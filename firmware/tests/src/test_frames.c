#include <zephyr/ztest.h>

#include "frames.h"

ZTEST_SUITE(frames, NULL, NULL, NULL, NULL, NULL);

ZTEST(frames, test_status_is_the_reference_of_the_protocol)
{
	const struct pod pod = {.state = POD_OCCUPIED, .fan = 420, .light = 70};
	const struct pod_input in = {.presence = true, .co2_valid = true, .co2_ppm = 1000};
	const uint8_t expected[] = {0x01, 0x03, 0x2a, 0x46, 0xe8, 0x03, 0x07, 0x47};
	uint8_t frame[FRAME_LEN];

	status_encode(frame, &pod, &in, 7);
	zassert_mem_equal(frame, expected, sizeof(expected));
}

ZTEST(frames, test_status_says_when_co2_is_unknown)
{
	const struct pod pod = {.state = POD_GRACE};
	const struct pod_input in = {0};
	uint8_t frame[FRAME_LEN];

	status_encode(frame, &pod, &in, 0);
	zassert_equal(frame[0], 2);
	zassert_equal(frame[1], 0x01, "still occupied, CO2 not valid");
}

/* The CRC bytes below were computed outside this code, with a separate Python script. */
ZTEST(frames, test_good_commands)
{
	const uint8_t light_40[] = {40, 0, 0, 0, 0, 0, 0, 0x4b};
	const uint8_t light_100[] = {100, 0, 0, 0, 0, 0, 0, 0x91};
	uint8_t light = 0;

	zassert_true(command_decode(light_40, 8, &light));
	zassert_equal(light, 40);
	zassert_true(command_decode(light_100, 8, &light));
	zassert_equal(light, 100);
}

ZTEST(frames, test_bad_commands_change_nothing)
{
	const uint8_t good[] = {40, 0, 0, 0, 0, 0, 0, 0x4b};
	const uint8_t bad_crc[] = {40, 0, 0, 0, 0, 0, 0, 0x4a};
	const uint8_t light_101[] = {101, 0, 0, 0, 0, 0, 0, 0x4e}; /* right CRC, wrong value */
	uint8_t light = 12;

	zassert_false(command_decode(bad_crc, 8, &light));
	zassert_false(command_decode(good, 7, &light));
	zassert_false(command_decode(good, 0, &light));
	zassert_false(command_decode(light_101, 8, &light));
	zassert_equal(light, 12);
}

ZTEST(frames, test_every_single_bit_error_is_caught)
{
	uint8_t light;

	for (int bit = 0; bit < 64; bit++) {
		uint8_t frame[] = {40, 0, 0, 0, 0, 0, 0, 0x4b};

		frame[bit / 8] ^= BIT(bit % 8);
		zassert_false(command_decode(frame, 8, &light), "bit %d", bit);
	}
}
