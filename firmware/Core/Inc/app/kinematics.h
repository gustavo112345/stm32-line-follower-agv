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
void kinematics(volatile struct WheelVelocities *w_wheel_target ,float v_ref, float w_car_ref);

#endif /* KINEMATICS_H_ */
