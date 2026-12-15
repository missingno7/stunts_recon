"""Check original camera endpoints and the presentation-only refresh golden."""
from __future__ import annotations

import copy
import json
import unittest

from tests.test_native_ready_render_world import ASSETS, ROOT, require_assets
from tools.native_ready.render.camera_experiment import experiment
from tools.native_ready.render.interpolation import golden_observations, sample


class CameraSampleTests(unittest.TestCase):
    def test_clearance_listener_and_next_physics_commit(self):
        require_assets(self)
        cases = experiment(ASSETS)
        fixture_path = ROOT / "docs/native-ready/data/camera-machine-samples.json"
        fixture = json.loads(fixture_path.read_text(encoding="utf-8"))["cases"]
        for name, plane_id, clamped, listener in (
            ("bank", 25, (3584, 62, 25056), (3584, 4, 25088)),
            ("ramp", 6, (17920, 36, 19968), (17920, 4, 19968)),
            ("vertical-forward", 0, (7626, 398, 5812), (7680, 300, 5990)),
        ):
            with self.subTest(case=name):
                row = cases[name]
                self.assertEqual(row["camera"]["eye"], clamped)
                self.assertEqual(row["camera"]["plane"]["id"], plane_id)
                self.assertEqual(row["listener"]["current"], listener)
                self.assertEqual(row["next_commits"]["0"]["frame"], 20)
                self.assertEqual(row["next_commits"]["0"]["steering"], 8)
                self.assertEqual(row["next_commits"]["0"], row["next_commits"]["1"])
                self.assertEqual(row["next_commits"]["0"], row["next_commits"]["3"])
                original = {key: row[key] for key in ("inputs", "camera", "listener")}
                original["next_commit"] = row["next_commits"]["0"]
                self.assertEqual(json.loads(json.dumps(original)), fixture[name])
        probe = cases["vertical-forward"]["camera"]
        self.assertEqual(probe["forward_xz"], (0, 0))
        self.assertEqual((probe["intatan_entry_ax"], probe["intatan_result_ax"]), (0, 0))

    def test_variable_refresh_golden_and_no_snapshot_mutation(self):
        path = ROOT / "docs/native-ready/data/render-presentation-golden.json"
        golden = json.loads(path.read_text(encoding="utf-8"))
        before = copy.deepcopy(golden)
        self.assertEqual(golden_observations(golden), golden["expected"])
        self.assertEqual(golden, before)
        a, b = (golden["snapshots"][key] for key in ("A", "B"))
        orientation = sample(a, b, 25)["entities"]["car:player"]["orientation"]
        self.assertEqual(orientation, (0, 0, 0, 1))


if __name__ == "__main__":
    unittest.main()
