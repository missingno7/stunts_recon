from collections import Counter
import os
from pathlib import Path
import unittest

from tools.native_ready.track.catalog import ROOT, build_catalog
from tools.native_ready.track.model import (
    CELLS, PLANE, SIZE, Track, TrackError, catalog, compile_route,
    logical_elements, placement_errors, terrain_errors, world_cell,
)
from tools.porting.format_reference import parse_track


def make_track(elements=(), terrains=()):
    data = bytearray(SIZE)
    for x, row, code in elements:
        data[30 * (29 - row) + x] = code
    for x, row, code in terrains:
        data[PLANE + 30 * row + x] = code
    data[CELLS], data[-1] = 3, 0xD5
    return Track.from_bytes(data)


class TrackModelTest(unittest.TestCase):
    def test_round_trip_and_asymmetric_rows(self):
        track = make_track([(4, 3, 0x24)], [(4, 3, 6), (4, 26, 1)])
        self.assertEqual(len(track.to_bytes()), SIZE)
        self.assertEqual(track.element_plane[26 * 30 + 4], 0x24)
        self.assertEqual(track.terrain_plane[3 * 30 + 4], 6)
        self.assertEqual(track.cell(4, 3), (0x24, 6))
        self.assertEqual(track.cell(4, 26), (0, 1))
        self.assertEqual((track.scenery, track.terrain_trailer), (3, 0xD5))
        self.assertEqual(world_cell(4 * 1024 + 512, 26 * 1024 + 512), (4, 3))
        self.assertEqual(world_cell(-1, 0), (-1, 29))
        with self.assertRaises(IndexError):
            track.cell(-1, 0)
        with self.assertRaises(TrackError):
            Track.from_bytes(track.to_bytes() + b"\x00")

    def test_parse_distinguishes_terrain_range_and_transition(self):
        self.assertEqual(terrain_errors(make_track(terrains=[(0, 0, 1)])), [])
        self.assertEqual(terrain_errors(make_track(terrains=[(0, 0, 19)]))[0].cell, (0, 0))
        errors = terrain_errors(make_track(terrains=[(4, 8, 6)]))
        self.assertEqual(len(errors), 4)
        self.assertTrue(all(error.code == 11 for error in errors))

    def test_footprint_geometry_and_editor_rule(self):
        track = make_track([(9, 15, 0x0B), (10, 15, 255), (9, 16, 254), (10, 16, 253)],
                           [(10, 16, 1)])
        elements, owners, issues = logical_elements(track)
        self.assertEqual(issues, [])
        self.assertEqual(owners[(10, 16)], (9, 15))
        self.assertEqual(elements[(9, 15)].origin, (10240, 0, 14336))
        self.assertEqual(placement_errors(track, owners)[0].code, 12)
        _, _, broken = logical_elements(make_track([(29, 29, 0x0B), (0, 0, 253)]))
        self.assertEqual(len(broken), 4)

    def test_continuation_does_not_wrap(self):
        track = make_track([(0, 0, 0xFF), (29, 1, 0x41)])
        _, owners, issues = logical_elements(track)
        self.assertNotIn((0, 0), owners)
        self.assertEqual(len(issues), 2)

    def test_independent_rectangular_route(self):
        track = make_track([(10, 10, 1), (10, 9, 6), (11, 9, 7),
                            (11, 10, 4), (11, 11, 9), (10, 11, 8)])
        route = compile_route(track)
        self.assertEqual([n.cell for n in route.nodes],
                         [(10, 10), (10, 9), (11, 9), (11, 10), (11, 11), (10, 11)])
        self.assertEqual([n.following for n in route.nodes], [1, 2, 3, 4, 5, 0])
        self.assertEqual([n.reversed for n in route.nodes], [False, True, True, True, True, True])
        self.assertEqual(route.signs, ())
        self.assertEqual([s.node for s in route.samples], [0, 3])
        self.assertEqual(route.start_heading, 0)
        for starts, code in [([], 1), ([(0, 0, 1), (29, 29, 1)], 3), ([(0, 0, 1)], 7)]:
            with self.subTest(starts=starts), self.assertRaises(TrackError) as context:
                compile_route(make_track(starts))
            self.assertEqual(context.exception.code, code)

    def test_catalog_matches_source_indices(self):
        data = catalog()
        rebuilt = json_compatible(build_catalog())
        self.assertEqual(data, rebuilt)
        self.assertEqual(data["render_alias_indices"]["215"], {"terrain_descriptor": 0})
        self.assertEqual(data["terrain"][10]["shapes"], ["goup", "goup"])
        self.assertEqual(data["route_rows"][104]["reverse_path_ref"], ["shapedata42_10", 1086])
        self.assertTrue(any(row["route_rows"] == [10, 11] for row in data["elements_and_internal_descriptors"]))

    def test_all_local_trks_round_trip_and_validate(self):
        assets = Path(os.environ.get("STUNTS_ASSET_DIR", ROOT / "assets"))
        paths = sorted(p for p in assets.rglob("*") if p.is_file() and p.suffix.lower() == ".trk")
        if not paths:
            self.skipTest("local TRK assets unavailable")
        counts = Counter()
        for path in paths:
            with self.subTest(track=path.name):
                original = path.read_bytes()
                legacy = parse_track(original)
                track = Track.from_bytes(original)
                self.assertEqual(track.to_bytes(), original)
                self.assertEqual(track.element_plane, legacy["element_plane"])
                self.assertEqual(track.terrain_plane, legacy["terrain_plane"])
                self.assertEqual(terrain_errors(track), [])
                elements, owners, issues = logical_elements(track)
                self.assertEqual(issues, [])
                self.assertEqual(placement_errors(track, owners), [])
                route = compile_route(track)
                self.assertTrue(route.nodes)
                self.assertEqual(route.nodes[0].cell, route.start)
                self.assertTrue(all(n.cell in elements for n in route.nodes))
                self.assertTrue(any(n.following == 0 or n.secondary == 0 for n in route.nodes))
                counts["nodes"] += len(route.nodes)
        self.assertGreaterEqual(counts["nodes"], len(paths))


def json_compatible(value):
    import json
    return json.loads(json.dumps(value))


if __name__ == "__main__":
    unittest.main()
