"""Isolate quantization, Euler bias and a synthetic missed contact."""
from fractions import Fraction

from .model import RATES, distance, flight


def probe(rate):
    # One second at 60 mph should cover exactly 440 W in the unrounded map.
    delta = Fraction(60 * 256 * 1408, 768 * rate)
    truncated = int(delta) * rate
    residual = location = 0
    for _ in range(rate):
        whole, residual = divmod(delta + residual, 1)
        location += whole

    # Compare conventional semi-implicit Euler and integer kicks with
    # the 20 Hz map. Keep position exact to measure only the velocity bias.
    y = naive = rounded = 0
    fall = v = q = -420
    h = Fraction(20, rate)
    for _ in range(rate):
        y, fall = flight(y, fall, 21, rate)
        v += 21 * h
        naive -= h * v
        q += int(21 * h)
        rounded -= h * q

    # Thin synthetic slab [10,14] W along travel. Sampling origin is zero.
    # This is an endpoint counterexample, not the game's boxcheck routine.
    step = distance(60 * 256, rate)
    hit = any(640 <= step * i <= 896 for i in range(1, rate + 1))
    return dict(lost_P=location-truncated, naive_P=naive-y,
                integer_kick_P=rounded-y, sample_hit=hit)


if __name__ == '__main__':
    for frequency in RATES:
        print(frequency, probe(frequency))
