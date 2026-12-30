/* SysTick interrupts every 1 ms; every LED_PERIOD_MS the handler toggles LED0. */
#include <stdint.h>
#include "board.h"
#include "gpio.h"

/* SysTick registers, Armv7-M Architecture Reference Manual (DDI 0403). */
#define SYST_CSR (*(volatile uint32_t *)0xE000E010u)
#define SYST_RVR (*(volatile uint32_t *)0xE000E014u)
#define SYST_CVR (*(volatile uint32_t *)0xE000E018u)
#define CSR_ENABLE    (1u << 0)
#define CSR_TICKINT   (1u << 1)
#define CSR_CLKSOURCE (1u << 2) /* Processor clock */

#define TICK_HZ 1000u

#ifdef NEGATIVE_TEST
#define LED_PERIOD_MS 300u
#else
#define LED_PERIOD_MS 500u
#endif

_Static_assert(BOARD_CPU_CLOCK_HZ / TICK_HZ - 1u <= 0xFFFFFFu, "SysTick reload is 24-bit");

volatile uint32_t g_ticks; /* Read by scripts/lab.py through Renode. */

void SysTick_Handler(void)
{
    uint32_t ticks = g_ticks + 1u;
    g_ticks = ticks;
    if (ticks % LED_PERIOD_MS == 0u) {
        gpio_toggle(BOARD_LED0_PIN);
    }
}

int main(void)
{
    gpio_output_init(BOARD_LED0_PIN);

    SYST_RVR = BOARD_CPU_CLOCK_HZ / TICK_HZ - 1u;
    SYST_CVR = 0u;
    SYST_CSR = CSR_CLKSOURCE | CSR_TICKINT | CSR_ENABLE;

    for (;;) {
        __asm volatile("wfi");
    }
}
