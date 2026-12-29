#include "pod.h"

static void enter(struct pod *p, enum pod_state next)
{
	p->state = next;
	p->in_state_ms = 0;
}

static int32_t fan_target(const struct pod *p, const struct pod_input *in)
{
	switch (p->state) {
	case POD_FREE:
		return 0;
	case POD_PURGE:
		return POD_FAN_PURGE;
	default:
		break;
	}
	if (!in->co2_valid) {
		return POD_FAN_NO_SENSOR;
	}
	if (in->co2_ppm <= POD_CO2_LOW_PPM) {
		return POD_FAN_MIN;
	}
	if (in->co2_ppm >= POD_CO2_HIGH_PPM) {
		return POD_FAN_MAX;
	}
	return POD_FAN_MIN + (int32_t)(in->co2_ppm - POD_CO2_LOW_PPM) * (POD_FAN_MAX - POD_FAN_MIN) /
				     (int32_t)(POD_CO2_HIGH_PPM - POD_CO2_LOW_PPM);
}

void pod_init(struct pod *p)
{
	*p = (struct pod){.state = POD_FREE, .light_setpoint = POD_LIGHT_DEFAULT};
}

void pod_set_light(struct pod *p, uint8_t percent)
{
	p->light_setpoint = percent > 100 ? 100 : percent;
}

void pod_step(struct pod *p, const struct pod_input *in, uint32_t dt_ms)
{
	p->in_state_ms += dt_ms;
	p->presence_ms = in->presence ? p->presence_ms + dt_ms : 0;

	switch (p->state) {
	case POD_FREE:
		if (p->presence_ms >= POD_ENTER_MS) {
			enter(p, POD_OCCUPIED);
		}
		break;
	case POD_OCCUPIED:
		if (!in->presence) {
			enter(p, POD_GRACE);
		}
		break;
	case POD_GRACE:
		if (in->presence) {
			enter(p, POD_OCCUPIED);
		} else if (p->in_state_ms >= POD_GRACE_MS) {
			enter(p, POD_PURGE);
		}
		break;
	case POD_PURGE:
		if (p->presence_ms >= POD_ENTER_MS) {
			enter(p, POD_OCCUPIED);
		} else if ((in->co2_valid && in->co2_ppm < POD_CO2_GOOD_PPM) ||
			   p->in_state_ms >= POD_PURGE_MAX_MS) {
			enter(p, POD_FREE);
		}
		break;
	}

	/* The fan changes slowly, so that nobody hears it jump. */
	int32_t target = fan_target(p, in);
	int32_t step = (int32_t)(dt_ms / 10u);

	if (p->fan < target) {
		p->fan = p->fan + step > target ? target : p->fan + step;
	} else {
		p->fan = p->fan - step < target ? target : p->fan - step;
	}
	p->light = pod_is_occupied(p) ? p->light_setpoint : 0;
}
