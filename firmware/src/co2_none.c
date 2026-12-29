/* No CO2 sensor has been chosen for the real board: the core then ventilates at a fixed speed. */
#include "co2.h"

bool co2_read(uint16_t *ppm)
{
	(void)ppm;
	return false;
}
