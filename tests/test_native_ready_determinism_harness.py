from __future__ import annotations

import json
import os
from pathlib import Path
import tempfile
import unittest

from tools.native_ready.determinism.harness import (
    CORE_SIZE, PREFIX, ROOT, WORK, compare, digest, layout, read_rows, read_tape, run,
    value_at,
)


class DeterminismFormatTests(unittest.TestCase):
    def test_domain_hash_excludes_camera_audio_and_opaque_bytes(self):
        fields, size = layout("GAMESTATE")
        self.assertEqual(size, CORE_SIZE)
        names = {field.name: field for field in fields}
        self.assertEqual(names["game_frame"].offset, 0x140)
        self.assertEqual(names["game_debris_vertical_step[1]"].width, 2)
        row = dict(step=1, input=1, tick=2, core=bytes(size).hex(), kevin="010203040506",
                   race=[0] * 6)
        changed = bytearray(size)
        for name in ("game_chase_camera_prev[0].y", "playerstate.car_audio_flags",
                     "opponentstate.field_BA", "field_45F"):
            changed[names[name].offset] = 15
        alternate = dict(row, core=changed.hex())
        self.assertEqual(digest(row, "gameplay"), digest(alternate, "gameplay"))
        self.assertNotEqual(digest(row, "state"), digest(alternate, "state"))
        self.assertNotEqual(digest(row, "raw"), digest(alternate, "raw"))
        self.assertNotEqual(digest(row, "continuation"),
                            digest(dict(row, kevin="010203040507"), "continuation"))

    def test_comparison_identifies_field_and_surrounding_steps(self):
        rpm = next(f for f in layout("GAMESTATE")[0] if f.name == "playerstate.car_currpm")

        def records(change):
            for step in (1, 2, 3):
                state = bytearray(CORE_SIZE)
                state[0x140] = step
                if step == 2:
                    state[rpm.offset:rpm.offset + 2] = change.to_bytes(2, "little")
                yield dict(step=step, input=1, tick=step, core=state.hex(),
                           kevin="010203040506", race=[0] * 6)

        with tempfile.TemporaryDirectory() as temporary:
            left, right = (Path(temporary) / name for name in ("left", "right"))
            for path, value in ((left, 1000), (right, 1001)):
                path.write_text("".join(json.dumps(row) + "\n" for row in records(value)))
            result = compare(left, right, radius=1)
            self.assertEqual(result["first_difference"],
                             dict(step=2, field=rpm.name, left=1000, right=1001))
            self.assertEqual([row["step"] for row in result["neighbours"]["left"]], [1, 2, 3])

    def test_control_tape_preserves_header_and_track(self):
        with tempfile.TemporaryDirectory() as temporary:
            tape = Path(temporary) / "tape.rpl"
            inputs = Path(temporary) / "inputs.json"
            prefix = bytearray(PREFIX)
            prefix[22] = 20
            prefix[24] = 1
            tape.write_bytes(prefix + b"\x00")
            inputs.write_text("[0,1,69,255]")
            encoded = read_tape(tape, inputs)
            self.assertEqual(encoded[:24], prefix[:24])
            self.assertEqual(encoded[24:26], b"\x04\x00")
            self.assertEqual(encoded[26:PREFIX], prefix[26:])
            self.assertEqual(encoded[PREFIX:], b"\x00\x01\x45\xff")
            inputs.write_text("[true]")
            with self.assertRaises(ValueError):
                read_tape(tape, inputs)


class DeterminismPortTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.exe = Path(os.environ.get("STUNTS_TEST_EXECUTABLE", ROOT / "build/sdl3/stunts.exe"))
        cls.replay = ROOT / "assets/DEFAULT.RPL"
        if not (cls.exe.is_file() and (cls.exe.parent / "SDL3.dll").is_file()
                and cls.replay.is_file() and (ROOT / "assets/FONTDEF.FNT").is_file()):
            raise unittest.SkipTest("requires isolated SDL3 build and local Stunts assets")

    def setUp(self):
        temporary = tempfile.TemporaryDirectory(dir=WORK if WORK.is_dir() else None)
        self.addCleanup(temporary.cleanup)
        self.directory = Path(temporary.name)

    def test_direct_and_draw_skipping_follow_normal_playback(self):
        normal = run(self.exe, self.replay, self.directory / "normal", steps=32, mode="race")
        skipped = run(self.exe, self.replay, self.directory / "skip", steps=32, mode="race",
                      draw_every=0, audio="pc15")
        direct = run(self.exe, self.replay, self.directory / "direct", steps=32)
        self.assertGreater(normal["guest_draws"], 0)
        self.assertEqual(skipped["guest_draws"], 0)
        self.assertEqual(direct["first_tick"], direct["last_tick"])
        for case in ("skip", "direct"):
            result = compare(self.directory / "normal/steps.jsonl",
                             self.directory / case / "steps.jsonl", profile="continuation")
            self.assertTrue(result["equal"], result)
            self.assertEqual(result["steps_compared"], 32)

    def test_mid_crash_resume_requires_live_seed_for_continuation(self):
        inputs = self.directory / "crash-inputs.json"
        prefix = self.replay.read_bytes()[PREFIX:PREFIX + 300]
        inputs.write_text(json.dumps(list(prefix) + [1] * 350))
        baseline = self.directory / "baseline"
        run(self.exe, self.replay, baseline, inputs=inputs, steps=620, save_at=580)
        reference = baseline / "steps.jsonl"
        step_580 = next(row for row in read_rows(reference) if row["step"] == 580)
        self.assertEqual(value_at(step_580, "playerstate.car_crashBmpFlag", "state"), 1)
        self.assertNotEqual(bytes.fromhex(step_580["core"])[0x3ee:0x3f4],
                            bytes.fromhex(step_580["kevin"]))
        for restore in ("core", "checkpoint", "rng", "race"):
            with self.subTest(restore=restore):
                output = self.directory / restore
                run(self.exe, self.replay, output, inputs=inputs, steps=620,
                    load=baseline / "snapshot.bin", restore=restore)
                result = compare(reference, output / "steps.jsonl", profile="continuation", start=581)
                self.assertEqual(result["equal"], restore in ("rng", "race"), result)
                if not result["equal"]:
                    self.assertEqual(result["first_difference"]["step"], 581)
                    self.assertTrue(result["first_difference"]["field"].startswith("kevin_live["))

    def test_waiting_gate_resume_requires_saved_angle(self):
        inputs = self.directory / "stage-inputs.json"
        inputs.write_text(json.dumps([0] * 60))
        reference = self.directory / "stage"
        run(self.exe, self.replay, reference, inputs=inputs, mode="stage",
            steps=60, save_at=48)
        for restore in ("phase", "angle"):
            with self.subTest(restore=restore):
                output = self.directory / restore
                run(self.exe, self.replay, output, inputs=inputs, mode="stage",
                    steps=60, load=reference / "snapshot.bin", restore=restore)
                result = compare(reference / "steps.jsonl", output / "steps.jsonl",
                                 start=49)
                if restore == "phase":
                    self.assertFalse(result["equal"], result)
                    change = result["first_difference"]
                    self.assertEqual((change["step"], change["field"]), (49, "game_speed_frame_sum"))
                    self.assertGreater(change["left"], change["right"])
                else:
                    self.assertTrue(result["equal"], result)
