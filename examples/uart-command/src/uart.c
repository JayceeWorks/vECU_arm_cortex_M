/* PL011 registers follow the Arm PrimeCell UART (PL011) TRM, DDI 0183. */
#include "uart.h"
#include <stdbool.h>
#include "board.h"

#define REG(offset) (*(volatile uint32_t *)(BOARD_UART0_BASE + (offset)))
#define UARTDR    REG(0x000u)
#define UARTFR    REG(0x018u)
#define UARTIBRD  REG(0x024u)
#define UARTFBRD  REG(0x028u)
#define UARTLCR_H REG(0x02Cu)
#define UARTCR    REG(0x030u)
#define UARTIMSC  REG(0x038u)
#define UARTICR   REG(0x044u)

#define DR_ERRORS   (0xFu << 8) /* Overrun, break, parity, framing */
#define FR_RXFE     (1u << 4)
#define FR_TXFF     (1u << 5)
#define LCR_H_WLEN8 (3u << 5)
#define CR_UARTEN   (1u << 0)
#define CR_TXE      (1u << 8)
#define CR_RXE      (1u << 9)
#define IMSC_RXIM   (1u << 4)
#define ICR_ALL     0x7FFu

/* NVIC interrupt set-enable, Armv7-M Architecture Reference Manual (DDI 0403). */
#define NVIC_ISER0 (*(volatile uint32_t *)0xE000E100u)

#define RX_SIZE 64u /* One slot stays empty, so 63 bytes fit. */
_Static_assert((RX_SIZE & (RX_SIZE - 1u)) == 0u, "RX_SIZE must be a power of two");

static volatile uint8_t rx_buffer[RX_SIZE];
static volatile uint32_t rx_head; /* Written by the interrupt handler. */
static volatile uint32_t rx_tail; /* Written by uart_read. */
static volatile bool rx_lost;

volatile uint32_t g_rx_interrupts; /* Read by scripts/lab.py through Renode. */

void UART0_IRQHandler(void)
{
    g_rx_interrupts = g_rx_interrupts + 1u;
    /* Reading UARTDR until it is empty also clears the interrupt. */
    while ((UARTFR & FR_RXFE) == 0u) {
        uint32_t data = UARTDR;
        uint32_t head = rx_head;
        uint32_t next = (head + 1u) % RX_SIZE;
        if ((data & DR_ERRORS) != 0u || next == rx_tail) {
            rx_lost = true;
        } else {
            rx_buffer[head] = (uint8_t)data;
            rx_head = next;
        }
    }
}

void uart_init(uint32_t baud)
{
    /* Divisor in 1/64ths, rounded: clock * 64 / (16 * baud). */
    uint32_t divisor = (BOARD_CPU_CLOCK_HZ * 4u + baud / 2u) / baud;

    UARTCR = 0u;
    UARTIMSC = 0u;
    UARTICR = ICR_ALL;
    UARTIBRD = divisor >> 6;
    UARTFBRD = divisor & 0x3Fu;
    /* FIFOs stay off so that every byte interrupts. Must follow IBRD/FBRD. */
    UARTLCR_H = LCR_H_WLEN8;
#ifndef NEGATIVE_TEST
    UARTIMSC = IMSC_RXIM;
#endif
    NVIC_ISER0 = 1u << BOARD_UART0_IRQ;
    UARTCR = CR_UARTEN | CR_TXE | CR_RXE;
}

void uart_write(const char *text)
{
    while (*text != '\0') {
        while ((UARTFR & FR_TXFF) != 0u) {
        }
        UARTDR = (uint8_t)*text++;
    }
}

int uart_read(void)
{
    for (;;) {
        int result;
        bool ready = true;

        /* Interrupts are off between the check and wfi, so a byte cannot slip
         * in unnoticed. A pending interrupt still wakes wfi; the handler runs
         * at cpsie. */
        __asm volatile("cpsid i" ::: "memory");
        if (rx_lost) {
            rx_lost = false;
            rx_tail = rx_head;
            result = UART_INPUT_LOST;
        } else if (rx_tail != rx_head) {
            result = rx_buffer[rx_tail];
            rx_tail = (rx_tail + 1u) % RX_SIZE;
        } else {
            ready = false;
            __asm volatile("wfi");
        }
        __asm volatile("cpsie i\n isb" ::: "memory");
        if (ready) {
            return result;
        }
    }
}
