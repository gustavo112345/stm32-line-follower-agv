/*
 * motor_test.h
 *
 *  Created on: Dec 05, 2026
 *      Author: gusta
 */

#ifndef MOTOR_TEST_H_
#define MOTOR_TEST_H_

#include <stdint.h>

float motor_ramp_test(float step);
float motor_staircase_test(float step, uint32_t hold_time);

#endif /* MOTOR_TEST_H_ */
