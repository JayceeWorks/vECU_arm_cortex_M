# Demo 2: SysTick LED

The Cortex-M4 system timer (SysTick) interrupts the CPU every 1 ms. Every 500
interrupts, the handler toggles LED0, so the LED is on for 500 ms and off for
500 ms.

It shows interrupt-driven timing: `main` only does the setup and then sleeps,
and all the work happens in the interrupt handler.

## Run it

From the repository root, after the setup in the [main README](../../README.md):

```powershell
.venv\Scripts\python scripts\lab.py all --example systick-led
```

To watch the LED change in the Renode log, build first, then:

```powershell
tools\renode-1.17.1\renode_1.17.1-portable\renode.exe --console --disable-gui -e '$elf=@examples/systick-led/build/firmware.elf; include @board/vcm4-reference/run.resc; logLevel -1 gpioa.led0; start'
```

Type `quit` to stop.

## How it works

1. **Start-up.** `Reset_Handler` sets up RAM and calls `main`.
2. **LED pin.** `gpio_output_init` sets the output latch low, then switches pin
   5 to output, so the LED starts off without a glitch.
3. **Timer.** `main` sets the SysTick reload value, clears the counter, and
   enables the timer with its interrupt.
4. **Sleep.** `main` loops on `wfi` (wait for interrupt).
5. **Interrupt.** Each time the counter reaches zero, the CPU runs
   `SysTick_Handler`. It adds one to `g_ticks`, and toggles LED0 when the count
   is a multiple of 500.

## Timing diagram

![Recorded LED0 level over 2010 ms, and SysTick interrupts around the first toggle](timing.svg)

The top panel shows LED0 for the whole run. The bottom panel zooms in on the
first change: SysTick interrupts arrive every 1 ms, and the 500th one turns the
LED on.

The diagram is drawn from a recorded run, not by hand. After changing the
firmware, redraw it with:

```powershell
.venv\Scripts\python scripts\lab.py trace --example systick-led
```

To watch LED0 blink in your browser while the firmware runs:

```powershell
.venv\Scripts\python scripts\lab.py live --example systick-led
```

## Technical details

### SysTick

SysTick is a 24-bit down-counter inside the Cortex-M core. Its handler is
exception 15 in the vector table. `main.c` replaces the weak default handler
simply by defining a function named `SysTick_Handler`.

| Register | Address | Value | Meaning |
|---|---|---|---|
| `SYST_RVR` | `0xE000E014` | 79999 | Reload value |
| `SYST_CVR` | `0xE000E018` | 0 | Any write clears the counter |
| `SYST_CSR` | `0xE000E010` | 7 | Processor clock, interrupt on, timer on |

The counter takes `reload + 1` clock cycles per interrupt:

```text
80,000,000 Hz / 1,000 Hz - 1 = 79,999
```

A compile-time check makes sure the value fits in 24 bits.

### GPIO

LED0 is on GPIOA pin 5 and is lit when the pin is high.

| Register | Address | Use |
|---|---|---|
| `MODER` | `0x40000000` | Bits 11:10 = `01` make pin 5 an output |
| `ODR` | `0x40000014` | Read to find the current level |
| `BSRR` | `0x40000018` | Write bit 5 to set the pin, bit 21 to clear it |

Writing `BSRR` changes only the chosen pin, so no other pin can be disturbed.
The [board specification](../../docs/virtual-board-spec.md) has the full
register contract.

### Shared data

`g_ticks` is `volatile` because an interrupt handler changes it and Renode
reads it from outside the program. Only the handler writes it, so no locking
is needed.

## Files

| File | Purpose |
|---|---|
| `src/main.c` | SysTick setup, interrupt handler and idle loop |
| `src/gpio.c`, `include/gpio.h` | GPIOA output driver |
| `include/board.h` | Board addresses, clock and pin numbers |
| `startup/startup_cm4.c` | Vector table and reset handler |
| `startup/system_cm4.c` | Enables the FPU in `softfp` and `hard` builds |
| `linker/cortexm4.ld` | Flash and SRAM layout |
| `cmake/arm-gcc.cmake` | Compiler and CPU flags |
| `CMakeLists.txt` | Build rules |

`board.h`, `startup/`, `linker/` and `cmake/` are the same in every example.
If you change one, change every copy; `lab.py check-board` reports differences.

## How it is verified

`lab.py verify` runs the firmware for 2010 ms of virtual time and checks that:

- LED0 has the right state 10 ms before and after each expected change
  (500, 1000, 1500 and 2000 ms)
- LED0 changes exactly 4 times
- `g_ticks` matches the elapsed milliseconds, within 1

`lab.py negative-test` builds with `NEGATIVE_TEST`, which toggles every 300 ms,
and confirms that the result differs from the correct one.

If you change `LED_PERIOD_MS`, update `led_behaviour(500)` in `scripts/lab.py`
to match.

## Limits

- Timing is measured in Renode's virtual time, which is not cycle-accurate.
- LED0 is a logic state only; nothing electrical is modelled.
