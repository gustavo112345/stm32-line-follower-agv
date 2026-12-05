# Toolchain para o STM32F411 (Cortex-M4F) com o GCC da Arm
set(CMAKE_SYSTEM_NAME      Generic)
set(CMAKE_SYSTEM_PROCESSOR arm)

# Se o arm-none-eabi-gcc nao estiver no PATH, mete aqui o caminho da pasta bin, por exemplo:
# set(TOOLCHAIN_PREFIX "/opt/st/stm32cubeide_1.x/plugins/.../tools/bin/arm-none-eabi-")
if(NOT DEFINED TOOLCHAIN_PREFIX)
    set(TOOLCHAIN_PREFIX "arm-none-eabi-")
endif()

set(CMAKE_C_COMPILER   ${TOOLCHAIN_PREFIX}gcc)
set(CMAKE_ASM_COMPILER ${TOOLCHAIN_PREFIX}gcc)
set(CMAKE_OBJCOPY      ${TOOLCHAIN_PREFIX}objcopy)
set(CMAKE_SIZE         ${TOOLCHAIN_PREFIX}size)

# Sem isto o CMake tenta ligar um executavel de teste e falha (nao ha main nem linker script)
set(CMAKE_TRY_COMPILE_TARGET_TYPE STATIC_LIBRARY)
