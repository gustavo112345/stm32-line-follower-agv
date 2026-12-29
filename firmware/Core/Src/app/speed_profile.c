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
#define ACCEL 2.5f
#define CYCLES_TO_SLOW 2
#define V_CRUISE_DEFAULT 0.70f
#define V_CRUISE_MIN 0.30f
#define V_CRUISE_MAX 0.90f
#define V_SHARP_CURVE 0.70f

volatile float v_cruise = V_CRUISE_DEFAULT;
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

void change_cruise_speed(float step)
{
	float v_new = v_cruise + step;

	if(v_new > V_CRUISE_MAX) v_new = V_CRUISE_MAX;
	if(v_new < V_CRUISE_MIN) v_new = V_CRUISE_MIN;
	v_cruise = v_new;
}

float select_speed(void)
{
	static uint8_t count;

	if(detect_curve())
	{	
		if(count < CYCLES_TO_SLOW) count ++;
		if(count >= CYCLES_TO_SLOW && v_cruise > V_SHARP_CURVE) return V_SHARP_CURVE;
	}
	else count = 0;

	return v_cruise;
}