from __future__ import annotations

from contextlib import redirect_stdout
from io import StringIO
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

from tools.native_ready.determinism import checkpoint_window, controller, harness


WORK = harness.ROOT / "build/workers/nr-closure"


class ControllerToolTests(unittest.TestCase):
    def test_exe_option_before_and_after_subcommand(self):
        executable = Path("unit-build/stunts.exe")
        for args in (
            ["--exe", str(executable), "run", "fixture.rpl", "out"],
            ["run", "fixture.rpl", "out", "--exe", str(executable)],
        ):
            with (
                self.subTest(args=args),
                patch.object(sys, "argv", ["determinism", *args]),
                patch.object(harness, "run", return_value={}) as run,
                redirect_stdout(StringIO()),
            ):
                self.assertEqual(harness.main(), 0)
                self.assertEqual(run.call_args.kwargs["executable"], executable)
                self.assertEqual(run.call_args.kwargs["mode"], "direct")

    def test_original_checkpoint_and_tape_guards(self):
        assets = harness.ROOT / "assets"
        deps = harness.ROOT / "build/python"
        required = ("MCGA.HDR", "EGA.CMN", "MCGA.DIF", "MCGA.COD")
        if not all((assets / name).is_file() for name in required) or not (deps / "unicorn").is_dir():
            self.skipTest("requires the local locked DOS assets and Unicorn")
        result = checkpoint_window.probe(assets)
        writes = result["writes_beyond_dos_allocation"]
        self.assertEqual(writes[0], [20, 6000, 22400, 23520])
        self.assertEqual(writes[-1], [39, 11700, 43680, 44800])
        self.assertEqual(len(writes), 20)
        self.assertTrue(result["outer_guards_unchanged"])
        self.assertTrue(result["prompt_leaves_tape_and_ring_intact"])
        self.assertEqual(result["backward_seek_at_6000"], {"slot": 19, "restored_frame": 5700})
        self.assertEqual(result["compaction"]["true_frame"], 12000)
        self.assertEqual(result["compaction"]["recorded"], 11701)
        self.assertEqual(result["compaction"]["first_commit"]["true_frame"], 12001)


class ControllerPortTests(unittest.TestCase):
    def test_stage_extent_is_discarded_before_first_live_analog_commit(self):
        exe = Path(os.environ.get("STUNTS_TEST_EXECUTABLE", harness.ROOT / "build/sdl3/stunts.exe")).resolve()
        gdb = Path(os.environ.get("STUNTS_TEST_GDB", controller.GDB)).resolve()
        assets = harness.ROOT / "assets"
        if not (exe.is_file() and (exe.parent / "SDL3.dll").is_file() and gdb.is_file()
                and (assets / "DEFAULT.TRK").is_file() and (assets / "FONTDEF.FNT").is_file()):
            self.skipTest("requires the SDL3 executable, GDB and local game assets")
        temp_root = WORK if WORK.is_dir() else None
        with tempfile.TemporaryDirectory(dir=temp_root) as tmp:
            root = Path(tmp).resolve()
            script = root / "input.json"
            controller.live_script(script)
            controller.native_capture(root / "native", script, exe, gdb, assets)
            rows, seeks = controller.steps(controller.native_rows(root / "native"))
            first = next(i for i, row in enumerate(rows) if row["mode"] == 0)
            self.assertGreater(first, 48)
            self.assertEqual(rows[first - 1]["mode"], 1)
            actual = rows[first]
            self.assertEqual((actual["step"], actual["tmr2"], actual["recorded"]), (1, 1, 1))
            self.assertEqual((actual["input"], actual["checkpoint"], actual["kevin"]),
                             (5, 0, "522fa92b974f"))
            self.assertEqual(harness.digest(actual, "raw"),
                             "2027f27ad362e559d181f45cc3fc6b6f38509222e0aa16ac6c97c70c49811d83")
            self.assertEqual([(seek["target"], seek["first_old_frame"], seek["slot"]) for seek in seeks],
                             [(620, 600, 1), (619, 600, 1)])
            saved = harness.read_tape(root / "native/saves/closure.rpl")
            self.assertEqual(len(saved) - harness.PREFIX, 637)
