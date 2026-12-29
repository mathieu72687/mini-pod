/* The CAN messages of docs/protocol.md, and their JSON form. No I/O here, so it is tested anywhere. */
#ifndef FRAME_H
#define FRAME_H

#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

#define FRAME_STATUS_ID  0x101u
#define FRAME_COMMAND_ID 0x201u
#define FRAME_SIZE       8u

struct status {
	uint8_t state; /* enum pod_state */
	bool occupied;
	bool co2_valid;
	uint8_t fan;   /* percent */
	uint8_t light; /* percent */
	uint16_t co2_ppm;
	uint8_t counter;
};

uint8_t frame_crc8(const uint8_t *data, size_t size);

/* False, and *out untouched, if the size, the CRC or a value is wrong. */
bool frame_read_status(const uint8_t *data, size_t size, struct status *out);

void frame_write_command(uint8_t data[FRAME_SIZE], uint8_t light, uint8_t counter);

/* Messages missing between two counters received one after the other. */
uint8_t frame_lost(uint8_t previous, uint8_t current);

/* "0" to "100" in digits only (not zero-terminated). -1 if it is anything else. */
int frame_parse_light(const char *text, size_t size);

void frame_status_json(const struct status *s, uint32_t lost, uint32_t rejected, char *out, size_t size);

#endif
