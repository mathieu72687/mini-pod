# Firmware

The pod's controller: a [Zephyr RTOS](https://zephyrproject.org) 4.5.1 application in C around `core/pod.c`.
Every 100 ms, one loop reads the sensors, applies the light commands received on CAN, runs `pod_step()`,
drives the fan and the light, sends the status frame when it is due, and feeds the watchdog.

| File | Role |
|---|---|
| `src/main.c` | start-up and the control loop |
| `src/frames.c` | the two CAN messages of `docs/protocol.md`, to and from bytes |
| `src/co2.h` | where a CO2 sensor plugs in: one function |
| `src/co2_none.c` | real board: no sensor chosen yet, so "no value" (the core then sets the fan to 60 % when occupied) |
| `src/sim.c` | QEMU only: a simulated person, CO2 level and gateway |
| `boards/` | the wiring of each board (devicetree overlays) |
| `tests/` | ztest suites for the core and the frames |

There is one application thread on the real board (the loop), and a second one in QEMU for the simulation.
The loop is the only user of the pod's state, so there is no lock.

## Install

```
./setup.sh
. ~/.cache/mini-pod/firmware/env.sh
```

This puts Zephyr, the Arm compiler and QEMU in `~/.cache/mini-pod/firmware` (about 3.5 GB). It needs git and
Python 3.12 or later.

## Test

```
west twister -T tests -p qemu_cortex_m3 -O build/tests --inline-logs
```

The tests run on an emulated Cortex-M3: `15 of 15 executed test cases passed (100.00%)`. They also run on GitHub
at each change, with both builds.

## Run in QEMU

```
west build -b qemu_cortex_m3 -d build/qemu
west build -d build/qemu -t run        # Ctrl-A then X to leave
```

Everything around the firmware is simulated: Zephyr's CAN loopback driver gives the messages back to the
program itself, presence is an emulated GPIO, and CO2 is a number that goes up and down faster than in real life.
QEMU skips the idle time, so the scenario goes by in a moment. Extract (`...` marks lines left out):

```
[00:00:02.010,000] <inf> sim: somebody comes in
[00:00:02.510,000] <inf> sim: bus: 01 03 01 46 ea 01 02 7b
...
[00:00:06.110,000] <inf> pod: command: light 40 %
[00:00:06.110,000] <wrn> pod: bad command ignored, 1 so far
[00:00:06.510,000] <inf> sim: bus: 01 03 1f 28 2a 03 06 31
...
[00:00:12.030,000] <inf> sim: they leave
[00:00:12.110,000] <inf> sim: bus: 02 03 57 28 e1 04 0c ba
...
[00:00:42.110,000] <inf> sim: bus: 03 02 39 00 b5 03 2a da
```

The first byte is the state: occupied, then grace, then purge 30 s after the last detection.

**Watchdog.** It is fed in one place, at the end of the loop. To see it work, add
`if (k_uptime_get() > 5000) { k_sleep(K_FOREVER); }` before `pod_step()`: in QEMU the board restarts about 3 s
after the loop stops, again and again. This chip's watchdog resets at the second timeout, not the first.

## Build for a real board

```
west build -b nucleo_g474re -d build/nucleo
```

The NUCLEO-G474RE is a common board with a CAN controller, two free PWM timers and a watchdog, all supported by
Zephyr. Its CAN pins (PA11, PA12) need an external transceiver. Presence is on D2, the fan PWM on D5 (25 kHz) and
the light PWM on D13 (1 kHz, also the green LED).

| Build | Flash | RAM |
|---|---|---|
| `qemu_cortex_m3` | 28,348 B | 9,696 B |
| `nucleo_g474re` | 42,044 B | 7,360 B |

## Not tested

- The Nucleo version compiles; it has never run on a board. PWM, real CAN (bit timing, errors, unplugged cable),
  the STM32 watchdog and the wiring are therefore not tested.
- There is no CO2 driver, and QEMU has no PWM: there, the fan and light values are only visible in the status frame.
- Gaps in the command counter are not detected.
