"""Opt-in check of paired original/port audio captures (not part of the gate).

The captures come from DOSBox-X observer runs described in
docs/native-ready/audio-and-input.md. Name them with STUNTS_AUDIO_OPPONENT_CAPTURE
and STUNTS_AUDIO_CRASH_CAPTURE, then run:
    python tools/native_ready/audio_input/verify_captures.py -v
"""
import os
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import sequence_trace


class CaptureTests(unittest.TestCase):
    def case(self, variable):
        path = os.getenv(variable)
        if not path or not Path(path).is_dir():
            self.skipTest(f"{variable} must name the paired capture directory")
        return Path(path)

    def test_opponent_clock_is_shared_by_the_two_targets(self):
        report = sequence_trace.paired(self.case("STUNTS_AUDIO_OPPONENT_CAPTURE"), sequence_trace.opponent)
        dos, port = (report[key] for key in ("original", "port"))
        self.assertEqual(len(dos["targets"]), 14)
        self.assertEqual(len(port["targets"]), 14)
        self.assertEqual([x["words"][:8] for x in dos["targets"]],
                         [x["words"][:8] for x in port["targets"]])
        for rows, first in ((dos["targets"], 57), (port["targets"], 63)):
            self.assertEqual([r["words"][-1] for r in rows], [first] * 2 + [5] * 12)
        self.assertTrue(all(r["words"][-1] == r["callback_count"] for r in dos["targets"]))
        self.assertEqual([(r["voice"], r["chunk"]) for r in dos["starts"]], [(1, 16), (2, 17)])
        self.assertEqual([(r["voice"], r["chunk"]) for r in port["starts"]], [(1, 16), (2, 17)])
        self.assertEqual(dos["starts"][1]["raw_tick"] - dos["starts"][0]["raw_tick"], 1)
        self.assertEqual(port["starts"][1]["raw_tick"] - port["starts"][0]["raw_tick"], 0)

    def test_pc15_crash_bind_start_poll_and_release(self):
        report = sequence_trace.paired(self.case("STUNTS_AUDIO_CRASH_CAPTURE"), sequence_trace.crash)
        for side, result in report.items():
            for kind, entry in (("bind", 0x21), ("start", 0x09), ("first_poll", 0x27),
                                ("release", 0x0C), ("clear", 0x0F)):
                row = result[kind]
                self.assertEqual((row["entry"], row["voice"], row["chunk"]), (entry, 5, 19))
                self.assertEqual((row["resource"]["name"], row["resource"]["offset"]), ("PCENG1.VCE", 458))
            start = result["start"]
            arguments = start["stack_u16"] if side == "original" else start["arguments_u16"]
            indices = (0, 3, 4) if side == "original" else (0, 1, 2)
            self.assertEqual([arguments[index] for index in indices], [5, 60, 127])
            self.assertEqual(result["first_poll"]["raw_tick"] - start["raw_tick"], 1)
            self.assertEqual(result["poll_count"], 130)
            self.assertEqual(result["elapsed_to_release"], 130)
            self.assertEqual(result["first_targets"][0]["words"][-1], 5)
        events = report["port"]["stream"]
        self.assertEqual([(row["command"], row["resource"]["offset"], row["delta"])
                          for row in events if row["kind"] == "chunk_event"],
                         [(0xDC, 1738, 0), (60, 1741, 0), (0xD9, 1745, 130)])
        self.assertEqual(events[-1]["values_u32"], [0xD9, 0])


if __name__ == "__main__":
    unittest.main()
