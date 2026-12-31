# VCM4 virtual board specification

A simulation target defined by this project. It does not represent a
commercial MCU. Values come from `board/vcm4-reference/board_config.yaml`.

## Memory map

| Region | Base | Size | Renode 1.17.1 model | Status |
|---|---|---|---|---|
| Flash | `0x00000000` | 512 KB | `Memory.MappedMemory` | Active |
| SRAM | `0x20000000` | 128 KB | `Memory.MappedMemory` | Active |
| GPIOA | `0x40000000` | 4 KB | `GPIOPort.STM32_GPIOPort` | Active, no IRQ |
| UART0 | `0x40001000` | 4 KB | `UART.PL011` | Active, IRQ 0 |
| TIMER0 | `0x40002000` | 4 KB | none | Reserved |
| NVIC, SysTick | `0xE000E000` | architectural | `IRQControllers.NVIC` | Active |

The CPU is `CPU.CortexM` with `cpuType: "cortex-m4"`. The nominal clock is
80 MHz, with 4 NVIC priority bits. Reserved regions have no register contract
and are not simulated, so firmware must not access them.

## UART0 registers used

UART0 follows the Arm PrimeCell UART (PL011) Technical Reference Manual,
DDI 0183. The firmware uses these registers:

| Offset | Register | Access | Reset | Use |
|---|---|---|---|---|
| `0x000` | UARTDR | RW | - | Transmit and receive data; bits 11:8 are receive errors |
| `0x018` | UARTFR | RO | `0x090` | Bit 5 TXFF: transmit FIFO full; bit 4 RXFE: receive FIFO empty |
| `0x024` | UARTIBRD | RW | `0` | Integer baud divisor |
| `0x028` | UARTFBRD | RW | `0` | Fractional baud divisor |
| `0x02C` | UARTLCR_H | RW | `0` | 8-bit words, FIFO enable (off in the command demo) |
| `0x030` | UARTCR | RW | `0x300` | UART, transmitter and receiver enable |
| `0x038` | UARTIMSC | RW | `0` | Interrupt mask; bit 4 RXIM: receive interrupt |
| `0x044` | UARTICR | WO | - | Interrupt clear |

At 80 MHz and 115200 baud the divisors are 43 and 26.

### Receive interrupt

UART0 raises NVIC interrupt 0 (exception 16). With the FIFOs off, every received
byte raises it, and reading UARTDR until RXFE is set clears it. With the FIFOs on,
the interrupt waits for a fill level, and the PL011 relies on its receive timeout
to report the last few bytes. The Renode model has no receive timeout, so
firmware for this board must receive with the FIFOs off.

## GPIOA registers used

GPIOA has 16 pins. Its layout is defined by this project as a subset of the
STM32F4 GPIO layout, because that is what the Renode model implements. This
does not make the board an STM32.

| Offset | Register | Access | Reset | Use |
|---|---|---|---|---|
| `0x00` | MODER | RW | `0` | 2 bits per pin: `00` input, `01` output |
| `0x14` | ODR | RW | `0` | Bits 15:0, output latch |
| `0x18` | BSRR | WO | - | Bits 15:0 set a pin, bits 31:16 clear it; set wins |

Use 32-bit accesses. The latch drives a pin only in output mode. Other
registers in the model are not part of this contract. No clock enable is
needed.

LED0 is connected to pin 5 and is lit when the pin is high.

## SysTick

SysTick follows the Armv7-M Architecture Reference Manual (DDI 0403) and is
clocked at 80 MHz. The LED demo reloads it with 79999 for a 1 ms interrupt.

## Limits of the simulation

- Flash is ordinary memory in Renode: firmware writes to it are not blocked.
- The PL011 model never reports a full transmit FIFO and does not require the
  transmitter to be enabled. A passing run does not prove that handling, or
  baud-rate accuracy.
- The PL011 model never reports a receive overrun: it accepts more bytes than the
  hardware could hold. Overrun, parity, framing and break errors are not tested.
- The PL011 model has no receive timeout (checked: 1 byte, FIFO on, 10 ms).
- Renode is not cycle-accurate.
- Interrupt periods are checked in Renode's virtual time, not real time.
- LED0 is a logic state only: no electrical behaviour is modelled.
- GPIO input, FPU instructions and GDB debugging have not been tested on this board.
