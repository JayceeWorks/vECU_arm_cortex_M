cmake_minimum_required(VERSION 3.20)
if(NOT CMAKE_BUILD_TYPE)
  set(CMAKE_BUILD_TYPE Debug CACHE STRING "Build type" FORCE)
endif()
project(uart_command C)

# Test hook: leaves the receive interrupt off so the check can be proven to fail.
option(NEGATIVE_TEST "Leave the UART receive interrupt disabled" OFF)

set(LINKER_SCRIPT "${CMAKE_SOURCE_DIR}/linker/cortexm4.ld")
add_executable(firmware
  startup/startup_cm4.c
  startup/system_cm4.c
  src/gpio.c
  src/uart.c
  src/main.c)
set_target_properties(firmware PROPERTIES
  SUFFIX ".elf" C_STANDARD 11 C_EXTENSIONS ON LINK_DEPENDS "${LINKER_SCRIPT}")
target_include_directories(firmware PRIVATE include)
target_compile_options(firmware PRIVATE -Wall -Wextra -Werror)
target_compile_definitions(firmware PRIVATE $<$<BOOL:${NEGATIVE_TEST}>:NEGATIVE_TEST>)
target_link_options(firmware PRIVATE
  "-T${LINKER_SCRIPT}" "-Wl,-Map=firmware.map" -Wl,--print-memory-usage)
add_custom_command(TARGET firmware POST_BUILD
  COMMAND ${CMAKE_OBJCOPY} -O binary $<TARGET_FILE:firmware> firmware.bin
  COMMAND ${CMAKE_SIZE} $<TARGET_FILE:firmware>
  BYPRODUCTS firmware.bin firmware.map)
