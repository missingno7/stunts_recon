"""Velocity-space calculation after boxcheck reports overlap."""
from .model import polar, sine, s, u


def radius(x, z):
    if not (x or z):
        return 0
    a = abs(polar(x,z))
    a = min(a,512-a)
    v, scale = (z, sine(256+a)) if a <= 128 else (x, sine(a))
    return (abs(v) << 14)//scale


def collision(first, second, yaw_a, yaw_b):
    def velocity(v, a):
        return tuple(((v >> 8)*sine(t)+8192) >> 14 for t in (a,a+256))
    a, b = velocity(first,yaw_a), velocity(second,yaw_b)
    approach = max(10, radius(a[0]-b[0], a[1]-b[1]))
    loss = u(s(768*approach) >> 2)
    return (max(0, first-loss), second, (yaw_b-yaw_a+511)%1024-511,
            (yaw_a-yaw_b+511)%1024-511, approach > 30)
