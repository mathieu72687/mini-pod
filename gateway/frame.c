#include "frame.h"

#include <stdio.h>

#include "pod.h"

uint8_t frame_crc8(const uint8_t *data, size_t size)
{
	uint8_t crc = 0;

	for (size_t i = 0; i < size; i++) {
		crc ^= data[i];
		for (int bit = 0; bit < 8; bit++) {
			crc = (uint8_t)(crc & 0x80 ? (crc << 1) ^ 0x07 : crc << 1);
		}
	}
	return crc;
}

bool frame_read_status(const uint8_t *data, size_t size, struct status *out)
{
	if (size != FRAME_SIZE || frame_crc8(data, 7) != data[7]) {
		return false;
	}
	if (data[0] > POD_PURGE || data[2] > 100 || data[3] > 100) {
		return false;
	}
	*out = (struct status){
		.state = data[0],
		.occupied = data[1] & 1,
		.co2_valid = data[1] & 2,
		.fan = data[2],
		.light = data[3],
		.co2_ppm = (uint16_t)(data[4] | data[5] << 8),
		.counter = data[6],
	};
	return true;
}

void frame_write_command(uint8_t data[FRAME_SIZE], uint8_t light, uint8_t counter)
{
	for (size_t i = 0; i < FRAME_SIZE; i++) {
		data[i] = 0;
	}
	data[0] = light;
	data[6] = counter;
	data[7] = frame_crc8(data, 7);
}

uint8_t frame_lost(uint8_t previous, uint8_t current)
{
	return (uint8_t)(current - previous - 1);
}

int frame_parse_light(const char *text, size_t size)
{
	int value = 0;

	if (size < 1 || size > 3) {
		return -1;
	}
	for (size_t i = 0; i < size; i++) {
		if (text[i] < '0' || text[i] > '9') {
			return -1;
		}
		value = value * 10 + (text[i] - '0');
	}
	return value <= 100 ? value : -1;
}

void frame_status_json(const struct status *s, uint32_t lost, uint32_t rejected, char *out, size_t size)
{
	static const char *const state_names[] = {"free", "occupied", "grace", "purge"};
	char co2[8] = "null"; /* an unknown value must not look like a measurement */

	if (s->co2_valid) {
		snprintf(co2, sizeof co2, "%u", (unsigned)s->co2_ppm);
	}
	snprintf(out, size,
		 "{\"state\":\"%s\",\"occupied\":%s,\"co2_ppm\":%s,\"fan\":%u,\"light\":%u,"
		 "\"lost\":%u,\"rejected\":%u}",
		 state_names[s->state], s->occupied ? "true" : "false", co2, (unsigned)s->fan,
		 (unsigned)s->light, (unsigned)lost, (unsigned)rejected);
}
