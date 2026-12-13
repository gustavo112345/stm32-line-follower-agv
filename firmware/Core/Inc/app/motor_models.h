/**
 * @file    motor_models.h
 * @brief   
 * @date    05/12/2026
 */

#ifndef MOTOR_MODELS_H_
#define MOTOR_MODELS_H_

struct MotorVoltages
{
	float right;
	float left;
};

extern struct WheelVelocities w_wheel_max;
extern struct MotorVoltages ff;

void motors_max_w(struct WheelVelocities *w_wheel_max, float v_bat);
void motors_feedforward(struct MotorVoltages *ff, volatile struct WheelVelocities *w_wheel_target);

#endif /* MOTOR_MODELS_H_ */
