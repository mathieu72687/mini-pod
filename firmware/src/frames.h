/* The two CAN messages of docs/protocol.md, to and from bytes. */
#ifndef FRAMES_H
#define FRAMES_H

#include <stddef.h>

#include "pod.h"

#define FRAME_STATUS_ID  0x101
#define FRAME_COMMAND_ID 0x201
#define FRAME_LEN        8

void status_encode(uint8_t out[FRAME_LEN], const struct pod *p, const struct pod_input *in,
		   uint8_t counter);

/* False, and *light untouched, if the message must be ignored. */
bool command_decode(const uint8_t *data, size_t len, uint8_t *light);

#endif
