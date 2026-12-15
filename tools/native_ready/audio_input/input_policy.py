"""Proposed controller and wheel transfer before classic steering quantization."""
from dataclasses import dataclass


@dataclass(frozen=True)
class Axis:
    minimum: int
    center: int
    maximum: int
    dead_zone_permille: int

    def __post_init__(self):
        if not self.minimum < self.center < self.maximum:
            raise ValueError("axis calibration requires minimum < center < maximum")
        if not 0 <= self.dead_zone_permille < 1000:
            raise ValueError("dead zone must be in [0, 1000) permille")

    def target(self, raw: int) -> int:
        """Map one signed calibrated axis to a signed classic target [-127, 127]."""
        delta = min(self.maximum, max(self.minimum, raw)) - self.center
        extent = self.maximum - self.center if delta >= 0 else self.center - self.minimum
        excess = max(0, 1000 * abs(delta) - self.dead_zone_permille * extent)
        active_span = extent * (1000 - self.dead_zone_permille)
        magnitude = (2 * 127 * excess + active_span) // (2 * active_span)
        return -magnitude if delta < 0 else magnitude


def pedal(raw: int, released: int, depressed: int) -> int:
    """Map a possibly inverted unipolar pedal to an unsigned 0-1024 value."""
    extent = abs(depressed - released)
    if extent == 0:
        raise ValueError("pedal release and depression endpoints must differ")
    delta = raw - released if depressed > released else released - raw
    distance = min(extent, max(0, delta))
    return (2 * 1024 * distance + extent) // (2 * extent)


def pedal_latch(level: int, pressed: bool) -> bool:
    """Proposed 20% press and 15% release thresholds at the step boundary."""
    return level >= (154 if pressed else 205)
