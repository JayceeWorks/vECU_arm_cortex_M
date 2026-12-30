# VCM4 virtual board specification

A simulation target defined by this project. It does not represent a
commercial MCU. Values come from `board/vcm4-reference/board_config.yaml`.

## Memory map

| Region | Base | Size | Renode 1.17.1 model | Status |
|---|---|---|---|---|
| Flash | `0x00000000` | 512 KB | `Memory.MappedMemory` | Active |
| SRAM | `0x20000000` | 128 KB | `Memory.MappedMemory` | Active |
| GPIOA | `0x40000000` | 4 KB | none | Reserved |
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
| `0x000` | UARTDR | RW | - | Transmit data |
| `0x018` | UARTFR | RO | `0x090` | Bit 5 TXFF: transmit FIFO full |
| `0x024` | UARTIBRD | RW | `0` | Integer baud divisor |
| `0x028` | UARTFBRD | RW | `0` | Fractional baud divisor |
| `0x02C` | UARTLCR_H | RW | `0` | 8-bit words, FIFO enable |
| `0x030` | UARTCR | RW | `0x300` | UART and transmitter enable |
| `0x038` | UARTIMSC | RW | `0` | Interrupt mask |
| `0x044` | UARTICR | WO | - | Interrupt clear |

At 80 MHz and 115200 baud the divisors are 43 and 26.

## Limits of the simulation

- Flash is ordinary memory in Renode: firmware writes to it are not blocked.
- The PL011 model never reports a full transmit FIFO and does not require the
  transmitter to be enabled. A passing run does not prove that handling, or
  baud-rate accuracy.
- Renode is not cycle-accurate.
- SysTick, UART interrupts, UART receive, FPU instructions and GDB debugging
  have not been tested on this board.
