/*
 * speed_profile.c
 *
 *  Created on: Nov 23, 2026
 *      Author: gubber
 */

#include "app/speed_profile.h"

#define SAMPLE_TIME_S ((DT_MS) / 1000.0f)
#define V_START 0.25f
#define ACCEL 0.5f

static float v = V_START;

void ramp_reset(void)
{
	v = V_START;
}

float ramp_velocity(float v_ref)
{
	v += ACCEL * SAMPLE_TIME_S;

	if(v > v_ref)
	{
		v = v_ref;
	}

	return v;
}

float calc_v_ref(float w_car_ref, volatile float *normalizedADC)
{
	float v_ref = 1.10f;

	if((fabsf(w_car_ref) >= 6.0f) && ((normalizedADC[IR_FAR_RIGHT] > 0.5f) || (normalizedADC[IR_FAR_LEFT] > 0.5f)))
	{
		v_ref = 0.65f;
	}

	return v_ref;
}
