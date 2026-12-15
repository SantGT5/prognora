"""Simulated sensors on a structure. Treat this file as given: it stands in for
the real data sources (accelerometers, fibre-optic strain gauges, a temperature
probe) that would arrive from a database, a wireless gateway or USB.

The signals follow the wall clock, so the structure keeps ageing while the edge
service is stopped, as a real structure would. One "life" lasts LIFE_SECONDS;
after that the structure is considered replaced and starts healthy again.
"""

import math
import os
import random
import time

LIFE_SECONDS = float(os.environ.get("SENSOR_LIFE_SECONDS", "3600"))
CHANNELS = ["accel_x", "accel_y", "accel_z", "strain_1", "strain_2", "temp_c"]


def damage_at(t: float) -> float:
    """Damage between 0 (new) and 1 (end of life) at wall-clock time t."""
    return (t % LIFE_SECONDS) / LIFE_SECONDS


def sample_at(t: float, rng: random.Random) -> dict:
    d = damage_at(t)
    freq = 12.0 * (1.0 - 0.25 * d)          # stiffness loss lowers the resonance
    amp = 0.2 + 1.6 * d ** 2                 # vibration grows with damage
    phase = 2 * math.pi * freq * t
    return {
        "ts": t,
        "accel_x": amp * math.sin(phase) + rng.gauss(0, 0.05),
        "accel_y": 0.6 * amp * math.sin(phase + 1.1) + rng.gauss(0, 0.05),
        "accel_z": 1.0 + 0.4 * amp * math.sin(2 * phase) + rng.gauss(0, 0.05),
        "strain_1": 120.0 + 80.0 * d + 5 * math.sin(phase / 7) + rng.gauss(0, 1.5),
        "strain_2": 118.0 + 95.0 * d ** 1.5 + 5 * math.sin(phase / 7) + rng.gauss(0, 1.5),
        "temp_c": 21.0 + 1.5 * math.sin(2 * math.pi * t / 600) + rng.gauss(0, 0.1),
    }


def stream(rate_hz: float):
    """Yield one sample dict every 1/rate_hz seconds, forever."""
    rng = random.Random()
    period = 1.0 / rate_hz
    next_t = time.time()
    while True:
        now = time.time()
        if now < next_t:
            time.sleep(next_t - now)
        yield sample_at(time.time(), rng)
        next_t += period
