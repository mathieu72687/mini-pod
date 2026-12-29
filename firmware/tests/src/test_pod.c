#include <stdlib.h>

#include <zephyr/ztest.h>

#include "pod.h"

#define STEP_MS 100

static struct pod pod;

static void before(void *fixture)
{
	pod_init(&pod);
}

ZTEST_SUITE(pod, NULL, NULL, before, NULL, NULL);

static void run(uint32_t ms, struct pod_input in)
{
	for (uint32_t t = 0; t < ms; t += STEP_MS) {
		pod_step(&pod, &in, STEP_MS);
	}
}

static struct pod_input inside(uint16_t ppm)
{
	return (struct pod_input){.presence = true, .co2_valid = true, .co2_ppm = ppm};
}

static struct pod_input empty(uint16_t ppm)
{
	return (struct pod_input){.presence = false, .co2_valid = true, .co2_ppm = ppm};
}

ZTEST(pod, test_starts_free_and_off)
{
	run(5000, empty(1500));
	zassert_equal(pod.state, POD_FREE);
	zassert_equal(pod.fan, 0);
	zassert_equal(pod.light, 0);
}

ZTEST(pod, test_short_detection_does_not_count)
{
	run(POD_ENTER_MS - STEP_MS, inside(500));
	zassert_equal(pod.state, POD_FREE);
	run(STEP_MS, empty(500));
	run(POD_ENTER_MS - STEP_MS, inside(500));
	zassert_equal(pod.state, POD_FREE, "the gap must restart the count");
	run(STEP_MS, inside(500));
	zassert_equal(pod.state, POD_OCCUPIED);
	zassert_equal(pod.light, POD_LIGHT_DEFAULT);
}

ZTEST(pod, test_sitting_still_keeps_the_light)
{
	run(1000, inside(900));
	run(POD_GRACE_MS, empty(900));
	zassert_equal(pod.state, POD_GRACE);
	zassert_equal(pod.light, POD_LIGHT_DEFAULT);
	run(STEP_MS, inside(900));
	zassert_equal(pod.state, POD_OCCUPIED);
}

ZTEST(pod, test_purge_stops_when_the_air_is_good)
{
	run(1000, inside(1000));
	run(STEP_MS + POD_GRACE_MS, empty(1000));
	zassert_equal(pod.state, POD_PURGE);
	zassert_equal(pod.light, 0);
	run(10000, empty(POD_CO2_GOOD_PPM));
	zassert_equal(pod.state, POD_PURGE, "700 is the limit, not below it");
	zassert_equal(pod.fan, POD_FAN_PURGE);
	run(STEP_MS, empty(POD_CO2_GOOD_PPM - 1));
	zassert_equal(pod.state, POD_FREE);
}

ZTEST(pod, test_purge_without_sensor_ends_after_five_minutes)
{
	const struct pod_input blind = {.presence = false, .co2_valid = false};

	run(1000, inside(1000));
	run(STEP_MS + POD_GRACE_MS, blind);
	run(POD_PURGE_MAX_MS - STEP_MS, blind);
	zassert_equal(pod.state, POD_PURGE);
	run(STEP_MS, blind);
	zassert_equal(pod.state, POD_FREE);
}

ZTEST(pod, test_somebody_can_enter_during_a_purge)
{
	run(1000, inside(1000));
	run(STEP_MS + POD_GRACE_MS, empty(1000));
	zassert_equal(pod.state, POD_PURGE);
	run(POD_ENTER_MS, inside(1000));
	zassert_equal(pod.state, POD_OCCUPIED);
}

ZTEST(pod, test_fan_follows_co2_between_its_limits)
{
	run(20000, inside(400));
	zassert_equal(pod.fan, POD_FAN_MIN);
	run(20000, inside(POD_CO2_LOW_PPM));
	zassert_equal(pod.fan, POD_FAN_MIN);
	run(20000, inside(1000));
	zassert_equal(pod.fan, 650, "halfway");
	run(20000, inside(POD_CO2_HIGH_PPM));
	zassert_equal(pod.fan, POD_FAN_MAX);
	run(20000, inside(UINT16_MAX));
	zassert_equal(pod.fan, POD_FAN_MAX);
}

ZTEST(pod, test_sensor_failure_still_ventilates)
{
	run(20000, inside(400));
	run(20000, (struct pod_input){.presence = true, .co2_valid = false, .co2_ppm = 400});
	zassert_equal(pod.state, POD_OCCUPIED);
	zassert_equal(pod.fan, POD_FAN_NO_SENSOR);
}

ZTEST(pod, test_fan_never_moves_more_than_one_percent_per_step)
{
	int32_t previous = pod.fan;

	for (int i = 0; i < 600; i++) {
		run(STEP_MS, i < 200 ? inside(2000) : empty(2000));
		zassert_true(abs(pod.fan - previous) <= 10, "step %d", i);
		previous = pod.fan;
	}
}

ZTEST(pod, test_light_setpoint_is_limited_and_waits_for_somebody)
{
	pod_set_light(&pod, 200);
	run(STEP_MS, empty(500));
	zassert_equal(pod.light, 0);
	run(POD_ENTER_MS, inside(500));
	zassert_equal(pod.light, 100);
}
