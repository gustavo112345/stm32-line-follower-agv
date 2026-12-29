/*
 * line_sensor.c
 *
 *  Created on: 21/10/2026
 *      Author: Gustavo
 */

#include "app/line_sensor.h"
#include <math.h>

#define MAX_ADC_READ 3900.0f
#define DEADZONE 0.1f
#define CYCLES_TO_ESCAPE 6
#define ESCAPE_THRESHOLD 12.0f
#define MIN_LINE_SUM 0.15f
#define MAX_POSITION 25.0f
#define LINE_DETECT_THRESH 0.5f

static const float min_adc_read[N_SENSORS] = {1700.0f, 1400.0f, 1500.0f, 1600.0f, 1900.0f};
static const float weights[N_SENSORS] = {-32.0f, -16.0f, 0.0f, 16.0f, 32.0f};
static enum line_side escape_side = SIDE_NONE;
static float prev_position;
static uint8_t count;
static bool was_visible = false;
bool position_valid = false;
static bool curve = false;

static void process_sensors(volatile uint16_t *bufferADC, volatile float *normalizedADC, float *sum, float *weight_sum)
{
	*sum = 0.0f;
	*weight_sum = 0.0f;

	for(enum IR_sensor_array i = IR_FAR_LEFT; i < N_SENSORS; i++)
	{
		float normalized = (MAX_ADC_READ - bufferADC[i]) / (MAX_ADC_READ - min_adc_read[i]);

		if(normalized < DEADZONE) normalized = 0.0f;
		else if(normalized > 1.0f) normalized = 1.0f;
		
		normalizedADC[i] = normalized;
		*sum += normalized;
		*weight_sum += (normalized * weights[i]);
	}
}

float update_line_position(volatile uint16_t *bufferADC, volatile float *normalizedADC)
{
    float sum, weight_sum;
    process_sensors(bufferADC, normalizedADC, &sum, &weight_sum);

    if (sum < MIN_LINE_SUM)
    {
        position_valid = false;
        was_visible = false;
        if (count < CYCLES_TO_ESCAPE) count++;
        if (count >= CYCLES_TO_ESCAPE)
        {
            switch (escape_side)
            {
                case SIDE_LEFT:  return -MAX_POSITION;
                case SIDE_RIGHT: return  MAX_POSITION;
                default:         return 0.0f;
            }
        }
        return prev_position;
    }

    position_valid = was_visible;
    was_visible = true;
    count = 0;

    float position = weight_sum / sum;
    prev_position = position;

    curve = (normalizedADC[IR_FAR_LEFT] > LINE_DETECT_THRESH) || (normalizedADC[IR_FAR_RIGHT] > LINE_DETECT_THRESH);
    if (position < -ESCAPE_THRESHOLD) escape_side = SIDE_LEFT;
    else if (position > ESCAPE_THRESHOLD) escape_side = SIDE_RIGHT;

    return position;
}

bool detect_curve(void)
{
    return curve;
}

bool detect_straight(void)
{
    return was_visible && (fabsf(prev_position) < ESCAPE_THRESHOLD);
}

void line_sensor_reset(void)
{
	escape_side = SIDE_NONE;
	prev_position = 0.0f;
	count = 0;
	was_visible = false;
	position_valid = false;
}

