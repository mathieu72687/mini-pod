<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/img/hero-dark.svg">
  <img src="docs/img/hero-light.svg" width="100%" alt="mini-pod, a simulated office booth, drawn in section. Somebody sits down: the light comes on, the CO2 climbs and the fan speeds up. They leave: after 30 seconds of waiting, a purge changes the air. Each state travels from the firmware over CAN to the gateway, then to MQTT.">
</picture>

# mini-pod

A small model of a connected office booth: Zephyr firmware, a CAN to MQTT gateway with signed updates, and a simulator of
the air inside. Somebody sits down, the light comes on, the fan follows the CO2. They leave, the booth waits 30 seconds,
then changes the air for the next person.

**Everything here is simulated.** No real booth, sensor or board has been used yet. The picture is computed too:
`core/pod.c` ran an 8-minute visit in the simulator, and the frames are the ones the protocol gives for it.

## What is proven

| Part and stack | Proven, and not |
|---|---|
| **[`core/`](core)**<br>C11, integers only | the control logic, run by the tests of the firmware and of the simulator |
| **[`firmware/`](firmware)**<br>C, Zephyr 4.5, CAN, PWM, watchdog | 15 tests on an emulated Cortex-M3 (QEMU)<br>**Not yet:** it compiles for a Nucleo-G474RE but has never run on a board |
| **[`gateway/`](gateway)**<br>C, SocketCAN, MQTT, systemd; Python and Ed25519 for updates | 15 unit tests, and 9 end-to-end tests in an Ubuntu VM on a virtual CAN bus<br>**Not yet:** a real CAN bus or a real pod |
| **[`simulator/`](simulator)**<br>Python, WebAssembly | 6 tests in Python, 3 in Node; both languages give the same curve<br>**Not yet:** the air model was not compared with a real booth |

The end-to-end tests stop the broker, kill the gateway, cut the CAN interface, send a wrong CRC, install a broken update
(rolled back) and a tampered one (refused). GitHub runs the tests of a part each time it changes ([results](../../actions)).

## How it fits together

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/img/architecture-dark.svg">
  <img src="docs/img/architecture-light.svg" width="100%" alt="The file core/pod.c is compiled into the Zephyr firmware and into the simulator. The firmware sends the CAN frame 0x101, bytes 01 03 2a 46 e8 03 07 47, to the Linux gateway, which publishes it as JSON over MQTT. A light command comes back as frame 0x201.">
</picture>

One C file decides, and it is never rewritten: the firmware, the Python simulator and the browser demo all compile the same
`core/pod.c`. The parts agree on one page, [`docs/protocol.md`](docs/protocol.md), and the frame in the picture is its test
reference.

## Does the logic work well?

Partly. In the simulated day it keeps the CO2 peak 95 ppm lower than a fixed fan that uses the same energy, with the same
average: it speeds up for two people, and lets the CO2 go a little higher for one.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/img/day-dark.svg">
  <img src="docs/img/day-light.svg" width="100%" alt="CO2 over a simulated day. The core peaks at 1149 ppm for 28.8 Wh, a fan fixed at 75 % with presence at 1244 ppm for 28.7 Wh. With one person the core stays near 985 ppm and the fixed fan near 920.">
</picture>

With a slow sensor it loses that advantage. When the sensor fails, it falls back to a 60 % fan, which is too low for two people:

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/img/sensor-failure-dark.svg">
  <img src="docs/img/sensor-failure-light.svg" width="100%" alt="The CO2 sensor fails from 13:20 to 14:20 with two people inside. The fan drops from about 90 % to 60 % and the CO2 rises to 1393 ppm, instead of 1149 ppm at most with a working sensor.">
</picture>

Both charts come from `uv run python compare.py` in `simulator/`. The model, its assumptions and the full table are in
[`simulator/README.md`](simulator/README.md).

## Known weak points

- `POD_FAN_NO_SENSOR` (60 %) lets two people reach 1393 ppm in the simulation. 80 % would keep them near 1200.
- Nothing filters the CO2 reading, so sensor noise makes the fan move by several percent.
- If the office air is already above 700 ppm, a purge always lasts its full five minutes.
- The firmware reports the light as it is, not as it was asked, so a command can't be confirmed while the booth is empty.

## Run it

The quickest look is the browser demo, where one second is one minute in the booth. It needs only Python:

```sh
cd simulator
python3 -m http.server
```

Then open `http://localhost:8000/web/`.

The tests, each from the folder of its part (its README says what to install):

```sh
uv run pytest                                            # simulator
west twister -T tests -p qemu_cortex_m3 -O build/tests   # firmware
make test                                                # gateway
```

`make e2e` in `gateway/` changes the system: use a throwaway Linux VM.

`python3 docs/img/draw.py` draws the two animated pictures again.

MIT licence.
