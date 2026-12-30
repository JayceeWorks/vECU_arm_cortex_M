# CortexM AI Lab

Sprint 1: a product-defined Cortex-M4 virtual board that runs a UART Hello
World in Renode. The AI backend and VS Code extension are not started yet.

See [PENDING_WORK.md](PENDING_WORK.md) for what is left to do.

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
PASS: UART0 output is b'Hello from Cortex-M4 Virtual Lab!\r\n'
PASS: the UART check rejected the wrong message
```

To run one step at a time:

| Command | What it does |
|---|---|
| `lab.py doctor` | Finds the tools and prints their versions |
| `lab.py check-board` | Checks the board files against `board_config.yaml` |
| `lab.py build` | Builds the firmware and checks the ELF |
| `lab.py verify` | Runs the ELF in Renode and checks UART0 |
| `lab.py negative-test` | Confirms that a wrong message is rejected |

Add `--float-abi hard` to `build` to use the FPU ABI.

### Step 5: Run the unit tests

```powershell
.venv\Scripts\python -m unittest discover -s scripts/tests
```

### Optional: Run the board by hand

Build first (step 4), then:

```powershell
tools\renode-1.17.1\renode_1.17.1-portable\renode.exe --console --disable-gui -e 'include @board/vcm4-reference/run.resc; showAnalyzer uart0; start'
```

The greeting appears in the console log. At the `(vcm4)` prompt, use `pause`,
`start`, `machine Reset` (restarts the firmware) and `quit`.

## Troubleshooting

| Problem | What to do |
|---|---|
| `... not found. Install it, add it to PATH or set ...` | Set the named variable to the full path of the executable |
| `Renode 1.17.1 is required` | Repeat step 2, and clear `RENODE` if it points to another version |
| `Board files disagree` | Update the listed file to match `board_config.yaml` |
| `UART0 mismatch` | Read `uart0.log` and `renode.log` in `examples/uart-hello/build` |
| `No module named 'yaml'` | Repeat step 3 and use `.venv\Scripts\python`, not `python` |

## Layout

| Path | Purpose |
|---|---|
| `board/vcm4-reference/` | Board definition and Renode files |
| `examples/uart-hello/` | Firmware project |
| `scripts/lab.py` | Build, run and check workflow |
| `docs/virtual-board-spec.md` | Memory map, UART contract and limits |
| `PENDING_WORK.md` | Remaining tasks by milestone |
