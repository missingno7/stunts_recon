"""Synthetic section tests, not a simulator. Units follow game/carsim.c.
Run as python -m tools.native_ready.timestep.model [--csv PATH].
"""
import argparse
import csv
from dataclasses import dataclass
from fractions import Fraction
from math import sqrt

RATES = (10, 20, 40, 60, 120, 240)
STEER = {
    10: (16, 14, 12, 10, 8, 8, 6, 6, 4, 4, 4, 2, 2, 1, 1, 1),
    20: (8, 7, 6, 5, 4, 4, 3, 3, 2, 2, 2, 1, 1, 1, 1, 1),
}
# Synthetic SIMD. Automatic, loaded rear axle, level road. No stall/overspeed,
# wheel slip, opponent or traction discontinuity in this engine experiment.
RATIOS = (0, 24576, 16384, 12288)
KNOB = ((0, 0), (-12, -14), (-12, 14), (12, -14))
IDLE, DOWN, UP, MAX = 900, 1600, 4400, 7600
MASS, BRAKE, AERO, TORQUE = 30, 320, 24, 60


def torque(index):
    return max(28, 72 - index)


def drag(index):
    return AERO * index * index >> 9


def approach(x, goal, step):
    return max(x - step, min(x + step, goal))


@dataclass
class Engine:
    speed: int = 0
    rpm: int = IDLE
    gear: int = 1
    ratio: int = RATIOS[1]
    x: int = KNOB[1][0]
    y: int = KNOB[1][1]
    shifting: int = 0
    hold: int = 0
    limiter: int = 0

    def control(self, rate):
        self.limiter = max(0, self.limiter - 1)
        if not self.shifting:
            change = int(self.rpm > UP and self.gear < 3) - int(self.rpm < DOWN and self.gear > 1)
            if change:
                self.gear += change
                self.shifting = 1
                self.hold = rate + rate // 2
        if not self.shifting:
            self.hold = max(0, self.hold - 1)
            return
        x, y = KNOB[self.gear]
        step = 120 // rate
        if (self.x, self.y) == (x, y):
            self.shifting = 0
            self.ratio = RATIOS[self.gear]
        elif self.x == x:
            self.y = approach(self.y, y, step)
        elif self.y == 0:
            self.x = approach(self.x, x, step)
        else:
            self.y = approach(self.y, 0, step)

    def advance(self, rate, braking, phase=0):
        """High rates retain control and limiter decisions at 20 Hz."""
        n = max(rate // 20, 1)
        if not phase:
            self.control(min(rate, 20))
        delta = -drag(int(self.speed) >> 10)
        before = self.rpm
        if braking:
            self.limiter = 0
            delta -= BRAKE
        elif self.shifting:
            self.limiter = 0
            self.rpm -= Fraction(800, rate)
        else:
            t = TORQUE if self.gear == 1 and self.rpm < 2600 else torque(int(self.rpm) >> 7)
            if self.limiter and self.rpm < 5000:
                t = (TORQUE + t) >> 1
            delta += ((self.ratio >> 8) * t) >> 4
            # This fixture has positive powered delta, so // agrees with IDIV.
            assert delta >= 0
            delta = (delta * 25 // MASS) >> 1
            if delta > 296 and not phase:
                self.limiter = 5
        self.speed = max(0, self.speed + Fraction(20 * delta, rate))
        self.rpm = max(IDLE, self.rpm if self.shifting else (int(self.speed) * self.ratio >> 16))
        assert self.rpm < MAX and abs(before - self.rpm) <= 2000 and self.speed < 245 * 256
        if rate <= 20:
            self.speed, self.rpm = int(self.speed), int(self.rpm)


def steering(angle, speed, key, rate):
    """dosteering, candidate reevaluates snap and reversal every substep."""
    step = STEER[min(rate, 20)][int(speed) >> 12]
    r = (0, step, -step, 0)[key]
    scale = Fraction(20, rate) if rate > 20 else 1
    if not r:
        if speed:
            angle = approach(angle, 0, 2 * step * scale)
        return 0 if abs(angle) < 8 else angle
    if (r > 0 and angle < -1) or (r < 0 and angle > 1):
        r *= 4
    cap = 160 if rate == 10 else 80
    return max(-240, min(240, angle + scale * max(-cap, min(cap, r))))


def shock(offset, target, height, rate):
    """doshock on bounded heights. High-rate return is diagnostic only."""
    s = Fraction(20, rate) if rate > 20 else 1
    old = offset
    target = approach(target, 0, 4 * s)
    if height < 0 and offset > -height:
        height = 0
    if height == 0:
        offset = approach(offset, target, 128 * s)
        correction = max(0, old - offset)
    elif height > 0:
        offset = min(384, offset + min(192, height) * s)
        correction = 0
    else:
        step = height if height + offset > -288 else (3 * height >> 2)
        offset = max(-384, offset + step * s)
        correction = old - offset + height * s
    return offset, target, old + correction


def flight(y, fall, gravity, rate):
    """Positive down fall in Q6 per reference step, constant free flight."""
    if rate <= 20:
        for _ in range(20 // rate):
            fall += gravity
            y -= fall
        return y, fall
    h = Fraction(20, rate)
    return y - h * fall - gravity * h * (h + 1) / 2, fall + h * gravity


def distance(speed, rate):
    raw = speed * 1408
    return raw // (768 * rate) if rate <= 20 else Fraction(raw, 768 * rate)


def surface(speed, rate, wheels=4):
    d = (255, 256, 192, 128, 64)[wheels]
    if not wheels:
        return speed
    if rate <= 20:
        return speed - speed // d
    return speed * (1 - 1 / d) ** (20 / rate)


def stimulus(i, rate):
    # All boundaries align at all six rates.
    k = i * 10 // rate
    key = (1, 2, 0, 1, 0)[(k // 4) % 5]
    height = (90, 0, -117, -60, 0)[(k // 3) % 5]
    return k >= 60, key, height


def trajectory(rate):
    engine = Engine()
    angle = pos = offset = 0
    target = 32
    # Independent shock, surface, flight and longitudinal experiments.
    y, fall = 0, -420
    speed4 = 120 * 256
    for i in range(8 * rate):
        brake, key, height = stimulus(i, rate)
        engine.advance(rate, brake, i % max(1, rate // 20))
        pos += distance(engine.speed, rate)
        angle = steering(angle, engine.speed, key, rate)
        offset, target, _ = shock(offset, target, height, rate)
        speed4 = surface(speed4, rate)
        if i < 2 * rate:
            y, fall = flight(y, fall, 21, rate)
        yield dict(hz=rate, t=(i + 1) / rate, mph=engine.speed / 256,
                   rpm=engine.rpm, gear=engine.gear, ratio=engine.ratio,
                   angle=angle, distance=pos / 64, jump=y / 64 if i < 2 * rate else None,
                   shock=offset, surface=speed4 / 256)


def compare(rate, rows, ref):
    """Common endpoints only. No interpolation across events."""
    common = min(rate, 20)
    a = rows[rate // common - 1::rate // common]
    b = ref[20 // common - 1::20 // common]
    for key in ('mph', 'rpm', 'angle', 'distance', 'jump', 'shock', 'surface'):
        errors = [float(x[key] - y[key]) for x, y in zip(a, b, strict=True) if x[key] is not None]
        yield f"{key} {sqrt(sum(e*e for e in errors)/len(errors)):.5f}/{max(map(abs, errors)):.5f}"
    for key in ('gear', 'ratio'):
        yield f"{key} {[y['t'] for x, y in zip(rows, rows[1:]) if x[key] != y[key]]}"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--csv')
    args = parser.parse_args()
    traces = {rate: list(trajectory(rate)) for rate in RATES}
    print('Hz, RMS/peak absolute errors vs 20 Hz, first changed endpoint times in seconds')
    for rate, rows in traces.items():
        print(rate, *compare(rate, rows, traces[20]))
    if args.csv:
        with open(args.csv, 'w', newline='') as stream:
            out = csv.DictWriter(stream, fieldnames=traces[20][0])
            out.writeheader()
            for rows in traces.values():
                for row in rows:
                    out.writerow({k: float(v) if isinstance(v, Fraction) else v for k, v in row.items()})


if __name__ == '__main__':
    main()
