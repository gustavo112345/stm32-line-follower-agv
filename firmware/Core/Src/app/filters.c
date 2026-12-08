/*
 * filters.c
 *
 *  Created on: Dec 07, 2026
 *      Author: gusta
 */

#include "app/filters.h"

float ema_filter(float new_value, float previous, float alpha)
{
    return alpha * new_value + (1.0f - alpha) * previous;
}