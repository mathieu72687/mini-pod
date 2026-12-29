import math

import pytest

from booth import (DT, LEAK, MAX_FLOW, PERSON_CO2, ROOM_CO2, SENSOR_FAILURE, OPEN, VOLUME,
                   CoreStrategy, air_step, simulate)


def run_air(co2, people, flow, seconds):
    for _ in range(round(seconds / DT)):
        co2 = air_step(co2, people, flow)
    return co2


def test_closed_booth_keeps_all_the_co2():
    co2 = run_air(ROOM_CO2, people=1, flow=0, seconds=600)
    litres_gained = (co2 - ROOM_CO2) * 1e-6 * VOLUME
    assert litres_gained == pytest.approx(PERSON_CO2 * 600)


def test_mass_is_conserved_over_the_day():
    breathed = blown_out = 0.0
    before = ROOM_CO2
    for people, co2, fan in simulate(CoreStrategy()):
        breathed += people * PERSON_CO2 * DT
        blown_out += (LEAK + MAX_FLOW * fan) * (before - ROOM_CO2) * 1e-6 * DT
        before = co2
    stored = (before - ROOM_CO2) * 1e-6 * VOLUME
    assert breathed == pytest.approx(blown_out + stored)


def test_steady_state():
    flow = 10.0
    expected = ROOM_CO2 + PERSON_CO2 / flow * 1e6
    assert run_air(ROOM_CO2, 1, flow, seconds=3600) == pytest.approx(expected, abs=0.1)


def test_time_constant():
    flow = 10.0
    # With nobody inside, the excess must be divided by e after V / Q seconds.
    co2 = run_air(ROOM_CO2 + 1000, 0, flow, seconds=VOLUME / flow)
    assert co2 - ROOM_CO2 == pytest.approx(1000 / math.e, rel=1e-3)


def test_same_seed_same_day():
    first = simulate(CoreStrategy(), seed=1)
    assert first == simulate(CoreStrategy(), seed=1)
    assert first != simulate(CoreStrategy(), seed=2)


def test_core_falls_back_to_60_percent_without_sensor():
    trace = simulate(CoreStrategy(), failure=SENSOR_FAILURE)
    ten_minutes_later = SENSOR_FAILURE[0] - OPEN + 600
    assert trace[round(ten_minutes_later / DT)][2] == 0.6
