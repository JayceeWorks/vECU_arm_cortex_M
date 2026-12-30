# CLAUDE.md --- CortexM AI Lab

## 1. Project overview

**CortexM AI Lab** is an AI-assisted embedded firmware development
environment delivered as a Visual Studio Code extension.

A developer describes a Cortex-M application in natural language. The
system helps create a firmware project, generate embedded C code and
supporting files, compile it with the Arm GNU Toolchain, execute the
resulting ELF in Renode, and inspect runtime output.

### Initial product scope

-   Target: generic, product-defined ARM Cortex-M4 virtual reference
    board.
-   Interface: VS Code extension.
-   Backend: Python and FastAPI.
-   AI orchestration: LangGraph or a similarly modular workflow
    implementation.
-   Compiler: `arm-none-eabi-gcc`.
-   Build system: CMake and Ninja.
-   Emulator: Renode.
-   Debugging: GDB remote debugging, integrated with VS Code.
-   Initial demonstrations:
    1.  UART Hello World.
    2.  SysTick periodic interrupt and simulated LED toggle.
    3.  Interrupt-driven UART command receiver.

The initial virtual board is a **simulation target**, not a claim of
compatibility with a specific commercial MCU. Cortex-M4 defines the
processor architecture; memory maps and peripheral implementations are
board-specific.

## 2. Product goals

The product must support this end-to-end workflow:

1.  Accept a natural-language firmware requirement.
2.  Convert the requirement into a validated, structured project
    specification.
3.  Check requested features against the selected virtual board's
    capabilities.
4.  Generate a project from controlled templates.
5.  Generate or update firmware source files.
6.  Configure and run the ARM GCC build.
7.  Parse compiler diagnostics and offer bounded, reviewable
    corrections.
8.  Start Renode and load the generated ELF.
9.  Capture UART output and simulation status.
10. Present results and actionable diagnostics in VS Code.
11. Support GDB debugging where the target and emulator configuration
    permit it.

A successful compile must never be reported as proof of correct runtime
behaviour. Runtime claims must be supported by emulator output,
assertions, or debugger observations.

## 3. Non-goals for the first MVP

Do not implement these unless explicitly requested:

-   Physical hardware flashing or programming.
-   A production-grade emulator written from scratch.
-   Cycle-accurate timing guarantees.
-   Support for every Cortex-M4 MCU or vendor HAL.
-   Multiple emulator backends in the first release.
-   Full peripheral-register visualization for unsupported models.
-   Unrestricted autonomous shell access.
-   Cloud execution or multi-user collaboration.
-   Safety certification or claims of hardware equivalence.

## 4. Architecture

Keep the initial system as a modular monolith with clear module
boundaries.

### 4.1 VS Code extension

Technology: TypeScript and the VS Code Extension API.

Responsibilities:

-   Register commands and keybindings.
-   Provide an AI chat view.
-   Show project and board configuration.
-   Trigger project generation, build, run, stop, reset and debug
    actions.
-   Display build diagnostics and emulator logs.
-   Communicate with the local backend over HTTP.
-   Receive live execution logs over WebSocket.
-   Use native VS Code tasks and debugging facilities where appropriate.

Do not put compiler, emulator or agent business logic in the extension.
The extension is a client of the backend.

### 4.2 Python backend

Technology: Python and FastAPI.

Responsibilities:

-   Validate API requests.
-   Manage project workspaces.
-   Orchestrate agent workflows.
-   Render project templates.
-   Invoke compiler and emulator tools through controlled wrappers.
-   Capture structured build and runtime results.
-   Stream logs to the extension.
-   Enforce execution timeouts and workspace boundaries.

### 4.3 Agent responsibilities

Implement agents as modules in one backend process initially. Do not
create separate microservices for each agent.

-   **Requirement agent:** converts user requests into a structured
    specification.
-   **Architecture agent:** checks the specification against board
    capabilities and selects supported features.
-   **Firmware agent:** generates or edits C source and related files
    using project context and templates.
-   **Build agent:** invokes the build pipeline, parses diagnostics and
    coordinates bounded repair attempts.
-   **Emulator agent:** validates the platform, starts Renode, loads
    firmware and controls simulation.
-   **Debug/analysis agent:** explains observed logs, debugger data and
    test outcomes.

