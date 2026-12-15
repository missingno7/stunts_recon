from __future__ import annotations

import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from tools.native_ready.coverage.batch import original_timed_out, retry_timeout
from tools.porting import replay_corpus


class CoverageBatchTests(unittest.TestCase):
    def test_internal_safety_exit_is_detected_without_dosbox(self):
        with tempfile.TemporaryDirectory() as directory:
            location = Path(directory)
            (location / "original").mkdir()
            (location / "original" / "acceptance.log").write_text(
                "observer started\n180000.000000 exit\n", encoding="utf-8")
            self.assertTrue(original_timed_out(location))

    def test_host_timeout_receipt_is_detected_and_clean_run_is_not(self):
        with tempfile.TemporaryDirectory() as directory:
            location = Path(directory)
            original = location / "original"
            original.mkdir()
            (original / "receipt.json").write_text(json.dumps({"returncode": -1}), encoding="utf-8")
            self.assertTrue(original_timed_out(location))
            (original / "receipt.json").write_text(json.dumps({"returncode": 0}), encoding="utf-8")
            self.assertFalse(original_timed_out(location))

    def test_retry_timeout_is_bounded_and_validated(self):
        self.assertEqual(retry_timeout(180), 360)
        self.assertEqual(retry_timeout(420), 840)
        self.assertEqual(retry_timeout(700), 900)
        with self.assertRaises(ValueError):
            retry_timeout(901)

    def test_missing_native_trace_records_exit_status_without_dosbox(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            exe = root / "stunts.exe"
            exe.write_bytes(b"stub executable")
            (exe.parent / "runtime" / "assets").mkdir(parents=True)
            replay = root / "input.rpl"
            replay.write_bytes(b"replay")
            script = root / "input.json"
            script.write_text("{}", encoding="utf-8")
            out = root / "capture"
            with patch.object(replay_corpus.subprocess, "run", return_value=subprocess.CompletedProcess([], 7)) as run:
                with self.assertRaisesRegex(RuntimeError, "trace=False"):
                    replay_corpus.run_port(out, script, replay, 1, 100, executable=exe)
            status = json.loads((out / "timing.json").read_text(encoding="utf-8"))
            self.assertEqual(status["returncode"], 7)
            self.assertFalse(status["trace_exists"])
            self.assertEqual(status["status"], "failed")
            self.assertEqual(run.call_args.kwargs["creationflags"],
                             getattr(subprocess, "CREATE_NO_WINDOW", 0))


if __name__ == "__main__":
    unittest.main()
