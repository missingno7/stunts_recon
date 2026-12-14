"""Independent arithmetic and table checks against the locked MCGA routines."""

import os
from pathlib import Path
import struct
import sys
import unittest


ROOT = Path(__file__).resolve().parents[1]
ASSETS = Path(os.environ.get("STUNTS_ASSET_DIR", ROOT / "assets"))
sys.path.insert(0, str(ROOT / "build/python"))

try:
    from tools.porting.diffharness import MemoryRegion, MemoryWrite, RoutineCase
    from tools.porting.diffharness.emulator import REGS, RealModeRunner
    from tools.porting.diffharness.oracle import OracleImage, dgroup_segment
except ModuleNotFoundError as error:
    if error.name not in {"unicorn", "capstone"}:
        raise
    MACHINE_MISSING = error.name
else:
    MACHINE_MISSING = None


def words(*values):
    return struct.pack("<" + "H" * len(values), *(value & 0xFFFF for value in values))


def signed(value, bits):
    mask = (1 << bits) - 1
    sign = 1 << (bits - 1)
    return ((value & mask) ^ sign) - sign


# Literal control masks from the scan layout. These inputs are independent of SDL.
KEY_CONTROLS = {
    0x39: 16, 0x1C: 32, 0x47: 9, 0x48: 1, 0x49: 5, 0x4D: 4,
    0x51: 6, 0x50: 2, 0x4F: 10, 0x4B: 8,
}
JOYSTICK_MAGNITUDE = [0] * 6 + list(range(4, 77, 4)) + [84, 90, 98, 106, 114, 121, 127, 127, 127]


class OriginalMachineAudioInputTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if MACHINE_MISSING:
            raise unittest.SkipTest(f"{MACHINE_MISSING} is required")
        if not all((ASSETS / file).is_file()
                   for file in ("MCGA.HDR", "EGA.CMN", "MCGA.DIF", "MCGA.COD")):
            raise unittest.SkipTest("local MCGA oracle assets are required")
        cls.ds = dgroup_segment()
        cls.oracle = OracleImage.load(ASSETS)
        cls.runner = RealModeRunner(cls.oracle)

    def put(self, offset, data):
        return MemoryWrite(self.ds, offset, data)

    def view(self, name, offset, size):
        return MemoryRegion(name, self.ds, offset, size)

    def radius(self, xyz):
        x, y, z = xyz
        r = self.runner.call(RoutineCase("horizontal radius", "polarRadius2D", [x, z]))
        r = self.runner.call(RoutineCase("spatial radius", "polarRadius2D", [r.registers["ax"], y]))
        return signed(r.registers["ax"], 16)

    def test_engine_rpm_distance_and_timer_interval(self):
        # DS:6364 + 0x4c*slot, shape pointer +24, volume +0a, rate +0c.
        # These offsets are the effective displacements in the locked routine.
        shape = 0x7000
        slot = 1
        timer = 0x6364 + 0x4C * slot
        previous_rate = 0xA125
        vectors = [
            (500, (0, 0, 0), (0, 0, 0), 5, 11, 0),
            (8650, (0, 0, 0), (0, 0, 0), 10, 6, 0),
            (8650, (0, 0, 0), (0, 0, 0), 5, 60, 0),
            (8650, (0, 0, 0), (0, 0, 0), 5, 5, 109),
            (8650, (0, 0, 2000), (0, 0, 1000), 20, 19, 8),
            (8650, (0, 0, 1000), (0, 0, 2000), 20, 19, 8),
            (8001, (600, -400, 2000), (950, 200, 1900), 7, 23, 17),
            (65535, (0, 0, 6000), (0, 0, 6000), 5, 255, 255),
            (2000, (0, 0, 6001), (0, 0, 6001), 0, 0, 0),
            (2000, (0, 0, 300), (0, 0, 0), 5, 19, 8),
            (2000, (0, 0, 1600), (0, 0, 100), 5, 19, 8),
        ]
        for rpm, old, new, ticks, divisor, bias in vectors:
            with self.subTest(rpm=rpm, old=old, new=new, ticks=ticks):
                distance = self.radius(new)
                # Reuse the locked radius calls as inputs to the separate rate model.
                rate = previous_rate
                if distance > 6000:
                    volume = 0
                else:
                    approach = signed((self.radius(old) - distance) * (100 // ticks), 16)
                    volume = 127 - (127 * distance // 6000)
                    if approach > 0:
                        volume -= volume >> 4
                    denominator = (6000 - approach) & 0xFFFF
                    if denominator:
                        base = (rpm // divisor + 16 * bias) & 0xFFFF
                        rate = 6000 * base // denominator
                result = self.runner.call(RoutineCase(
                    "engine control targets", "audio_op_unk2",
                    [slot, rpm, *old, *new, ticks],
                    memory=[self.put(timer + 0x24, words(shape, self.ds)),
                            self.put(shape + 0x0E, bytes([divisor, bias])),
                            self.put(timer + 0x0A, b"\x99\x5a" + words(previous_rate))],
                    compare=[self.view("targets", timer + 0x0A, 4)]))
                self.assertEqual(result.memory["targets"], bytes([volume, 0x5A]) + words(rate))

    def test_keyboard_bit_combinations(self):
        for scans in [(), *((key,) for key in KEY_CONTROLS), (0x48, 0x50),
                      (0x4B, 0x4D), (0x39, 0x1C, 0x47, 0x51), (0x20,)]:
            flags = 0
            held = bytearray(90)
            for scan in scans:
                held[scan] = 1
                flags |= KEY_CONTROLS.get(scan, 0)
            with self.subTest(scans=scans):
                result = self.runner.call(RoutineCase(
                    "held keyboard", "joystate",
                    memory=[self.put(0x446A, held), self.put(0x4690, b"\0")]))
                self.assertEqual(result.registers["ax"], flags)

    def test_keyboard_overwrite_peek_dequeue_and_held_state(self):
        regions = [self.view("slot", 0x43E0, 2),
                   self.view("queue", 0x4460, 8),
                   self.view("held", 0x446A, 90)]
        state = {"slot": words(0), "queue": words(0, 0, 2, 0), "held": bytes(90)}

        def memory():
            return [self.put(region.offset, state[region.name]) for region in regions]

        # A make, Up make and A break. Up overwrites A in the UI queue.
        # The separate held state loses A only after its break.
        for scan, word, a_held, up_held in [(0x1E, 0x0061, 1, 0),
                                           (0x48, 0x4800, 1, 1),
                                           (0x9E, 0x4800, 0, 1)]:
            with self.subTest(scan=scan):
                runner = RealModeRunner(self.oracle, io_ports={0x60: scan, 0x61: 0},
                                        writable_ports={0x20, 0x61})
                result = runner.call(RoutineCase(
                    "keyboard IRQ", "kb_int9_handler", [0x0202],
                    memory=memory(), compare=regions))
                state = result.memory
                self.assertEqual(state["slot"], words(word))
                self.assertEqual(state["queue"], words(0, 0, 2, 2))
                self.assertEqual((state["held"][0x1E], state["held"][0x48]),
                                 (a_held, up_held))

        for ah, word, count in [(1, 0x4800, 2), (1, 0x4800, 2),
                                (0, 0x4800, 0), (1, 0, 0), (0, 0, 0)]:
            with self.subTest(ah=ah, word=word, count=count):
                result = self.runner.call(RoutineCase(
                    "keyboard service", "kb_int16_handler", [0x0202],
                    registers={"ax": ah << 8}, memory=memory(), compare=regions))
                state = result.memory
                self.assertEqual(result.registers["ax"], word)
                self.assertEqual(state["queue"], words(0, 0, 2, count))
                self.assertEqual(state["held"][0x48], 1)
                if ah == 1:
                    self.assertEqual(bool(result.flags & 0x40), count == 0)

    def test_joystick_saved_axis_scaling(self):
        for sample, minimum, scale in [(79, 80, 128), (80, 80, 128), (143, 80, 128),
                                        (144, 80, 128), (208, 80, 128), (20000, 80, 450),
                                        (0x7FFF, 0xFFFF, 65535), (0x8000, 0x7FFF, 256)]:
            with self.subTest(sample=sample, minimum=minimum, scale=scale):
                d = max(0, signed(sample, 16) - signed(minimum, 16))
                expected = ((d * scale >> 8) - 31) & 0xFFFF
                result = self.runner.call(RoutineCase(
                    "saved joystick X", "replay_axis_value",
                    memory=[self.put(0x43A2, words(sample)), self.put(0x43A8, words(minimum)),
                            self.put(0x43C4, words(scale))]))
                self.assertEqual(result.registers["ax"], expected)

    def steering_storage(self, frame, previous_byte):
        return [
            self.put(0x8E64, words(frame)),  # core.game_frame
            self.put(0x9EBE, words(0x100, 0x6000)),  # g_tdreplay16buf far pointer
            MemoryWrite(0x6000, 0x100 + frame, bytes([previous_byte])),
        ]

    def test_mouse_target_and_button_recording(self):
        frame = 69  # ring wraps independently of the replay buffer
        ring = frame & 63
        for x, buttons, shifts in [(15, 0, ()), (141, 0, ()), (142, 1, ()),
                                   (160, 2, (0x1E,)), (178, 3, (0x2C,)),
                                   (179, 2, ()), (305, 0, (0x1E, 0x2C))]:
            with self.subTest(x=x, buttons=buttons, shifts=shifts):
                requests = []

                def int33(machine):
                    requests.append(machine.reg_read(REGS["ax"]))
                    for register, value in (("bx", buttons), ("cx", 2 * x), ("dx", 100)):
                        machine.reg_write(REGS[register], value)

                runner = RealModeRunner(self.oracle, interrupt_handlers={0x33: int33})
                yaw = x - 160
                target = max(yaw - 18, 0) + min(yaw + 18, 0)
                control = (2 if buttons & 1 else 1 if buttons & 2 else 0)
                control |= 16 * (0x1E in shifts) + 32 * (0x2C in shifts)
                self.check_recording(runner, frame, ring, b"\1", b"\0", shifts,
                                     target, control, extra=[self.put(0x4BAA, words(1))])
                self.assertEqual(requests, [3])

    def test_joystick_curve_and_keyboard_priority_in_recording(self):
        frame = 5
        for index in (-31, -30, -6, -5, 0, 5, 6, 24, 25, 30, 31, 33):
            with self.subTest(index=index):
                # Held diagonal + Enter suppress game-port polling in _joystate.
                # This leaves a controlled saved-axis sample while testing mask 0x33.
                target = JOYSTICK_MAGNITUDE[abs(index)] * (-1 if index < 0 else 1)
                self.check_recording(
                    self.runner, frame, frame, b"\0", b"\1", (0x49, 0x1C), target, 0x21,
                    extra=[self.put(0x43A2, words(80 + index + 31)),
                           self.put(0x43A8, words(80)), self.put(0x43C4, words(256))])

    def check_recording(self, runner, frame, ring, mouse, joystick, scans, target, control, extra=()):
        held = bytearray(90)
        for scan in scans:
            held[scan] = 1
        result = runner.call(RoutineCase(
            "timer-sampled replay record", "moveeverything", [0],
            memory=[*self.steering_storage(frame, 0xFF), *extra,
                    self.put(0x182, mouse), self.put(0x4690, joystick),
                    self.put(0x446A, held), self.put(0x9260, words(20)),
                    self.put(0xA642, b"\0"), self.put(0x926A, b"\0"),
                    self.put(0x911A, b"\0"), self.put(0xA6AA, b"\1"),
                    self.put(0xA2B4, words(0)), self.put(0x7592, words(frame)),
                    self.put(0x924C, words(frame))],
            compare=[self.view("target", 0x8B22 + ring, 1),
                     self.view("pending", 0x8B7A + ring, 1),
                     self.view("timer_frame", 0x7592, 2),
                     self.view("recorded", 0x924C, 2),
                     MemoryRegion("control", 0x6000, 0x100 + frame, 1)]))
        self.assertEqual(result.memory, {
            "target": bytes([target & 0xFF]), "pending": b"\1",
            "timer_frame": words(frame + 1), "recorded": words(frame + 1),
            "control": bytes([control]),
        })

    def test_locked_ten_hz_final_bucket_is_symmetric(self):
        # initsim at 0x06b54 points DS:9278 to DS:064a at 10 Hz.
        # The final bucket extends two bytes beyond the 62 C initializers.
        # Test its effective locked behaviour without injecting table contents.
        for control, expected in [(0, 0), (1, 1), (2, -1), (3, 0)]:
            with self.subTest(control=control):
                result = self.runner.call(RoutineCase(
                    "240 mph or faster at 10 Hz", "dosteering", [control],
                    memory=[self.put(0x9278, words(0x064A)), self.put(0x9260, words(10)),
                            self.put(0x8E96, words(0)), self.put(0x8EA2, words(240 << 8))],
                    compare=[self.view("angle", 0x8E96, 2)]))
                self.assertEqual(result.memory["angle"], words(expected))

    def test_steering_quantizes_and_consumes_only_the_pending_slot(self):
        frame = 69
        ring = frame & 63
        vectors = [
            (0, 18, 8, 8, 1), (0, 19, 8, 8, 1), (0, 20, 9, 9, 1),
            (0, 0, -9, 9, 1), (0, -3, 0, 2, 1), (0, -8, 0, 2, 1),
            (0, 8, 0, 2, 1), (4 << 10, 0, -9, 9, 0),
            (4 << 10, 17, 16, 40, 1), (65535, 0, 9, 15, 1),
        ]
        for speed, angle, target, base, pending in vectors:
            with self.subTest(speed=speed, angle=angle, target=target, base=base, pending=pending):
                # Unrelated lookup buckets contain 0, so wrong speed indexing is visible.
                table = bytearray(64)
                table[((speed >> 10) & 0xFC) + 1] = base
                toward_center = (angle < target and angle < -1) or (angle > target and angle > 1)
                step = signed(base * (4 if toward_center else 1), 8)
                direction = 0
                if pending and angle > target and angle - step >= target:
                    direction = 8
                if pending and angle < target and angle + step <= target:
                    direction = 4
                result = self.runner.call(RoutineCase(
                    "signed steering target", "mousesteer",
                    memory=[*self.steering_storage(frame, 0x21),
                            self.put(0x8B22 + ring, bytes([target & 0xFF])),
                            self.put(0x8B7A + ring - 1, bytes([0xA5, pending, 0x5A])),
                            self.put(0x8E96, words(angle)), self.put(0x8EA2, words(speed)),
                            self.put(0x9278, words(0x7000)), self.put(0x7000, table)],
                    compare=[self.view("pending", 0x8B7A + ring - 1, 3),
                             self.view("angle", 0x8E96, 2),
                             MemoryRegion("control", 0x6000, 0x100 + frame, 1)]))
                self.assertEqual(result.memory, {"control": bytes([0x21 | direction]),
                                                 "angle": words(angle),
                                                 "pending": b"\xa5\0\x5a"})


if __name__ == "__main__":
    unittest.main()

