import gzip
import hashlib
import json
from pathlib import Path
import struct
import tempfile
import unittest

from tools.native_ready.coverage.control import build, flood_offroad
from tools.native_ready.coverage.measure import collision_cell, measure
from tools.native_ready.coverage.sweep import validate_choices
from tools.porting.format_reference import parse_replay
from tools.porting.replay_corpus import ROOT, compare_reference, full_replay_order, rows, sha, state_fields


class CoverageToolTests(unittest.TestCase):
    def test_control_uses_declared_rate_and_unmodified_track(self):
        track = bytes(1802)
        for rate in (10, 20):
            parsed = parse_replay(build(track, 'default', rate, 3))
            self.assertEqual(parsed['fps'], rate)
            self.assertEqual(parsed['opponent_type'], 3)
            self.assertEqual(parsed['map_bytes'], track)
            self.assertEqual(parsed['input_bytes'], b'\x01' * (5 * rate) + b'\x09' * rate + b'\x02' * (3 * rate))

    def test_asymmetric_grid_follows_collision_row_mapping_and_continuation(self):
        track = bytearray(1802)
        track[30 * 4 + 8] = 0xff
        track[30 * 4 + 7] = 0x3c
        track[901 + 30 * 25 + 8] = 6
        track[901 + 30 * 4 + 8] = 2
        self.assertEqual(collision_cell(track, (8 << 10) + 60, (4 << 10) + 91), (6, 0xff, 0x3c))
        self.assertIsNone(collision_cell(track, -1, 0))
        self.assertEqual(collision_cell(track, 8 << 10, 29 << 10), (0, 0, 0))
        flooded = flood_offroad(track)
        self.assertEqual(collision_cell(flooded, 8 << 10, 4 << 10), (6, 0xff, 0x3c))
        self.assertEqual(collision_cell(flooded, 8 << 10, 29 << 10), (1, 0, 0))

    def test_duplicate_replay_identity_loses_coverage_credit(self):
        with tempfile.TemporaryDirectory() as directory:
            paths = [Path(directory) / name for name in ('one.rpl', 'two.rpl')]
            for path in paths:
                path.write_bytes(b'identical')
            with self.assertRaisesRegex(ValueError, 'duplicate'):
                validate_choices(paths)

    def test_incomplete_capture_only_tolerates_a_torn_final_row(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'capture.jsonl'
            path.write_bytes(b'{"kind":"state"}\n{"kind"')
            self.assertEqual(list(rows(path, allow_torn_tail=True)), [{'kind': 'state'}])
            with self.assertRaises(json.JSONDecodeError):
                list(rows(path))
            path.write_bytes(path.read_bytes() + b'\n{"kind":"end"}\n')
            with self.assertRaises(json.JSONDecodeError):
                list(rows(path, allow_torn_tail=True))

    def test_exact_replay_order_requires_two_full_ordered_epochs(self):
        states = [(1, 1, 'a'), (1, 2, 'b'), (2, 1, 'a'), (2, 2, 'b')]
        self.assertTrue(full_replay_order(states, 2))
        self.assertFalse(full_replay_order([], 0))
        self.assertFalse(full_replay_order(states[:-1], 2))
        self.assertFalse(full_replay_order([states[0], states[2], states[3], states[1]], 2))

    def test_report_counts_equal_and_divergent_frames_without_realigning(self):
        offsets = {name: offset for name, offset, _ in state_fields()}

        def state(frame, penalty):
            value = bytearray(1120)
            struct.pack_into('<H', value, offsets['game_frame'], frame)
            struct.pack_into('<H', value, offsets['game_penalty'], penalty)
            value[offsets['playerstate.car_surfaceWhl[0]']] = 4
            return bytes(value)

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            path = root / 'control.rpl'
            path.write_bytes(build(bytes(1802), 'default', 10))
            states = [state(1, 0), state(2, 20), state(1, 0), state(2, 20)]
            expected = [[index // 2 + 1, index % 2 + 1, hashlib.sha256(raw).hexdigest()]
                        for index, raw in enumerate(states)]
            reference = {'schema': 'stunts-original-replay-v1', 'replay': {'sha256': sha(path)},
                         'provenance': {'oracle_lock_sha256': sha(ROOT / 'layout/oracle.lock.json'),
                                        'script_sha256': 'another-script'}, 'states': expected}
            with gzip.open(root / 'reference.json.gz', 'wt') as stream:
                json.dump(reference, stream)
            with gzip.open(root / 'states.bin.gz', 'wb') as stream:
                stream.write(b''.join(states))
            native = [states[0], state(2, 0), states[2], states[3]]
            (root / 'trace.jsonl').write_text('\n'.join(json.dumps(
                {'event_type': 'state_snapshot', 'bytes_hex': raw.hex()}) for raw in native))
            (root / 'inputs.json').write_text(json.dumps({'replay_sha256': sha(path), 'script_sha256': 'script'}))
            result = measure(path, root, root)
            self.assertEqual(result['compared_by_epoch'], {1: 2, 2: 2})
            self.assertEqual(result['exact_prefix_by_epoch'], {1: 1, 2: 2})
            self.assertEqual(result['first_state_difference_by_epoch'], {1: 2})
            self.assertEqual(result['original']['first_observation']['game_penalty'], [1, 2])
            self.assertEqual(result['equal']['first_observation']['game_penalty'], [2, 2])
            with self.assertRaisesRegex(ValueError, 'script differs'):
                compare_reference(root, root)


if __name__ == '__main__':
    unittest.main()
