/**
 * @file    motor_models.c
 * @brief   
 * @date    05/12/2026
 */

#include "app/motor_models.h"
#include "app/kinematics.h"
#include <math.h>

#define W_MIN 0.5f
#define MOTOR_HEADROOM 0.9f
#define K_RIGHT 0.1033f
#define K_LEFT 0.1095f
#define V0_RIGHT 0.624f
#define V0_LEFT 0.805f

struct WheelVelocities w_wheel_max = {0};
struct MotorVoltages ff = {0};

static float feedforward(float w, float K, float V0)
{
    float motor_volt;
    if(fabsf(w) < W_MIN) return 0.0f;
    
    if (w > 0.0f) motor_volt = (w * K) + V0;
    else motor_volt = (w * K) - V0;
   
    return motor_volt;
}

void motors_feedforward(struct MotorVoltages *ff, volatile struct WheelVelocities *w_wheel_target)
{
    ff->right = feedforward(w_wheel_target->right, K_RIGHT, V0_RIGHT);
    ff->left = feedforward(w_wheel_target->left, K_LEFT, V0_LEFT);
}

void motors_max_w(struct WheelVelocities *w_wheel_max, float v_bat)
{
    w_wheel_max->right = ((v_bat - V0_RIGHT) / K_RIGHT) * MOTOR_HEADROOM;
    w_wheel_max->left = ((v_bat - V0_LEFT) / K_LEFT) * MOTOR_HEADROOM;
}



