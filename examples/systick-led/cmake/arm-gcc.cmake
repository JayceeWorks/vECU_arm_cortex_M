# CMake toolchain file for Arm GNU bare-metal builds.
# ARM_GCC_BIN: folder holding arm-none-eabi-gcc (optional if it is on PATH).
# VCM4_FLOAT_ABI: soft (default), softfp or hard. Applied to every object and
# to the link, so ABIs cannot be mixed within one build.
set(CMAKE_SYSTEM_NAME Generic)
set(CMAKE_SYSTEM_PROCESSOR arm)
set(CMAKE_TRY_COMPILE_TARGET_TYPE STATIC_LIBRARY)

set(ARM_GCC_BIN "" CACHE PATH "Folder containing arm-none-eabi-gcc")
set(VCM4_FLOAT_ABI "soft" CACHE STRING "Floating-point ABI: soft, softfp or hard")
list(APPEND CMAKE_TRY_COMPILE_PLATFORM_VARIABLES ARM_GCC_BIN VCM4_FLOAT_ABI)

find_program(CMAKE_C_COMPILER arm-none-eabi-gcc HINTS "${ARM_GCC_BIN}" REQUIRED)
find_program(CMAKE_OBJCOPY arm-none-eabi-objcopy HINTS "${ARM_GCC_BIN}" REQUIRED)
find_program(CMAKE_SIZE arm-none-eabi-size HINTS "${ARM_GCC_BIN}" REQUIRED)

set(_cpu "-mcpu=cortex-m4 -mthumb -mfloat-abi=${VCM4_FLOAT_ABI}")
if(VCM4_FLOAT_ABI MATCHES "^(softfp|hard)$")
  string(APPEND _cpu " -mfpu=fpv4-sp-d16")
elseif(NOT VCM4_FLOAT_ABI STREQUAL "soft")
  message(FATAL_ERROR "VCM4_FLOAT_ABI must be soft, softfp or hard")
endif()

set(CMAKE_C_FLAGS_INIT "${_cpu} -ffunction-sections -fdata-sections -fno-common")
set(CMAKE_C_FLAGS_DEBUG_INIT "-Og -g3")
set(CMAKE_EXE_LINKER_FLAGS_INIT "${_cpu} -nostartfiles --specs=nano.specs -Wl,--gc-sections")
set(CMAKE_FIND_ROOT_PATH_MODE_PROGRAM NEVER)
