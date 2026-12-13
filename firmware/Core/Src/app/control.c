/*
 * control.c
 *
 *  Created on: Nov 23, 2026
 *      Author: gubber
 */

#include "app/control.h"
#include "app/telemetry.h"
#include "app/line_sensor.h"
#include "app/pid.h"
#include "app/encoder.h"
#include "app/battery.h"
#include "app/kinematics.h"
#include "app/apply_pwm.h"
#include "app/speed_profile.h"
#include "app/motor_models.h"

volatile bool is_Running = false;
volatile float v_bat;
volatile float position;
volatile float w_car_ref;
volatile float right_motor_volt;
volatile float left_motor_volt;
volatile float v_ref;
volatile float w_lim;
volatile float normalizedADC[N_SENSORS];
struct telem telemetry;

void TIM1_BRK_TIM9_IRQHandler(void)
{
	if(TIM9->SR & TIM_SR_UIF)
	{
		TIM9->SR &= ~(TIM_SR_UIF);
		control_update();
	}
}

void control_update(void)
{
	v_bat = bat_voltage((bufferADC));
	update_encoders(&encoders);

	if(is_Running)
	{
		position = update_line_position(bufferADC, normalizedADC);
		motors_max_w(&w_wheel_max, v_bat);
		w_lim = w_max_car(&w_wheel_max);
		pid_set_limits(&PID_angular, -w_lim, w_lim);
		pid_schedule_kp(&PID_angular, position, MAX_POSITION);
		if(!position_valid) pid_skip_derivative(&PID_angular, position, 0.0f);
		w_car_ref = pid_controller(&PID_angular, position, 0.0f);
		v_ref = select_speed(normalizedADC);
		kinematics(&w_wheel_target, &w_wheel_max, v_ref, w_car_ref);
		motors_feedforward(&ff, &w_wheel_target);
		pid_set_limits(&PID_right_motor, -v_bat - ff.right, v_bat - ff.right);
		pid_set_limits(&PID_left_motor, -v_bat - ff.left,  v_bat - ff.left);
		right_motor_volt = ff.right + pid_controller(&PID_right_motor, encoders.w_wheel[RIGHT_MOTOR], w_wheel_target.right);
		left_motor_volt = ff.left + pid_controller(&PID_left_motor, encoders.w_wheel[LEFT_MOTOR], w_wheel_target.left);
		apply_pwm(right_motor_volt, left_motor_volt, v_bat);
		log_telemetry_position();
	}
}

void control_start(void)
{
	line_sensor_reset();
	ramp_reset();
	pid_reset(&PID_angular);
	pid_reset(&PID_right_motor);
	pid_reset(&PID_left_motor);
	telemetry_record_start();
	is_Running = true;
}

void control_stop(void)
{
	is_Running = false;
	apply_pwm(0.0f, 0.0f, v_bat);
}

void log_telemetry_motors(void)
{
	telemetry.data[0] = (int16_t)(w_wheel_target.right * TELEM_SCALE_W);
    telemetry.data[1] = (int16_t)(w_wheel_target.left  * TELEM_SCALE_W);
    telemetry.data[2] = (int16_t)(encoders.w_wheel[RIGHT_MOTOR] * TELEM_SCALE_W);
    telemetry.data[3] = (int16_t)(encoders.w_wheel[LEFT_MOTOR]  * TELEM_SCALE_W);
    telemetry.data[4] = (int16_t)(v_bat     * TELEM_SCALE_VBAT);
    telemetry.data[5] = (int16_t)(position  * TELEM_SCALE_POS);
    telemetry.data[6] = (int16_t)(w_car_ref * TELEM_SCALE_W);
	telemetry_write(&telemetry);
}

void log_telemetry_position(void)
{
	for (int i = 0; i < N_SENSORS; i++)
    {
        telemetry.data[i] = (int16_t)(normalizedADC[i] * TELEM_SCALE_IR);
    }
    telemetry.data[5] = (int16_t)(position  * TELEM_SCALE_POS);
    telemetry.data[6] = (int16_t)(w_car_ref * TELEM_SCALE_W);
	telemetry_write(&telemetry);
}

