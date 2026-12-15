"""Original-machine and native probes for audio order and live replay input."""
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest

TREE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(TREE / "tools/native_ready/audio_input"))
import crash_sequence
import input_policy
import live_input
import sequence_trace
import wrapped_sequence

ROOT = live_input.ROOT
ASSETS = Path(os.environ.get("STUNTS_ASSET_DIR", ROOT / "assets"))
SCRIPT = json.loads((TREE / "docs/native-ready/data/live-input-script.json").read_text())


def original_available():
    return all((ASSETS / file).is_file()
               for file in ("MCGA.HDR", "EGA.CMN", "MCGA.DIF", "MCGA.COD"))


class OriginalWindowsTests(unittest.TestCase):
    def setUp(self):
        if not original_available():
            self.skipTest("local MCGA assets required")

    def machine(self, function, *args):
        try:
            return function(*args)
        except ModuleNotFoundError as error:
            if error.name not in {"unicorn", "capstone"}:
                raise
            self.skipTest(f"{error.name} required")

    def test_locked_live_input_script(self):
        actual = self.machine(lambda: list(live_input.machine(SCRIPT, ASSETS)))
        self.assertEqual(actual, list(live_input.expected(SCRIPT)))

    def test_locked_wrapped_track_reference_and_chunk_completion(self):
        self.assertEqual(self.machine(wrapped_sequence.machine, ASSETS), wrapped_sequence.EXPECTED)


    def test_locked_pc15_crash_cursor_and_driver_requests(self):
        if not all((ASSETS / file).is_file() for file in ("PCENG1.VCE", "GEENG.SFX")):
            self.skipTest("local PC15 crash voice and SFX banks required")
        report = self.machine(crash_sequence.machine, ASSETS)
        self.assertEqual(report["counts"], {
            0x30: 131, 0x21: 1, 0x09: 1, 0x27: 130, 0x0C: 1, 0x0F: 1, 0x1E: 1,
        })
        start, first_poll, last_wait, completion = report["boundary"]
        self.assertEqual((start["before"], start["after"]), ([1738, 0, 0], [1745, 129, 1]))
        self.assertEqual([x["entry"] for x in start["requests"]], [0x30, 0x21, 0x09])
        self.assertEqual(start["requests"][2]["note_velocity"], [60, 127])
        self.assertEqual(first_poll["requests"][0]["entry"], 0x27)
        self.assertEqual(last_wait["after"], [1745, 0, 1])
        self.assertEqual(completion["after"], [None, 0xFFFFFFFF, 0])
        self.assertEqual([x["entry"] for x in completion["requests"]], [0x0C, 0x0F, 0x27, 0x30, 0x1E])


class ShippedBankTests(unittest.TestCase):
    def test_shipped_pc15_crash_track_selects_tone_record(self):
        sys.path.insert(0, str(ROOT))
        from tools.porting.audio_bank import parse_archive, parse_events, parse_header_chunk
        if not all((ASSETS / name).is_file() for name in ("GEENG.SFX", "PCENG1.VCE")):
            self.skipTest("local PC15 crash voice and SFX banks required")
        sfx, voices = ((ASSETS / name).read_bytes() for name in ("GEENG.SFX", "PCENG1.VCE"))
        effect = next(c for c in parse_archive(sfx).chunks if c.name == "CRAS")
        header, track = parse_archive(sfx, effect.start, effect.end).chunks
        instrument_names = parse_header_chunk(sfx, header)["instrument_names"]
        events = parse_events(sfx, track.start + 4, track.end)
        self.assertEqual([event["command"] for event in events], [0xDC, 60, 0xD9])
        self.assertEqual((events[1]["value"], events[2]["delta"]), (130, 130))
        instrument = instrument_names[events[0]["param"]]
        record = next(c for c in parse_archive(voices).chunks if c.name == instrument)
        self.assertEqual((instrument, record.start, voices[record.start + 0x0C]), ("CRAS", 458, 0x60))


class NativeWindowsTests(unittest.TestCase):
    def setUp(self):
        # Default to the gate's production build; a private build may be named instead.
        build = os.getenv("STUNTS_AUDIO_PROBE_BUILD") or str(TREE / "build/sdl3")
        self.build = Path(build).resolve()
        receipt = self.build / "host-build/compile-report.json"
        if not receipt.is_file():
            self.skipTest("generated native audio and race windows required")
        cc = Path(json.loads(receipt.read_text())["compiler"])
        sdk = Path(os.getenv("SDL3_ROOT", "C:/tools/sdl3-3.4.16-i686"))
        if not cc.is_file() or not (sdk / "include/SDL3/SDL.h").is_file():
            self.skipTest("i686 GCC and SDL3 development libraries required")
        # A supplied private build also supplies a private parent for temporary files.
        self.work = Path(self.enterContext(tempfile.TemporaryDirectory(
            prefix="audio-input-test-", dir=self.build.parent))).resolve()

    def test_native_live_input_script(self):
        self.assertEqual(live_input.native(SCRIPT, self.build, self.work),
                         list(live_input.expected(SCRIPT)))

    def test_native_wrapped_track_reference_and_chunk_completion(self):
        self.assertEqual(wrapped_sequence.native(self.build, self.work), wrapped_sequence.EXPECTED)


class InputPolicyTests(unittest.TestCase):
    def test_bounded_axes_and_explicit_pedal_hysteresis(self):
        wheel = input_policy.Axis(-1000, 0, 2000, 20)
        pad = input_policy.Axis(-32768, 0, 32767, 80)
        for axis in (wheel, pad):
            values = [axis.target(raw) for raw in range(-40000, 40001, 31)]
            self.assertEqual((values[0], axis.target(axis.center), values[-1]), (-127, 0, 127))
            self.assertEqual(values, sorted(values))
        self.assertEqual([wheel.target(raw) for raw in (-20, 40, -510, 1020)], [0, 0, -64, 64])
        self.assertEqual([input_policy.pedal(raw, 100, -100) for raw in (200, 100, 0, -100, -200)],
                         [0, 0, 512, 1024, 1024])
        self.assertEqual([input_policy.pedal_latch(x, active)
                          for x, active in ((204, False), (205, False), (154, True), (153, True))],
                         [False, True, True, False])
        with self.assertRaises(ValueError):
            input_policy.Axis(0, 0, 1, 0)
        with self.assertRaises(ValueError):
            input_policy.pedal(0, 0, 0)


if __name__ == "__main__":
    unittest.main()

