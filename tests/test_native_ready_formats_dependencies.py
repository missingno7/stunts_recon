"""Car-interface and runtime dependency checks for native-ready formats."""

import json
import os
from pathlib import Path
import re
import struct
import tempfile
import unittest

from tools.native_ready.formats.archive import Archive, Entry, encode_archive
from tools.native_ready.formats.dependencies import (
    DRIVER_SONGS, SHAPE2D_EXTENSIONS, SHAPE3D_EXTENSIONS, _audio_candidates,
    build_inventory, choose_file,
)
from tools.native_ready.formats.machine import (
    compare_mixed_water_grip, compare_stateful_palette_pair, oracle_runner,
)
from tools.native_ready.formats.records import decode_car, decode_replay

ROOT = Path(__file__).resolve().parents[1]
ASSETS = Path(os.environ.get("STUNTS_ASSETS", ROOT / "assets"))
LOCKED = ("MCGA.HDR", "MCGA.DIF", "MCGA.COD", "EGA.CMN")


def archive(entries):
    rows = []
    offset = 0
    for name, data in entries:
        rows.append(Entry(name, offset, data))
        offset += len(data)
    return encode_archive(Archive(0, tuple(rows)))


def sprite(width, height, pixels):
    return struct.pack("<HHhhhh", width, height, 0, 0, 0, 0) + bytes(4) + pixels


def inventory_prerequisite_failure():
    if not ASSETS.is_dir():
        return "local game assets are absent"
    files = {path.name.upper() for path in ASSETS.iterdir() if path.is_file()}
    for basename, suffixes in (
            ("GAME", (".RES", ".PRE")),
            ("GAME1", SHAPE3D_EXTENSIONS), ("GAME2", SHAPE3D_EXTENSIONS)):
        if not any((basename + suffix).upper() in files for suffix in suffixes):
            return f"required {basename} archive is absent"
    replay_path = ASSETS / "DEFAULT.RPL"
    if not replay_path.is_file():
        return "DEFAULT.RPL is absent"
    replay = decode_replay(replay_path.read_bytes())
    player = replay.player_car.decode("ascii").upper()
    if replay.opponent_type == 0:
        available = sorted(name[3:7] for name in files
                           if re.fullmatch(r"CAR[A-Z0-9]{4}\.RES", name))
        second = next((name for name in available if name != player), None)
        if second is None:
            return "two installed CAR{id}.RES files are required for an absent opponent"
    else:
        second = replay.opponent_car.decode("ascii").upper()
    for car_id in (player, second):
        if not any(f"CAR{car_id}{suffix}" in files for suffix in (".RES", ".PRE")):
            return f"CAR{car_id}.RES/PRE is absent"
        if not any(f"ST{car_id}{suffix}" in files for suffix in SHAPE3D_EXTENSIONS):
            return f"ST{car_id} 3D archive is absent"
        for dashboard in ("STDA", "STDB"):
            if not any(f"{dashboard}{car_id}{suffix}" in files for suffix in SHAPE2D_EXTENSIONS):
                return f"{dashboard}{car_id} 2D archive is absent"
    for driver in ("AD15", "PC15"):
        if driver + ".DRV" not in files:
            return f"{driver}.DRV is absent"
        for base, family in (("eng1", "voice"), ("skidms", "voice"), ("eng", "sfx"),
                             *((song, "song") for song in DRIVER_SONGS)):
            candidates = _audio_candidates(base, family, driver[:2], extension_mode=False)
            if choose_file(ASSETS, candidates)[0] is None:
                return f"{driver} {base} bank is absent"
    return None


