/* Control logic of the pod: who is inside, how much air, how much light.
 * Plain C, integers only, no hardware: the firmware, the simulator and the web demo all run it. */
#ifndef POD_H
#define POD_H

#include <stdbool.h>
#include <stdint.h>

enum pod_state {
	POD_FREE,     /* nobody, everything off */
	POD_OCCUPIED, /* somebody is detected */
	POD_GRACE,    /* detection lost, but they may just be sitting still */
	POD_PURGE,    /* empty: change the air for the next person */
};

#define POD_ENTER_MS         500u /* presence must last this long to count */
#define POD_GRACE_MS       30000u
#define POD_PURGE_MAX_MS  300000u
#define POD_CO2_GOOD_PPM     700u /* a purge stops below this */
#define POD_CO2_LOW_PPM      800u /* the fan starts to speed up here... */
#define POD_CO2_HIGH_PPM    1200u /* ...and reaches its maximum here */
#define POD_FAN_MIN          300  /* thousandths of full speed */
#define POD_FAN_MAX         1000
#define POD_FAN_PURGE        800
#define POD_FAN_NO_SENSOR    600  /* air quality unknown: ventilate anyway */
#define POD_LIGHT_DEFAULT     70  /* percent */

struct pod_input {
	bool presence;
	bool co2_valid;
	uint16_t co2_ppm;
};

struct pod {
	enum pod_state state;
	uint32_t in_state_ms;  /* time spent in this state */
	uint32_t presence_ms;  /* how long presence has been seen without a gap */
	int32_t fan;           /* thousandths, limited to 100 per second of change */
	uint8_t light_setpoint; /* percent, chosen by the user */
	uint8_t light;          /* percent, applied now */
};

void pod_init(struct pod *p);

/* Advance by dt_ms. Call it at a steady pace, 10 ms to 1000 ms (the firmware uses 100). */
void pod_step(struct pod *p, const struct pod_input *in, uint32_t dt_ms);

void pod_set_light(struct pod *p, uint8_t percent);

static inline bool pod_is_occupied(const struct pod *p)
{
	return p->state == POD_OCCUPIED || p->state == POD_GRACE;
}

static inline uint8_t pod_fan_percent(const struct pod *p)
{
	return (uint8_t)((p->fan + 5) / 10);
}

#endif
