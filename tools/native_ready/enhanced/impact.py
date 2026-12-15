"""Straight-line, parked-car limit of a swept contact solver. No steering."""

from fractions import Fraction

from tools.native_ready.physics.contact import collision
from .fixtures import BOX, ORIGIN, RATES, SECONDS, SEED, WHEELS

POLICIES = ('batch', 'first', 'endpoint')


def draw(seed):
    # game/rpmrand.ASM:_myrandom, cumulative byte sums then increment.
    for i in range(4, -1, -1):
        seed[i] = (seed[i] + seed[i+1]) & 255
    for i in range(5, -1, -1):
        seed[i] = (seed[i]+1) & 255
        if seed[i]:
            break
    return seed[0]


def barriers(case):
    """Return center Z at first admissible touch, P. Both normals are -Z."""
    x = case.position[0]
    for i, (dx, dz) in enumerate(WHEELS):
        if abs(x + dx*64) <= 150*64:
            yield (-150-dz)*64, 'wall', i, 161
    if abs(case.parked[0]-x) <= 2*BOX[0]*64:
        yield case.parked[2]-2*BOX[2]*64, 'pair', -1, 1


def hits(planes, start, end):
    """Rational TOI, then wall before pair and ordered participant IDs."""
    if end <= start:
        return []
    return sorted(((Fraction(z-start, end-start), kind, i, obj)
                   for z, kind, i, obj in planes if start <= z <= end),
                  key=lambda h: (h[0], h[1] != 'wall', h[2], h[3]))


def ground(x, y, z):
    # The fixture stays on the same flat grass parity patch (getpinfo).
    result = []
    for dx, dz in WHEELS:
        a, b = ORIGIN + x//64 + dx, ORIGIN + z//64 + dz
        height = ((a ^ b) >> 8) & 1
        result.append((y-384)//64-height)
    if any(result):
        raise ValueError('outside the supported flat, zero-offset contact patch')
    return result


def run(case, hz, policy, seconds=SECONDS, *, reverse=False):
    if hz not in RATES or policy not in POLICIES or not case.parked:
        raise ValueError('unsupported impact experiment')
    planes = list(barriers(case))
    if reverse:
        planes.reverse()
    n = hz//20
    x, y, z = case.position
    speed = case.speed
    seed = list(SEED)
    free = 24
    crashed = [0, 0]
    active = []
    for step in range(seconds*hz):
        if step % n == 0 and case.stop(step//n):
            speed = 0
        proposed = z + Fraction(speed*1408, 768*hz)
        events, draws, iterations, at = [], 0, 0, None
        audio = 1
        # Completely inelastic normal constraint. No acceleration or separation
        # in this fixture. Keep road speed separate from feasible normal motion.
        while True:
            iterations += 1
            if iterations > 2:
                raise RuntimeError('unresolved parked contact')
            if active:
                if any(z != wall for wall, *_ in active):
                    raise AssertionError('lost persistent constraint')
                break
            incoming = hits(planes, z, proposed)
            if not incoming:
                z = proposed
                break
            fraction = incoming[0][0]
            z += fraction*(proposed-z)
            at = Fraction(step + (1 if policy == 'endpoint' else fraction), hz)
            group = [hit for hit in incoming if hit[0] == fraction]
            if policy == 'first':
                group = group[:1]
            incident = speed
            for _, kind, wheel, obj in group:
                active.append((z, kind, wheel, obj))
                if kind == 'wall':
                    events.append(['wall', wheel, obj, 30*256])
                    audio |= 16
                    casualties = (0,) if incident > 30*256 else ()
                else:
                    events.append(['pair'])
                    speed, _, _, _, fatal = collision(incident, 0, 0, 0)
                    casualties = (0, 1) if fatal else ()
                for car in casualties:
                    if crashed[car]:
                        continue
                    crashed[car] = 1
                    events.append(['burst', car, draws])
                    count = min(free, 18)
                    free -= count
                    for _ in range(3*count):
                        draw(seed)
                        draws += 1
            # Next pass projects remaining travel onto the active constraints.
        yield dict(step=step+1, audio=audio, crash=crashed[0], other_crash=crashed[1],
                   speed=speed, position=[x, y, round(z)], proposed_z=round(proposed),
                   events=events, event_time=None if at is None else [at.numerator, at.denominator],
                   draws=draws, seed=bytes(seed).hex(), iterations=iterations,
                   heights=ground(x, y, z), other_heights=ground(*case.parked),
                   state=[z.numerator, z.denominator, free, [list(a[1:]) for a in active]])
