/*
 * ir_array.c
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
#define LIT_TH              0.3f
#define DARK_TH             0.1f
#define CLEAN_SUM_MAX       1.4f
#define CROSS_CLEAR_CYCLES  4

static bool    in_crossing = false;
static uint8_t clear_count = 0;

static const float min_adc_read[N_SENSORS] = {1700.0f, 1400.0f, 1500.0f, 1600.0f, 1900.0f};
static const float weights[N_SENSORS] = {-32.0f, -16.0f, 0.0f, 16.0f, 32.0f};
static enum line_side escape_side = SIDE_NONE;
static float prev_position;
static uint8_t count;
static bool was_visible = false;
bool position_valid = false;

static void process_sensors(volatile uint16_t *bufferADC, volatile float *normalizedADC, float *sum, float *weight_sum)
{
	*sum = 0.0f;
	*weight_sum = 0.0f;

	for(enum IR_sensor_array i = IR_FAR_RIGHT; i < N_SENSORS; i++)
	{
		float normalized = (MAX_ADC_READ - bufferADC[i]) / (MAX_ADC_READ - min_adc_read[i]);

		if(normalized < DEADZONE) normalized = 0.0f;
		else if(normalized > 1.0f) normalized = 1.0f;
		
		normalizedADC[i] = normalized;
		*sum += normalized;
		*weight_sum += (normalized * weights[i]);
	}
}

static bool crossing_pattern(volatile float *n)
{
    bool l0 = n[0] > LIT_TH, l1 = n[1] > LIT_TH, l2 = n[2] > LIT_TH;
    bool l3 = n[3] > LIT_TH, l4 = n[4] > LIT_TH;

    bool gap  = (l2 && l0 && n[1] < DARK_TH) || (l2 && l4 && n[3] < DARK_TH);
    bool both = (l0 || l1) && (l3 || l4);
    return gap || both;
}

float update_line_position(volatile uint16_t *bufferADC, volatile float *normalizedADC)
{
    float sum, weight_sum;
    process_sensors(bufferADC, normalizedADC, &sum, &weight_sum);

    if (sum < MIN_LINE_SUM)
    {
		in_crossing = false;
		clear_count = 0;
        position_valid = false;
        was_visible = false;
        if (count < CYCLES_TO_ESCAPE) count++;
        if (count >= CYCLES_TO_ESCAPE)
        {
            switch (escape_side)
            {
                case SIDE_RIGHT: return -MAX_POSITION;
                case SIDE_LEFT:  return  MAX_POSITION;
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

    /* deteção de cruzamento */
    if (crossing_pattern(normalizedADC))
    {
        in_crossing = true;
        clear_count = 0;
    }
    else if (in_crossing)
    {
        if (fabsf(position) < ESCAPE_THRESHOLD && sum < CLEAN_SUM_MAX)
        {
            if (++clear_count >= CROSS_CLEAR_CYCLES) in_crossing = false;
        }
        else clear_count = 0;
    }

    /* só fora de cruzamento é que a linha diz para que lado fugir */
    if (!in_crossing)
    {
        if (position < -ESCAPE_THRESHOLD)      escape_side = SIDE_RIGHT;
        else if (position > ESCAPE_THRESHOLD)  escape_side = SIDE_LEFT;
    }

    return position;
}

void line_sensor_reset(void)
{
	escape_side = SIDE_NONE;
	prev_position = 0.0f;
	count = 0;
	was_visible = false;
	position_valid = false;
	    in_crossing = false;
    clear_count = 0;
}

