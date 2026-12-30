"""Build and check workflow for the VCM4 virtual board and its examples.

  doctor         locate the tools and print their versions
  check-board    check platform.repl, linker scripts and board.h against the YAML
  build          configure and build the examples, then check each ELF
  verify         run each ELF in Renode and check its observed behaviour
  negative-test  confirm that deliberately wrong firmware is rejected
  all            every step above
  trace          record a run and redraw each example's timing.svg
  live           animate one example in the browser while it runs
"""
import argparse
import glob
import os
import re
import shutil
import struct
import subprocess
import sys
from pathlib import Path

import yaml

from live import Recorder, Typist, serve
from timing_svg import Panel, render

ROOT = Path(__file__).resolve().parent.parent
BOARD = ROOT / "board" / "vcm4-reference"
EXAMPLES_DIR = ROOT / "examples"
# Files every example carries a copy of; check-board keeps the copies identical.
SHARED_FILES = ("cmake/arm-gcc.cmake", "include/board.h", "linker/cortexm4.ld",
                "startup/startup_cm4.c", "startup/system_cm4.c")
RENODE_VERSION = "1.17.1"
VS_CMAKE = ("C:/Program Files*/Microsoft Visual Studio/*/*/Common7/IDE/"
            "CommonExtensions/Microsoft/CMake/")
# name: (environment override, fallback locations)
TOOLS = {
    "arm-none-eabi-gcc": ("ARM_GCC", "C:/ST/STM32CubeIDE_*/STM32CubeIDE/plugins/"
                          "*gnu-tools-for-stm32*/tools/bin/arm-none-eabi-gcc.exe"),
    "cmake": ("CMAKE", VS_CMAKE + "CMake/bin/cmake.exe"),
    "ninja": ("NINJA", VS_CMAKE + "Ninja/ninja.exe"),
    "renode": ("RENODE", str(ROOT / "tools" / f"renode-{RENODE_VERSION}" / "**" / "renode.exe")),
}


class LabError(Exception):
    """An expected failure with a message for the user."""


def find_tool(name):
    env, pattern = TOOLS[name]
    override = os.environ.get(env)
    if override:
        if not Path(override).is_file():
            raise LabError(f"{env} is set but is not a file: {override}")
        return Path(override)
    # The pinned Renode wins over PATH; other tools prefer PATH.
    local = sorted(glob.glob(pattern, recursive=True))
    on_path = shutil.which(name)
    if name == "renode" and local:
        return Path(local[-1])
    if on_path:
        return Path(on_path)
    if local:
        return Path(local[-1])
    raise LabError(f"{name} not found. Install it, add it to PATH or set {env}.")


def run(args, timeout, **kwargs):
    args = [str(a) for a in args]
    try:
        result = subprocess.run(args, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                stdin=subprocess.DEVNULL, timeout=timeout, **kwargs)
    except subprocess.TimeoutExpired as exc:
        output = (exc.stdout or b"").decode(errors="replace")
        raise LabError(f"{Path(args[0]).name} timed out after {timeout} s\n{output}")
    output = result.stdout.decode(errors="replace")
    if result.returncode:
        raise LabError(f"{Path(args[0]).name} exited with {result.returncode}\n{output}")
    return output


def doctor():
    for name in TOOLS:
        path = find_tool(name)
        version = run([path, "--version"], 60).strip().splitlines()[0]
        print(f"{name}: {version}\n    {path}")
        if name == "renode" and RENODE_VERSION not in version:
            raise LabError(f"Renode {RENODE_VERSION} is required, found: {version}")


def _number(text):
    text = text.strip()
    scale = {"K": 1024, "M": 1024 * 1024}.get(text[-1].upper(), 1)
    return int(text[:-1] if scale > 1 else text, 0) * scale


