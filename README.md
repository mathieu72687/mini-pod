# mini-pod

The electronics of a small soundproof office booth, in simulation. A controller switches the light on when somebody sits
down, turns the fan up as the CO2 rises, and sends what it sees to the office network.

<picture>
  <source media="(prefers-reduced-motion: reduce) and (prefers-color-scheme: dark)" srcset="docs/img/device-dark-still.webp">
  <source media="(prefers-reduced-motion: reduce)" srcset="docs/img/device-light-still.webp">
  <source type="image/avif" media="(prefers-color-scheme: dark)" srcset="docs/img/device-dark.avif">
  <source media="(prefers-color-scheme: dark)" srcset="docs/img/device-dark.webp">
  <source type="image/avif" srcset="docs/img/device-light.avif">
  <img src="docs/img/device-light.webp" width="100%" alt="3D animation of an office booth, cut open. A person sits on a stool under the light, a CO2 display on the wall climbs to 984 ppm and the fan speeds up. They leave: the booth waits 30 seconds, switches the light off and runs the fan at 80 % until the display is below 700 ppm. Then somebody else comes in. On top of the booth, a controller board sends 8-byte frames down a CAN cable to a gateway, a small Linux box on a table. The gateway passes them on over MQTT to a laptop, which shows the state, the CO2, the fan and the light.">
</picture>

<sub>I haven't built this booth or used a real board: everything runs in simulation. The numbers come from the project's own
control code, twelve minutes squeezed into twelve seconds. The purple dots stand for the CO2.</sub>

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/img/stack-dark.svg">
  <img src="docs/img/stack-light.svg" width="100%" alt="Main tools: C, Zephyr RTOS, CAN bus, Linux, MQTT, Python, WebAssembly">
</picture>

## A visit

Somebody comes in and sits down, and the light comes on. The fan stays at 30 % as long as the air is below 800 ppm of CO2.
Above that it speeds up, and it reaches full speed at 1200 ppm. With one person it settles near 984 ppm, with the fan at 62 %.

When the person leaves, nothing changes for 30 seconds, because a motion detector can also lose somebody who is just
sitting still. After that the light goes off and the fan runs at 80 % to clean the air for the next person. It stops below
700 ppm, or after five minutes.

## From the booth to the network

The controller is written in C on Zephyr, a small real-time system. Every second, and each time the state changes, it sends
8 bytes on a CAN bus, the two-wire cable used in cars. Four minutes into the visit, they are:

```
01 03 3a 46 be 03 05 22      occupied, fan 58 %, light 70 %, 958 ppm
```

The last two bytes are a counter and a checksum. The gateway is a Linux program, also in C. It
checks each frame and publishes it as JSON over MQTT, and it can send a light command the other way. If the booth is silent
for 3 seconds, it is reported offline. The full format is in [`docs/protocol.md`](docs/protocol.md).

A small Python tool updates the gateway. It only accepts signed versions, and puts the old one back if the new one doesn't work.

## Is this fan control any good?

I compared it with a fan that always runs at 75 % when somebody is inside, over an invented day. Both use the same energy:

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/img/day-dark.svg">
  <img src="docs/img/day-light.svg" width="100%" alt="CO2 over a simulated day. The controller peaks at 1149 ppm for 28.8 Wh, a fan fixed at 75 % with presence at 1244 ppm for 28.7 Wh. With one person the controller stays near 985 ppm and the fixed fan near 920.">
</picture>

The peak is 95 ppm lower, because the fan speeds up when there are two people. The average is about the same. With a CO2 sensor
four times slower, the simple fan wins.

## Try it

[`core/pod.c`](core/pod.c) takes all the decisions. The firmware, the Python simulator and a small web page all compile that
same file. To print the visit in the picture, you need Python 3 and a C compiler:

```sh
python3 simulator/visit.py
```

For the web page, where you can let people in and break the sensor, Python is enough:

```sh
cd simulator
python3 -m http.server     # then open http://localhost:8000/web/
```

The tests are explained in [`firmware/`](firmware), [`gateway/`](gateway) and [`simulator/`](simulator), and GitHub runs
them at each change ([results](../../actions)).

## Where it stands

The firmware runs on an emulated processor (QEMU). It compiles for a Nucleo-G474RE board but has never run on one, and
there is no driver for a CO2 sensor yet. I tested the gateway in a Linux virtual machine with a virtual CAN bus. The size of
the booth and the strength of the fan are assumptions, and I couldn't compare the air model with a real booth.

Some things I would change:

- If the CO2 sensor fails, the fan stays at 60 %. That's too little for two people: they reach 1393 ppm.
- Sensor noise isn't filtered, so the fan speed moves by a few percent all the time.
- In an office already above 700 ppm, cleaning the air always takes the full five minutes.
- While the booth is empty it reports the light as 0, so you can't tell if a light command arrived.

MIT licence.
