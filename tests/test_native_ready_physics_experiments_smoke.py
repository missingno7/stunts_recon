from __future__ import annotations

import gzip
import json
import tempfile
import unittest
from pathlib import Path

from tools.native_ready.physics_experiments.runner import (
    DEFAULT_ASSETS, DEFAULT_PORT, SCRATCH, run_case,
)
from tools.native_ready.physics_experiments.schema import make_case
from tools.native_ready.physics_experiments.suite import track


class SmokeTests(unittest.TestCase):
    def test_port_loads_synthetic_track_and_applies_step_controls(self):
        needed = [DEFAULT_ASSETS / name for name in
                  ("CARCOUN.RES", "DEFAULT.TRK", "AD15.DRV", "SDMAIN.PVS")]
        if not all(path.is_file() for path in needed):
            self.skipTest("local Stunts assets unavailable")
        if not DEFAULT_PORT.is_file() or not DEFAULT_PORT.with_name("SDL3.dll").is_file():
            self.skipTest("SDL3 build unavailable; build it with port/build.py")
        case = make_case("smoke", "COUN", "pavement", "manual", 10,
                         [["accelerate", 1500, ["throttle"]],
                          ["brake", 4500, ["brake"]]],
                         ["straight"])
        SCRATCH.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(prefix="smoke-", dir=SCRATCH) as folder:
            out = Path(folder) / "run"
            result = run_case(case, track("pavement"), exe=DEFAULT_PORT,
                              assets=DEFAULT_ASSETS, out=out, timeout=45)
            self.assertGreater(result["native"]["peak_mph"], 0)
            self.assertEqual(result["native"]["brake_end_mph"], 0)
            self.assertGreater(result["native"]["brake_to_zero_tiles"], 0)
            self.assertEqual(result["native"]["wheel_surface_counts"], {"1": 240})
            with gzip.open(out / "native-trajectory.jsonl.gz", "rt") as stream:
                metadata = json.loads(next(stream))
                samples = list(map(json.loads, stream))
            self.assertEqual(metadata["case"], case)
            self.assertEqual([row["step"] for row in samples], list(range(1, 61)))
            self.assertEqual(samples[15]["controls"], ["brake"])
            self.assertIn("car_speed2", samples[15]["raw_carstate"]["playerstate"])
