/*
 * motor_test.c
 *
 *  Created on: Dec 05, 2026
 *      Author: gusta
 */

#include "app/motor_test.h"

float motor_ramp_test(float step)
{
    static float volt;

    volt += step;
    if(volt >= 70.0f) volt = 0.0f;

    return volt;
}