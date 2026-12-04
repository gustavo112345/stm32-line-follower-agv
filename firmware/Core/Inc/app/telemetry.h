/*
 * telemetry.h
 *
 *  Created on: Nov 30, 2026
 *      Author: gubber
 */

#ifndef TELEMETRY_H_
#define TELEMETRY_H_

#include <stdint.h>
#include <stdbool.h>

struct telem
{
	uint32_t sample;
	float w_target_right;
	float w_target_left;
	float w_right;
	float w_left;
	float volt_right;
	float volt_left;
	float v_bat;
};

void telemetry_write (struct telem *telemetry);
void telemetry_send (void);
void telemetry_send_start (void);
void telemetry_record_start(void);
bool telemetry_busy(void);

#endif /* TELEMETRY_H_ */
