# CAN messages between the pod and the gateway

500 kbit/s, 11-bit identifiers, 8 data bytes, little-endian numbers.

| Identifier | Direction | When |
|---|---|---|
| `0x101` status | pod to gateway | every second, and at once when the state changes |
| `0x201` command | gateway to pod | when a user changes the light |

**Status `0x101`**

| Byte | Content |
|---|---|
| 0 | state: 0 free, 1 occupied, 2 grace, 3 purge |
| 1 | bit 0: occupied; bit 1: the CO2 value is valid |
| 2 | fan, percent |
| 3 | light, percent |
| 4-5 | CO2, ppm |
| 6 | counter, +1 for each message, back to 0 after 255 |
| 7 | CRC-8 of bytes 0 to 6 (polynomial 0x07, start 0) |

**Command `0x201`**: byte 0 is the light in percent (0 to 100), bytes 1 to 5 are zero, byte 6 is a counter,
byte 7 the same CRC-8.

A message with a wrong length, a wrong CRC or a value out of range is ignored and counted. A gap in the
counter means lost messages. After 3 seconds without a valid status, the gateway reports the pod offline.

Reference for tests: status `01 03 2a 46 e8 03 07` (occupied, fan 42 %, light 70 %, 1000 ppm, counter 7) has CRC `47`.
