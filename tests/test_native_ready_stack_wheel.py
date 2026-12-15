"""Run the original wheel scratch producers and consumers at the race stack depths."""
import os
from pathlib import Path
import struct
import sys
import tempfile
import unittest

from tools.porting import replay_corpus as replay
from tools.porting.diffharness import MemoryRegion, MemoryWrite, RoutineCase


ROOT = replay.ROOT
WORK = ROOT / "build/workers/nr-stack"
PLAYER, OPPONENT = 0xcb86, 0xcb9a


class WheelStackMachineTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        assets = ROOT / "assets"
        if not all((assets / f).is_file() for f in ("MCGA.HDR", "EGA.CMN", "MCGA.DIF", "MCGA.COD")):
            raise unittest.SkipTest("local MCGA assets absent")
        sys.path.insert(0, str(ROOT / "build/python"))
        cls.addClassCleanup(sys.path.pop, 0)
        try:
            import unicorn
        except ImportError as exc:
            raise unittest.SkipTest(f"Unicorn unavailable: {exc}") from exc
        from tools.porting.diffharness.emulator import RealModeRunner
        from tools.porting.diffharness.oracle import OracleImage, dgroup_segment
        cls.runner = RealModeRunner(OracleImage.load(assets), load_segment=0x824)
        cls.ds = dgroup_segment(cls.runner.load_segment)
        cls.unicorn = unicorn

    def setUp(self):
        from tools.porting.diffharness.emulator import REGS, linear
        u = self.unicorn
        self.uc = u.Uc(u.UC_ARCH_X86, u.UC_MODE_16)
        self.uc.mem_map(0, 1 << 20)
        self.base = self.runner.load_segment
        self.uc.mem_write(linear(self.base, 0), self.runner.oracle.relocated(self.base))
        self.regs = REGS
        self.linear = linear
        for reg in ("ds", "ss"):
            self.uc.reg_write(REGS[reg], self.ds)

    def put(self, offset, *values):
        self.uc.mem_write(self.linear(self.ds, offset), struct.pack(f"<{len(values)}H", *values))

    def angles(self, bp):
        return struct.unpack("<4h", self.uc.mem_read(self.linear(self.ds, bp - 0x140), 8))

    def execute(self, start, stop, bp, name="movecar", **registers):
        f = self.runner.symbols.resolve(name)
        self.assertTrue(f.start <= min(start, stop) < max(start, stop) < f.end)
        regs = dict(bp=bp, cs=f.far_at(self.base)[0], sp=bp - 0x1e8)
        for reg, value in (regs | registers).items():
            self.uc.reg_write(self.regs[reg], value)
        self.uc.emu_start(self.linear(self.base, start), self.linear(self.base, stop), count=5000)
        self.assertEqual(self.linear(self.uc.reg_read(self.regs["cs"]), self.uc.reg_read(self.regs["ip"])),
                         self.linear(self.base, stop))

    def test_integer_step_gate_then_all_three_reads(self):
        for bp in (PLAYER, OPPONENT):
            self.put(bp + 6, 0xb000)
            self.put(0xb036, 0xfffe)
            self.put(bp - 0x142, 1)
            for i in range(4):
                self.put(bp - 0xe8, i, 1)
                self.execute(0x510b, 0x4fbf, bp)
            self.assertEqual(self.angles(bp), (-3, -3, -2, -2))
            self.put(0xb036, 37)
            for i in range(4):
                self.put(bp - 0xe8, i, 0)
                self.execute(0x510b, 0x4fec, bp)
                for pc in (0x58a3, 0x59cf, 0x5b7d):
                    self.execute(pc, pc + 7, bp, di=2 * i)
                    self.assertEqual(self.uc.reg_read(self.regs["ax"]), 0xfffd if i < 2 else 0xfffe)

    def test_reciprocal_plane_and_old_position_aliases(self):
        self.put(PLAYER - 6, 0xb000, self.ds)
        self.put(0xb010, *range(9))
        self.execute(0x57ec, 0x5808, PLAYER)
        self.assertEqual(self.angles(OPPONENT), (4, 5, 6, 7))
        for i in (2, 3):
            self.put(OPPONENT - 0x146, OPPONENT - 0x176 + i * 12)
            self.put(OPPONENT - 0xde, 0xb100)
            self.put(0xb100, *range(i * 6, i * 6 + 6))
            self.execute(0x50d1, 0x510b, OPPONENT)
        self.assertEqual(self.angles(PLAYER), (17, 18, 19, 20))

    def test_timer_saves_interrupted_registers_over_opponent(self):
        self.execute(0x20329, 0x2032e, 0xca72, "timer_intr_callback", sp=0xca62,
                     ds=0x421e, es=0x7f6b, ax=15, bx=0x652e)
        self.assertEqual(self.angles(OPPONENT), (0x652e, 15, 0x7f6b, 0x421e))
        self.execute(0x58a3, 0x58a7, OPPONENT, di=4)
        self.assertEqual(self.uc.reg_read(self.regs["ax"]), 0x7f6b)

    def test_second_camera_matrix_call_saves_axes_and_far_return(self):
        for axes in (3, 5, 6, 7):
            self.put(0xca90 + 6, axes & 4, axes & 2, axes & 1)
            self.execute(0x14e46, 0x14e5f, 0xca90, "INIT_OBJECTS_BUFFER", sp=0xca7e)
            self.assertEqual(struct.unpack("<4H", self.uc.mem_read(self.linear(self.ds, 0xca5a), 8)),
                             (axes, 0xca70, 0x15fa if axes == 7 else 0x156a, 0x1cfa))

    def test_solid_polygon_clipping_saves_limits_and_caller(self):
        cs = self.runner.symbols.resolve("DRAW_OBJECTS").far_at(self.base)[0]
        raster = self.runner.symbols.resolve("drawpolypt").far_at(self.base)[0]
        self.uc.reg_write(self.regs["cs"], cs)
        self.uc.reg_write(self.regs["bp"], 0xca9a)
        self.uc.reg_write(self.regs["sp"], 0xca56)
        self.uc.mem_write(self.linear(raster, 0x5f3a), struct.pack("<HH", 0, 320))
        self.put(0xca98, 3)
        # Follow the real far call and stop just after polycmn saves the right limit.
        self.uc.emu_start(self.linear(self.base, 0x16070), self.linear(self.base, 0x21837), count=80)
        self.assertEqual(self.angles(PLAYER), (319, 0, 0xca9a - 65536, 0x131f))

    def test_last_crack_line_then_saved_registers(self):
        ds = self.ds
        cs = self.runner.symbols.resolve("clipline").far_at(self.base)[0]
        area = MemoryRegion("line", ds, 0xca46, 28)
        clipped = self.runner.call(RoutineCase(
            "final stroke", "clipline", args=[109, 4, 130, 0, area.offset],
            memory=[MemoryWrite(ds, area.offset, b"\xff" * 28),
                    MemoryWrite(cs, 0x5f30, struct.pack("<HH", 0, 200)),
                    MemoryWrite(cs, 0x5f3a, struct.pack("<HH", 0, 320))], compare=[area]))
        line = clipped.memory["line"]
        self.assertEqual(struct.unpack_from("<4H", line), (0, 130, 0, 0))
        result = self.runner.call(RoutineCase(
            "dirty rectangle", "zonecheck", args=[0xb000, 0xb010],
            registers={"sp": 0xca6a, "si": 76, "di": 8},
            memory=[MemoryWrite(ds, area.offset, line),
                    MemoryWrite(ds, 0xb000, struct.pack("<HH", 130, 0))], compare=[area]))
        self.assertEqual(struct.unpack_from("<4H", result.memory["line"], 20), (0, 0, 76, 8))


