/**
 * @file    motor_models.c
 * @brief   
 * @date    05/12/2026
 */

#include "app/motor_models.h"
#include <math.h>

#define W_MIN 0.5f

float feedforward(float w, float K, float V0)
{
    float motor_volt;
    if(fabsf(w) < W_MIN) return 0.0f;
    
    if (w > 0.0f) motor_volt = (w * K) + V0;
    else motor_volt = (w * K) - V0;
   
    return motor_volt;
}

