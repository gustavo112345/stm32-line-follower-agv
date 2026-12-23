/*
 * cinematics.c
 *
 *  Created on: Nov 14, 2026
 *      Author: gusta
 */

#include <app/kinematics.h>
#include "app/speed_profile.h"
#include <math.h>

#define WHEELBASE_M 0.105f
#define WHEEL_RADIUS_M 0.017f
#define V_TURN 0.4f
#define W_CAR_MIN 5.0f

volatile struct WheelVelocities w_wheel_target = {0};

float w_max_car(struct WheelVelocities *w_wheel_max)
{
	float w_wheel  = fminf(w_wheel_max->left,w_wheel_max->right);
	float w_lim = ((w_wheel * WHEEL_RADIUS_M)- V_TURN) / (WHEELBASE_M / 2.0f);

	if(w_lim < W_CAR_MIN) w_lim = W_CAR_MIN;
	return w_lim;
}

static float limit_v_ref(struct WheelVelocities *w_wheel_max, float v_ref, float rotation_component)
{
	float v_ref_max_right = (w_wheel_max->right * WHEEL_RADIUS_M) - (rotation_component);
	float v_ref_max_left = (w_wheel_max->left * WHEEL_RADIUS_M) + (rotation_component);

	float v_ref_max = fminf(v_ref_max_right, v_ref_max_left);
	if (v_ref_max < 0.0f) v_ref_max = 0.0f;

	if(v_ref > v_ref_max) v_ref = v_ref_max;
	return v_ref;
}

void kinematics(volatile struct WheelVelocities *w_wheel_target, struct WheelVelocities *w_wheel_max, float v_ref, float w_car_ref)
{
	float rotation_component = (WHEELBASE_M / 2.0f) * w_car_ref;
	
	v_ref = limit_v_ref(w_wheel_max, v_ref, rotation_component);
	v_ref = ramp_velocity(v_ref);

	w_wheel_target->right = (v_ref + rotation_component) / WHEEL_RADIUS_M;
	w_wheel_target->left = (v_ref - rotation_component) / WHEEL_RADIUS_M;
}
