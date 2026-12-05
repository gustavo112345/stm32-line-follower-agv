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
#include "app/motor_test.h"
#include "app/motor_models.h"

volatile bool is_Running = false;
volatile float v_bat;
volatile float position;
volatile float w_car_ref;
volatile float right_motor_volt;
volatile float left_motor_volt;
volatile float v_ref;
volatile float normalizedADC[N_SENSORS];
volatile float ff_right;
volatile float ff_left;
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
		position = update_line_position(bufferADC,normalizedADC);
		w_car_ref = pid_controller(&PID_angular, position, 0.0f);
		v_ref = calc_v_ref(normalizedADC);
		kinematics(&w_wheel_target, ramp_velocity(v_ref), w_car_ref);
		ff_right = feedforward(w_wheel_target.right, K_RIGHT, V0_RIGHT);
		ff_left = feedforward(w_wheel_target.left, K_LEFT, V0_LEFT);
		PID_right_motor.max_value =  v_bat - ff_right;
		PID_right_motor.min_value = -v_bat - ff_right;
		PID_left_motor.max_value =  v_bat - ff_left;
		PID_left_motor.min_value = -v_bat - ff_left;
		right_motor_volt = ff_right + pid_controller(&PID_right_motor, encoders.w_wheel[RIGHT_MOTOR], w_wheel_target.right);
		left_motor_volt = ff_left + pid_controller(&PID_left_motor, encoders.w_wheel[LEFT_MOTOR], w_wheel_target.left);
		apply_pwm(right_motor_volt, left_motor_volt, v_bat);
		log_telemetry();
	}
}

void control_start(void)
{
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

void log_telemetry(void)
{
	telemetry.w_target_right = w_wheel_target.right;
	telemetry.w_target_left = w_wheel_target.left;
	telemetry.w_right = encoders.w_wheel[RIGHT_MOTOR];
	telemetry.w_left = encoders.w_wheel[LEFT_MOTOR];
	telemetry.volt_right = right_motor_volt;
	telemetry.volt_left = left_motor_volt;
	telemetry.v_bat = v_bat;
	telemetry_write(&telemetry);
}

