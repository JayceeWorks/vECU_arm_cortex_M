/* Output-only driver for GPIOA. */
#ifndef GPIO_H
#define GPIO_H

#include <stdbool.h>
#include <stdint.h>

void gpio_output_init(uint32_t pin);
void gpio_write(uint32_t pin, bool high);
bool gpio_is_high(uint32_t pin);

#endif
