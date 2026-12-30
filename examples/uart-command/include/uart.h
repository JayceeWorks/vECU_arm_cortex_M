/* UART0 (Arm PL011) driver: polled transmit, interrupt-driven receive. */
#ifndef UART_H
#define UART_H

#include <stdint.h>

#define UART_INPUT_LOST (-1)

void uart_init(uint32_t baud);
void uart_write(const char *text);

/* Sleep until a byte arrives and return it (0 to 255), or UART_INPUT_LOST if
 * input was dropped or damaged. All input buffered up to then is discarded. */
int uart_read(void);

#endif
