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

void gpio_write(uint32_t pin, bool high)
{
    /* BSRR changes one pin without a read-modify-write of the others. */
    GPIO_BSRR = 1u << (high ? pin : pin + 16u);
}

bool gpio_is_high(uint32_t pin)
{
    return ((GPIO_ODR >> pin) & 1u) != 0u;
}
