/*
 * speed_profile.c
 *
 *  Created on: Nov 23, 2026
 *      Author: gubber
 */

#include "app/speed_profile.h"

#define SAMPLE_TIME_S ((DT_MS) / 1000.0f)
#define V_START 0.25f
#define ACCEL_START 0.75f
#define ACCEL 3.0f
#define CYCLES_TO_SLOW 3
#define V_BASE 1.00f
#define V_SHARP_CURVE 0.70f
#define OUTER_THRESHOLD 0.5f

static float v = V_START;
static bool start = true;

void ramp_reset(void)
{
	v = V_START;
	start = true;
}

float ramp_velocity(float v_ref)
{
	if (start == true) v += ACCEL_START * SAMPLE_TIME_S;
	else  v += ACCEL * SAMPLE_TIME_S;

	if(v >= v_ref)
	{
		v = v_ref;
		start = false;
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
