/*
 * pid.h
 *
 *  Created on: 21/10/2026
 *      Author: Gustavo
 */

#ifndef PID_H_
#define PID_H_

struct PID_parameters
{
	float kp;
	float ki;
	float kd;
	float integral;
	float prev_error;
	float d_filtered;
	float d_alpha;
	float max_value;
	float min_value;
};

extern volatile struct PID_parameters PID_angular;
extern volatile struct PID_parameters PID_right_motor;
extern volatile struct PID_parameters PID_left_motor;

float pid_controller(volatile struct PID_parameters *param, float current_value, float setpoint);
void pid_reset(volatile struct PID_parameters *param);
void pid_set_limits(volatile struct PID_parameters *param, float min, float max);
void pid_schedule_kp(volatile struct PID_parameters *param, float position, float max_pos);
void pid_skip_derivative(volatile struct PID_parameters *param, float current_value, float setpoint);

#endif /* PID_H_ */
