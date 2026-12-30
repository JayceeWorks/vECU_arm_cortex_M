# VCM4 reference board

- `board_config.yaml`: source of truth for the memory map, clock and peripherals.
- `platform.repl`: Renode hardware description.
- `run.resc`: creates the machine and loads the ELF in `$elf`.

After changing the YAML, update `platform.repl` and the linker script and
`board.h` in every example to match, then run `scripts/lab.py check-board`.

To run interactively, build first, then in the Renode monitor:

```text
include @C:/path/to/repo/board/vcm4-reference/run.resc
showAnalyzer uart0
start
```

See [the board specification](../../docs/virtual-board-spec.md) for limits.
