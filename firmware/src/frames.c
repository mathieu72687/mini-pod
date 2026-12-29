#include "frames.h"

#include <zephyr/sys/byteorder.h>
#include <zephyr/sys/crc.h>

static uint8_t frame_crc(const uint8_t *data)
{
	return crc8_ccitt(0, data, FRAME_LEN - 1); /* polynomial 0x07 */
}

void status_encode(uint8_t out[FRAME_LEN], const struct pod *p, const struct pod_input *in,
		   uint8_t counter)
{
	out[0] = p->state;
	out[1] = (pod_is_occupied(p) ? 1 : 0) | (in->co2_valid ? 2 : 0);
	out[2] = pod_fan_percent(p);
	out[3] = p->light;
	sys_put_le16(in->co2_ppm, &out[4]);
	out[6] = counter;
	out[7] = frame_crc(out);
}

bool command_decode(const uint8_t *data, size_t len, uint8_t *light)
{
	if (len != FRAME_LEN || data[7] != frame_crc(data) || data[0] > 100) {
		return false;
	}
	*light = data[0];
	return true;
}
