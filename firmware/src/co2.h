/* Where a real CO2 sensor would plug in. */
#ifndef CO2_H
#define CO2_H

#include <stdbool.h>
#include <stdint.h>

/* False if there is no value to trust; *ppm is then left alone. Must not block. */
bool co2_read(uint16_t *ppm);

#endif
