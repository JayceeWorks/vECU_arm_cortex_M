#include <stdint.h>
#include "uart.h"

#ifdef HELLO_NEGATIVE_TEST
#define MESSAGE "Deliberately wrong message\r\n"
#else
#define MESSAGE "Hello from Cortex-M4 Virtual Lab!\r\n"
#endif

/* Prove Reset_Handler set up RAM: volatile stops the compiler folding these. */
static volatile uint32_t data_canary = 0xC0DEF00Du;
static volatile uint32_t bss_canary;

int main(void)
{
    uart_init(115200u);
    if (data_canary != 0xC0DEF00Du || bss_canary != 0u) {
        uart_write("ERROR: RAM initialisation failed\r\n");
    } else {
        uart_write(MESSAGE);
    }
    for (;;) {
        __asm volatile("wfi");
    }
}
