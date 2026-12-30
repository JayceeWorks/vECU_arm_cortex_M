/* Receives text commands on UART0 and controls LED0. */
#include <stdbool.h>
#include <stddef.h>
#include <string.h>
#include "board.h"
#include "gpio.h"
#include "uart.h"

#define LINE_MAX 32u /* Longest command, without its line ending. */

static void run_command(const char *line)
{
    if (strcmp(line, "led on") == 0) {
        gpio_write(BOARD_LED0_PIN, true);
        uart_write("OK\r\n");
    } else if (strcmp(line, "led off") == 0) {
        gpio_write(BOARD_LED0_PIN, false);
        uart_write("OK\r\n");
    } else if (strcmp(line, "status") == 0) {
        uart_write(gpio_is_high(BOARD_LED0_PIN) ? "LED0 is on\r\n" : "LED0 is off\r\n");
    } else if (strcmp(line, "help") == 0) {
        uart_write("Commands: led on, led off, status, help\r\n");
    } else {
        uart_write("ERR unknown command\r\n");
    }
}

int main(void)
{
    char line[LINE_MAX + 1u];
    size_t length = 0u;
    bool discarding = false; /* Ignore the rest of a rejected line. */

    gpio_output_init(BOARD_LED0_PIN);
    uart_init(115200u);
    uart_write("Ready. Type help for commands.\r\n");

    for (;;) {
        int byte = uart_read();

        if (byte == UART_INPUT_LOST) {
            uart_write("ERR input lost\r\n");
            length = 0u;
            discarding = true;
        } else if (byte == '\r' || byte == '\n') {
            /* An empty line is ignored, so CR, LF and CRLF all work. */
            if (!discarding && length > 0u) {
                line[length] = '\0';
                run_command(line);
            }
            length = 0u;
            discarding = false;
        } else if (discarding) {
            /* Skip. */
        } else if (length == LINE_MAX) {
            uart_write("ERR line too long\r\n");
            discarding = true;
        } else {
            line[length++] = (char)byte;
        }
    }
}
