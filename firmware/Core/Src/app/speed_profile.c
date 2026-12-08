/*
 * speed_profile.c
 *
 *  Created on: Nov 23, 2026
 *      Author: gubber
 */

#include "drivers/hw_timers.h"
#include "app/speed_profile.h"
#include "app/line_sensor.h"

#define SAMPLE_TIME_S ((DT_MS) / 1000.0f)
#define V_START 0.25f
#define ACCEL_START 0.75f
#define ACCEL 3.0f
#define CYCLES_TO_SLOW 3
#define V_CRUISE 1.05f
#define V_SHARP_CURVE 0.70f
#define LINE_DETECT_THRESH 0.5f

static float v = V_START;
static bool first_launch = true;

void ramp_reset(void)
{
	v = V_START;
	first_launch = true;
}

float ramp_velocity(float v_ref)
{
	if(first_launch) v += ACCEL_START * SAMPLE_TIME_S;
	else  v += ACCEL * SAMPLE_TIME_S;

	if(v >= v_ref)
	{
		v = v_ref;
		first_launch = false;
	}

	return v;
}

float select_speed(volatile float *normalizedADC)
{
	static uint8_t count;

	if((normalizedADC[IR_FAR_RIGHT] > LINE_DETECT_THRESH) || (normalizedADC[IR_FAR_LEFT] > LINE_DETECT_THRESH))
	{	
		if(count < CYCLES_TO_SLOW) count ++;
		if(count >= CYCLES_TO_SLOW) return V_SHARP_CURVE;
	}
	else count = 0;

	return V_CRUISE;
}
