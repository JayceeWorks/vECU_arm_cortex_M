# CortexM AI Lab

**No board. No code. Create an embedded world.**

## Purpose

Trying out an embedded idea usually means buying a board, installing a
toolchain, and writing startup code and drivers before anything runs. CortexM
AI Lab is a hobby project that aims to remove those hurdles.

The goal is a Visual Studio Code extension where you describe the firmware you
want in plain English. It will then:

1. Turn the request into a checked specification for the virtual board.
2. Generate the C code and project files.
3. Build them with the Arm GNU Toolchain.
4. Run the firmware on a simulated Cortex-M4 board in Renode.
5. Show the output and help you debug it.

One rule guides the project: **compiling is not the same as working**. A result
counts only when it has been observed in the emulator or debugger.

The board is a simulation target defined by this project. It does not copy a
commercial microcontroller, and it does not replace testing on real hardware.

## Current status

| Part | Status |
|---|---|
| Cortex-M4 virtual board in Renode | Working |
| Demos: UART Hello World, SysTick LED, UART command receiver | Working and verified |
| Timing diagrams | Working |
| Live browser view | Working |
| GDB debugging | Next |
| Project generation from plain English | Not started |
| VS Code extension | Not started |

Today each demo is a fixed firmware project, run from the command line. See
[PENDING_WORK.md](PENDING_WORK.md) for the remaining work.

## Procedure (Windows)

Run every command in PowerShell from the repository root. Do steps 1 to 3 once
per computer, then repeat steps 4 and 5 whenever you change the firmware.

### Step 1: Install the build tools

You need Python 3.9 or later, `arm-none-eabi-gcc`, CMake 3.20 or later, and
Ninja.

`scripts/lab.py` looks for the compiler, CMake and Ninja on PATH, then in
STM32CubeIDE (`C:\ST`) and Visual Studio. To choose one yourself, set
`ARM_GCC`, `CMAKE`, `NINJA` or `RENODE` to the full path of the executable.

### Step 2: Install Renode 1.17.1

This unpacks Renode into the git-ignored `tools` folder. Skip it if
`tools\renode-1.17.1` already exists.

```powershell
$zip = "$env:TEMP\renode-1.17.1.windows-portable.zip"
curl.exe -fL -o $zip https://github.com/renode/renode/releases/download/v1.17.1/renode-1.17.1.windows-portable.zip
(Get-FileHash $zip -Algorithm SHA256).Hash -eq "226e7f984e9532847733ef3befe11063a225991e6ad7e7c1423d1f59edf2e744"
```

Continue only if the last command prints `True`:

```powershell
Expand-Archive $zip tools\renode-1.17.1
```

### Step 3: Create the Python environment and check the tools

```powershell
py -3 -m venv .venv
.venv\Scripts\python -m pip install -r scripts\requirements.txt
.venv\Scripts\python scripts\lab.py doctor
```

`doctor` prints the path and version of each tool, or says which is missing.

### Step 4: Build, run and verify

```powershell
.venv\Scripts\python scripts\lab.py all
```

A successful run includes these lines:

```text
PASS: uart-hello observed b'Hello from Cortex-M4 Virtual Lab!\r\n'
PASS: uart-hello check rejected the wrong firmware
PASS: systick-led observed {'states': [False, False, True, True, False, False, True, True, False], 'transitions': 4}
PASS: systick-led check rejected the wrong firmware
PASS: uart-command observed {'output': b'Ready. Type help for commands.\r\n...
PASS: uart-command check rejected the wrong firmware
```

To run one step at a time:

| Command | What it does |
|---|---|
| `lab.py doctor` | Finds the tools and prints their versions |
| `lab.py check-board` | Checks the board files against `board_config.yaml` |
| `lab.py build` | Builds each example and checks its ELF |
| `lab.py verify` | Runs each ELF in Renode and checks UART0, LED0 or both |
| `lab.py negative-test` | Confirms that deliberately wrong firmware is rejected |
| `lab.py trace` | Records a run and redraws each example's `timing.svg` (not part of `all`) |
| `lab.py live --example <name>` | Animates one example in the browser (see below) |

Add `--example uart-hello`, `systick-led` or `uart-command` to run only one demo. Add
`--float-abi hard` to use the FPU ABI; give it to both `build` and `verify`.

### Optional: Watch a demo in the browser

```powershell
.venv\Scripts\python scripts\lab.py live --example systick-led
.venv\Scripts\python scripts\lab.py live --example uart-hello
.venv\Scripts\python scripts\lab.py live --example uart-command
```

The LED demo animates live while the firmware runs, for 30 seconds unless you
add `--seconds`. The UART demo finishes in about 4 µs, so the page replays the
recorded run in slow motion instead. In the command demo you type commands on
the page and watch each byte arrive; it runs for 300 seconds unless you add
`--seconds`. The page is served only to your own
computer. Press Ctrl+C in the terminal to stop.

### Step 5: Run the unit tests

```powershell
.venv\Scripts\python -m unittest discover -s scripts/tests
```

### Optional: Run the board by hand

Build first (step 4), then:

```powershell
tools\renode-1.17.1\renode_1.17.1-portable\renode.exe --console --disable-gui -e 'include @board/vcm4-reference/run.resc; showAnalyzer uart0; start'
```

The greeting appears in the console log. For the LED demo, whose log shows a
state change every 500 ms:

```powershell
tools\renode-1.17.1\renode_1.17.1-portable\renode.exe --console --disable-gui -e '$elf=@examples/systick-led/build/firmware.elf; include @board/vcm4-reference/run.resc; logLevel -1 gpioa.led0; start'
```

To type commands to the third demo, see its
[README](examples/uart-command/README.md#type-commands-in-renode).

At the `(vcm4)` prompt, use `pause`,
`start`, `machine Reset` (restarts the firmware) and `quit`.

## Troubleshooting

| Problem | What to do |
|---|---|
| `... not found. Install it, add it to PATH or set ...` | Set the named variable to the full path of the executable |
| `Renode 1.17.1 is required` | Repeat step 2, and clear `RENODE` if it points to another version |
| `Board files disagree` | Update the listed file to match `board_config.yaml` |
| `... mismatch` | Read `renode.log` in that example's `build` folder (and `uart0.log` for the UART demos) |
| `No module named 'yaml'` | Repeat step 3 and use `.venv\Scripts\python`, not `python` |

## Layout

| Path | Purpose |
|---|---|
| `board/vcm4-reference/` | Board definition and Renode files |
| [`examples/uart-hello/`](examples/uart-hello/README.md) | Demo 1: polled UART output |
| [`examples/systick-led/`](examples/systick-led/README.md) | Demo 2: SysTick interrupt toggles LED0 |
| [`examples/uart-command/`](examples/uart-command/README.md) | Demo 3: interrupt-driven UART commands |
| `scripts/lab.py` | Build, run and check workflow |
| `docs/virtual-board-spec.md` | Memory map, register contracts and limits |
| `PENDING_WORK.md` | Remaining tasks by milestone |
