/*
 * apply_pwm.c
 *
 *  Created on: Nov 18, 2026
 *      Author: gubber
 */
#include "app/apply_pwm.h"
#include <stm32f4xx.h>
#include <stdint.h>
#include <math.h>

void apply_pwm(float right_motor_volt, float left_motor_volt, float v_bat)
{
    float duty_dir = right_motor_volt / v_bat;
    float duty_esq = left_motor_volt / v_bat;

    if (duty_dir > 1.0f) duty_dir = 1.0f;
    if (duty_dir < -1.0f) duty_dir = -1.0f;

    if (duty_esq > 1.0f) duty_esq = 1.0f;
    if (duty_esq < -1.0f) duty_esq = -1.0f;

    if (duty_esq < 0.0f) GPIOB->BSRR = GPIO_BSRR_BS12 | GPIO_BSRR_BR13;
    if (duty_esq > 0.0f) GPIOB->BSRR = GPIO_BSRR_BR12 | GPIO_BSRR_BS13;

    if (duty_dir < 0.0f) GPIOB->BSRR = GPIO_BSRR_BS14 | GPIO_BSRR_BR15;
    if (duty_dir > 0.0f) GPIOB->BSRR = GPIO_BSRR_BR14 | GPIO_BSRR_BS15;

    uint16_t pwm_dir = (uint16_t)((fabsf(duty_dir)) * 3999.0f);
    uint16_t pwm_esq = (uint16_t)((fabsf(duty_esq)) * 3999.0f);

    TIM3->CCR1 = pwm_esq;
    TIM3->CCR2 = pwm_dir;
}
