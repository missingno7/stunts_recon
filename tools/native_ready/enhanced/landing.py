"""Coupled four-point experiment on a level road. Integer feedback throughout."""

from math import atan2, isqrt, pi

from tools.native_ready.physics.model import sine, shock

from .fixtures import LANDING, RATES, SECONDS, WHEELS

# Extra units per P. Divisible by 2*n*n for n in {2,3,6,12}.
S = 288 * 1024
ONE = 1 << 30
ROAD = 2*64*S
POLICIES = ('clocked', 'scaled', 'entry', 'repeat')


def nearest(x, d):
    return (x + d//2)//d


def unit(vector):
    length = isqrt(sum(x*x for x in vector))
    if length == 0:
        raise ValueError('degenerate wheel basis')
    return tuple(nearest(x*ONE, length) for x in vector)


def cross(a, b):
    return tuple(a[i-2]*b[i-1] - a[i-1]*b[i-2] for i in range(3))


def initial_basis(pitch, roll):
    c, t = sine(pitch+256), sine(pitch)
    r, u = sine(roll+256), sine(roll)
    forward = unit((0, t*16384, c*16384))
    up = unit(cross(forward, (r*16384, -u*c, u*t)))
    return unit(cross(up, forward)), up, forward


def refit(points):
    # Front/rear and right/left contrasts, orthogonalized in that order.
    center = []
    forward = []
    side = []
    for a, b, c, d in zip(*points):
        center.append(nearest(a+b+c+d, 4))
        forward.append(a+b-c-d)
        side.append(b+c-a-d)
    f = unit(forward)
    up = unit(cross(f, side))
    return center, (unit(cross(up, f)), up, f)


def display_angles(basis):
    # Diagnostics only. The integrator never consumes this quantized view.
    right, up, f = basis
    def angle(a, b):
        return round(atan2(a, b)*512/pi)
    return [angle(-f[0], f[2]) % 1024, angle(f[1], isqrt(f[0]**2+f[2]**2)),
            angle(-right[1], up[1])]


def suspension(policy, o, h, n, entered):
    """Fixed-point offset in, (offset, lift response) out. Target stays zero."""
    if policy in ('repeat', 'clocked'):
        response, new, _ = shock(o//S, 0, h)
        return new*S, response*S
    if h < 0 and o > -h*S:
        h = 0
    if h > 0:
        return min(384*S, o + min(192, h)*S//n), o
    if h == 0:
        limit = 128*S//n
        new = o + max(-limit, min(limit, -o))
        return new, o + max(o-new, 0)
    if policy == 'entry' and not entered:
        return o, o
    scale = S if policy == 'entry' else S//n
    change = h if o + h*S > -288*S else (3*h >> 2)
    new = max(-384*S, o + change*scale)
    return new, 2*o + h*scale - new


def run(hz, policy, seconds=SECONDS):
    if hz not in RATES or policy not in POLICIES:
        raise ValueError('unsupported subdivision or suspension policy')
    n = hz//20
    f = LANDING
    center = [v*S for v in f.position]
    basis = initial_basis(*f.angles[1:])
    offsets, fall = [0]*4, [v*S for v in f.fall]
    contact = [False]*4
    low = [None]*4
    for step in range(seconds*hz):
        if step % n == 0:
            speed = 0 if f.stop(step//n) else f.speed
        advance = speed*1408*S//(768*hz)
        right, up, forward = basis
        events, heights, surface, points, lifts, wheel_y = [], [], [], [], [], []
        audio = 1
        for i, (x, z) in enumerate(WHEELS):
            o = offsets[i]
            w = [center[k] + nearest(right[k]*x*64*S - up[k]*(384*S+o)
                                     + forward[k]*(z*64*S+advance), ONE) for k in range(3)]
            y = w[1] - ROAD
            if y >= 64*S:
                g = (21 if i < 2 else 15)*S
                y -= fall[i]//n + g*(n+1)//(2*n*n)
                fall[i] += g//n
            h = y//(64*S)
            heights.append(h)
            surface.append(int(h <= 12))
            entered = h <= 0 and not contact[i]
            contact[i] = h <= 0
            if contact[i]:
                if entered:
                    events.append(['support', i, nearest(fall[i], S)])
                    if fall[i] > 250*S:
                        audio |= 32
                fall[i] = 0
                # One unilateral projection, independent of impulse policy.
                y = max(y, 0)
            w[1] = ROAD+y
            wheel_y.append(w[1]//(64*S))
            low[i] = h if step % n == 0 else min(low[i], h)
            if policy == 'clocked' and (step+1) % n:
                lift = o
            else:
                value = low[i] if policy == 'clocked' else h
                offsets[i], lift = suspension(policy, o, value, n, entered)
            lifts.append(lift)
            points.append([v+nearest(axis*(384*S+lift), ONE) for v, axis in zip(w, up)])
        center, basis = refit(points)
        yield dict(step=step+1, speed=speed, audio=audio, events=events, iterations=1,
                   heights=heights, wheel_y=wheel_y, surface=surface, draws=0,
                   angles=display_angles(basis), position=[nearest(v, S) for v in center],
                   offset=[nearest(v, S) for v in offsets], fall=[nearest(v, S) for v in fall],
                   response=[nearest(v, S) for v in lifts],
                   # Include fractional state and held height history in replay checks.
                   state=[center, basis, offsets.copy(), fall.copy(), low.copy(), contact.copy()])