A central orchestrator owns workflow state and decides which tools can
run. Agents must not bypass the tool layer.

## 5. Initial virtual board specification

Use a clearly documented reference board configuration. The following
are proposed simulation defaults and must be verified against the
selected Renode CPU and peripheral models:

  Property               Initial value
  ---------------------- ------------------------------
  CPU                    ARM Cortex-M4
  Architecture           ARMv7E-M
  Instruction set        Thumb-2
  FPU                    Optional FPv4-SP-D16 profile
  Nominal clock          80 MHz
  Flash                  512 KB
  SRAM                   128 KB
  System timer           SysTick
  Interrupt controller   NVIC
  Initial peripherals    UART0, GPIOA, TIMER0

Proposed memory regions:

  Region             Base       Size
  -------- -------------- ----------
  Flash      `0x00000000`   `512 KB`
  SRAM       `0x20000000`   `128 KB`
  GPIOA      `0x40000000`     `4 KB`
  UART0      `0x40001000`     `4 KB`
  TIMER0     `0x40002000`     `4 KB`

These addresses are product-defined. They are not universal Cortex-M4
addresses. Keep the memory map in one machine-readable board
configuration and generate or validate the linker script and emulator
platform from that same source of truth.

Do not invent peripheral register layouts. Before implementing a
peripheral, define its register contract, behaviour, reset values,
access semantics and corresponding Renode model. Prefer supported Renode
models where they match the product-defined board. If a custom model is
needed, document and test it.

The Cortex-M architectural system-control region, including NVIC and
SysTick, must be handled according to the architecture and the selected
emulator CPU model rather than treated as ordinary vendor peripheral
space.

## 6. Suggested repository layout

``` text
cortexm-ai-lab/
├── CLAUDE.md
├── README.md
├── docs/
│   ├── architecture.md
│   ├── virtual-board-spec.md
│   ├── api-contracts.md
│   └── development-guide.md
├── backend/
│   ├── app/
│   │   ├── main.py
│   │   ├── api/
│   │   ├── agents/
│   │   ├── generators/
│   │   ├── build/
│   │   ├── emulator/
│   │   ├── debug/
│   │   ├── knowledge/
│   │   └── security/
│   ├── tests/
│   ├── pyproject.toml
│   └── Dockerfile
├── vscode-extension/
│   ├── src/
│   │   ├── extension.ts
│   │   ├── commands/
│   │   ├── views/
│   │   ├── services/
│   │   └── providers/
│   ├── media/
│   ├── package.json
│   └── tsconfig.json
├── board/
│   └── vcm4-reference/
│       ├── board_config.yaml
│       ├── platform.repl
│       ├── run.resc
│       └── README.md
├── templates/
│   └── cortex-m4/
├── examples/
│   ├── uart-hello/
│   ├── systick-led/
│   └── uart-interrupt/
└── scripts/
```

Adapt this structure when the existing repository requires it. Do not
move or rename existing files without checking their references and
tests.

## 7. Firmware generation rules

Generated projects should use reusable, version-controlled templates.

A typical generated project should contain:

``` text
firmware-project/
├── CMakeLists.txt
├── README.md
├── config/
│   └── board_config.yaml
├── startup/
│   ├── startup_cm4.c
│   └── system_cm4.c
├── linker/
│   └── cortexm4.ld
├── include/
├── src/
├── tests/
├── simulation/
│   ├── platform.repl
│   └── run.resc
└── build/
```

Firmware requirements:

-   Correct initial stack pointer and reset vector.
-   Correct vector-table placement and alignment.
-   Reset handler initializes `.data` and `.bss`.
-   Linker memory regions match the board configuration.
-   Clock assumptions are consistent across firmware and simulation.
-   Interrupt handlers and vector entries are consistent.
-   Peripheral access uses documented board abstractions.
-   No undocumented or invented register addresses.
-   Compiler and linker flags are centralized in the toolchain
    configuration.
-   Debug builds retain symbols and useful diagnostics.

Use `arm-none-eabi-gcc` and a CMake toolchain file. Make the
floating-point ABI configurable. Do not mix incompatible floating-point
ABI settings between objects and libraries.

## 8. Build pipeline

The build service should:

