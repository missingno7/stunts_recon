"""Focused original-machine checks for record widths and checkpoint ownership."""

import json
import os
from pathlib import Path
import struct
import sys
import unittest

from tools.native_ready.datamodel import layouts

ROOT = Path(__file__).resolve().parents[1]
ASSETS = Path(os.environ.get("STUNTS_ASSET_DIR", ROOT / "assets"))


class Layouts(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.records = layouts.build()

    def test_primary_layouts(self):
        expected = {
            "GAMESTATE": 0x460, "CARSTATE": 0xD0, "GAMEINFO": 0x1A,
            "SIMD": 0x308, "TRACKOBJECT": 14, "TRKOBJINFO": 14,
            "SHAPE3D": 22, "SHAPE2D": 16, "SPRITE": 30, "VECTOR": 6,
            "VECTORLONG": 12, "MATRIX": 18,
        }
        for tag, size in expected.items():
            with self.subTest(tag=tag):
                self.assertEqual(self.records[tag]["canonical"]["size"], size)

    def test_semantically_distinct_views(self):
        state = self.records["GAMESTATE"]
        sources = {row["source"]: row for row in [state["canonical"]] + state["other_views"]}
        for source in ("game/carsim.c", "game/frontend.c", "game/render.c", "game/trkscene.c"):
            view = {r["name"]: r for r in sources[source]["fields"]}
            self.assertEqual(view["game_inputmode"]["offset"], 0x3F5)
        for source, width in (("game/carsim.c", 2), ("game/render.c", 1)):
            view = {r["name"]: r for r in sources[source]["fields"]}
            self.assertEqual((view["game_debris_vertical_step"]["offset"],
                              view["game_debris_vertical_step"]["element_bytes"]), (0x3BE, width))
        self.assertEqual(self.records["GAMEINFO"]["canonical"]["padding"], [[0x17, 1]])
        overlay = next(r for r in self.records["TRKOBJINFO"]["canonical"]["fields"] if r["name"] == "cameraOverlay")
        self.assertEqual((overlay["offset"], overlay["size"]), (0xA, 2))
        self.assertEqual([r["offset"] for r in overlay["members"]], [0, 0, 0])


class CensusArtifacts(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        data = ROOT / "docs/native-ready/data"
        cls.ownership = json.loads((data / "state-ownership.json").read_bytes())
        cls.names = json.loads((data / "original-names.json").read_bytes())
        cls.registry = json.loads((ROOT / "layout/names-registry.json").read_bytes())["names"]

    def test_registered_global_coverage_and_boundary(self):
        globals_by_address = {row["address"]: row for row in self.ownership["globals"]}
        self.assertEqual(len(globals_by_address), len(self.ownership["globals"]))
        for address, registered in self.registry.items():
            if registered["kind"] == "data":
                self.assertEqual(globals_by_address[int(address)]["name"], registered["name"])
        core = globals_by_address[0x34494]
        self.assertEqual((core["size_bytes"], core["save_restore"]), (0x460, "full_extent"))
        self.assertIn("game/carsim.c:movecar", core["address_escapes"])
        self.assertEqual(globals_by_address[0x3594A]["save_restore"], "live_six_bytes")
        self.assertIn("400", globals_by_address[0x30ED6]["adjacency_reliance"])

    def test_names_keep_proof_scope_and_dos_coordinate(self):
        names = {r["original"]: r for r in self.names["symbols"]}
        self.assertEqual(len(names), len(self.names["symbols"]))
        self.assertFalse(set(names) & {r[0] for r in self.names["unpaired_exports"]})
        core = names["cv"]
        self.assertEqual((core["identifier"], core["mcga_load_address"]), ("core", 0x34494))
        self.assertNotEqual(core["mcga_load_address"], core["fmtowns_flat_address"])
        self.assertFalse(core["applied_in_source"])
        self.assertEqual(core["matching_trial"]["status"], "name-sensitive")
        self.assertEqual(names["rndseed"]["matching_trial"]["status"], "proof-error")
        self.assertEqual(names["move_explode"]["matching_trial"]["status"], "clean")


class LockedMachine(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not all((ASSETS / file).is_file() for file in ("MCGA.HDR", "MCGA.DIF", "MCGA.COD", "EGA.CMN")):
            raise unittest.SkipTest("local MCGA assets required")
        sys.path.insert(0, str(ROOT / "build/python"))
        try:
            from tools.porting.diffharness.emulator import RealModeRunner
            from tools.porting.diffharness.oracle import dgroup_segment, OracleImage
        except ModuleNotFoundError as error:
            if error.name not in {"unicorn", "capstone"}:
                raise
            raise unittest.SkipTest(str(error)) from error
        cls.runner = RealModeRunner(OracleImage.load(ASSETS))
        cls.ds = dgroup_segment(cls.runner.load_segment)
        registry = json.loads((ROOT / "layout/names-registry.json").read_bytes())["names"]
        cls.offsets = {v["name"]: int(k) - 0x2B770 for k, v in registry.items() if v["kind"] == "data"}

    def call(self, routine, args, writes, reads):
        from tools.porting.diffharness.model import MemoryRegion, MemoryWrite, RoutineCase

        case = RoutineCase(routine, routine, args,
                           memory=[MemoryWrite(*row) for row in writes],
                           compare=[MemoryRegion(*row) for row in reads])
        return self.runner.call(case).memory

    def test_makeobjdef_byte_paints_and_far_layout(self):
        source_segment, source_offset, output = 0x6400, 0x20, 0xC300
        vertex_count, primitive_count, paints = 129, 133, 0xE2
        asset_header = bytes([vertex_count, primitive_count, paints, 0x83])
        result = self.call(
            "makeobjdef", [source_offset, source_segment, output],
            [(source_segment, source_offset, asset_header), (self.ds, output - 1, bytes([0xA5]) * 24)],
            [("surrounded", self.ds, output - 1, 24)],
        )["surrounded"]
        vertex_start = source_offset + 4
        cull_first = vertex_start + vertex_count * 6
        cull_second = cull_first + primitive_count * 4
        primitive_start = cull_second + primitive_count * 4
        expected = struct.pack("<HHHHBBHHHHHH", vertex_count, vertex_start, source_segment,
                               primitive_count, paints, 0xA5, primitive_start, source_segment,
                               cull_first, source_segment, cull_second, source_segment)
        self.assertEqual(result, b"\xA5" + expected + b"\xA5")

    def test_getsimdata_copies_tuning_and_rebinds_drag(self):
        source_segment, drag_segment, drag_offset = 0x6400, 0x6500, 0x30
        data = bytearray((i * 37 + 3) & 255 for i in range(0x308))
        coefficient = -219
        struct.pack_into("<h", data, 0x38, coefficient)
        addr = self.offsets
        pointer = struct.pack("<HH", drag_offset, drag_segment)
        expected_drag = struct.pack("<64h", *((coefficient * i * i) >> 9 for i in range(64)))
        for mode, name, tuning, drag, text in (
            (0, b"gnam", "simdp7", "track04_plyraero", "textstr"),
            (1, b"gsna", "ophys_7", "trackdata_05_opp_aerotbl", "g_gsnashape_data"),
        ):
            with self.subTest(mode=mode):
                payload = bytes(data) + b"P\0"
                # Two names and two offsets follow the six-byte resource prefix.
                directory = struct.pack("<IH", 22 + len(payload), 2) + b"simd" + name
                archive = directory + struct.pack("<II", 0, len(data)) + payload
                result = self.call(
                    "getsimdata", [0, source_segment, mode],
                    [(source_segment, 0, archive), (self.ds, addr[drag], pointer),
                     (drag_segment, drag_offset - 1, b"\xA7" * 130)],
                    [("simd", self.ds, addr[tuning], 0x308), ("drag", drag_segment, drag_offset - 1, 130),
                     ("name", self.ds, addr[text], 2)],
                )
                self.assertEqual(result["simd"], data[:0x304] + pointer)
                self.assertEqual(result["drag"], b"\xA7" + expected_drag + b"\xA7")
                self.assertEqual(result["name"], b"P\0")

    def test_checkpoint_copy_boundary_and_live_rng(self):
        core = bytearray((i * 13 + 19) & 255 for i in range(0x460))
        core[0x140:0x142] = b"\0\0"
        core[0x3F4:0x3F7] = b"\1\0\0"
        seed = b"\x09\x87\xE4\x00\x02\xFF"
        bank, ring, replay = 0x6400, 0x30, 0x2000
        addr = self.offsets
        writes = [(self.ds, addr["core"], bytes(core)),
                  (self.ds, addr["randomseeds"], seed),
                  (self.ds, addr["g_cvxintvl"], struct.pack("<H", 600)),
                  (self.ds, addr["gm_playmode"], b"\0"),
                  (self.ds, addr["cvxs_a"], struct.pack("<HH", ring, bank)),
                  (self.ds, addr["g_tdreplay16buf"], struct.pack("<HH", replay, bank)),
                  (bank, ring - 1, b"\xE7" * (0x460 + 2)), (bank, replay, b"\0")]
        reads = [("ring", bank, ring - 1, 0x460 + 2), ("core", self.ds, addr["core"], 0x460)]
        result = self.call("movesim", [], writes, reads)
        core[0x3EE:0x3F4] = seed
        self.assertEqual(result["ring"], b"\xE7" + core + b"\xE7")
        core[0x140] = 1
        self.assertEqual(result["core"], core)
        restored = self.call(
            "gotosim", [1],
            [(self.ds, addr["core"], b"\0" * 0x140 + b"\2\0"),
             (self.ds, addr["randomseeds"], b"\xCC" * 6),
             (self.ds, addr["g_cvxintvl"], struct.pack("<H", 600)),
             (self.ds, addr["cvxs_a"], struct.pack("<HH", ring, bank)),
             (bank, ring, result["ring"][1:-1])],
            [("core", self.ds, addr["core"], 0x460),
             ("seed", self.ds, addr["randomseeds"], 6), ("tmr2", self.ds, addr["tmr2"], 2)],
        )
        self.assertEqual(restored["core"], result["ring"][1:-1])
        self.assertEqual(restored["seed"], seed)
        self.assertEqual(restored["tmr2"], b"\0\0")


if __name__ == "__main__":
    unittest.main()
