"""Discrete equations for Stunts 1.1. No port or oracle dependencies."""
from dataclasses import dataclass, replace
from math import atan, pi, sin
from struct import unpack_from


def u(n):
    return n & 65535


def s(n):
    return (n + 32768) % 65536 - 32768


def trunc(n, d):
    return (-1 if n < 0 else 1) * (abs(n) // d)  # positive divisor


def clip(x, bound):
    return min(bound, max(-bound, x))


@dataclass(frozen=True)
class Setup:
    mass: int
    brake: int
    idle: int
    down: int
    up: int
    red: int
    ratios: tuple
    knobs: tuple
    drag: int
    launch: int
    curve: bytes

    @classmethod
    def from_simd(cls, data):
        return cls(*unpack_from('<HhhHHH', data, 2),
                   unpack_from(f'<{1+data[0]}H', data, 14),
                   tuple(unpack_from('<hh', data, 28+4*i) for i in range(data[0]+1)),
                   unpack_from('<h', data, 56)[0], data[58], bytes(data[59:163]))


@dataclass(frozen=True)
class Drive:
    speed: int
    road: int
    rpm: int
    gear: int
    ratio: int
    knob: tuple
    changing: bool = False
    timer: int = 0
    limiter: int = 0


def shift(d, spec, hz, buttons, automatic, rear):
    if not d.changing:
        if automatic:
            delta = (int(u(d.rpm) > spec.up) - int(u(d.rpm) < spec.down)
                     if rear and d.gear else 0)
        else:
            delta = 1 if buttons & 16 else -int(bool(buttons & 32))
        if not delta or not 1 <= d.gear+delta < len(spec.ratios):
            return replace(d, timer=max(0, d.timer-1))
        d = replace(d, gear=d.gear+delta, changing=True, timer=hz*3//2)
    x, y = d.knob
    a, b = spec.knobs[d.gear]
    if (x, y) == (a, b):
        return replace(d, changing=False, ratio=spec.ratios[d.gear])
    if a != x:
        b = spec.knobs[0][1]
    step = 120//hz
    return replace(d, knob=(x, y+clip(b-y, step)) if b != y else (x+clip(a-x, step), y))


def rpm(current, speed, ratio, changing, idle):
    return max(idle, u(current) if changing else speed*ratio >> 16)


def thrust(net, mass):
    return s(((25*s(net)) & 0xffffffff)//mass) >> 1


def engine(d, spec, hz, buttons, rear, front, slope=0, automatic=False, ai=None):
    """Return next drivetrain. ai is opponent_spd_tbl[0], or None for player."""
    d = shift(d, spec, hz, buttons, automatic, rear)
    old = r = d.rpm
    v, w = d.speed, d.road
    timer = max(0, d.limiter-1)
    delta = s(slope - (spec.drag*(v >> 10)**2 >> 9))
    mode = buttons & 3
    if u(r) > spec.red:
        r = spec.red-1
        delta -= spec.brake
    elif mode == 2:
        timer = 0
        delta -= spec.brake * (1 if ai is None else 2)
    elif mode == 1:
        if d.changing:
            timer = 0
            r -= 800//hz
        elif not rear:
            if r < spec.red and v < 64000:
                delta += 768
        else:
            t = spec.launch if d.gear <= 1 and r < 2600 else spec.curve[r >> 7]
            if timer and r < 5000:
                t = (t + spec.launch)//2
            delta = thrust(delta + ((d.ratio >> 8)*t >> 4), spec.mass)
            if ai is not None:
                delta -= trunc(((200-ai)//2 % 256)*delta, 200)
            if delta > 296:
                timer = 5
    delta = s(delta*(20//hz))
    candidate = max(0, v+delta)
    if v >= 32768 and delta >= 0:
        candidate = min(candidate, 62720)
    if rear:
        if s(abs(s(w-candidate))) > 5120:
            timer, candidate = 5, (v+w)//2
        w = candidate
    r = s(rpm(r, candidate, d.ratio, d.changing, spec.idle))
    if (front or rear) and old > r:
        if s(old-r) > 2000:
            if s(spec.launch*(d.ratio >> 8)) > 12000:
                timer = 30
        elif s(r-old) > 2000:
            w, timer = u(w-1280), 10
    return replace(d, speed=candidate, road=w, rpm=r, limiter=timer)


def steer(hz, road, angle, buttons):
    """10 Hz table ends after index 61. The adjacent divisor supplies -1,0."""
    mag = (8, 7, 6, 5, 4, 4, 3, 3, 2, 2, 2, 1, 1, 1, 1, 1)[road >> 12]
    if hz == 10 and road < 13*4096:
        mag *= 2
    delta = (0, mag, -mag, 0)[buttons]
    if delta and delta*angle < 0 and abs(angle) > 1:
        delta *= 4
    if not delta and road:
        delta = clip(-angle, 2*mag)
    result = clip(angle+clip(delta, 1600//hz), 240)
    return 0 if buttons in (0, 3) and abs(result) < 8 else result


def sine(a):
    return round(16384*sin((a % 1024)*pi/512))


def grip(speed, road, steering, drift, spin, surfaces, base, sliding, player):
    """No banking or crash. Initial sliding flag and grip outputs zero."""
    if not any(surfaces):
        return speed, road, drift, spin, 0, 0, 0, False
    n = surfaces.count(4)
    if n:
        speed = road = road-road//(320-64*n)
    a, v = s(steering+drift), speed >> 8
    demand = s((v*v >> 6)*(s(abs(a)) >> 3))
    supply = s((s(2*base)*s(sum(sliding[i] for i in surfaces))) >> 10)
    skid = player and supply < demand
    limit = a
    if player:
        if skid:
            bound = s(trunc(supply*256, v*v))
            limit = s(a + (3 if a >= 0 else -3)*bound) >> 2
        front = 0 if spin else limit
        severe = s(supply+1000) < demand
        if severe or spin:
            spin = trunc(s(spin + trunc(s(limit-a), 14)), 2)
            if not severe and not spin:
                cosine = sine(256+drift)
                road = u((s(road)*cosine+8192) >> 14) if cosine >= 0 else 0
                drift = 0
    else:
        front, spin = s(4*steering), s(15*spin) >> 4
    drift = s(drift-spin) if spin else s(15*drift) >> 4
    loss = u(2*abs(s(a-limit))) if skid else 0
    if skid and min(speed, road) <= loss:
        speed = road = 0
    else:
        speed, road = speed-loss, road-loss
    return speed, road, drift, spin, front, demand, supply, skid


def shock(offset, target, height):
    target += clip(-target, 4)
    if height < 0 and offset > s(-height):
        height = 0
    if height == 0:
        step = clip(target-offset, 128)
        return s(offset-min(step, 0)), offset+step, target
    if height > 0:
        return offset, min(384, offset+min(height, 192)), target
    new = s(offset+height)
    if new <= -288:
        new = max(-384, s(offset+(s(3*height) >> 2)))
    return s(2*offset+height-new), new, target


def polar(a, b):
    """atan2 for nondegenerate vectors in the normal signed domain."""
    small, large = sorted((abs(a), abs(b)))
    if not large or large >= 32768:
        raise ValueError('register-dependent or DIV edge')
    i = (small*256 + large//2)//large
    t = round(atan(i/256)*512/pi)
    if abs(a) > abs(b):
        t = 256-t
    if b < 0:
        t = 512-t
    return -t if a < 0 else t


def rotate(a, x, y):
    c, t = sine(a+256), sine(a)
    return (s((c*x >> 14)+(-t*y >> 14)), s((t*x >> 14)+(c*y >> 14)))


def orientation(wheels):
    def contrast(values, pair):
        return s(sum(x if i in pair else -x for i, x in enumerate(values)))

    def tilt(horizontal, vertical):
        a = polar(horizontal, vertical)-256
        return 0 if abs(a) < 2 else a

    x, y, z = zip(*wheels)
    yaw = polar(contrast(x, (2, 3)), -contrast(z, (2, 3))) % 1024
    z, x = zip(*(rotate(yaw, *p) for p in zip(z, x)))
    pitch = tilt(-contrast(z, (2, 3)), contrast(y, (2, 3)))
    y, z = zip(*(rotate(pitch, *p) for p in zip(y, z)))
    roll = tilt(contrast(x, (1, 2)), contrast(y, (1, 2)))
    return yaw, pitch, roll


def flight(hz, road, wheels, fall, height, yaw):
    """One airborne movecar step. Initially level, no slip or suspension offset."""
    steps = 20//hz
    advance = road*1408//(768*hz)
    dz, dx = rotate(-yaw, advance, 0)
    points, speeds = [], []
    for (x, z), v, g in zip(wheels, fall, (21, 21, 15, 15)):
        z, x = rotate(-yaw, z, x)
        drop = sum(s(v+j*g) for j in range(1, steps+1))
        speeds.append(s(v+steps*g))
        points.append((x+dx, height-drop, z+dz))
    center = tuple(sum(axis)//4 for axis in zip(*points))
    relative = [tuple(x-c for x, c in zip(p, center)) for p in points]
    return center, tuple(speeds), orientation(relative)