def parse_repl(text):
    """Return {name: {model, base, <property>: value}} for a flat .repl file."""
    devices, current = {}, None
    for line in text.splitlines():
        line = line.split("//")[0].rstrip()
        head = re.match(r"(\w+):\s*([\w.]+)\s*@\s*(\w+)"
                        r"(?:\s+<?(0x[0-9A-Fa-f]+)(?:,\s*\+(0x[0-9A-Fa-f]+)>)?)?$", line)
        if head:
            current = devices[head[1]] = {"model": head[2], "parent": head[3]}
            if head[4]:
                current["base"] = int(head[4], 16)
            if head[5]:
                current["size"] = head[5]
        elif current is not None and line.startswith(" "):
            prop = re.match(r"\s+(\w+):\s*(.+)$", line)
            irq = re.match(r"\s+->\s*nvic@(\d+)$", line)
            pin = re.match(r"\s+(\d+)\s*->\s*(\w+)@0$", line)
            if prop:
                current[prop[1]] = prop[2].strip('"')
            elif irq:
                current["irq"] = int(irq[1])
            elif pin:
                current.setdefault("pins", {})[pin[2]] = int(pin[1])
    return devices


def board_mismatches(config, repl_text, linker_text, header_text):
    """List every disagreement between the board config and derived files."""
    problems = []

    def check(what, actual, expected):
        if actual != expected:
            problems.append(f"{what}: found {actual!r}, board_config.yaml says {expected!r}")

    def number(device, key):
        value = devices.get(device, {}).get(key)
        return None if value is None else _number(str(value))

    devices = parse_repl(repl_text)
    clock = config["cpu"]["clock_hz"]
    bits = config["cpu"]["nvic_priority_bits"]
    check("platform cpuType", devices.get("cpu", {}).get("cpuType"), config["cpu"]["type"])
    check("platform systickFrequency", number("nvic", "systickFrequency"), clock)
    check("platform priorityMask", number("nvic", "priorityMask"), (0xFF << (8 - bits)) & 0xFF)

    regions = {m[1].lower(): (_number(m[2]), _number(m[3])) for m in re.finditer(
        r"(\w+)\s*\(\w+\)\s*:\s*ORIGIN\s*=\s*(\w+)\s*,\s*LENGTH\s*=\s*(\w+)", linker_text)}
    for name, region in config["memory"].items():
        expected = (region["base"], region["size"])
        check(f"platform {name}", (number(name, "base"), number(name, "size")), expected)
        check(f"linker {name}", regions.get(name), expected)

    defines = {m[1]: _number(m[2]) for m in re.finditer(
        r"#define\s+(BOARD_\w+)\s+(\w+?)u?\s*(?:/\*.*)?$", header_text, re.M) if m[1] != "BOARD_H"}
    check("board.h clock", defines.get("BOARD_CPU_CLOCK_HZ"), clock)
    for name, item in config["peripherals"].items():
        if item["status"] == "reserved":
            if name in devices:
                problems.append(f"{name} is reserved but present in platform.repl")
            continue
        device = devices.get(name, {})
        for key in ("model", "base", "irq"):
            check(f"platform {name} {key}", device.get(key), item.get(key))
        if "size" in device:
            check(f"platform {name} size", number(name, "size"), item["size"])
        if "frequency" in device:
            check(f"platform {name} frequency", number(name, "frequency"), clock)
        check(f"board.h {name} base", defines.get(f"BOARD_{name.upper()}_BASE"), item["base"])
        check(f"board.h {name} irq", defines.get(f"BOARD_{name.upper()}_IRQ"),
              item.get("irq"))
    for name, led in config["leds"].items():
        device = devices.get(name, {})
        pins = devices.get(led["port"], {}).get("pins", {})
        check(f"platform {name} model", device.get("model"), "Miscellaneous.LED")
        check(f"platform {name} port", device.get("parent"), led["port"])
        check(f"platform {name} pin", pins.get(name), led["pin"])
        check(f"board.h {name} pin", defines.get(f"BOARD_{name.upper()}_PIN"), led["pin"])

    spans = sorted((r["base"], r["base"] + r["size"], n) for n, r in
                   [*config["memory"].items(), *config["peripherals"].items()])
    for left, right in zip(spans, spans[1:]):
        if left[1] > right[0]:
            problems.append(f"{left[2]} overlaps {right[2]}")
    return problems


