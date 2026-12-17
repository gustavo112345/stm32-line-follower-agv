/*
 * pid.c
 *
 *  Created on: 21/10/2026
 *      Author: Gustavo
 */

#include "app/pid.h"
#include "app/filters.h"
#include "app/line_sensor.h"

#define KP_DEFAULT 0.34f
#define KP_STRAIGHT 0.30f
#define KP_CURVE 0.375f

volatile struct PID_parameters PID_angular =
{
		.kp = KP_DEFAULT,
		.ki = 0.0f,
		.kd = 0.2f,
		.integral = 0.0f,
		.prev_error = 0.0f,
		.d_filtered = 0.0f,
		.d_alpha = 0.5f,
		.max_value = 17.0f,
		.min_value = -17.0f,
};

volatile struct PID_parameters PID_right_motor =
{
		.kp = 0.23f,
		.ki = 0.018f,
		.kd = 0.0f,
		.integral = 0.0f,
		.prev_error = 0.0f,
		.d_filtered = 0.0f,
		.d_alpha = 1.0f,
		.max_value = 8.4f,
		.min_value = -8.4f,
};

volatile struct PID_parameters PID_left_motor =
{
		.kp = 0.23f,
		.ki = 0.018f,
		.kd = 0.0f,
		.integral = 0.0f,
		.prev_error = 0.0f,
		.d_filtered = 0.0f,
		.d_alpha = 1.0f,
		.max_value = 8.4f,
		.min_value = -8.4f,
};

void pid_reset(volatile struct PID_parameters *param)
{
	param->integral = 0;
	param->prev_error = 0;
	param->d_filtered = 0;
}

void pid_set_limits(volatile struct PID_parameters *param, float min, float max)
{
	param->min_value = min;
	param->max_value = max;
}

void pid_skip_derivative(volatile struct PID_parameters *param, float current_value, float setpoint)
{
	param->prev_error = setpoint - current_value;
	param-> d_filtered = 0.0f;
}

float pid_controller(volatile struct PID_parameters *param, float current_value, float setpoint)
{
	float error = setpoint - current_value;
	float derivative = error - param->prev_error;
	param->d_filtered = ema_filter(derivative, param->d_filtered, param->d_alpha);
	param->prev_error = error;

	float output = (param->kp * error) + (param->ki * param->integral) + (param->kd * param->d_filtered);

	if(!((output > param->max_value && error > 0) || (output < param->min_value &&  error < 0)))
	{
		param->integral += error;
	}

	if(output > param->max_value) output = param->max_value;
	if(output < param->min_value) output = param->min_value;

	return output;
}

void pid_schedule_kp(volatile struct PID_parameters *param)
{
	static bool in_curve = false;
	static uint8_t count = 0;

	if(!in_curve)
	{
		if(detect_curve()) count ++;
		else count = 0;

		if(count >= 2)
		{
			in_curve = true;
			count = 0;
		}
	}
	else
	{
		if(detect_straight()) count ++;
		else count = 0;

		if(count >= 10)
		{
			in_curve = false;
			count = 0;
		}
	}

	if(in_curve) param->kp = KP_CURVE;
	else param->kp = KP_STRAIGHT;
}
