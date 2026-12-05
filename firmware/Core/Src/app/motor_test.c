/*
 * motor_test.c
 *
 *  Created on: Dec 05, 2026
 *      Author: gusta
 */

#include "app/motor_test.h"
#include "drivers/hw_timers.h"

float motor_ramp_test(float step)
{
    static float volt;

    volt += step;
    if(volt >= 70.0f) volt = 0.0f;

    return volt;
}

float motor_staircase_test(float step, uint32_t hold_time)
{
    static float volt;
    static float tick;

    if (tick >= (hold_time / DT_MS))
    {
        volt += 0.5f;
        tick = 0;
    } 
    if(volt >= 8.40f) volt = 0.0f;
    tick++;

    return volt;
}
