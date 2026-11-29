/*
 * apply_pwm.h
 *
 *  Created on: Nov 18, 2026
 *      Author: gubber
 */

#ifndef APPLY_PWM_H_
#define APPLY_PWM_H_

#include "app/kinematics.h"
#include "stm32f4xx.h"
#include "stdint.h"
#include "math.h"

void apply_pwm(float right_motor_volt, float left_motor_volt, float v_bat);

#endif /* APPLY_PWM_H_ */
