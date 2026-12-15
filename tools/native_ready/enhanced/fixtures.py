"""Controlled inputs to movecar and the independent contact experiments."""

from dataclasses import dataclass, replace

ORIGIN = 10 * 1024 + 512  # W, center of (10, 10) in getpinfo coordinates
WHEELS = ((-16, 32), (16, 32), (16, -32), (-16, -32))  # x,z in W
BOX = (22, 24, 40, 48)  # half-width, height, half-length, reach in W
SEED = (3, 5, 7, 11, 13, 17)
SECONDS = 8
RATES = (40, 60, 120, 240)


@dataclass(frozen=True)
class Fixture:
    name: str
    code: int
    # Position P relative to the cell center in X/Z, absolute in Y.
    position: tuple
    angles: tuple
    speed: int
    fall: tuple
    stop_tick: int  # index into 20 Hz speed command stream
    parked: tuple | None = None

    def stop(self, tick):
        return tick >= self.stop_tick


LANDING = Fixture('landing', 4, (0, 4800, -200*64), (0, 22, 75),
                  12*256, (-90,)*4, 40)
IMPACT = Fixture('impact', 159, (146*64, 480, -196*64), (0, 0, 0),
                 40*256, (0,)*4, 2, (174*64, 480, -115*64))
# Move the parked car 13 W along Z. First swept contact now coincides
# exactly with the wheel reaching wall 161. Do not assume the guest sees both.
TIE = replace(IMPACT, name='tie', parked=(174*64, 480, -102*64))
CASES = (LANDING, IMPACT, TIE)
