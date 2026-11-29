/*
 * ir_array.c
 *
 *  Created on: 21/10/2026
 *      Author: Gustavo
 */

#include "app/line_sensor.h"

#define MAX_ADC_READ 3900.0f

float update_line_position(volatile uint16_t *bufferADC, volatile float *normalizedADC)
{
	static const float min_adc_read[N_SENSORS] = {1200.0f, 1000.0f, 1100.0f, 1000.0f, 1400.0f};
	static const float weights[N_SENSORS] = {-32.0f, -16.0f, 0.0f, 16.0f, 32.0f};
	static float last_position;
	float sum = 0.0f;
	float weight_sum = 0.0f;

	for(enum IR_sensor_array i = IR_FAR_RIGHT; i < N_SENSORS; i++)
	{
		float normalized = (MAX_ADC_READ - bufferADC[i]) / (MAX_ADC_READ - min_adc_read[i]);

		if(normalized < 0.1f)  // deadzone para eliminar ruido branco
		{
			normalized = 0.0f;
		}
		else if(normalized > 1.0f)
		{
			normalized = 1.0f;
		}
		normalizedADC[i] = normalized;
		sum += normalized;
		weight_sum += (normalized * weights[i]);
	}

	if(sum < 0.4f)
	{
		if (last_position > 0.0f) return 32.0f;
		if (last_position < 0.0f) return -32.0f;
		return 0.0f;
	}

	float position = weight_sum / sum;
	last_position = position;
	//if(position > 16.0f || position < -16.0f) last_position = position;

	return position;
}

