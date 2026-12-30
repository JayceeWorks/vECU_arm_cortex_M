/* Output-only driver for GPIOA. */
#ifndef GPIO_H
#define GPIO_H

#include <stdint.h>

void gpio_output_init(uint32_t pin);
void gpio_toggle(uint32_t pin);

#endif
