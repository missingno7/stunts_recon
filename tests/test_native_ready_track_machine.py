import os
from pathlib import Path
import unittest

from tools.native_ready.track.catalog import ROOT
from tools.native_ready.track.model import Track


class TrackMachineTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        assets = Path(os.environ.get("STUNTS_ASSET_DIR", ROOT / "assets"))
        if any(not (assets / name).is_file()
               for name in ("MCGA.HDR", "EGA.CMN", "MCGA.DIF", "MCGA.COD")):
            raise unittest.SkipTest("locked MCGA assets unavailable")
        try:
            from tools.native_ready.track.machine import Machine
        except ModuleNotFoundError as e:
            if e.name not in {"unicorn", "capstone"}:
                raise
            raise unittest.SkipTest(f"{e.name} unavailable") from e
        cls.assets = assets
        cls.machine = Machine(assets)

    def test_asymmetric_terrain_element_pairing_and_visual_aliases(self):
        self.machine.contact_probe()
        self.assertEqual(self.machine.alias_probe(), [215, 222, 223, 224, 225])

    def test_terrain_checker_padding_is_not_a_terrain_definition(self):
        self.assertEqual(self.machine.terrain_pad_probe(), [0, 11, 11, 0])

    def test_auxiliary_geometry_and_boundary_audio_word_alias(self):
        _, z_by_seed = self.machine.auxiliary_probe()
        self.assertEqual(z_by_seed, [[-384, 640], [128, 1152]])

    def test_plane_signed_distance(self):
        path = self.assets / "GAME.PRE"
        if not path.is_file():
            self.skipTest("local GAME.PRE unavailable")
        self.assertIn((14, -9), self.machine.plane_probe(path))

    def test_opponent_route_uses_memory_after_speed_chunk(self):
        path = self.assets / "OPP1.PRE"
        if not path.is_file():
            self.skipTest("local OPP1.PRE unavailable")
        self.assertEqual(self.machine.opponent_spill_probe(path), [2, 1])

    def test_route_graph_sign_and_camera_caches(self):
        names = ("DEFAULT.TRK", "ALLJUMPS.TRK", "FUNHILLS.TRK", "HELL3.TRK")
        available = [self.assets / name for name in names if (self.assets / name).is_file()]
        if not available:
            self.skipTest("machine comparison track fixtures unavailable")
        for path in available:
            with self.subTest(track=path.name):
                route = self.machine.assert_route(Track.from_bytes(path.read_bytes()))
                self.assertIsNotNone(route)


if __name__ == "__main__":
    unittest.main()
