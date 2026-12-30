/* Register contract: docs/virtual-board-spec.md, "GPIOA registers used". */
#include "gpio.h"
#include "board.h"

#define REG(offset) (*(volatile uint32_t *)(BOARD_GPIOA_BASE + (offset)))
#define GPIO_MODER REG(0x00u)
#define GPIO_ODR   REG(0x14u)
#define GPIO_BSRR  REG(0x18u)

#define MODE_MASK   3u
#define MODE_OUTPUT 1u

void gpio_output_init(uint32_t pin)
{
    GPIO_BSRR = 1u << (pin + 16u); /* Start low, before driving the pin. */
    GPIO_MODER = (GPIO_MODER & ~(MODE_MASK << (pin * 2u))) | (MODE_OUTPUT << (pin * 2u));
}

void gpio_toggle(uint32_t pin)
{
    /* BSRR changes one pin without a read-modify-write of the others. */
    uint32_t is_high = (GPIO_ODR >> pin) & 1u;
    GPIO_BSRR = 1u << (is_high ? pin + 16u : pin);
}
