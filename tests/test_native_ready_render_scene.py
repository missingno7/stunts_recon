"""Check camera-independent placement and concrete coplanar asset witnesses."""
from __future__ import annotations

from collections import Counter
import os
from pathlib import Path
import struct
import unittest

from tools.native_ready.render.scene_dump import Catalog, Row, build_static_scene, load_catalog
from tools.porting.diffharness.oracle import DEFAULT_ASSETS, OracleImage
from tools.porting.format_reference import decompress, parse_archive, parse_shape3d_chunk, parse_track

ASSETS = Path(os.environ.get("STUNTS_ASSET_DIR", DEFAULT_ASSETS))


def shape_chunk(assets, archive, name):
    blob, _ = decompress((assets / archive).read_bytes())
    entry, = (entry for entry in parse_archive(blob)["entries"] if entry["name"] == name)
    return blob[entry["start"]:entry["end"]]


def horizontal_face(chunk, ordinal):
    shape = parse_shape3d_chunk(chunk)
    record = shape["primitive_records"][ordinal]
    vertices = [struct.unpack_from("<3h", chunk, 4 + 6 * index)
                for index in record["vertex_indices"]]
    heights = {pt[1] for pt in vertices}
    if len(heights) != 1 or not 3 <= record["type"] <= 10:
        raise ValueError(f"primitive {ordinal} is not a horizontal face")
    return vertices, record


def strictly_inside_xz(vertices, point):
    """The named stock witnesses are convex; require strict edge halfplanes."""
    x, z = point
    crosses = [(b[0] - a[0]) * (z - a[2]) - (b[2] - a[2]) * (x - a[0])
               for a, b in zip(vertices, vertices[1:] + vertices[:1])]
    return all(v > 0 for v in crosses) or all(v < 0 for v in crosses)


class SceneTests(unittest.TestCase):
    def require(self, *files):
        if not all((ASSETS / file).is_file() for file in files):
            self.skipTest("local original assets are absent")

    def test_synthetic_multicell_anchor_and_continuation_validation(self):
        rows = [Row(0, None, None, 0, 0, 0, 0)] * 247
        rows[1] = Row(256, 0, 1, 0, 0, 1, 3)
        names = ("body", "zobj") + ("",) * 41 + ("high",)
        catalog = Catalog(tuple(rows), names, 450, (214, 215) * 4, (0,) * 8)
        elements = bytearray(901)
        terrain = bytearray(901)

        def put(col, row, code):
            elements[(29 - row) * 30 + col] = code

        put(2, 3, 1)
        put(3, 3, 0xFF)
        put(2, 4, 0xFE)
        put(3, 4, 0xFD)
        terrain[3 * 30 + 2] = 6
        track = {"element_plane": elements, "terrain_plane": terrain}
        scene = build_static_scene(track, catalog)
        base, = (i for i in scene if i.kind == "road_or_scenery")
        self.assertEqual((base.tile, base.position, base.yaw, base.mesh_high, base.mesh_low),
                         ((2, 3), (3072, 450, 26624), 256, "body", "zobj"))
        self.assertEqual({i.position for i in scene if i.kind == "hill_support"},
                         {(2560, 450, 27136), (3584, 450, 27136),
                          (2560, 450, 26112), (3584, 450, 26112)})
        put(3, 4, 0)
        with self.assertRaisesRegex(ValueError, "missing continuation marker"):
            build_static_scene(track, catalog)

    def test_default_track_static_instances(self):
        self.require("DEFAULT.TRK", "MCGA.HDR", "MCGA.DIF", "MCGA.COD", "EGA.CMN")
        scene = build_static_scene(parse_track((ASSETS / "DEFAULT.TRK").read_bytes()),
                                   load_catalog(OracleImage.load(ASSETS)))
        self.assertEqual(Counter(i.kind for i in scene),
                         {"boundary": 116, "hill_support": 11, "terrain": 60,
                          "overlay": 8, "road_or_scenery": 138})
        corner, = (i for i in scene if i.kind == "boundary" and i.tile == (29, 0))
        self.assertEqual((corner.row, corner.mesh_high, corner.mesh_low, corner.position),
                         (215, "cfen", "zcfe", (30208, 0, 30208)))
        raised = [i for i in scene if i.tile == (7, 16)]
        self.assertEqual([(i.kind, i.mesh_high, i.position, i.keep_insertion) for i in raised],
                         [("hill_support", "high", (7680, 450, 13824), True),
                          ("overlay", "road", (7680, 450, 13824), True),
                          ("road_or_scenery", "barr", (7680, 450, 13824), False)])
        loop, = (i for i in scene if i.tile == (22, 19) and i.mesh_high == "loop")
        self.assertEqual(loop.position, (23040, 0, 10240))
        self.assertEqual(loop.mesh_low, "zloo")

    def test_stock_centerline_road_and_hill_support_share_depth(self):
        self.require("GAME1.P3S", "GAME2.P3S")
        road = shape_chunk(ASSETS, "GAME1.P3S", "road")
        high = shape_chunk(ASSETS, "GAME2.P3S", "high")
        hill_top, hill = horizontal_face(high, 0)
        pavement, road_fill = horizontal_face(road, 0)
        stripe, marking = horizontal_face(road, 1)
        self.assertEqual({y for _, y, _ in hill_top + pavement + stripe}, {0})
        self.assertEqual([hill["materials"][0], road_fill["materials"][0], marking["materials"][0]],
                         [101, 19, 21])
        self.assertEqual(marking["flags"] & 3, 3)
        for points in (hill_top, pavement, stripe):
            self.assertTrue(strictly_inside_xz(points, (0, -470)))

    def test_stock_pipe_floor_and_markings_share_depth(self):
        self.require("GAME1.P3S")
        pipe = shape_chunk(ASSETS, "GAME1.P3S", "pipe")
        pavement, road_fill = horizontal_face(pipe, 4)
        stripe, marking = horizontal_face(pipe, 5)
        self.assertEqual({y for _, y, _ in pavement + stripe}, {0})
        self.assertEqual((road_fill["materials"][0], marking["materials"][0]), (19, 21))
        self.assertEqual(marking["flags"] & 3, 3)
        self.assertTrue(strictly_inside_xz(pavement, (0, -470)))
        self.assertTrue(strictly_inside_xz(stripe, (0, -470)))


if __name__ == "__main__":
    unittest.main()
