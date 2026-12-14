"""Local-resource checks with independent reference results."""

import hashlib
import json
import os
from pathlib import Path
import unittest

from tools.native_ready.formats.archive import decode_archive
from tools.native_ready.formats.audit import decode_all
from tools.native_ready.formats.compression import decompress
from tools.native_ready.formats.graphics import decode_shape3d
from tools.native_ready.formats.records import decode_replay

ASSETS = Path(os.environ.get("STUNTS_ASSETS", Path(__file__).resolve().parents[1] / "assets"))


class LocalFormatsTests(unittest.TestCase):
    def test_available_asset_inventory(self):
        if not ASSETS.is_dir():
            self.skipTest("local game assets are absent")
        report = decode_all(ASSETS)
        if not report["typed"] and not report["errors"]:
            self.skipTest("no local game resources found")
        self.assertEqual(report["errors"], {})
        checks = (
            (".P3S", 14, {"meshes": 197, "primitives": 4601, "vertices": 8885}),
            (".FNT", 3, {"glyphs": 229}),
            (".VCE", 8, {"voices": 105}),
            (".KMS", 4, {"song_events": 4753}),
            (".SFX", 1, {"song_events": 49}),
            (".PLB", 1, {"mt32_patches": 5, "mt32_timbres": 5}),
        )
        for extension, file_count, expected in checks:
            rows = [row for name, row in report["assets"].items()
                    if "/" not in name and Path(name).suffix.upper() == extension]
            if len(rows) == file_count:
                with self.subTest(extension=extension):
                    measured = {key: sum(row["measurements"][key] for row in rows) for key in expected}
                    self.assertEqual(measured, expected)

    def test_reference_mesh_topology_digest(self):
        # Expected values from tools.porting.format_reference.analyze, using its
        # own directory/primitive parser and the same JSON field sequence.
        expected = {
            "TITLE.P3S": "ff99539618916012ddd9f1b2f29f001e8bc8f35d830d652e14a2c9dfb6925c16",
            "GAME1.P3S": "9a8d30fe9dc7f57dc1804994cb4899d8dc2e68b28781b9e19526a07462c82622",
            "STANSX.P3S": "43328a50c689314b51523e2724a9581e24dd99048e437999da08f8c7a2da7a33",
        }
        local = [name for name in expected if (ASSETS / name).is_file()]
        if not local:
            self.skipTest("reference mesh archives are absent")
        for name in local:
            with self.subTest(name=name):
                data = decompress((ASSETS / name).read_bytes())[0]
                view = []
                for entry in decode_archive(data).entries:
                    mesh = decode_shape3d(entry.data)
                    view.append([entry.name.decode("latin1"), len(mesh.vertices), len(mesh.primitives),
                                 mesh.paint_count, [[p.type, p.flags, list(p.materials), list(p.indices)]
                                                    for p in mesh.primitives]])
                digest = hashlib.sha256(json.dumps(view, separators=(",", ":")).encode()).hexdigest()
                self.assertEqual(digest, expected[name])

    def test_default_replay_counts(self):
        replay = ASSETS / "DEFAULT.RPL"
        if not replay.is_file():
            self.skipTest("bundled replay is absent")
        decoded = decode_replay(replay.read_bytes())
        self.assertEqual(len(decoded.inputs), 10646)
        self.assertEqual(sum(bool(value & 0xC0) for value in decoded.inputs), 0)

