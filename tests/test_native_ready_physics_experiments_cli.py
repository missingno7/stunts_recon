from __future__ import annotations

import contextlib
import io
from pathlib import Path
import tempfile
import unittest

from tools.native_ready.physics_experiments.runner import main


class PhysicsExperimentsCliTests(unittest.TestCase):
    def test_list_accepts_output_outside_default_scratch(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            assets = root / "assets"
            assets.mkdir()
            (assets / "CARCOUN.RES").write_bytes(b"")
            output = root / "elsewhere" / "listed"
            stdout = io.StringIO()
            with contextlib.redirect_stdout(stdout):
                code = main(["--assets", str(assets), "--out", str(output), "--list",
                             "--case", "longitudinal-pavement-coun-automatic-20"])
            self.assertEqual(code, 0)
            self.assertEqual(stdout.getvalue().strip(), "longitudinal-pavement-coun-automatic-20")
            self.assertFalse(output.exists())


if __name__ == "__main__":
    unittest.main()
