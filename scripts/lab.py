"""Sprint 1 workflow for the VCM4 virtual board.

  doctor       locate the tools and print their versions
  check-board  check platform.repl, linker script and board.h against the YAML
  build        configure and build examples/uart-hello, then check the ELF
  verify       run the ELF in Renode and compare the captured UART0 output
  all          every step above, plus a negative test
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

ROOT = Path(__file__).resolve().parent.parent
BOARD = ROOT / "board" / "vcm4-reference"
PROJECT = ROOT / "examples" / "uart-hello"
EXPECTED = b"Hello from Cortex-M4 Virtual Lab!\r\n"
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
        head = re.match(r"(\w+):\s*([\w.]+)\s*@\s*sysbus(?:\s+(0x[0-9A-Fa-f]+))?$", line)
        if head:
            current = devices[head[1]] = {"model": head[2]}
            if head[3]:
                current["base"] = int(head[3], 16)
        elif current is not None and line.startswith(" "):
            prop = re.match(r"\s+(\w+):\s*(.+)$", line)
            irq = re.match(r"\s+->\s*nvic@(\d+)$", line)
            if prop:
                current[prop[1]] = prop[2].strip('"')
            elif irq:
                current["irq"] = int(irq[1])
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
        r"#define\s+(BOARD_\w+)\s+(\w+?)u?\s*$", header_text, re.M) if m[1] != "BOARD_H"}
    check("board.h clock", defines.get("BOARD_CPU_CLOCK_HZ"), clock)
    for name, item in config["peripherals"].items():
        if item["status"] == "reserved":
            if name in devices:
                problems.append(f"{name} is reserved but present in platform.repl")
            continue
        device = devices.get(name, {})
        for key in ("model", "base", "irq"):
            check(f"platform {name} {key}", device.get(key), item[key])
        if "frequency" in device:
            check(f"platform {name} frequency", number(name, "frequency"), clock)
        check(f"board.h {name} base", defines.get(f"BOARD_{name.upper()}_BASE"), item["base"])
        check(f"board.h {name} irq", defines.get(f"BOARD_{name.upper()}_IRQ"), item["irq"])

    spans = sorted((r["base"], r["base"] + r["size"], n) for n, r in
                   [*config["memory"].items(), *config["peripherals"].items()])
    for left, right in zip(spans, spans[1:]):
        if left[1] > right[0]:
            problems.append(f"{left[2]} overlaps {right[2]}")
    return problems


def load_config():
    return yaml.safe_load((BOARD / "board_config.yaml").read_text())


def check_board():
    problems = board_mismatches(
        load_config(),
        (BOARD / "platform.repl").read_text(),
        (PROJECT / "linker" / "cortexm4.ld").read_text(),
        (PROJECT / "include" / "board.h").read_text())
    if problems:
        raise LabError("Board files disagree:\n  " + "\n  ".join(problems))
    print("Board files match board_config.yaml")


def build(build_dir, negative=False, float_abi="soft"):
    gcc, ninja = find_tool("arm-none-eabi-gcc"), find_tool("ninja")
    cmake = find_tool("cmake")
    print(run([cmake, "-S", PROJECT, "-B", build_dir, "-G", "Ninja",
               f"-DCMAKE_MAKE_PROGRAM={ninja.as_posix()}",
               f"-DCMAKE_TOOLCHAIN_FILE={(PROJECT / 'cmake' / 'arm-gcc.cmake').as_posix()}",
               f"-DARM_GCC_BIN={gcc.parent.as_posix()}",
               f"-DVCM4_FLOAT_ABI={float_abi}",
               f"-DHELLO_NEGATIVE_TEST={'ON' if negative else 'OFF'}"], 120))
    print(run([cmake, "--build", build_dir, "--verbose"], 120))
    for name in ("firmware.elf", "firmware.bin", "firmware.map"):
        if not (build_dir / name).is_file():
            raise LabError(f"Build succeeded but {name} is missing")
    check_image(build_dir, gcc)


def check_image(build_dir, gcc):
    """Check vector table placement, initial stack pointer and reset vector."""
    nm = gcc.with_name(gcc.name.replace("gcc", "nm"))
    symbols = {}
    for line in run([nm, build_dir / "firmware.elf"], 30).splitlines():
        fields = line.split()
        if len(fields) == 3:
            symbols[fields[2]] = int(fields[0], 16)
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


def verify(build_dir):
    """Run for 0.5 s of virtual time; UART0 must emit exactly EXPECTED."""
    elf, log = build_dir / "firmware.elf", build_dir / "uart0.log"
    if not elf.is_file():
        raise LabError(f"{elf} not found; run build first")
    if log.exists():
        log.unlink()  # A stale capture must never pass.
    commands = "; ".join([
        f"$elf={renode_path(elf)}",
        f"include {renode_path(BOARD / 'run.resc')}",
        "sysbus WhatPeripheralIsAt 0x40001000",
        f"uart0 CreateFileBackend {renode_path(log)} true",
        'emulation RunFor "0.5"',
        "cpu PC",
        "quit"])
    output = run([find_tool("renode"), "--console", "--disable-gui", "--plain",
                  "-e", commands], 60, cwd=build_dir)
    (build_dir / "renode.log").write_text(output, encoding="utf-8")
    print(output)
    captured = log.read_bytes() if log.exists() else b""
    if captured != EXPECTED:
        raise LabError(f"UART0 mismatch\n  expected {EXPECTED!r}\n  captured {captured!r}")
    print(f"PASS: UART0 output is {captured!r}")


def negative_test():
    build_dir = PROJECT / "build-negative"
    build(build_dir, negative=True)
    try:
        verify(build_dir)
    except LabError as exc:
        if "Deliberately wrong message" in str(exc):
            print("PASS: the UART check rejected the wrong message")
            return
        raise
    raise LabError("Negative test failed: the wrong message was accepted")


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("command", choices=["doctor", "check-board", "build", "verify",
                                            "negative-test", "all"])
    parser.add_argument("--float-abi", choices=["soft", "softfp", "hard"], default="soft")
    parser.add_argument("--build-dir", type=Path, default=PROJECT / "build")
    args = parser.parse_args()
    build_dir = args.build_dir.resolve()
    if ROOT not in build_dir.parents:
        parser.error("--build-dir must be inside the repository")
    steps = {
        "doctor": doctor,
        "check-board": check_board,
        "build": lambda: build(build_dir, float_abi=args.float_abi),
        "verify": lambda: verify(build_dir),
        "negative-test": negative_test,
    }
    try:
        for name in steps if args.command == "all" else [args.command]:
            print(f"== {name}", flush=True)
            steps[name]()
    except LabError as exc:
        print(f"FAIL: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
