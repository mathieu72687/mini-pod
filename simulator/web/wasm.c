/* What JavaScript can call: one pod per WebAssembly instance, and only numbers in and out. */
#include "../../core/pod.h"

#define EXPORT __attribute__((visibility("default")))

static struct pod pod;

EXPORT void init(void) { pod_init(&pod); }

EXPORT void step(bool presence, bool co2_valid, uint32_t co2_ppm, uint32_t dt_ms)
{
	const struct pod_input in = {presence, co2_valid, (uint16_t)co2_ppm};

	pod_step(&pod, &in, dt_ms);
}

EXPORT void set_light(uint32_t percent) { pod_set_light(&pod, percent > 100 ? 100 : (uint8_t)percent); }
EXPORT uint32_t state(void) { return pod.state; }
EXPORT int32_t fan(void) { return pod.fan; }
EXPORT uint32_t light(void) { return pod.light; }
