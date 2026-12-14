from __future__ import annotations

import copy
import hashlib
import tempfile
import struct
import unittest
from pathlib import Path

from tools.native_ready.physics_experiments.fixtures import import_replay, replay_bytes, track_bytes
from tools.native_ready.physics_experiments.runner import ROOT, compare_states
from tools.native_ready.physics_experiments.schema import (
    SCHEMA, expand_packed, expand_phases, input_steps, make_case, validate,
)
from tools.native_ready.physics_experiments.suite import make_suite
from tools.native_ready.physics_experiments.trajectory import decode, field_layout, trajectory


class SchemaTests(unittest.TestCase):
    def setUp(self):
        self.suite = make_suite(["COUN"])
        self.case = self.suite["experiments"][0]

    def test_exact_step_mapping_and_control_encodings(self):
        case = make_case("control", "COUN", "pavement", "manual", 20,
                         [["launch", 100, ["throttle", "shift_up"]],
                          ["turn", 200, ["steer_left"]],
                          ["brake", 100, ["brake"]]],
                         ["straight"])
        steps = list(input_steps(case))
        self.assertEqual(len(steps), 8)
        self.assertEqual(steps[:2], [("launch", ["throttle", "shift_up"])] * 2)
        track = track_bytes(self.suite["tracks"]["pavement"], Path("."))
        replay = replay_bytes(case, track)
        self.assertEqual(replay[:7], b"COUN\x00\x00\x00")
        self.assertEqual(struct.unpack_from("<HH", replay, 22), (20, 8))
        self.assertEqual(replay[26:1828], track)
        self.assertEqual(replay[1828:], bytes([17, 17, 8, 8, 8, 8, 2, 2]))
        self.assertEqual(len(track), 1802)
        self.assertEqual(track[2 * 30 + 7], 1)
        self.assertEqual(track[1 * 30 + 7], 8)
        self.assertEqual(track[28 * 30 + 7], 6)
        self.assertEqual(set(track[900:]), {0})

    def test_rejects_misaligned_time_conflicts_and_duplicate_cases(self):
        with self.assertRaisesRegex(ValueError, "whole number"):
            expand_phases([["off", 101, []]], 20)
        case = copy.deepcopy(self.case)
        case["timeline"][0]["controls"] = ["steer_left", "steer_right"]
        suite = dict(schema=SCHEMA, experiments=[case], tracks=self.suite["tracks"])
        with self.assertRaisesRegex(ValueError, "conflicting"):
            validate(suite)
        suite["experiments"] = [self.case, self.case]
        with self.assertRaisesRegex(ValueError, "duplicate"):
            validate(suite)

    def test_decode_full_layout_signedness_and_frame_check(self):
        case = make_case("snapshot", "COUN", "pavement", "manual", 20,
                         [["launch", 50, ["throttle"]]], ["straight"])
        layout = field_layout(ROOT)
        raw = bytearray(1120)
        struct.pack_into("<H", raw, 320, 1)
        player_fields = {name: (offset, width) for name, offset, width, _ in layout["playerstate"]}
        def write(name, value, signed=False):
            offset, width = player_fields[name]
            raw[offset:offset + width] = value.to_bytes(width, "little", signed=signed)

        write("car_speed2", 0xF500)
        write("car_posWorld1.x", -65536, signed=True)
        write("car_current_gear", 1)
        write("car_route_point_index", 255)
        write("car_wheel_suspension_offset[0]", -12, signed=True)
        original = decode(raw, layout)
        self.assertEqual(len(original["playerstate"]), len(original["opponentstate"]))
        self.assertEqual(sum(f[2] for f in layout["playerstate"]), 208)
        self.assertEqual(original["playerstate"]["car_route_point_index"], 255)
        self.assertEqual(original["playerstate"]["car_wheel_suspension_offset[0]"], -12)
        sample = trajectory(case, [raw], layout)[0]
        self.assertEqual(sample["time_s"], 0.05)
        self.assertEqual(sample["player"]["speed_mph"], 245)
        self.assertEqual(sample["player"]["position_tiles"][0], -1)
        self.assertIsNone(sample["player"]["yaw_rate_deg_per_s"])
        with self.assertRaisesRegex(ValueError, "trace length"):
            trajectory(case, [raw, raw], layout)
        raw[320] = 2
        with self.assertRaisesRegex(ValueError, "expected game frame"):
            trajectory(case, [raw], layout)

    def test_compact_program_and_local_replay_projection(self):
        template = self.suite["tracks"]["pavement"]
        cases = [{**self.case, "timeline_program": 0}]
        cases[0].pop("timeline")
        packed = dict(schema=SCHEMA, tracks=self.suite["tracks"],
                      experiments=cases, programs=[self.case["timeline"]])
        self.assertEqual(expand_packed(packed)["experiments"], [self.case])
        cases[0]["timeline_program"] = -1
        with self.assertRaisesRegex(ValueError, "program reference"):
            expand_packed(packed)
        car = make_case("import", "COUN", "fixture", "manual", 20,
                        [["accelerate", 100, ["throttle"]], ["brake", 100, ["brake"]]],
                        ["straight"])
        raw = replay_bytes(car, track_bytes(template, Path(".")))
        replay = {"filename": "LOCAL.RPL", "kind": "replay_asset"}
        external = {k: v for k, v in car.items() if k != "timeline"}
        external["steps"] = 3
        external["timeline_source"] = dict(kind="stunts_1_1_digital_replay", first_input_step=0,
                                           sha256=hashlib.sha256(raw).hexdigest())
        with tempfile.TemporaryDirectory() as folder:
            assets = Path(folder)
            (assets / replay["filename"]).write_bytes(raw)
            same, display = import_replay(external, replay, assets)
            self.assertEqual(same, raw)
            self.assertEqual(list(input_steps(display)),
                             [("recorded", ["throttle"])] * 2 + [("recorded", ["brake"])])
            external["timeline_source"]["sha256"] = "0" * 64
            with self.assertRaisesRegex(ValueError, "identity"):
                import_replay(external, replay, assets)

    def test_comparison_counts_entire_frames(self):
        self.assertEqual(compare_states([b"ab", b"cd"], [b"ab", b"cD"]),
                         dict(compared_steps=2, differing_steps=1, first_difference_step=2))
        with self.assertRaisesRegex(ValueError, "equal complete windows"):
            compare_states([b"ab"], [])
