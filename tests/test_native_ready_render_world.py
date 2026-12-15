"""Check fixed-step scene export against original DEFAULT submissions."""
from __future__ import annotations

import importlib.util
import os
from pathlib import Path
import sys
import unittest

from tools.native_ready.render.scene_dump import build_world_scene, load_catalog, sine_table
from tools.native_ready.render.world_experiment import experiment
from tools.porting.diffharness.oracle import DEFAULT_ASSETS, OracleImage, ROOT
from tools.porting.format_reference import parse_track


ASSETS = Path(os.environ.get("STUNTS_ASSET_DIR", DEFAULT_ASSETS))


def require_assets(test, *extra):
    sys.path.insert(0, str(ROOT / "build/python"))
    if any(importlib.util.find_spec(name) is None for name in ("unicorn", "capstone")):
        test.skipTest("local Unicorn/Capstone dependencies are absent")
    files = ("MCGA.HDR", "MCGA.DIF", "MCGA.COD", "EGA.CMN", "DEFAULT.TRK", "GAME.PRE",
             "GAME1.P3S", "GAME2.P3S", "STCOUN.P3S", "CARCOUN.RES", *extra)
    missing = [file for file in files if not (ASSETS / file).is_file()]
    if missing:
        test.skipTest(f"local original assets are absent: {', '.join(missing)}")


class WorldSceneTests(unittest.TestCase):
    def test_default_scene_comparison_and_independent_variant_selection(self):
        require_assets(self)
        cases = experiment(ASSETS)
        before, after = cases["gate-before"], cases["gate-after"]
        self.assertEqual((before["step"]["frame"], after["step"]["frame"]), (8, 9))
        def gate(row):
            return next(s for s in row["submissions"] if s["mesh"] == "truk")

        self.assertEqual([gate(frame)["position"] for frame in (before, after)], [(7716, 0, 5194)] * 2)
        self.assertEqual([gate(frame)["paint"] for frame in (before, after)], [1, 2])
        self.assertEqual([gate(frame)["anchors"][0][2] for frame in (before, after)], [80, 81])
        self.assertEqual(before["compared"]["wheel"], 4)
        self.assertEqual(cases["crash"]["compared"]["debris"], 18)
        self.assertEqual(cases["intact-sign"]["compared"]["sign"], 1)
        self.assertEqual(cases["broken-sign"]["compared"]["debris"], 8)
        self.assertNotIn("sign", cases["broken-sign"]["compared"])
        self.assertEqual(cases["steering-return"]["step"]["cars"][0]["steering"], 0)
        self.assertEqual(cases["steering-return"]["compared"]["wheel"], 4)
        low = cases["pipe-low-lod"]
        self.assertNotIn("wheel", low["compared"])
        with_lod = {row["id"]: row for row in low["scene"]["instances"]}
        overlay = "tile:22:11:overlay"
        self.assertFalse(with_lod[overlay]["selected"])
        self.assertEqual(with_lod[overlay]["parent"], "tile:22:11:road_or_scenery")
        self.assertEqual(with_lod["tile:22:11:road_or_scenery"]["mesh"], "zpip")

        image = OracleImage.load(ASSETS)
        track = parse_track((ASSETS / "DEFAULT.TRK").read_bytes())
        independent = build_world_scene(track, load_catalog(image), sine_table(image),
                                        dict(low["step"], low_lod_tiles=[]))
        high = {row["id"]: row for row in independent["instances"]}
        self.assertEqual(set(high), set(with_lod))
        self.assertTrue(high[overlay]["selected"])
        self.assertEqual(high[overlay]["mesh"], "pip2")
        self.assertEqual(high["car:player"]["mesh"], "STCOUN.P3S:car1")
        self.assertGreater(len(high), len(low["submissions"]))

        old = next(i for i in cases["crash"]["scene"]["instances"] if i["id"] == "debris:0")
        new = next(i for i in cases["broken-sign"]["scene"]["instances"] if i["id"] == "debris:0")
        self.assertEqual((old["generation"], old["parent"]), (1, "car:player"))
        self.assertEqual((new["generation"], new["parent"]), (2, "sign:4"))


if __name__ == "__main__":
    unittest.main()