def load_config():
    return yaml.safe_load((BOARD / "board_config.yaml").read_text())


def check_board():
    config, problems = load_config(), []
    repl = (BOARD / "platform.repl").read_text()
    reference, *others = EXAMPLES
    for example in EXAMPLES:
        project = EXAMPLES_DIR / example
        problems += [f"{example}: {p}" for p in board_mismatches(
            config, repl, (project / "linker" / "cortexm4.ld").read_text(),
            (project / "include" / "board.h").read_text())]
    for example in others:
        problems += [f"{example}/{name} differs from {reference}/{name}"
                     for name in SHARED_FILES
                     if (EXAMPLES_DIR / example / name).read_text()
                     != (EXAMPLES_DIR / reference / name).read_text()]
    if problems:
        raise LabError("Board files disagree:\n  " + "\n  ".join(problems))
    print("Board files match board_config.yaml")


def build_path(example, float_abi, negative=False):
    suffix = ("" if float_abi == "soft" else f"-{float_abi}") + ("-negative" if negative else "")
    return EXAMPLES_DIR / example / f"build{suffix}"


def build(example, float_abi, negative=False):
    project, build_dir = EXAMPLES_DIR / example, build_path(example, float_abi, negative)
    gcc, ninja = find_tool("arm-none-eabi-gcc"), find_tool("ninja")
    cmake = find_tool("cmake")
    print(run([cmake, "-S", project, "-B", build_dir, "-G", "Ninja",
               f"-DCMAKE_MAKE_PROGRAM={ninja.as_posix()}",
               f"-DCMAKE_TOOLCHAIN_FILE={(project / 'cmake' / 'arm-gcc.cmake').as_posix()}",
               f"-DARM_GCC_BIN={gcc.parent.as_posix()}",
               f"-DVCM4_FLOAT_ABI={float_abi}",
               f"-DNEGATIVE_TEST={'ON' if negative else 'OFF'}"], 120))
    print(run([cmake, "--build", build_dir, "--verbose"], 120))
    for name in ("firmware.elf", "firmware.bin", "firmware.map"):
        if not (build_dir / name).is_file():
            raise LabError(f"Build succeeded but {name} is missing")
    check_image(build_dir)


def read_symbols(elf):
    gcc = find_tool("arm-none-eabi-gcc")
    fields = [line.split() for line in
              run([gcc.with_name(gcc.name.replace("gcc", "nm")), elf], 30).splitlines()]
    return {f[2]: int(f[0], 16) for f in fields if len(f) == 3}


def check_image(build_dir):
    """Check vector table placement, initial stack pointer and reset vector."""
    symbols = read_symbols(build_dir / "firmware.elf")
    memory = load_config()["memory"]
    stack, reset = struct.unpack("<II", (build_dir / "firmware.bin").read_bytes()[:8])
    top = memory["sram"]["base"] + memory["sram"]["size"]
    if symbols["g_vectors"] != memory["flash"]["base"]:
        raise LabError(f"Vector table is at {symbols['g_vectors']:#x}")
    if stack != top:
        raise LabError(f"Initial stack pointer is {stack:#x}, expected {top:#x}")
    if reset != (symbols["Reset_Handler"] | 1):
        raise LabError(f"Reset vector {reset:#x} is not Reset_Handler with the Thumb bit")
    print(f"ELF checks passed: vectors {symbols['g_vectors']:#010x}, "
          f"SP {stack:#010x}, reset {reset:#010x}")


def renode_path(path):
    return "@" + Path(path).resolve().as_posix().replace(" ", "\\ ")


def renode_args(build_dir, commands, stay=False):
    """Command line that loads the build's ELF on the board and runs monitor commands.

    With stay, Renode then keeps reading monitor commands from stdin instead of quitting.
    """
    elf = build_dir / "firmware.elf"
    if not elf.is_file():
        raise LabError(f"{elf} not found; run build first")
    script = "; ".join([f"$elf={renode_path(elf)}",
                        f"include {renode_path(BOARD / 'run.resc')}", *commands, *([] if stay else ["quit"])])
    return [find_tool("renode"), "--console", "--disable-gui", "--plain", "-e", script]


