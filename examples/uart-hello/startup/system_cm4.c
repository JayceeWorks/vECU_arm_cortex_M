/* Core setup that must happen before main(). */
#include <stdint.h>

void SystemInit(void)
{
#if defined(__ARM_FP)
    /* Grant full access to CP10/CP11 (the FPU) in SCB->CPACR. */
    *(volatile uint32_t *)0xE000ED88u |= 0xFu << 20;
    __asm volatile("dsb\n isb");
#endif
}