class FormatDependencyTests(unittest.TestCase):
    def test_six_signed_factors_keep_the_raw_trailing_bytes(self):
        raw = bytearray(0x308)
        struct.pack_into("<h", raw, 0xA4, 512)
        factors = (0, 256, 192, 64, 128, -19)
        struct.pack_into("<6h", raw, 0xB4, *factors)
        tail = bytes.fromhex("a0 a1 a2 a3 a4 a5 a6 a7")
        raw[0xC0:0xC8] = tail

        decoded = decode_car(bytes(raw))
        self.assertEqual(decoded.surface_factors, factors)
        self.assertEqual(decoded.trailing_c0, tail)
        self.assertEqual(decoded.bytes_be, struct.pack("<h", -19) + tail)

        if not all((ASSETS / name).is_file() for name in LOCKED):
            self.skipTest("locked MCGA assets required for original dohandling")
        try:
            grip = compare_mixed_water_grip(bytes(raw), ASSETS)
        except (ImportError, FileNotFoundError) as exc:
            self.skipTest(f"original machine dependency unavailable: {exc}")
        self.assertEqual(grip, {"water_factor": -19, "expected_grip": 749, "original_grip": 749})

    def test_synthetic_shape_extension_order(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            for extension in reversed(SHAPE2D_EXTENSIONS):
                (root / ("STTEST" + extension)).write_bytes(b"")
            path, tried = choose_file(root, ["STTEST" + suffix for suffix in SHAPE2D_EXTENSIONS])
            self.assertEqual(path.name, "STTEST.PVS")
            self.assertEqual(tried, ["STTEST" + suffix for suffix in SHAPE2D_EXTENSIONS])
            path.unlink()
            path, _ = choose_file(root, ["STTEST" + suffix for suffix in SHAPE2D_EXTENSIONS])
            self.assertEqual(path.name, "STTEST.XVS")

    def test_driver_audio_fallback_candidates_follow_signature_mode(self):
        self.assertEqual(_audio_candidates("eng1", "voice", "AD", extension_mode=False)[0],
                         "ADeng1.vce")
        self.assertEqual(_audio_candidates("eng1", "voice", "AD", extension_mode=True)[0],
                         "ADeng1.dvc")
        self.assertEqual(_audio_candidates("eng", "sfx", "AD", extension_mode=False)[0],
                         "ADeng.sfx")
        self.assertEqual(_audio_candidates("eng", "sfx", "AD", extension_mode=True)[0],
                         "ADeng.dsf")

    def test_synthetic_archive_pair_retains_prior_palette_map_on_original(self):
        mapping = bytes(range(20, 36))
        first = archive(((b"!MGA", sprite(0, 0, mapping)),))
        second = archive(((b"test", sprite(1, 1, b"\x03")),))
        if not all((ASSETS / name).is_file() for name in LOCKED):
            self.skipTest("locked MCGA assets required for original palette routines")
        try:
            result = compare_stateful_palette_pair(oracle_runner(ASSETS), first, second)
        except (ImportError, FileNotFoundError) as exc:
            self.skipTest(f"original machine dependency unavailable: {exc}")
        self.assertEqual(result["map"], list(mapping))
        self.assertEqual(result["fallback_first_pixel"], mapping[3])
        self.assertTrue(result["fallback_absent_map_retained"])

    def test_default_and_two_car_resolved_inventory(self):
        missing = inventory_prerequisite_failure()
        if missing:
            self.skipTest(missing)
        report = build_inventory(ASSETS, run_machine=True)
        self.assertEqual(report["schema"], "stunts-native-ready-resolved-assets-v1")
        self.assertEqual(len(report["cars"]), 2)
        for car in report["cars"]:
            self.assertEqual(car["simulation_resource"]["simd"]["byte_extent"], 776)
            self.assertEqual(len(car["simulation_resource"]["surface_factors_i16"]), 6)
            self.assertTrue(car["geometry"]["references"])
            self.assertTrue(car["dashboard"]["std_a"]["references"])
            self.assertTrue(car["dashboard"]["std_b"]["references"])
        self.assertEqual(len(report["world_models"]["resolved_models"]), 116)
        self.assertGreater(report["collision_resources"]["plan"]["byte_extent"], 0)
        self.assertGreater(report["collision_resources"]["wall"]["byte_extent"], 0)
        self.assertEqual(len(report["audio_profiles"]), 2)
        for driver in report["audio_profiles"]:
            self.assertFalse(driver["extension_mode"])
            self.assertEqual(driver["extension_mode_signature"], 0)
            banks = driver["bank_references"]
            self.assertEqual(banks["engine_voice_eng1"]["status"], "resolved")
            self.assertEqual(banks["menu_voice_skidms"]["status"], "resolved")
            self.assertEqual(banks["engine_effect_bank"]["status"], "resolved")
            self.assertTrue(all(song["status"] == "resolved" for song in banks["menu_song_banks"]))
        fixture = report.get("collision_fixture", {})
        if fixture.get("evidence") != "VERIFIED_MACHINE":
            self.skipTest(f"original getpinfo unavailable: {fixture.get('reason', 'not run')}")
        self.assertEqual(fixture["queried_marks"], {"element": 115, "terrain": 6})
        self.assertEqual(fixture["mirror_marks"], {"element": 14, "terrain": 1})
        self.assertEqual(fixture["selected"]["plane_index"], 0)
        self.assertEqual(fixture["selected"]["height_bias"], 452)
        self.assertEqual(fixture["selected"]["contact_surface_class"], 1)
        self.assertEqual(fixture["selected"]["physical_model"], 34)
        self.assertEqual(fixture["selected"]["wall_id"], 146)
        self.assertEqual(fixture["selected"]["wall_height_limit"], 42)
        self.assertEqual(fixture["selected_plan_row"]["row_index"], 0)
        self.assertEqual(fixture["selected_plan_row"]["byte_extent"], 34)
        self.assertEqual(fixture["selected_wall_row"]["row_index"], 146)
        self.assertEqual(fixture["selected_wall_row"]["byte_extent"], 6)
        self.assertEqual(len(fixture["selected_wall_row"]["local_anchor_x_z"]), 2)
        self.assertEqual(fixture["selected"]["wall_facing_angle"],
                         (-fixture["selected_wall_row"]["orientation_i16"]) & 0x3FF)
        self.assertEqual(fixture["selected_wall_row"]["entry_byte_offset"],
                         fixture["wall_entry"]["decoded_file_offset"] + 146 * 6)


if __name__ == "__main__":
    unittest.main()