def simulate(build_dir, commands):
    """Run monitor commands on the loaded board and return the log."""
    output = run(renode_args(build_dir, commands), 60, cwd=build_dir)
    (build_dir / "renode.log").write_text(output, encoding="utf-8")
    print(output)
    return output


def observe_uart(build_dir):
    """Return the bytes UART0 sends in 0.5 s of virtual time."""
    log = build_dir / "uart0.log"
    if log.exists():
        log.unlink()  # A stale capture must never pass.
    simulate(build_dir, [f"uart0 CreateFileBackend {renode_path(log)} true",
                         'emulation RunFor "0.5"'])
    return log.read_bytes() if log.exists() else b""


# Virtual times in ms: 10 ms either side of each expected 500 ms LED edge.
LED_SAMPLES = (10, 490, 510, 990, 1010, 1490, 1510, 1990, 2010)


def led_behaviour(period_ms):
    """LED0 state at each sample, and edges seen, when toggled every period_ms."""
    return {"states": [t // period_ms % 2 == 1 for t in LED_SAMPLES],
            "transitions": LED_SAMPLES[-1] // period_ms}


def parse_led_log(output):
    """Return ([(state, ticks) per sample], number of LED transitions)."""
    # Renode logs asynchronously, so a log line can land inside a sample.
    replies = "\n".join(line for line in output.splitlines()
                        if not re.match(r"\[\d\d:\d\d:\d\d", line))
    samples = re.findall(r"^SAMPLE\s+(True|False)\s+(0x[0-9A-Fa-f]+)\s*$", replies, re.M)
    return ([(state == "True", int(ticks, 16)) for state, ticks in samples],
            len(re.findall(r"LED state changed to (?:True|False)", output)))


def observe_led(build_dir):
    """Sample LED0 and the SysTick interrupt count over virtual time."""
    ticks_address = read_symbols(build_dir / "firmware.elf")["g_ticks"]
    commands, now = ["logLevel -1 gpioa.led0"], 0
    for sample in LED_SAMPLES:
        commands += [f'emulation RunFor "{(sample - now) / 1000}"', 'echo "SAMPLE"',
                     "gpioa.led0 State", f"sysbus ReadDoubleWord {ticks_address:#x}"]
        now = sample
    samples, transitions = parse_led_log(simulate(build_dir, commands))
    if len(samples) != len(LED_SAMPLES):
        raise LabError(f"Expected {len(LED_SAMPLES)} LED samples, got {len(samples)}")
    print("SysTick interrupts at each sample: " + ", ".join(str(t) for _, t in samples))
    for expected, (_, ticks) in zip(LED_SAMPLES, samples):
        if abs(ticks - expected) > 1:
            raise LabError(f"SysTick fired {ticks} times in {expected} ms, expected one per ms")
    return {"states": [state for state, _ in samples], "transitions": transitions}


COMMAND_READY = "Ready. Type help for commands.\r\n"
BYTE_GAP = '"0.0001"'  # Seconds between typed bytes; 115200 baud needs 87 us.
# (input, sent as one burst?, expected reply, expected LED0 state afterwards)
COMMAND_STEPS = (
    ("status\r", False, "LED0 is off\r\n", False),
    ("led on\r", False, "OK\r\n", True),
    ("status\r\n", False, "LED0 is on\r\n", True),  # CR LF counts as one line ending.
    ("led off\n", False, "OK\r\n", False),
    ("help\r", False, "Commands: led on, led off, status, help\r\n", False),
    ("LED ON\r", False, "ERR unknown command\r\n", False),
    ("led on" + "x" * 34 + "\r", False, "ERR line too long\r\n", False),
    ("led on\r", True, "OK\r\n", True),
    ("x" * 100, True, "ERR input lost\r\n", True),  # The driver buffers 63 bytes.
    ("led off\r", False, "", True),  # Still the damaged line, so it must not run.
    ("status\r", False, "LED0 is on\r\n", True),
)


def command_behaviour():
    """Expected UART output, LED0 states and total receive interrupts after each step."""
    interrupts, total = [], 0
    for text, burst, _, _ in COMMAND_STEPS:
        total += 1 if burst else len(text)
        interrupts.append(total)
    return {"output": (COMMAND_READY + "".join(step[2] for step in COMMAND_STEPS)).encode(),
            "leds": [step[3] for step in COMMAND_STEPS], "interrupts": interrupts}


def type_commands(text, burst=False):
    """Monitor commands that send text to UART0, then let the firmware respond."""
    commands = []
    for byte in text.encode():
        commands.append(f"uart0 WriteChar {byte:#x}")
        if not burst:
            commands.append(f"emulation RunFor {BYTE_GAP}")
    return commands + ['emulation RunFor "0.001"']


def observe_commands(build_dir):
    """Type each step into UART0; record the replies, LED0 and receive interrupts."""
    counter = read_symbols(build_dir / "firmware.elf")["g_rx_interrupts"]
    log = build_dir / "uart0.log"
    if log.exists():
        log.unlink()  # A stale capture must never pass.
    commands = [f"uart0 CreateFileBackend {renode_path(log)} true", 'emulation RunFor "0.001"']
    for text, burst, _, _ in COMMAND_STEPS:
        commands += [*type_commands(text, burst), 'echo "SAMPLE"', "gpioa.led0 State",
                     f"sysbus ReadDoubleWord {counter:#x}"]
    samples, _ = parse_led_log(simulate(build_dir, commands))
    if len(samples) != len(COMMAND_STEPS):
        raise LabError(f"Expected {len(COMMAND_STEPS)} samples, got {len(samples)}")
    return {"output": log.read_bytes() if log.exists() else b"",
            "leds": [led for led, _ in samples], "interrupts": [n for _, n in samples]}


TRACE_NOTE = ("Recorded in Renode's virtual time, which assumes 100 million instructions per "
              "second. Not cycle-accurate.")

# Hook expression: virtual time in microseconds.
STAMP = "self.GetMachine().ElapsedVirtualTime.TimeElapsed.TotalMicroseconds"


def watch_writes(tag, register):
    """Print "tag time value" whenever the firmware writes a 32-bit address."""
    return f"sysbus AddWatchpointHook {register:#x} 4 2 \"print '{tag} %s %s' % ({STAMP}, value)\""


def hook_commands(functions, register):
    """Print "EV name time" on function entry and "WR time value" on register writes."""
    commands = [f"cpu AddHook {address:#x} \"print 'EV {name} %s' % {STAMP}\""
                for name, address in functions.items()]
    return [*commands, watch_writes("WR", register)]


def record(build_dir, functions, register, run_for, extra=()):
    """Run and return ({name: [entry times]}, [(time, value written)], log) in us."""
    commands = hook_commands(functions, register)
    log = simulate(build_dir, [*commands, *extra, f'emulation RunFor "{run_for}"'])
    calls = {name: [float(t) for t in re.findall(rf"^EV {name} ([\d.]+)\s*$", log, re.M)]
             for name in functions}
    writes = [(float(t), int(v)) for t, v in re.findall(r"^WR ([\d.]+) (\d+)\s*$", log, re.M)]
    missing = [name for name, times in calls.items() if not times]
    if missing:
        raise LabError(f"Trace never reached: {', '.join(missing)}")
    return calls, writes, log


def find_wfi(build_dir, main_address):
    """Address of the first wfi (0xBF30) in main; the image is linked at address 0."""
    code = (build_dir / "firmware.bin").read_bytes()
    for address in range(main_address & ~1, len(code) - 1, 2):
        if code[address:address + 2] == b"\x30\xbf":
            return address
    raise LabError("No wfi instruction found in main")


def hook_points(example, build_dir):
    """Return ({name: address} to hook, register to watch) for an example."""
    symbols = read_symbols(build_dir / "firmware.elf")
    if example == "systick-led":
        return {"SysTick_Handler": symbols["SysTick_Handler"] & ~1}, 0x40000018  # BSRR
    if example == "uart-command":
        # A watchpoint's time stamp can lag until the next CPU hook, so also hook the
        # functions that write the registers of interest.
        names = ("UART0_IRQHandler", "gpio_write", "uart_write")
        return {name: symbols[name] & ~1 for name in names}, 0x40001000  # UARTDR
    names = ("Reset_Handler", "main", "uart_init", "uart_write")
    functions = {name: symbols[name] & ~1 for name in names}
    functions["wfi"] = find_wfi(build_dir, symbols["main"])
    return functions, 0x40001000  # UARTDR


def trace_uart(build_dir):
    functions, register = hook_points("uart-hello", build_dir)
    calls, writes, _ = record(build_dir, functions, register, "0.001")
    sent = bytes(value for _, value in writes)
    if sent != EXAMPLES["uart-hello"][1]:
        raise LabError(f"Trace saw unexpected UART data: {sent!r}")
    starts = [calls[name][0] for name in functions]
    end = starts[-1] + 0.4
    labels = ["Reset", "main", "uart_init", "uart_write (polling loop)", "sleep"]
    panel = Panel("From reset to sleep", 0, end, 0.5, "\u00b5s")
    panel.segments("CPU", list(zip(starts, starts[1:] + [end], labels)))
    ends = [t for t, _ in writes[1:]] + [starts[-1]]
    names = {13: "CR", 10: "LF", 32: "\u2423"}
    panel.segments("UART0 data", [(t, e, names.get(v, chr(v)))
                                  for (t, v), e in zip(writes, ends)])
    return render(
        "UART Hello World: recorded execution",
        f"The CPU runs Reset, main, uart_init and uart_write, then sleeps at "
        f"{starts[-1]:.2f} microseconds. {len(sent)} bytes are written to UART0.",
        ["The unlabelled sliver after Reset is main calling uart_init.",
         "Each UART0 box starts when the CPU writes that byte to UARTDR. \u2423 is a space.",
         "Renode sends bytes instantly. At 115200 baud, real hardware needs about 87 \u00b5s "
         "per byte.", TRACE_NOTE], [panel])


def trace_led(build_dir):
    calls, writes, log = record(build_dir, *hook_points("systick-led", build_dir), "2.01",
                                ["logLevel -1 gpioa.led0"])
    pin = load_config()["leds"]["led0"]["pin"]
    ticks = [t / 1000 for t in calls["SysTick_Handler"]]
    edges = [(0, 0)] + [(t / 1000, 1 if value >> pin & 1 else 0) for t, value in writes]
    # The register writes must agree with what the LED model itself reported.
    reported = [state == "True" for state in re.findall(r"LED state changed to (\w+)", log)]
    changes = [new == 1 for (_, old), (_, new) in zip(edges, edges[1:]) if new != old]
    if changes != reported or len(changes) != EXAMPLES["systick-led"][1]["transitions"]:
        raise LabError(f"LED trace disagrees with the LED model: {changes} / {reported}")
    overview = Panel("Whole run: LED0 toggles every 500 ms", 0, 2010, 250, "ms")
    overview.level("LED0 (PA5)", edges)
    zoom = Panel("Zoom on the first toggle: the 500th interrupt turns LED0 on", 495, 505, 1, "ms")
    zoom.events("SysTick IRQ", ticks)
    zoom.level("LED0 (PA5)", edges)
    return render(
        "SysTick LED: recorded execution",
        f"LED0 changes {len(changes)} times in 2010 ms, once every 500 ms. "
        f"SysTick interrupts occur every 1 ms.",
        ["Each SysTick mark is one entry to SysTick_Handler, which is too short to show as "
         "a width here.", TRACE_NOTE], [overview, zoom])


def trace_commands(build_dir):
    typed, reply = "led on\r", "OK\r\n"
    # Watch BSRR as well as UARTDR. The LED pin starts low and is set by the command.
    calls, writes, log = record(
        build_dir, *hook_points("uart-command", build_dir), "0.0001",
        [watch_writes("LED", 0x40000018), 'emulation RunFor "0.001"', *type_commands(typed)])
    interrupts = calls["UART0_IRQHandler"]
    sent = bytes(value for _, value in writes).decode()
    pin = load_config()["leds"]["led0"]["pin"]
    edges = [(float(t), int(v) >> pin & 1)
             for t, v in re.findall(r"^LED ([\d.]+) (\d+)\s*$", log, re.M)]
    if sent != COMMAND_READY + reply or len(interrupts) != len(typed) \
            or [level for _, level in edges] != [0, 1]:
        raise LabError(f"Trace saw {sent!r}, {len(interrupts)} interrupts, LED writes {edges}")
    names = {"\r": "CR", "\n": "LF", " ": "\u2423"}
    answers = writes[-len(reply):]
    if not interrupts[-1] < edges[-1][0] < answers[0][0]:
        raise LabError("Trace times are out of order: expected interrupt, LED, then reply")
    overview = Panel("Typing \"led on\" and Enter: one interrupt per byte",
                     900, 1700, 100, "\u00b5s")
    overview.segments("UART0 in", [(t - 87, t, names.get(c, c))
                                   for t, c in zip(interrupts, typed)])
    overview.events("UART0 IRQ", interrupts)
    overview.level("LED0 (PA5)", edges)
    last = interrupts[-1]
    zoom = Panel("Zoom on Enter: the command runs and the reply is sent",
                 0, 2.5, 0.5, "\u00b5s")
    zoom.events("UART0 IRQ", [0])
    zoom.level("LED0 (PA5)", [(t - last, v) for t, v in edges])
    ends = [t for t, _ in answers[1:]] + [answers[-1][0] + 0.3]
    zoom.segments("UART0 out", [(t - last, e - last, names.get(chr(v), chr(v)))
                                for (t, v), e in zip(answers, ends)])
    if answers[-1][0] - last > 2.2:
        raise LabError("The reply no longer fits the zoomed panel; widen it")
    return render(
        "UART command receiver: recorded execution",
        f"Seven typed bytes cause seven interrupts. After Enter, LED0 turns on "
        f"{edges[-1][0] - last:.2f} microseconds later and the firmware replies OK.",
        ["\u2423 is a space. Renode delivers input instantly; the UART0 in boxes are drawn "
         "87 \u00b5s wide to show a byte at 115200 baud.",
         "The zoom counts from the last interrupt. Each output box starts when the CPU "
         "writes that byte to UARTDR.", TRACE_NOTE], [overview, zoom])


TRACERS = {"uart-hello": trace_uart, "systick-led": trace_led, "uart-command": trace_commands}
# Default live run time in seconds. The UART greeting is over in 5 us, so it has none.
LIVE_SECONDS = {"uart-hello": None, "systick-led": 30, "uart-command": 300}


def trace(example, float_abi):
    build(example, float_abi)
    target = EXAMPLES_DIR / example / "timing.svg"
    svg = TRACERS[example](build_path(example, float_abi))
    target.write_bytes(svg.encode("utf-8"))
    print(f"Wrote {target.relative_to(ROOT).as_posix()}")


def live(example, float_abi, seconds, port, open_browser):
    build(example, float_abi)
    build_dir = build_path(example, float_abi)
    recorder = Recorder(example, load_config()["leds"]["led0"]["pin"])
    seconds = seconds or LIVE_SECONDS[example]
    if example == "uart-command":
        # Interactive: Renode free-runs while the page's input arrives through its stdin.
        commands = [*hook_commands(*hook_points(example, build_dir)),
                    watch_writes("LED", 0x40000018),
                    "uart0 AddAfterReadDoubleWordHook 0 "  # Bytes the CPU reads from UARTDR.
                    f"\"print 'RD %s %s' % ({STAMP}, value)\"", "start"]
        serve(renode_args(build_dir, commands, stay=True), build_dir, recorder, port,
              open_browser, Typist(recorder, seconds))
        return
    # The UART demo sleeps after 5 us, so recording it needs only a moment.
    run_for = seconds if example == "systick-led" else 0.001
    functions, register = hook_points(example, build_dir)
    commands = hook_commands({} if example == "systick-led" else functions, register)
    if example == "systick-led":
        # Watch the firmware's tick counter rather than hooking SysTick_Handler:
        # a CPU hook hit 1000 times a second makes Renode slower and slower.
        address = read_symbols(build_dir / "firmware.elf")["g_ticks"]
        commands.append(
            f"sysbus AddWatchpointHook {address:#x} 4 2 \"import System; value % 20 == 0 "
            f"and System.Console.Out.WriteLine('TK %s %s' % ({STAMP}, value))\"")
    commands.append(f'emulation RunFor "{run_for}"')
    serve(renode_args(build_dir, commands), build_dir, recorder, port, open_browser)


# name: (observe, correct behaviour, exact behaviour of the NEGATIVE_TEST build)
EXAMPLES = {
    "uart-hello": (observe_uart, b"Hello from Cortex-M4 Virtual Lab!\r\n",
                   b"Deliberately wrong message\r\n"),
    "systick-led": (observe_led, led_behaviour(500), led_behaviour(300)),
    # The wrong build never enables the receive interrupt, so it only prints the banner.
    "uart-command": (observe_commands, command_behaviour(),
                     {"output": COMMAND_READY.encode(), "leds": [False] * len(COMMAND_STEPS),
                      "interrupts": [0] * len(COMMAND_STEPS)}),
}


def verify(example, float_abi):
    observe, expected, _ = EXAMPLES[example]
    observed = observe(build_path(example, float_abi))
    if observed != expected:
        raise LabError(f"{example} mismatch\n  expected {expected!r}\n  observed {observed!r}")
    print(f"PASS: {example} observed {observed!r}")


def negative_test(example, float_abi):
    """The wrong firmware must run, and differ from correct in the predicted way."""
    observe, expected, wrong = EXAMPLES[example]
    build(example, float_abi, negative=True)
    observed = observe(build_path(example, float_abi, negative=True))
    if observed == expected or observed != wrong:
        raise LabError(f"{example} negative test\n  expected {wrong!r}\n  observed {observed!r}")
    print(f"PASS: {example} check rejected the wrong firmware")


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    board_steps = {"doctor": doctor, "check-board": check_board}
    example_steps = {"build": build, "verify": verify, "negative-test": negative_test}
    parser.add_argument("command", choices=[*board_steps, *example_steps, "all", "trace", "live"])
    parser.add_argument("--example", choices=list(EXAMPLES), help="default: every example")
    parser.add_argument("--float-abi", choices=["soft", "softfp", "hard"], default="soft")
    parser.add_argument("--seconds", type=int,
                        help="live: run time (default 30 for systick-led, 300 for uart-command)")
    parser.add_argument("--port", type=int, default=0, help="live: default picks a free port")
    parser.add_argument("--no-browser", action="store_true", help="live: only print the address")
    args = parser.parse_args()
    if args.command == "live" and not args.example:
        parser.error("live needs --example")
    if args.seconds is not None and not 1 <= args.seconds <= 3600:
        parser.error("--seconds must be between 1 and 3600")
    try:
        for name, step in board_steps.items():
            if args.command in (name, "all"):
                print(f"== {name}", flush=True)
                step()
        for example in [args.example] if args.example else EXAMPLES:
            for name, step in example_steps.items():
                if args.command in (name, "all"):
                    print(f"== {name} {example}", flush=True)
                    step(example, args.float_abi)
            if args.command == "live":
                live(example, args.float_abi, args.seconds, args.port, not args.no_browser)
            if args.command == "trace":
                print(f"== trace {example}", flush=True)
                trace(example, args.float_abi)
    except LabError as exc:
        print(f"FAIL: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