class WheelReplayTests(unittest.TestCase):
    def test_first_differences_in_both_epochs(self):
        # The two original epochs take different paths through presentation.
        # Compare positions measured independently on the locked 30k original.
        exe = Path(os.environ.get("STUNTS_TEST_EXECUTABLE", ROOT / "build/sdl3/stunts.exe")).resolve()
        if (os.name != "nt" or not exe.is_file() or not (exe.parent / "SDL3.dll").is_file()
                or not (exe.parent / "runtime/assets/FONTDEF.FNT").is_file()):
            self.skipTest("requires i686 port with SDL3 and local runtime assets")
        cases = [
            ("ZCT053_28ALANCHUYTRIX", 338, 2992, (1005545, 592, 1160625), (1005528, 592, 1160644)),
            ("ZCT074_03KRYSTOFF", 546, 538, (851956, 27561, 491632), (851955, 27561, 491625)),
            ("ZCT077_01CTG", 546, 1054, (1402628, 29815, 739339), (1402621, 29815, 739340)),
        ]
        for name, offset, frame, first, second in cases:
            with self.subTest(tape=name):
                tape = ROOT / "build/replays/zak" / (name + ".RPL")
                if not tape.is_file():
                    self.skipTest("requires local Zak replays")
                WORK.mkdir(parents=True, exist_ok=True)
                with tempfile.TemporaryDirectory(dir=WORK) as tmp:
                    from tools.native_ready.stack.probe import play
                    out = Path(tmp) / "native"
                    extra = {}
                    if name.startswith("ZCT077"):
                        extra[1, 1053] = (1402629, 29793, 739359)
                    if name.startswith("ZCT074"):
                        extra[1, 696] = (847055, 27843, 491315)
                        extra[1, 923] = (843220, 27202, 490892)
                        # At 31k there was no intervening INT 8 overwrite.
                        extra[2, 924] = (843302, 27212, 490890)
                        extra[2, 933] = (843222, 27173, 490858)
                        extra[2, 938] = (843150, 27158, 490833)
                    expected = {(1, frame): first, (2, frame): second, **extra}
                    play(exe, tape, out, replay.metadata(tape)["frames"] + max(f for _, f in expected))
                    states = {(e, f): struct.unpack_from("<iii", data, offset)
                              for e, f, data in replay.snapshots(out / "trace.jsonl")
                              if (e, f) in expected}
                    self.assertEqual(states, expected)


if __name__ == "__main__":
    unittest.main()
