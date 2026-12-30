/* VCM4 board definitions. Must match board/vcm4-reference/board_config.yaml. */
#ifndef BOARD_H
#define BOARD_H

#define BOARD_CPU_CLOCK_HZ 80000000u
#define BOARD_UART0_BASE   0x40001000u
#define BOARD_UART0_IRQ    0
#define BOARD_GPIOA_BASE   0x40000000u
#define BOARD_LED0_PIN     5u /* On GPIOA, active high */

#endif