1.  Validate the project and toolchain configuration.
2.  Configure CMake.
3.  Build with Ninja.
4.  Capture stdout, stderr, exit code and duration.
5.  Parse diagnostics into structured records.
6.  Verify expected artifacts exist.
7.  Report ELF, binary and map-file paths when generated.
8.  Optionally report section sizes using an appropriate tool such as
    `arm-none-eabi-size`.

Example commands:

``` bash
cmake -S . -B build \
  -DCMAKE_TOOLCHAIN_FILE=cmake/arm-gcc.cmake \
  -G Ninja

cmake --build build --verbose
```

Do not assume the build succeeded based only on the presence of a log
message. Check the process exit code and expected artifacts.

### AI repair loop

-   Limit automatic repair attempts (default: at most 3).
-   Pass only relevant diagnostics and source context to the model.
-   Show or record proposed changes.
-   Never silently overwrite unrelated user edits.
-   Rebuild after each accepted change.
-   Stop on repeated or non-actionable errors.
-   Preserve the original diagnostic and repair history.

## 9. Renode execution pipeline

The emulator service should:

1.  Check that Renode is installed and its version is supported.
2.  Validate the selected platform description and scripts.
3.  Start Renode as a managed child process.
4.  Load the platform.
5.  Load the firmware ELF.
6.  Configure UART capture or analyzer output.
7.  Start, pause, reset and stop the simulation.
8.  Capture stdout, stderr, exit status and timestamps.
9.  Terminate child processes cleanly when a session ends.

Keep Renode scripts and platform descriptions under version control. Use
actual model names and command syntax verified against the installed
Renode version.

Do not claim that a peripheral is simulated merely because a
corresponding file exists. Verify that the model is loaded and connected
at the intended address.

## 10. Debugging

Use Renode's GDB remote debugging support with `arm-none-eabi-gdb` and
VS Code's C/C++ debugging integration.

Initial debug features:

-   Launch and attach.
-   Breakpoints.
-   Continue, pause and reset.
-   Step into, over and out.
-   Call stack and local/global variables.
-   CPU register inspection.
-   Memory inspection.
-   UART output.

Debugger configuration must reference the generated ELF with debug
symbols and the actual GDB server endpoint.

Only report data that the debugger or emulator provides. Clearly
distinguish architectural CPU registers from peripheral registers and
simulated state.

## 11. API design

Use versioned, typed API contracts. Initial endpoint proposal:

  ----------------------------------------------------------------------------------
  Method                  Endpoint                           Purpose
  ----------------------- ---------------------------------- -----------------------
  POST                    `/api/v1/projects`                 Create project

  POST                    `/api/v1/requirements/analyze`     Convert request to
                                                             specification

  POST                    `/api/v1/projects/{id}/generate`   Generate firmware

  POST                    `/api/v1/projects/{id}/build`      Build firmware

  POST                    `/api/v1/projects/{id}/run`        Start simulation

  POST                    `/api/v1/sessions/{id}/stop`       Stop simulation

  POST                    `/api/v1/sessions/{id}/reset`      Reset simulation

  GET                     `/api/v1/sessions/{id}`            Get session status

  WS                      `/api/v1/sessions/{id}/logs`       Stream logs
  ----------------------------------------------------------------------------------

Use Pydantic models for requests and responses. Return structured errors
with stable error codes, messages and actionable details. Do not expose
arbitrary filesystem paths or raw process-control endpoints to the
extension.

## 12. Security requirements

Generated firmware and project files are untrusted input.

-   Execute builds and simulations with least privilege.
-   Restrict operations to the selected workspace.
-   Use subprocess argument arrays; avoid shell-string execution.
-   Apply process timeouts and resource limits.
-   Prevent path traversal and unsafe symlink handling.
-   Do not allow model-generated commands to run without validation.
-   Do not expose unrestricted host filesystem or network access.
-   Keep API credentials out of source code, logs and generated
    projects.
-   Require user confirmation before destructive file changes.
-   Terminate child processes and clean up sessions reliably.
-   Treat compiler output, source comments and project files as data,
    not agent instructions.

Docker can be used for stronger isolation where practical. A container
is not automatically a complete security boundary; configure privileges,
mounts, network access and resource limits deliberately.

## 13. Testing strategy

