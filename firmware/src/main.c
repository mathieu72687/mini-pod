/* One control loop: read the sensors, take the commands, decide, act, report, feed the watchdog. */
#include <zephyr/drivers/can.h>
#include <zephyr/drivers/gpio.h>
#include <zephyr/drivers/pwm.h>
#include <zephyr/drivers/watchdog.h>
#include <zephyr/kernel.h>
#include <zephyr/logging/log.h>

#include "co2.h"
#include "frames.h"
#include "pod.h"

LOG_MODULE_REGISTER(pod, LOG_LEVEL_INF);

#define PERIOD_MS   100
#define STATUS_MS   1000
#define WATCHDOG_MS 2000

#define IO DT_PATH(zephyr_user) /* the wiring is in boards/<board>.overlay */

static const struct device *const can = DEVICE_DT_GET(DT_CHOSEN(zephyr_canbus));
static const struct device *const watchdog = DEVICE_DT_GET(DT_ALIAS(watchdog0));
static const struct gpio_dt_spec presence = GPIO_DT_SPEC_GET(IO, presence_gpios);
/* QEMU has no PWM: there, .dev is NULL and nothing is driven. */
static const struct pwm_dt_spec fan = PWM_DT_SPEC_GET_BY_NAME_OR(IO, fan, {0});
static const struct pwm_dt_spec light = PWM_DT_SPEC_GET_BY_NAME_OR(IO, light, {0});

CAN_MSGQ_DEFINE(commands, 4); /* filled by the CAN driver, emptied by the loop */

static int watchdog_channel;

static int init(void)
{
	const struct can_filter filter = {.id = FRAME_COMMAND_ID, .mask = CAN_STD_ID_MASK};
	const struct wdt_timeout_cfg timeout = {
		.window.max = WATCHDOG_MS,
		.flags = WDT_FLAG_RESET_SOC,
	};
	int err;

	if (!device_is_ready(can) || !device_is_ready(watchdog) || !gpio_is_ready_dt(&presence) ||
	    (fan.dev && !pwm_is_ready_dt(&fan)) || (light.dev && !pwm_is_ready_dt(&light))) {
		return -ENODEV;
	}
	err = gpio_pin_configure_dt(&presence, GPIO_INPUT);
	if (err) {
		return err;
	}
	if (IS_ENABLED(CONFIG_CAN_LOOPBACK)) {
		err = can_set_mode(can, CAN_MODE_LOOPBACK);
		if (err) {
			return err;
		}
	}
	err = can_add_rx_filter_msgq(can, &commands, &filter);
	if (err < 0) {
		return err;
	}
	err = can_start(can);
	if (err) {
		return err;
	}
	watchdog_channel = wdt_install_timeout(watchdog, &timeout);
	if (watchdog_channel < 0) {
		return watchdog_channel;
	}
	return wdt_setup(watchdog, 0);
}

static void apply_commands(struct pod *pod)
{
	static uint32_t ignored;
	struct can_frame frame;
	uint8_t percent;

	while (k_msgq_get(&commands, &frame, K_NO_WAIT) == 0) {
		if (command_decode(frame.data, can_dlc_to_bytes(frame.dlc), &percent)) {
			pod_set_light(pod, percent);
			LOG_INF("command: light %u %%", percent);
		} else {
			LOG_WRN("bad command ignored, %u so far", ++ignored);
		}
	}
}

static void set_output(const struct pwm_dt_spec *out, uint8_t percent)
{
	if (out->dev && pwm_set_pulse_dt(out, out->period / 100 * percent)) {
		LOG_ERR("PWM failed");
	}
}

static void on_sent(const struct device *dev, int error, void *arg)
{
}

static void send_status(const struct pod *pod, const struct pod_input *in)
{
	static uint8_t counter;
	struct can_frame frame = {.id = FRAME_STATUS_ID, .dlc = FRAME_LEN};

	status_encode(frame.data, pod, in, counter++);
	/* Without a callback, can_send() would wait for an acknowledgement that never comes
	 * when the bus is unplugged, and stop the loop. */
	if (can_send(can, &frame, K_NO_WAIT, on_sent, NULL)) {
		LOG_WRN("status not sent");
	}
}

int main(void)
{
	struct pod pod;
	struct k_timer tick;
	uint32_t since_status = 0;
	int err = init();

	if (err) {
		LOG_ERR("init failed: %d", err);
		return err;
	}
	LOG_INF("started");
	pod_init(&pod);
	k_timer_init(&tick, NULL, NULL);
	k_timer_start(&tick, K_MSEC(PERIOD_MS), K_MSEC(PERIOD_MS));

	while (true) {
		uint32_t dt = PERIOD_MS * k_timer_status_sync(&tick); /* counts missed ticks */
		enum pod_state before = pod.state;
		struct pod_input in = {0};

		in.presence = gpio_pin_get_dt(&presence) > 0; /* an error reads as nobody */
		in.co2_valid = co2_read(&in.co2_ppm);
		apply_commands(&pod);
		pod_step(&pod, &in, dt);
		set_output(&fan, pod_fan_percent(&pod));
		set_output(&light, pod.light);

		since_status += dt;
		if (since_status >= STATUS_MS || pod.state != before) {
			since_status = 0;
			send_status(&pod, &in);
		}
		wdt_feed(watchdog, watchdog_channel); /* only here: a stuck loop is a reset */
	}
}
