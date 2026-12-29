/* Unit tests of frame.c: no CAN bus, no broker, no Linux. */
#undef NDEBUG
#include <assert.h>
#include <stdio.h>
#include <string.h>

#include "frame.h"
#include "pod.h"

/* The reference of docs/protocol.md: occupied, fan 42 %, light 70 %, 1000 ppm, counter 7. */
static const uint8_t reference[8] = {0x01, 0x03, 0x2a, 0x46, 0xe8, 0x03, 0x07, 0x47};

/* Is the reference, with one byte replaced and a correct CRC, accepted? */
static bool accepts(size_t index, uint8_t value)
{
	uint8_t data[8];
	struct status s;

	memcpy(data, reference, 8);
	data[index] = value;
	data[7] = frame_crc8(data, 7);
	return frame_read_status(data, 8, &s);
}

static void test_reference(void)
{
	struct status s;

	assert(frame_crc8(reference, 7) == 0x47);
	assert(frame_read_status(reference, 8, &s));
	assert(s.state == POD_OCCUPIED && s.occupied && s.co2_valid);
	assert(s.fan == 42 && s.light == 70 && s.co2_ppm == 1000 && s.counter == 7);
}

static void test_damaged(void)
{
	struct status s;

	for (int bit = 0; bit < 64; bit++) {
		uint8_t data[8];

		memcpy(data, reference, 8);
		data[bit / 8] ^= (uint8_t)(1 << bit % 8);
		assert(!frame_read_status(data, 8, &s));
	}
	for (size_t size = 0; size < 8; size++) {
		assert(!frame_read_status(reference, size, &s));
	}
}

static void test_range(void)
{
	assert(accepts(0, 3) && !accepts(0, 4));
	assert(accepts(2, 100) && !accepts(2, 101));
	assert(accepts(3, 100) && !accepts(3, 101));
}

static void test_lost(void)
{
	assert(frame_lost(7, 8) == 0);
	assert(frame_lost(255, 0) == 0);
	assert(frame_lost(7, 10) == 2);
	assert(frame_lost(254, 1) == 2);
}

static void test_command(void)
{
	uint8_t data[8];
	const uint8_t start[7] = {35, 0, 0, 0, 0, 0, 9};

	frame_write_command(data, 35, 9);
	assert(memcmp(data, start, 7) == 0);
	assert(data[7] == frame_crc8(data, 7));
}

static void test_parse_light(void)
{
	assert(frame_parse_light("0", 1) == 0);
	assert(frame_parse_light("100", 3) == 100);
	assert(frame_parse_light("70garbage", 2) == 70); /* MQTT gives a size, not a string end */

	const char *bad[] = {"", "101", "-1", "7.5", " 7", "0070", "on"};
	for (size_t i = 0; i < sizeof bad / sizeof bad[0]; i++) {
		assert(frame_parse_light(bad[i], strlen(bad[i])) == -1);
	}
}

static void test_json(void)
{
	char json[160];
	struct status s;

	assert(frame_read_status(reference, 8, &s));
	frame_status_json(&s, 2, 5, json, sizeof json);
	assert(strcmp(json, "{\"state\":\"occupied\",\"occupied\":true,\"co2_ppm\":1000,\"fan\":42,"
			    "\"light\":70,\"lost\":2,\"rejected\":5}") == 0);

	/* The longest possible text fits, and an invalid CO2 value is null. */
	s = (struct status){.state = POD_OCCUPIED, .fan = 100, .light = 100};
	frame_status_json(&s, UINT32_MAX, UINT32_MAX, json, sizeof json);
	assert(strstr(json, "\"co2_ppm\":null") && json[strlen(json) - 1] == '}');
}

int main(void)
{
	test_reference();
	test_damaged();
	test_range();
	test_lost();
	test_command();
	test_parse_light();
	test_json();
	puts("test_frame: 7 tests passed");
	return 0;
}