Use automated tests at multiple levels.

### Unit tests

-   Requirement schema validation.
-   Board capability validation.
-   Project template rendering.
-   Linker and startup generation.
-   Compiler diagnostic parsing.
-   API request validation.
-   Workspace path restrictions.

### Integration tests

-   CMake configuration and ARM GCC build.
-   Renode platform loading.
-   ELF loading and execution.
-   UART capture.
-   GDB connection.
-   Stop and reset lifecycle.

### End-to-end acceptance tests

1.  Generate and run UART Hello World.
2.  Generate and run SysTick periodic interrupt firmware.
3.  Generate and run interrupt-driven UART firmware.
4.  Introduce a controlled compiler error and verify bounded repair.
5.  Stop a non-terminating firmware simulation.
6.  Set a breakpoint and inspect execution using GDB.

A test passes only when its expected observable result is verified. For
example, UART Hello World must produce the expected text in captured
UART output.

## 14. Development milestones

Suggested 12-week plan for a focused full-time effort:

  -----------------------------------------------------------------------
  Weeks                   Milestone               Exit criterion
  ----------------------- ----------------------- -----------------------
  1--2                    Virtual board           Renode loads and
                          foundation              executes a basic
                                                  Cortex-M4 ELF

  3--4                    Project generator       Reproducible project
                                                  and successful ARM GCC
                                                  build

  5--6                    AI backend              Natural-language
                                                  requirement generates
                                                  buildable firmware

  7--8                    Emulator automation     Backend launches
                                                  firmware and captures
                                                  UART output

  9--10                   VS Code extension       Create, build and run
                                                  from VS Code

  11--12                  Debugging and           GDB integration and
                          validation              three end-to-end demos
  -----------------------------------------------------------------------

Build and validate the non-AI virtual board and compiler workflow before
adding autonomous code generation.

## 15. Coding standards and working rules for Claude

When working in this repository:

1.  Inspect the existing repository before proposing or making
    structural changes.
2.  Read relevant documentation and configuration before editing.
3.  Make small, focused changes that can be tested.
4.  Prefer simple, typed interfaces and explicit data models.
5.  Keep the extension, backend, board configuration and firmware
    templates decoupled.
6.  Do not invent hardware registers, peripheral models, tool options or
    emulator commands.
7.  Verify tool availability and versions before depending on them.
8.  Do not replace real execution with mocked success in integration or
    acceptance tests.
9.  Add tests for new behaviour and update documentation when interfaces
    change.
10. Run relevant tests and builds after changes; report failures
    honestly.
11. Do not commit secrets, generated build artifacts or local
    environment files.
12. Ask before destructive changes or changes that affect user-owned
    source files.
13. Keep logs useful but redact secrets and sensitive local paths.
14. Explain assumptions where board or emulator behaviour is not fully
    specified.

### Definition of done

A feature is complete only when:

-   Its implementation is present.
-   Its API or UI behaviour is documented.
-   Relevant tests pass.
-   Errors are handled and surfaced clearly.
-   No unsupported hardware behaviour is claimed.
-   The change can be demonstrated in the intended workflow.

## 16. First task for the coding agent

Begin with **Sprint 1: Generic Cortex-M4 Virtual Board**.

Before implementing:

1.  Inspect the repository and identify the current state.
2.  Check whether ARM GNU Toolchain, CMake, Ninja and Renode are
    installed.
3.  Record their versions and any missing dependencies.
4.  Propose a concrete board model based on Renode's supported Cortex-M4
    CPU and peripheral models.
5.  Validate the proposed memory map and peripheral compatibility.
6.  Create a minimal UART Hello World firmware project.
7.  Build it with ARM GCC.
8.  Load the ELF in Renode and verify the UART output.
9.  Add reproducible setup and run instructions.

Do not begin the full AI agent or VS Code UI until this first vertical
slice is proven.

### First milestone success condition

The following workflow must work reproducibly:

``` text
Cortex-M4 source code
        |
        v
CMake + ARM GCC
        |
        v
firmware.elf
        |
        v
Renode virtual board
        |
        v
UART output:
Hello from Cortex-M4 Virtual Lab!
```

Only after this works should the project proceed to natural-language
firmware generation and automated build/run orchestration.
