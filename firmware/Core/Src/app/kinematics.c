/*
 * cinematics.c
 *
 *  Created on: Nov 14, 2026
 *      Author: gusta
 */

#include <app/kinematics.h>
#include "app/speed_profile.h"
#include <math.h>

#define WHEELBASE_M 0.09f
#define WHEEL_RADIUS_M 0.017f
#define V_WHEEL_MAX (60 * WHEEL_RADIUS_M)

volatile struct WheelVelocities w_wheel_target = {0};

static float limit_v_ref(float v_ref, float rotation_component)
{
	float v_ref_max = V_WHEEL_MAX - fabsf(rotation_component);
	if (v_ref_max < 0.0f) v_ref_max = 0.0f;

	if(v_ref > v_ref_max) v_ref = v_ref_max;
	return v_ref;
}

void kinematics(volatile struct WheelVelocities *w_wheel_target  ,float v_ref, float w_car_ref)
{
	float rotation_component = (WHEELBASE_M / 2.0f) * w_car_ref;
	
	v_ref = limit_v_ref(v_ref, rotation_component);
	v_ref = ramp_velocity(v_ref);

	w_wheel_target->right = (v_ref + rotation_component) / WHEEL_RADIUS_M;
	w_wheel_target->left = (v_ref - rotation_component) / WHEEL_RADIUS_M;
}
