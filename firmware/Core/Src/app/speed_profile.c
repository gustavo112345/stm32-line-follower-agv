/*
 * speed_profile.c
 *
 *  Created on: Nov 23, 2026
 *      Author: gubber
 */

#include "app/speed_profile.h"

#define SAMPLE_TIME_S ((DT_MS) / 1000.0f)
#define V_START 0.25f
#define ACCEL 0.8f
#define CYCLES_TO_SLOW 3
#define V_BASE 1.00f
#define V_SHARP_CURVE 0.70f
#define OUTER_THRESHOLD 0.5f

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

float calc_v_ref(volatile float *normalizedADC)
{
	float v_ref = V_BASE;
	static uint8_t count;

	if((normalizedADC[IR_FAR_RIGHT] > OUTER_THRESHOLD) || (normalizedADC[IR_FAR_LEFT] > OUTER_THRESHOLD))
	{	
		if(count < CYCLES_TO_SLOW) count ++;
		if(count >= CYCLES_TO_SLOW) v_ref = V_SHARP_CURVE;
	}
	else count = 0;

	return v_ref;
}
