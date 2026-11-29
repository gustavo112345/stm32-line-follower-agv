/*
 * speed_profile.h
 *
 *  Created on: Nov 23, 2026
 *      Author: gubber
 */

#ifndef SPEED_PROFILE_H_
#define SPEED_PROFILE_H_

#include "drivers/hw_timers.h"
#include "app/line_sensor.h"
#include <math.h>

float ramp_velocity(float v_ref);
void ramp_reset(void);
float calc_v_ref(float w_car_ref, volatile float *normalizedADC);

#endif /* SPEED_PROFILE_H_ */
