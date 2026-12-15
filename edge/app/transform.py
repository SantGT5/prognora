"""Stand-in for our transformation code: turns a window of raw sensor samples
into the model's input features. The real code is ours and not part of this task.
"""

import math


def features(window: list[dict]) -> list[float]:
    n = len(window)

    def col(name):
        return [s[name] for s in window]

    def rms(xs):
        return math.sqrt(sum(x * x for x in xs) / len(xs))

    def mean(xs):
        return sum(xs) / len(xs)

    def std(xs):
        m = mean(xs)
        return math.sqrt(sum((x - m) ** 2 for x in xs) / len(xs))

    az = col("accel_z")
    az_mean = mean(az)
    return [
        rms(col("accel_x")),
        rms(col("accel_y")),
        rms([z - az_mean for z in az]),
        max(abs(x) for x in col("accel_x")),
        mean(col("strain_1")),
        mean(col("strain_2")),
        std(col("strain_2")),
        mean(col("temp_c")),
    ] if n else []
