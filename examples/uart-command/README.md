# Demo 3: UART command receiver

You send text commands to the board over UART0 and it answers. The commands
control LED0.

It shows interrupt-driven input: each byte that arrives interrupts the CPU, the
handler stores it in a buffer, and the main program sleeps until there is
something to read.

| Command | Reply | Effect |
|---|---|---|
| `led on` | `OK` | LED0 turns on |
| `led off` | `OK` | LED0 turns off |
| `status` | `LED0 is on` or `LED0 is off` | None |
| `help` | The list of commands | None |
| Anything else | `ERR unknown command` | None |

Commands are lower case and end with Enter (CR, LF or both). The board does not
echo what you type.

## Run it

From the repository root, after the setup in the [main README](../../README.md):

```powershell
.venv\Scripts\python scripts\lab.py all --example uart-command
```

### Type commands in your browser

```powershell
.venv\Scripts\python scripts\lab.py live --example uart-command
```

Type a command on the page or press one of its buttons. The page shows each byte
and its interrupt as they happen, then the reply and LED0. Bytes are sent 0.08 s
apart so that you can follow them. The board runs for 300 seconds unless you add
`--seconds`. Press Ctrl+C in the terminal to stop.

### Type commands in Renode

Build first, then start the board:

```powershell
tools\renode-1.17.1\renode_1.17.1-portable\renode.exe --console --disable-gui -e '$elf=@examples/uart-command/build/firmware.elf; include @board/vcm4-reference/run.resc; logLevel -1 gpioa.led0; showAnalyzer uart0; start'
```

At the `(vcm4)` prompt, send a line to UART0 with `WriteLine`. The quotes are
needed:

```text
uart0 WriteLine "led on"
uart0 WriteLine "status"
```

The replies and LED changes appear in the log. Type `quit` to stop.

## How it works

1. **Setup.** `main` sets LED0 as an output, starts UART0 with its receive
   interrupt, and prints a greeting.
2. **Sleep.** `uart_read` finds the buffer empty and executes `wfi`.
3. **Interrupt.** A byte arrives and the CPU runs `UART0_IRQHandler`, which
   copies it from the UART into the buffer.
4. **Collect.** `uart_read` returns the byte and `main` adds it to the line.
5. **Run.** At the end of the line, `main` compares it with the known commands,
   acts and replies.

The handler only moves bytes. The slow work, such as sending replies, happens in
`main`, so new input is still received while a reply is being sent.

## Timing diagram

![Recorded input bytes, UART0 interrupts, LED0 level and the reply for the command "led on"](timing.svg)

The top panel shows one interrupt for each byte of `led on` and Enter. The
bottom panel zooms in on Enter: the command runs, LED0 turns on and the reply
goes out.

The diagram is drawn from a recorded run, not by hand. After changing the
firmware, redraw it with:

```powershell
.venv\Scripts\python scripts\lab.py trace --example uart-command
```

## Technical details

### Receive interrupt

Three things must be enabled for a byte to interrupt the CPU:

| Register | Address | Value | Meaning |
|---|---|---|---|
| `UARTCR` | `0x40001030` | `0x301` | UART, transmitter and receiver on |
| `UARTIMSC` | `0x40001038` | `0x10` | Let the UART raise its receive interrupt |
| `NVIC_ISER0` | `0xE000E100` | `0x1` | Let interrupt 0 reach the CPU |

UART0 is external interrupt 0, which is exception 16 in the vector table.

### Why the FIFOs are off

With the FIFOs on, the PL011 waits for several bytes before it interrupts, and
uses a timeout to report the last few. Renode's PL011 model has no timeout, so a
short command would never be noticed. With the FIFOs off, every byte interrupts.

The cost is more interrupts, and on real hardware each byte must be read before
the next one finishes arriving, about 87 µs later at 115200 baud.

### Ring buffer

The handler writes at `rx_head` and `uart_read` reads at `rx_tail`. Each index
has one writer, so the two sides cannot overwrite each other's position. The
buffer holds 63 bytes.

### Sleeping without missing a byte

If a byte arrived after `uart_read` checked the buffer but before `wfi`, the CPU
could sleep with input waiting. So interrupts are disabled (`cpsid i`) during
the check. A pending interrupt still wakes `wfi`, and the handler runs as soon as
interrupts are enabled again (`cpsie i`).

### Bad input

- **Line over 32 characters:** replies `ERR line too long` and ignores the rest
  of that line.
- **Buffer overflow or UART receive error:** replies `ERR input lost`, discards
  what was buffered, and ignores everything up to the next Enter. A damaged line
  is never run as a command, but an undamaged command joined to it is lost too.

## Files

| File | Purpose |
|---|---|
| `src/main.c` | Line collection and commands |
| `src/uart.c`, `include/uart.h` | UART0 driver: receive interrupt, buffer, polled transmit |
| `src/gpio.c`, `include/gpio.h` | GPIOA output driver |
| `include/board.h` | Board addresses, clock, interrupt and pin numbers |
| `startup/startup_cm4.c` | Vector table and reset handler |
| `startup/system_cm4.c` | Enables the FPU in `softfp` and `hard` builds |
| `linker/cortexm4.ld` | Flash and SRAM layout |
| `cmake/arm-gcc.cmake` | Compiler and CPU flags |
| `CMakeLists.txt` | Build rules |

`board.h`, `startup/`, `linker/` and `cmake/` are the same in every example.
If you change one, change every copy; `lab.py check-board` reports differences.

## How it is verified

`lab.py verify` sends 11 pieces of input and checks the exact replies, the LED0
state and the number of receive interrupts after each one. They cover every
command, all three line endings, an unknown command, a line that is too long, a
command sent in one burst, a buffer overflow, and recovery after it.

`lab.py negative-test` builds with `NEGATIVE_TEST`, which leaves the UART receive
interrupt off, and confirms that the board then prints only its greeting.

If you change a command or reply, update `COMMAND_STEPS` in `scripts/lab.py`.

## Limits

- Renode delivers input instantly and never reports a receive overrun, so a pass
  does not prove baud timing or the handling of UART receive errors.
- Timing is measured in Renode's virtual time, which is not cycle-accurate.
