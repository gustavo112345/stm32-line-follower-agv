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

#define TELEM_SCALE_W    100.0f    
#define TELEM_SCALE_POS  100.0f    
#define TELEM_SCALE_VBAT 1000.0f 
#define TELEM_SCALE_IR 1000.0f 

struct telem
{
    uint16_t sample;
    int16_t data[7];
};

void telemetry_write (struct telem *telemetry);
void telemetry_send (void);
void telemetry_send_start (void);
void telemetry_record_start(void);
bool telemetry_busy(void);

#endif /* TELEMETRY_H_ */
