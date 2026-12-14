"""Focused original-machine camera, projection, matrix and visibility evidence."""
from __future__ import annotations

import importlib.util
import json
import os
from pathlib import Path
import struct
import unittest

from tools.porting.diffharness.oracle import DEFAULT_ASSETS, OracleImage, ROOT, SymbolMap

ASSETS = Path(os.environ.get("STUNTS_ASSET_DIR", DEFAULT_ASSETS))
Q = 16384
IDENTITY = (Q, 0, 0, 0, Q, 0, 0, 0, Q)


def words(*values):
    return struct.pack(f"<{len(values)}H", *(value & 0xFFFF for value in values))


def matrix_apply(matrix, vector):
    return tuple(sum((matrix[row + 3 * col] * vector[col]) >> 14
                     for col in range(3)) for row in range(3))


def compose(left, right):
    return sum((matrix_apply(left, right[col:col + 3]) for col in (0, 3, 6)), ())


class RenderMachineTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import sys

        sys.path.insert(0, str(ROOT / "build/python"))
        if any(importlib.util.find_spec(name) is None for name in ("unicorn", "capstone")):
            raise unittest.SkipTest("local Unicorn/Capstone dependencies are absent")
        if not all((ASSETS / file).is_file()
                   for file in ("MCGA.HDR", "MCGA.DIF", "MCGA.COD", "EGA.CMN")):
            raise unittest.SkipTest("locked MCGA oracle inputs are absent")
        from tests import test_sdl3_shape_pipeline as parity

        cls.dos = parity
        cls.image = OracleImage.load(ASSETS)
        cls.symbols = SymbolMap()
        layout = json.loads((ROOT / "layout/data-symbols.json").read_text())
        cls.offsets = {name.lstrip("_"): row["load_address"] - layout["frame_load_address"]
                       for name, row in layout["symbols"].items()}

    def machine(self):
        return self.dos.FrozenMachine(self.image, self.symbols)

    def put(self, machine, name, data, at=0):
        machine.write_ds(self.offsets[name] + at, data)

    def read(self, machine, name, fmt, at=0):
        return struct.unpack(fmt, machine.read_ds(self.offsets[name] + at, struct.calcsize(fmt)))

    def initialize_matrices(self, machine):
        # Only the allocator is a fixture service. INIT_MATRIX writes each
        # cached rotation and initializes the camera-local cull classifier.
        dos = self.dos
        entry = dos._linear(*self.symbols.resolve("resmem").far_at(machine.load))

        def allocation(uc, _addr, _size, _user):
            segment = uc.reg_read(dos.UC_X86_REG_SS)
            sp = uc.reg_read(dos.UC_X86_REG_SP)
            ip, cs = struct.unpack("<HH", uc.mem_read(dos._linear(segment, sp), 4))
            uc.reg_write(dos.UC_X86_REG_AX, 0)
            uc.reg_write(dos.UC_X86_REG_DX, 0x7800)
            uc.reg_write(dos.UC_X86_REG_IP, ip)
            uc.reg_write(dos.UC_X86_REG_CS, cs)
            uc.reg_write(dos.UC_X86_REG_SP, sp + 4)

        hook = machine.uc.hook_add(dos.UC_HOOK_CODE, allocation, begin=entry, end=entry)
        machine.call("INIT_MATRIX")
        machine.uc.hook_del(hook)

    def test_composed_rotation_uses_original_axis_order(self):
        machine = self.machine()
        self.initialize_matrices(machine)
        angles = (93, -151, 261)
        axis_matrices = []
        for axis, angle in zip("zxy", angles):
            machine.call("xform" + axis, (0xDF00, angle))
            axis_matrices.append(struct.unpack("<9h", machine.read_ds(0xDF00, 18)))
        rz, rx, ry = axis_matrices
        result = []
        for reverse in (0, 1):
            machine.call("makematrix", (*angles, reverse))
            offset = machine.uc.reg_read(self.dos.UC_X86_REG_AX)
            result.append(struct.unpack("<9h", machine.read_ds(offset, 18)))
        self.assertEqual(result, [compose(ry, compose(rx, rz)), compose(rz, compose(rx, ry))])
        self.assertNotEqual(result[0], result[1])
        machine.write_ds(0xDF00, words(*result[1]))
        machine.write_ds(0xDF12, words(-1250, 77, 2127))
        machine.call("mat_vec", (0xDF12, 0xDF00, 0xDF18))
        self.assertEqual(struct.unpack("<3h", machine.read_ds(0xDF18, 6)),
                         matrix_apply(result[1], (-1250, 77, 2127)))

    def test_dashboard_projection_matches_original_words(self):
        machine = self.machine()
        machine.call("setprojectp", (35, 151 // 6, 320, 151))
        fx, = self.read(machine, "projection_x_scale", "<h")
        fy, = self.read(machine, "projection_y_scale", "<h")
        self.assertEqual(self.read(machine, "projection_center_x", "<h"), (160,))
        self.assertEqual(self.read(machine, "projection_center_y", "<h"), (75,))
        self.assertEqual(self.read(machine, "projection_x_angle", "<h"), (99,))
        self.assertEqual(self.read(machine, "projection_y_angle", "<h"), (71,))
        for xyz, expected in (((200, -100, 1000), (160 + fx // 5, 75 + fy // 10)),
                              ((-100, 100, 1000), (160 - fx // 10, 75 - fy // 10)),
                              ((0, 0, 0), (-32768, -32768))):
            machine.write_ds(0xDF00, words(*xyz))
            machine.call("projectp", (0xDF00, 0xDF06))
            self.assertEqual(struct.unpack("<2h", machine.read_ds(0xDF06, 4)), expected)

    def camera(self, mode, *, target=0, angles=(0, 0, 0), position=(4608, 100, 6000),
               chase=(4608, 150, 5000), sample=(4608, 60, 4000), terrain=0):
        machine = self.machine()
        self.initialize_matrices(machine)
        self.put(machine, "cammd", bytes([mode]))
        self.put(machine, "intraffic", bytes([target]))
        self.put(machine, "camheading", words(512))
        self.put(machine, "campitch", words(0))
        self.put(machine, "camlen", words(210))
        self.put(machine, "simdp7", words(46), at=0xD0)  # car_height
        self.put(machine, "core", struct.pack("<3i", *(p * 64 + 31 for p in position)),
                 at=(0x152, 0x222)[target])
        self.put(machine, "core", words(*angles), at=(0x152, 0x222)[target] + 24)
        self.put(machine, "core", words(*chase), at=0x120 + 6 * target)
        self.put(machine, "core", bytes([target]), at=0x3F7 + target)
        self.put(machine, "trkptrpath", words(0x100, 0x6800))
        self.put(machine, "g_planlist", words(0x200, 0x6800))
        self.put(machine, "td14tb", words(0x300, 0x6800))
        self.put(machine, "td15p_9", words(0x700, 0x6800))
        self.put(machine, "lnoffsets", words(*(30 * (29 - row) for row in range(30))))
        self.put(machine, "gterrtrk", words(*(30 * row for row in range(30))))
        machine.uc.mem_write(0x68100 + 6 * target, words(*sample))
        machine.uc.mem_write(0x68200, words(0, 0, 0, 0, 0, 0, Q, 0, *IDENTITY))
        machine.uc.mem_write(0x68700, bytes([terrain]) * 900)
        machine.write_ds(0xDF00, words(0, 320, 0, 200))
        observed = []
        resume = (machine.load << 4) + 0xA509  # drawworld after INIT_OBJECTS_BUFFER

        def capture(uc, _address, _size, _user):
            bp = uc.reg_read(self.dos.UC_X86_REG_BP)
            xyz = struct.unpack("<3h", machine.read_ds(bp - 0x58, 6))
            ypr = tuple(struct.unpack("<h", machine.read_ds(bp - delta, 2))[0]
                        for delta in (0x5C, 0xFA, 0xFE))
            observed.append((xyz, ypr, self.read(machine, "wkmatx", "<9h")))
            machine.state["returned"] = True
            uc.emu_stop()

        machine.uc.hook_add(self.dos.UC_HOOK_CODE, capture, begin=resume, end=resume)
        machine.call("drawworld", (0, 0xDF00))
        self.assertEqual(len(observed), 1)
        return observed[0]

    def test_polar_heading_is_caller_dependent_at_zero(self):
        from tools.porting.diffharness import RealModeRunner, RoutineCase

        runner = RealModeRunner(self.image)
        for initial in (0x1234, 0x023F):
            result = runner.call(RoutineCase(name="degenerate polar heading", routine="intatan",
                                             args=(0, 0), registers={"ax": initial}))
            self.assertEqual(result.registers["ax"], initial)

    def test_original_camera_placements_and_projection_basis(self):
        cases = [
            ("F1 upright", 0, {}, (4608, 140, 6000), (0, 0, 0), IDENTITY),
            ("F1 inverted", 0, {"angles": (0, 0, 512)}, (4608, 60, 6000),
             (0, 0, 512), (-Q, 0, 0, 0, -Q, 0, 0, 0, Q)),
            ("F1 opponent uses player eye height", 0, {"target": 1},
             (4608, 140, 6000), (0, 0, 0), IDENTITY),
            ("F2 chase", 1, {}, (4608, 150, 5000), (0, 0, 0), IDENTITY),
            ("F2 lateral chase", 1, {"chase": (3608, 150, 6000)},
             (3608, 150, 6000), (768, 0, 0), (0, 0, Q, 0, Q, 0, -Q, 0, 0)),
            ("F2 hill clearance", 1, {"position": (4608, 412, 6000), "terrain": 6},
             (4608, 463, 5000), (0, 0, 0), IDENTITY),  # hill 450 + parity 1 + clearance 12
            ("F3 orbit", 2, {"position": (4608, -38, 6000)},
             (4608, 12, 5790), (0, 0, 0), IDENTITY),
            ("F4 opponent sample", 3, {"target": 1},
             (4608, 150, 4000), (0, 0, 0), IDENTITY),
        ]
        for label, mode, fixture, xyz, angles, matrix in cases:
            with self.subTest(case=label):
                self.assertEqual(self.camera(mode, **fixture), (xyz, angles, matrix))

    def test_chase_smoothing_and_trackside_sample_cadence(self):
        for rate, frame, route_valid, crash, expected_pos, expected_sample in (
            (20, 10, False, 0, (4608, 130, 5120), 1),
            (10, 5, False, 0, (4608, 130, 5240), 1),
            (20, 9, True, 0, (4728, 130, 5000), 0),
            (20, 9, True, 1, (4608, 130, 5120), 0),
        ):
            with self.subTest(rate=rate, frame=frame, route_valid=route_valid, crash=crash):
                machine = self.machine()
                self.put(machine, "rate_frame", words(rate))
                self.put(machine, "core", words(frame), at=0x140)
                self.put(machine, "core", words(4608, 100, 5000), at=0x120)
                self.put(machine, "core", struct.pack("<3i", 4608 * 64, 100 * 64, 6000 * 64),
                         at=0x152)
                self.put(machine, "core", words(0 if route_valid else -1), at=0x152 + 0x4A)
                self.put(machine, "core", words(5608, 100, 5000), at=0x152 + 0xA4)
                self.put(machine, "core", bytes([crash]), at=0x152 + 0xC9)
                self.put(machine, "trk_sample_count", bytes([3]))
                self.put(machine, "trkptrpath", words(0x100, 0x6800))
                machine.uc.mem_write(0x68100, words(4608, 400, 7000,
                                                   4608, 50, 5990,
                                                   4608, 99, 6010))
                machine.call("movehelicopters")
                self.assertEqual(self.read(machine, "core", "<3h", at=0x120), expected_pos)
                self.assertEqual(self.read(machine, "core", "<3h", at=0x12C), (4608, 100, 5000))
                self.assertEqual(self.read(machine, "core", "<B", at=0x3F7), (expected_sample,))

    def test_stock_road_marking_writes_after_the_pavement(self):
        if not (ASSETS / "GAME1.P3S").is_file():
            self.skipTest("local GAME1.P3S is absent")
        from tests.test_native_ready_render_scene import shape_chunk

        chunk = shape_chunk(ASSETS, "GAME1.P3S", "road")
        result = self.dos._oracle_render(self.image, self.symbols, chunk, {
            "camera": (0, 0, 0), "pos": (0, -150, 760), "rotation": (0, 0, 0),
            "unk": 0x800, "projection": (35, 33, 320, 200), "clip": (0, 320, 0, 200),
            "flags": 0, "material": 0,
        })
        self.assertEqual(result["count"], 7)
        link = result["links"][400]
        self.assertEqual(link, 0)
        self.assertEqual(result["pool"][2], 19)
        self.assertEqual(result["links"][0], 1)
        self.assertEqual(result["pool"][6 + 4 * 4 + 2], 21)
        self.assertIn(21, result["frame"][:320 * 200])
        self.assertIn(19, result["frame"][:320 * 200])

    def test_two_stage_direction_visibility_and_continuation(self):
        # With positive Z and identity camera, this list is front-facing in
        # screen space. Reversing it lets us isolate each exception.
        vertices = [(-50, -40, 0), (-50, 40, 0), (50, 40, 0), (50, -40, 0)]
        front, back = bytes((0, 1, 2)), bytes((2, 1, 0))
        fixture = {"camera": (0, 0, 0), "pos": (0, 0, 500), "rotation": (0, 0, 0),
                   "unk": 1, "projection": (35, 33, 320, 200), "clip": (0, 320, 0, 200),
                   "material": 0}
        all_directions = 0xFFFFFFFF
        # Local forward +Z maps angle 768 to bin 11, counted from the MSB.
        forward_mask = 1 << (31 - 11)
        for label, records, object_flags, expected in (
            ("wound", [(front, 0, all_directions, 0)], 2, 1),
            ("back", [(back, 0, all_directions, 0)], 2, 0),
            ("double sided", [(back, 1, all_directions, 0)], 2, 1),
            ("primary forward bin", [(front, 0, forward_mask, 0)], 0, 1),
            ("adjacent primary bin rejects", [(front, 0, forward_mask >> 1, 0)], 0, 0),
            ("primary mask rejects even double sided", [(back, 1, 0, all_directions)], 0, 0),
            ("secondary mask bypasses winding", [(back, 0, all_directions, forward_mask)], 0, 1),
            ("adjacent secondary bin does not bypass", [(back, 0, all_directions, forward_mask >> 1)], 0, 0),
            ("view position disables secondary bypass", [(back, 0, all_directions, all_directions)], 2, 0),
            ("rejected parent skips continuation", [(back, 0, all_directions, 0),
                                                    (front, 2, all_directions, 0)], 2, 0),
            ("accepted parent allows continuation", [(front, 0, all_directions, 0),
                                                    (front, 2, all_directions, 0)], 2, 2),
        ):
            with self.subTest(case=label):
                chunk = (bytes((len(vertices), len(records), 1, 0))
                         + b"".join(words(*v) for v in vertices)
                         + b"".join(struct.pack("<I", cull1) for _, _, cull1, _ in records)
                         + b"".join(struct.pack("<I", cull2) for _, _, _, cull2 in records)
                         + b"".join(bytes((3, flags, 7)) + indices
                                    for indices, flags, _, _ in records) + bytes(3))
                result = self.dos._oracle_render(self.image, self.symbols, chunk,
                                                  dict(fixture, flags=object_flags))
                self.assertEqual(result["count"], expected)


if __name__ == "__main__":
    unittest.main()
