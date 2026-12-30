# Project tasks

Last updated: 2026-12-30

✅ = done, ⬜ = pending. Mark a task ✅ only when its result has been observed
(emulator output, a passing test or a debugger session), not when the code
merely compiles. Milestones follow section 14 of [CLAUDE.md](CLAUDE.md).

**Next up:** task 6.1, the GDB connection to Renode.

## Summary

| Milestone | Done | Status |
|---|---|---|
| 1. Virtual board foundation | 10 of 12 | In progress |
| 2. Project generator | 0 of 3 | Not started |
| 3. AI backend | 0 of 5 | Not started |
| 4. Emulator automation | 0 of 4 | Not started; `scripts/lab.py` covers three fixed examples |
| 5. VS Code extension | 0 of 2 | Not started |
| 6. Debugging and validation | 0 of 3 | Next |

## All tasks

| No. | Task | Done |
|---|---|:---:|
| | **1. Virtual board foundation** | |
| 1.1 | Board configuration, platform file and consistency check | ✅ |
| 1.2 | Startup code, linker script and CMake build | ✅ |
| 1.3 | UART Hello World verified in Renode, with a negative test | ✅ |
| 1.4 | Project under git | ✅ |
| 1.5 | GPIOA register contract, using `GPIOPort.STM32_GPIOPort` | ✅ |
| 1.6 | SysTick demo toggles LED0 every 500 ms, verified in Renode, with a negative test | ✅ |
| 1.7 | UART0 receive and interrupt (IRQ 0) demo: command receiver, verified in Renode, with a negative test | ✅ |
| 1.8 | Timing diagrams drawn from recorded runs (`lab.py trace`) | ✅ |
| 1.9 | Live browser view for all three demos (`lab.py live`); the command receiver takes typed commands | ✅ |
| 1.10 | README for the project and for each demo | ✅ |
| 1.11 | Define the TIMER0 register contract and confirm the Renode model (candidate: `Timers.ARM_SP804_Timer`, not yet inspected) | ⬜ |
| 1.12 | Test floating-point instructions in a hard-float build | ⬜ |
| | **2. Project generator** | |
| 2.1 | Move the examples into reusable templates under `templates/cortex-m4/` | ⬜ |
| 2.2 | Generate the linker script, `board.h` and `platform.repl` from `board_config.yaml` (today they are hand-written and checked) | ⬜ |
| 2.3 | Tests for template rendering and generated builds | ⬜ |
| | **3. AI backend** | |
| 3.1 | FastAPI service with typed, versioned endpoints and structured errors | ⬜ |
| 3.2 | Requirement, architecture and firmware agents with an orchestrator | ⬜ |
| 3.3 | Compiler diagnostic parser | ⬜ |
| 3.4 | Repair loop limited to 3 attempts, with reviewable changes | ⬜ |
| 3.5 | Workspace path restrictions and safe symlink handling | ⬜ |
| | **4. Emulator automation** | |
| 4.1 | Managed Renode sessions: start, pause, reset, stop and clean-up | ⬜ |
| 4.2 | Stream live logs over WebSocket | ⬜ |
| 4.3 | Stop a firmware image that never finishes | ⬜ |
| 4.4 | Resource limits for builds and simulations (only timeouts exist today) | ⬜ |
| | **5. VS Code extension** | |
| 5.1 | Commands for create, build, run, stop and reset | ⬜ |
| 5.2 | Chat view, board view, diagnostics and live logs | ⬜ |
| | **6. Debugging and validation** | |
| 6.1 | GDB connection to Renode: breakpoint, step, registers and memory | ⬜ |
| 6.2 | VS Code launch and attach configuration | ⬜ |
| 6.3 | All six acceptance tests from section 13 of CLAUDE.md | ⬜ |

## Known limits

These come from the Renode models and are not tasks:

- The PL011 model cannot prove baud timing or full-FIFO handling,
  and it never reports a receive overrun or a receive timeout.
- Flash writes from firmware are not blocked.
- Renode is not cycle-accurate.
