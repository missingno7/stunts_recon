"""Check locked ordering, coverage and intentional differences in GPU pass models."""
from collections import Counter
import unittest

from tests.test_native_ready_render_world import ASSETS, require_assets
from tools.native_ready.render.order_experiment import experiment


class PrimitiveOrderTests(unittest.TestCase):
    def test_default_layers_continuations_clipping_and_wheels(self):
        require_assets(self, "STANSX.P3S", "STAUDI.P3S", "STFGTO.P3S", "STLM02.P3S")
        observed = experiment(ASSETS)
        layers = observed["layers"]
        raised = layers["raised"]
        self.assertEqual([(p["mesh"], p["ordinal"], p["depth_key"], p["emission_order"])
                          for p in raised["primitives"]],
                         [("high", 0, 829, 32), ("road", 0, 829, 33), ("road", 1, 360, 34)])
        self.assertEqual(raised["sample"]["shared_centers_by_original_index"], {14: 30, 28: 4})
        self.assertEqual([p["primitives"][0]["mesh"] for p in layers["pipes"]], ["pipe", "hpip", "pipe"])
        for case in [raised, *layers["pipes"]]:
            self.assertEqual(case["sample"]["original"], case["sample"]["ordered_equal_depth"])
            self.assertNotEqual(case["sample"]["original"], case["sample"]["strict_depth_less"])
            stripe = case["primitives"][-1]
            self.assertEqual((stripe["primary"], stripe["secondary"], stripe["flags"]),
                             (0xFFFFFFFF, 0xFFFFFFFF, 3))

        concave = observed["concave"]
        self.assertEqual((concave["primitive"]["ordinal"], concave["primitive"]["depth_key"]), (13, 195))
        self.assertEqual(sum(depth < 12 for depth in concave["source_z"]), 1)
        self.assertEqual(len(concave["primitive"]["points"]), 6)
        self.assertEqual(concave["coverage"], {"original_coverage": 10152, "simple_even_odd_difference": 208,
                                              "triangle_fan_difference": 1405, "fan_outside_simple": 1385})
        continuation = observed["continuation"]
        self.assertEqual([[p["ordinal"] for p in case["visited"]] for case in continuation],
                         [[0, 1, 2, 3], [0, 3], [0, 1, 2, 3], [0, 1, 2, 3]])
        self.assertEqual([r["emitted"] for r in continuation], [[0, 1, 2, 3], [3], [0, 2, 3], [0, 3]])
        self.assertEqual({k: observed["stipple"][k] for k in ("written", "transparent", "cutout_mismatches")},
                         dict(written=96, transparent=32, cutout_mismatches=0))
        expected = [(0, 2, 8, 10), (1, 9), (0, 7, 8, 15), (1, 6, 9, 14), (0, 8), (5, 6, 13, 14, 16, 17)]
        self.assertEqual([tuple(face["ordinal"] for face in r["zero_area"]) for r in observed["wheels"]], expected)
        self.assertTrue(all(face["coverage"] for r in observed["wheels"] for face in r["zero_area"]))
        self.assertEqual([r["area_only_pixel_difference"] for r in observed["wheels"]], [0, 0, 0, 0, 0, 1])
        self.assertTrue(all(r["recomposition_equal"] for r in observed["wheels"]))
        kinds = Counter(r["category"] for r in observed["classifications"])
        self.assertEqual(set(kinds), {"stable_depth", "explicit_layer", "stipple_cutout", "reference_raster_only"})
        self.assertGreater(sum(kinds.values()), 20000)


if __name__ == "__main__":
    unittest.main()
