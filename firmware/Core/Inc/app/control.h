/*
 * control.h
 *
 *  Created on: Nov 23, 2026
 *      Author: gubber
 */

#ifndef CONTROL_H_
#define CONTROL_H_

#include <stdbool.h>
#include <drivers/hw_adc.h>

extern volatile float v_bat;
void TIM1_BRK_TIM9_IRQHandler(void);
void control_update(void);
void control_start(void);
void control_stop(void);
void log_telemetry_motors(void);
void log_telemetry_position(void);

#endif /* CONTROL_H_ */
