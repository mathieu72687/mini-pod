/* QEMU only: a person, a CO2 level and the gateway side of the CAN bus, all simulated. */
#include <zephyr/drivers/can.h>
#include <zephyr/drivers/gpio.h>
#include <zephyr/drivers/gpio/gpio_emul.h>
#include <zephyr/kernel.h>
#include <zephyr/logging/log.h>

#include "co2.h"
#include "frames.h"

LOG_MODULE_REGISTER(sim, LOG_LEVEL_INF);

static const struct device *const can = DEVICE_DT_GET(DT_CHOSEN(zephyr_canbus));
static const struct gpio_dt_spec presence = GPIO_DT_SPEC_GET(DT_PATH(zephyr_user), presence_gpios);

/* Called by the control loop every 100 ms. Much faster than real air, to keep the demo short. */
bool co2_read(uint16_t *ppm)
{
	static uint16_t level = 450;

	if (gpio_pin_get_dt(&presence) > 0) {
		level += 8;
	} else if (level > 450) {
		level -= 1;
	}
	*ppm = level;
	return true;
}

static void on_status(const struct device *dev, struct can_frame *f, void *arg)
{
	const uint8_t *d = f->data;

	LOG_INF("bus: %02x %02x %02x %02x %02x %02x %02x %02x", d[0], d[1], d[2], d[3], d[4], d[5],
		d[6], d[7]);
}

static void scenario(void)
{
	const struct can_filter status = {.id = FRAME_STATUS_ID, .mask = CAN_STD_ID_MASK};
	/* light 40 %, counter 0, and its CRC */
	struct can_frame command = {
		.id = FRAME_COMMAND_ID, .dlc = FRAME_LEN, .data = {40, 0, 0, 0, 0, 0, 0, 0x4b}};

	can_add_rx_filter(can, on_status, NULL, &status);
	k_sleep(K_SECONDS(2));
	LOG_INF("somebody comes in");
	gpio_emul_input_set_dt(&presence, 1);
	k_sleep(K_SECONDS(4));
	can_send(can, &command, K_FOREVER, NULL, NULL);
	command.data[0] = 90; /* the CRC is now wrong */
	can_send(can, &command, K_FOREVER, NULL, NULL);
	k_sleep(K_SECONDS(6));
	LOG_INF("they leave");
	gpio_emul_input_set_dt(&presence, 0);
}

K_THREAD_DEFINE(sim, 1024, scenario, NULL, NULL, NULL, 5, 0, 0);
