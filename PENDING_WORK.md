# Pending work

Last updated: 2026-12-30

Tick an item only when its result has been observed (emulator output, a passing
test or a debugger session), not when the code merely compiles. Milestones
follow section 14 of [CLAUDE.md](CLAUDE.md).

## Status

| Milestone | Status |
|---|---|
| 1. Virtual board foundation | UART Hello World done; items below remain |
| 2. Project generator | Not started |
| 3. AI backend | Not started |
| 4. Emulator automation | Not started; `scripts/lab.py` covers one fixed example |
| 5. VS Code extension | Not started |
| 6. Debugging and validation | Not started |

## Next up

- [ ] Put the project under git and make the first commit
- [ ] Define the GPIOA register contract and confirm the Renode model
      (candidate: `GPIOPort.STM32_GPIOPort`)
- [ ] SysTick demo: periodic interrupt toggles a simulated LED, checked in Renode

## 1. Virtual board foundation

- [x] Board configuration, platform file and consistency check
- [x] Startup code, linker script and CMake build
- [x] UART Hello World verified in Renode, with a negative test
- [ ] UART0 receive and interrupt (IRQ 0) demo: command receiver
- [ ] Define the TIMER0 register contract and confirm the Renode model
      (candidate: `Timers.ARM_SP804_Timer`, not yet inspected)
- [ ] Test floating-point instructions in a hard-float build

## 2. Project generator

- [ ] Move the example into reusable templates under `templates/cortex-m4/`
- [ ] Generate the linker script, `board.h` and `platform.repl` from
      `board_config.yaml` (today they are hand-written and checked)
- [ ] Tests for template rendering and generated builds

## 3. AI backend

- [ ] FastAPI service with typed, versioned endpoints and structured errors
- [ ] Requirement, architecture and firmware agents with an orchestrator
- [ ] Compiler diagnostic parser
- [ ] Repair loop limited to 3 attempts, with reviewable changes
- [ ] Workspace path restrictions and safe symlink handling

## 4. Emulator automation

- [ ] Managed Renode sessions: start, pause, reset, stop and clean-up
- [ ] Stream live logs over WebSocket
- [ ] Stop a firmware image that never finishes
- [ ] Resource limits for builds and simulations (only timeouts exist today)

## 5. VS Code extension

- [ ] Commands for create, build, run, stop and reset
- [ ] Chat view, board view, diagnostics and live logs

## 6. Debugging and validation

- [ ] GDB connection to Renode: breakpoint, step, registers and memory
- [ ] VS Code launch and attach configuration
- [ ] All six acceptance tests from section 13 of CLAUDE.md

## Known limits

These come from the Renode models and are not tasks:

- The PL011 model cannot prove baud timing or full-FIFO handling.
- Flash writes from firmware are not blocked.
- Renode is not cycle-accurate.
