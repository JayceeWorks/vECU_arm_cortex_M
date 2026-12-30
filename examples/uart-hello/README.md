# Demo 1: UART Hello World

The firmware boots on the VCM4 virtual board, sets up UART0, prints one line
and goes to sleep:

```text
Hello from Cortex-M4 Virtual Lab!
```

It proves the basics that every later demo relies on: the vector table, RAM
setup, linker script, build flags and Renode platform all work together.

## Run it

From the repository root, after the setup in the [main README](../../README.md):

```powershell
.venv\Scripts\python scripts\lab.py all --example uart-hello
```

## How it works

1. **Reset.** The CPU reads the initial stack pointer (`0x20020000`, the top of
   SRAM) from address `0x0` and the address of `Reset_Handler` from `0x4`.
2. **RAM setup.** `Reset_Handler` copies `.data` from flash to SRAM, clears
   `.bss`, calls `SystemInit` and then `main`.
3. **Self-check.** `main` tests one initialised and one zeroed variable. If
   either is wrong, it prints an error instead of the greeting.
4. **Transmit.** `uart_write` waits until the transmit FIFO has room, then
   writes one byte at a time to the data register. This is polling: no
   interrupts are used.
5. **Idle.** `main` loops on `wfi` (wait for interrupt).

## Timing diagram

![Recorded CPU activity and UART0 bytes from reset to sleep](timing.svg)

The CPU row shows which function is running. The UART0 row shows each byte at
the moment the CPU writes it to the data register. Renode transmits instantly,
so the bytes are only as far apart as the instructions between them. On real
hardware at 115200 baud, each byte takes about 87 µs, and the CPU would spend
most of its time waiting for the FIFO.

The diagram is drawn from a recorded run, not by hand. After changing the
firmware, redraw it with:

```powershell
.venv\Scripts\python scripts\lab.py trace --example uart-hello
```

To watch the same events in slow motion in your browser:

```powershell
.venv\Scripts\python scripts\lab.py live --example uart-hello
```

## Technical details

UART0 is an Arm PL011 at `0x40001000`, set to 115200 baud, 8 data bits, no
parity, 1 stop bit, with FIFOs enabled.

The PL011 baud divisor is `clock / (16 * baud)`, stored as an integer part and
a fraction in 64ths:

```text
80,000,000 / (16 * 115,200) = 43.403
UARTIBRD = 43
UARTFBRD = 26   (0.403 * 64, rounded)
```

`uart_init` disables the UART, sets the divisors, writes the line control
register (which latches the divisors), and only then enables the UART.

## Files

| File | Purpose |
|---|---|
| `src/main.c` | RAM self-check and greeting |
| `src/uart.c`, `include/uart.h` | Polled UART0 transmit driver |
| `include/board.h` | Board addresses, clock and pin numbers |
| `startup/startup_cm4.c` | Vector table and reset handler |
| `startup/system_cm4.c` | Enables the FPU in `softfp` and `hard` builds |
| `linker/cortexm4.ld` | Flash and SRAM layout |
| `cmake/arm-gcc.cmake` | Compiler and CPU flags |
| `CMakeLists.txt` | Build rules |

`board.h`, `startup/`, `linker/` and `cmake/` are the same in every example.
If you change one, change every copy; `lab.py check-board` reports differences.

## How it is verified

`lab.py verify` runs the firmware for 0.5 s of virtual time and captures UART0
to `build/uart0.log`. It passes only if the bytes are exactly the greeting
followed by CR LF. `lab.py negative-test` builds with `NEGATIVE_TEST`, which
changes the message, and confirms that the check rejects it.

## Limits

- Renode's PL011 never reports a full transmit FIFO, so the waiting loop is
  never exercised.
- A passing run does not prove baud-rate accuracy on a real serial line.
- The driver only transmits. Receive and UART interrupts are not used here.
