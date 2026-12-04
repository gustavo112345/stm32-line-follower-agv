/*
 * telemetry.c
 *
 *  Created on: Nov 30, 2026
 *      Author: gubber
 */


#include "app/telemetry.h"
#include "app/time_base.h"
#include "stm32f411xe.h"

#define BUFFER_SIZE 2000
#define SEND_PAUSE_MS 200
#define CHUNK_SAMPLE 4 

static struct telem bufferTELEM[BUFFER_SIZE];
volatile static uint16_t index = 0;
volatile static bool buffer_full = false;
volatile static bool recording = false;
volatile static uint32_t send_pos;
volatile static uint32_t send_left;
volatile static uint32_t last_count;

void telemetry_record_start(void)
{
	index = 0;
	buffer_full = false;
	recording = true;
}

void telemetry_write(struct telem *telemetry)
{
	if(!recording) return;

	bufferTELEM[index] = *telemetry;
	telemetry->sample++;

	index++;
	if(index == BUFFER_SIZE)
	{
		index = 0;
		buffer_full = true;
	} 
}

void telemetry_send_start (void)
{
	recording = false;
	
	if(buffer_full)
	{
		send_pos = index;
		send_left = BUFFER_SIZE;
	} 
	else 
	{
		send_pos = 0;
		send_left = index;
	}
}

void telemetry_send(void)
{
	if(send_left == 0) return;
	if(DMA2_Stream7->CR & DMA_SxCR_EN) return;
	if((tick - last_count) < SEND_PAUSE_MS) return;

	uint32_t n = CHUNK_SAMPLE;
	if (n > send_left) n = send_left;
	if (n > (BUFFER_SIZE - send_pos)) n = BUFFER_SIZE -send_pos;

	DMA2->HIFCR = DMA_HIFCR_CFEIF7 | DMA_HIFCR_CDMEIF7 | DMA_HIFCR_CTEIF7 | DMA_HIFCR_CHTIF7 | DMA_HIFCR_CTCIF7;
	DMA2_Stream7->M0AR = (uint32_t)&bufferTELEM[send_pos];
	DMA2_Stream7->NDTR = n * sizeof(struct telem);
	DMA2_Stream7->CR |= DMA_SxCR_EN;

	last_count = tick;

	send_pos += n;
	if(send_pos == BUFFER_SIZE) send_pos = 0;
	send_left -= n;
}

bool telemetry_busy(void)
{
	if(send_left == 0) return false;
	return true;
}
