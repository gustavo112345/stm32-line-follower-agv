/*
 * cinematics.h
 *
 *  Created on: Nov 14, 2026
 *      Author: gusta
 */

#ifndef KINEMATICS_H_
#define KINEMATICS_H_

#include <drivers/hw_timers.h>

struct WheelVelocities
{
	float right;
	float left;
};

extern volatile struct WheelVelocities w_wheel_target;
void kinematics(volatile struct WheelVelocities *w_wheel_target, struct WheelVelocities *w_wheel_max, float v_ref, float w_car_ref);
float w_max_car(struct WheelVelocities *w_wheel_max);

#endif /* KINEMATICS_H_ */
