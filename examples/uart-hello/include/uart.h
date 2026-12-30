/* Polled transmit driver for UART0 (Arm PL011). */
#ifndef UART_H
#define UART_H

#include <stdint.h>

void uart_init(uint32_t baud);
void uart_write(const char *text);

#endif
