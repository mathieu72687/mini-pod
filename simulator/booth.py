"""The air in the booth, and the real control logic (core/pod.c) reacting to it.

Units: litres, seconds, ppm. README.md gives the source of each constant.
"""
import ctypes
import json
import random
import subprocess
import tempfile
from pathlib import Path

VOLUME = 2100.0                        # L, assumption: 1.0 x 1.0 x 2.1 m of air
MAX_FLOW = 20.0                        # L/s, assumption: 10 L/s for each of two people
LEAK = 1.0                             # L/s, assumption: gaps around the door
ROOM_CO2 = 600.0                       # ppm, assumption: the fan blows in air from the office
PERSON_CO2 = 0.0048 * 293.15 / 273.15  # L/s, measured at 0 °C in the source, here at 20 °C

DT = 0.1             # s, the firmware's pace
SENSOR_LAG = 30.0    # s, time constant
SENSOR_PERIOD = 5.0  # s between two readings, assumption
SENSOR_NOISE = 10.0  # ppm, standard deviation of one reading, assumption

POD_C = Path(__file__).parents[1] / "core" / "pod.c"


def air_step(co2, people, flow, dt=DT):
    """Mass balance: what people breathe out, plus the room air that replaces booth air."""
    return co2 + dt / VOLUME * (people * PERSON_CO2 * 1e6 + flow * (ROOM_CO2 - co2))


class PodInput(ctypes.Structure):  # struct pod_input
    _fields_ = [("presence", ctypes.c_bool), ("co2_valid", ctypes.c_bool), ("co2_ppm", ctypes.c_uint16)]


class Pod(ctypes.Structure):  # struct pod
    _fields_ = [
        ("state", ctypes.c_int),
        ("in_state_ms", ctypes.c_uint32),
        ("presence_ms", ctypes.c_uint32),
        ("fan", ctypes.c_int32),
        ("light_setpoint", ctypes.c_uint8),
        ("light", ctypes.c_uint8),
    ]


def load_core():
    """Compile core/pod.c and open it. Done at each start, so it can never be out of date."""
    with tempfile.TemporaryDirectory() as folder:  # once open, the file is no longer needed
        library = f"{folder}/libpod.so"
        subprocess.run(["cc", "-std=c11", "-O2", "-Wall", "-Werror", "-shared", "-fPIC",
                        "-o", library, POD_C], check=True)
        core = ctypes.CDLL(library)
    core.pod_init.argtypes = [ctypes.POINTER(Pod)]
    core.pod_init.restype = None
    core.pod_step.argtypes = [ctypes.POINTER(Pod), ctypes.POINTER(PodInput), ctypes.c_uint32]
    core.pod_step.restype = None
    return core


CORE = load_core()


# A strategy is called at every step with what the pod knows, and returns the fan speed, 0 to 1.

def always_full(presence, co2_valid, co2_ppm):
    return 1.0


def presence_only(speed):
    return lambda presence, co2_valid, co2_ppm: speed if presence else 0.0


class CoreStrategy:
    def __init__(self):
        self.pod = Pod()
        CORE.pod_init(self.pod)

    def __call__(self, presence, co2_valid, co2_ppm):
        CORE.pod_step(self.pod, PodInput(presence, co2_valid, co2_ppm), round(DT * 1000))
        return self.pod.fan / 1000


def at(hour, minute=0):
    return (hour * 60 + minute) * 60


# An invented busy day: (start, end, people), in seconds since midnight.
OPEN, CLOSE = at(8), at(18)
DAY = [
    (at(8, 30), at(9), 1), (at(9, 5), at(10), 2), (at(10, 15), at(10, 25), 1),
    (at(10, 30), at(11, 30), 1), (at(11, 32), at(12), 1), (at(13), at(14), 2),
    (at(14, 10), at(14, 30), 1), (at(15), at(16, 30), 1), (at(16, 35), at(17), 2),
    (at(17, 15), at(17, 45), 1),
]
SENSOR_FAILURE = (at(13, 20), at(14, 20))


def simulate(strategy, failure=None, noise=SENSOR_NOISE, seed=1):
    """Run the day. Returns one (people, co2, fan) for each step; co2 is the true value."""
    rng = random.Random(seed)
    co2 = lagged = ROOM_CO2
    reading = 0
    trace = []
    for i in range(round((CLOSE - OPEN) / DT)):
        now = OPEN + i * DT
        people = next((n for start, end, n in DAY if start <= now < end), 0)
        sensor_ok = not (failure and failure[0] <= now < failure[1])

        lagged += (co2 - lagged) * DT / SENSOR_LAG
        if i % round(SENSOR_PERIOD / DT) == 0:
            reading = int(lagged + rng.gauss(0, noise) + 0.5)

        fan = strategy(people > 0, sensor_ok, reading if sensor_ok else 0)
        co2 = air_step(co2, people, LEAK + MAX_FLOW * fan)
        trace.append((people, co2, fan))
    return trace


if __name__ == "__main__":
    # The reference curve for web/test.mjs: the core, no noise, one point per second.
    every = round(1 / DT)
    print(json.dumps({
        "open": OPEN, "day": DAY, "failure": SENSOR_FAILURE,
        "trace": simulate(CoreStrategy(), SENSOR_FAILURE, noise=0)[every - 1::every],
    }))
