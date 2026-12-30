/* PL011 registers follow the Arm PrimeCell UART (PL011) TRM, DDI 0183. */
#include "uart.h"
#include "board.h"

#define REG(offset) (*(volatile uint32_t *)(BOARD_UART0_BASE + (offset)))
#define UARTFR    REG(0x018u)
#define UARTDR    REG(0x000u)
#define UARTIBRD  REG(0x024u)
#define UARTFBRD  REG(0x028u)
#define UARTLCR_H REG(0x02Cu)
#define UARTCR    REG(0x030u)
#define UARTIMSC  REG(0x038u)
#define UARTICR   REG(0x044u)

#define FR_TXFF     (1u << 5)
#define LCR_H_FEN   (1u << 4)
#define LCR_H_WLEN8 (3u << 5)
#define CR_UARTEN   (1u << 0)
#define CR_TXE      (1u << 8)
#define ICR_ALL     0x7FFu

void uart_init(uint32_t baud)
{
    /* Divisor in 1/64ths, rounded: clock * 64 / (16 * baud). */
    uint32_t divisor = (BOARD_CPU_CLOCK_HZ * 4u + baud / 2u) / baud;

    UARTCR = 0u;
    UARTIMSC = 0u;
    UARTICR = ICR_ALL;
    UARTIBRD = divisor >> 6;
    UARTFBRD = divisor & 0x3Fu;
    UARTLCR_H = LCR_H_WLEN8 | LCR_H_FEN; /* Must follow IBRD/FBRD: latches them. */
    UARTCR = CR_UARTEN | CR_TXE;
}

void uart_write(const char *text)
{
    while (*text != '\0') {
        while ((UARTFR & FR_TXFF) != 0u) {
        }
        UARTDR = (uint8_t)*text++;
    }
}
