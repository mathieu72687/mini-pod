"""One visit to the booth, as the CAN bus would see it: the numbers of the picture in the main README.

    python3 simulator/visit.py          (Python 3 and a C compiler, nothing else)

Somebody stays 8 minutes, the booth is empty for 4, and so on. core/pod.c decides, booth.py computes the air
(sensor noise off), and each frame is sent when firmware/src/main.c would send it.
"""
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).parents[1] / "gateway"))

from booth import (DT, LEAK, MAX_FLOW, ROOM_CO2, SENSOR_LAG, SENSOR_PERIOD,  # noqa: E402
                   CoreStrategy, air_step)
from fake_pod import STATES, status_frame  # noqa: E402

STAY, EMPTY = 480, 240  # s


def visits(count=6):
    """Return the status frames of the last visit, as (seconds since they sat down, state changed, bytes).

    After a few visits every new one is the same: the picture can loop on it."""
    core = CoreStrategy()
    co2 = lagged = ROOM_CO2
    reading = counter = steps_since_status = 0
    frames = []
    period = round((STAY + EMPTY) / DT)
    for i in range(count * period):
        step = i % period
        inside = step * DT < STAY
        lagged += (co2 - lagged) * DT / SENSOR_LAG
        if i % round(SENSOR_PERIOD / DT) == 0:
            reading = int(lagged + 0.5)
        before = core.pod.state
        fan = core(inside, True, reading)
        co2 = air_step(co2, int(inside), LEAK + MAX_FLOW * fan)
        changed = core.pod.state != before
        steps_since_status += 1
        if changed or steps_since_status * DT >= 1:  # STATUS_MS
            steps_since_status = 0
            percent = (core.pod.fan + 5) // 10  # pod_fan_percent()
            frame = status_frame(STATES[core.pod.state], percent, core.pod.light, reading, counter % 256)
            counter += 1
            if i >= (count - 1) * period:
                frames.append((round(step * DT, 1), changed, frame))
    return frames


if __name__ == "__main__":
    print("time   state     CO2, ppm  fan, %  light, %  CAN frame 0x101")
    shown = -60
    for second, changed, frame in visits():
        if changed or second >= shown + 60:
            shown = second
            print(f"{int(second) // 60:2}:{int(second) % 60:02}  {STATES[frame[0]]:9} "
                  f"{int.from_bytes(frame[4:6], 'little'):8} {frame[2]:7} {frame[3]:9}  {frame.hex(' ')}")
