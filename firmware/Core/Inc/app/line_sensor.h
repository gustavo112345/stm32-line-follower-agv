/*
 * line_sensor.h
 *
 *  Created on: 21/10/2026
 *      Author: Gustavo
 */

#ifndef LINE_SENSOR_H_
#define LINE_SENSOR_H_


#include <stdint.h>
#include <stdbool.h>

enum IR_sensor_array
{
	IR_FAR_RIGHT,
	IR_RIGHT,
	IR_CENTER,
	IR_LEFT,
	IR_FAR_LEFT,
	N_SENSORS
};

enum line_side
{
	SIDE_NONE,
	SIDE_LEFT,
	SIDE_RIGHT
};

extern bool position_valid;

float update_line_position(volatile uint16_t *bufferADC, volatile float *normalizedADC);
void line_sensor_reset(void);
bool detect_curve(void);
bool detect_straight(void);

#endif /* LINE_SENSOR_H_ */
