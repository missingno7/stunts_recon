"""Locked MCGA regressions and optional playback on a specified i686 build."""
import json
import os
from pathlib import Path
import shutil
import struct
import subprocess
import sys
import tempfile
import unittest

from tools.porting import replay_corpus as replay
from tools.porting.diffharness import MemoryRegion, MemoryWrite, RoutineCase


ROOT = replay.ROOT
WORK = ROOT / "build/workers/nr-divergence"


class ContactAndRouteMachineTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        assets = ROOT / "assets"
        if not all((assets / f).is_file() for f in ("MCGA.HDR", "EGA.CMN", "MCGA.DIF", "MCGA.COD")):
            raise unittest.SkipTest("local MCGA assets absent")
        sys.path.insert(0, str(ROOT / "build/python"))
        try:
            import unicorn  # noqa: F401
        except ImportError as exc:
            raise unittest.SkipTest(f"Unicorn unavailable: {exc}") from exc
        finally:
            sys.path.pop(0)
        from tools.porting.diffharness.emulator import RealModeRunner
        from tools.porting.diffharness.oracle import OracleImage, dgroup_segment
        cls.runner = RealModeRunner(OracleImage.load(assets))
        cls.ds = dgroup_segment(cls.runner.load_segment)

    def test_airborne_calcrpm_stack_reaches_wall_retry_shock(self):
        from unicorn import Uc, UC_ARCH_X86, UC_MODE_16
        from tools.porting.diffharness.emulator import REGS, linear

        # ZCT049 input 898. Keep the actual caller stack depth differences
        # (4, 3 and 5 argument words) across these three instruction windows.
        uc = Uc(UC_ARCH_X86, UC_MODE_16)
        uc.mem_map(0, 1 << 20)
        base = self.runner.load_segment
        uc.mem_write(linear(base, 0), self.runner.oracle.relocated(base))
        ds = self.ds
        car, setup, bp = 0x8e76, 0xa6ea, 0xcb86
        for reg, value in dict(ds=ds, ss=ds, si=81).items():
            uc.reg_write(REGS[reg], value)

        def words(offset, *values):
            uc.mem_write(linear(ds, offset), struct.pack("<" + "H" * len(values), *values))

        def execute(name, start, stop, frame, sp):
            routine = self.runner.symbols.resolve(name)
            self.assertTrue(routine.start <= start < stop < routine.end)
            uc.reg_write(REGS["cs"], routine.far_at(base)[0])
            uc.reg_write(REGS["bp"], frame)
            uc.reg_write(REGS["sp"], sp)
            uc.emu_start(linear(base, start), linear(base, stop), count=500)
            self.assertEqual(linear(uc.reg_read(REGS["cs"]), uc.reg_read(REGS["ip"])),
                             linear(base, stop))

        words(car + 0x22, 10999)
        words(car + 0x2a, 54194)
        words(car + 0x30, 13287)
        words(car + 0x54, 384, 384, 384, 384)
        uc.mem_write(linear(ds, car + 0xc1), bytes(1))  # airborne
        words(setup + 6, 1800)
        words(bp + 2 + 10, car, setup)
        execute("doengine", 0x7f45, 0x7f65, bp + 2, bp + 2 - 14)
        self.assertEqual(uc.reg_read(REGS["ax"]), 10987)
        words(bp + 4 + 6, car, setup, 1)
        execute("dohandling", 0x7fd9, 0x7ffa, bp + 4, bp + 4)
        heights = linear(ds, bp - 0x16)
        self.assertEqual(struct.unpack("<4h", uc.mem_read(heights, 8)), (10999, -11342, 13287, 81))

        # Only wheel zero got a final height store before the fifth retry.
        words(bp - 0x16, 0)
        words(bp + 6, car)
        words(bp - 0xe8, 1)
        execute("movecar", 0x5e55, 0x5e70, bp, bp - 0x1e8)
        self.assertEqual(struct.unpack("<h", uc.mem_read(linear(ds, car + 0x56), 2))[0], 8261)
        self.assertEqual(uc.reg_read(REGS["ax"]), (-18835) & 0xffff)

    def test_findcar_visits_missing_link_then_reads_wrapped_next_word(self):
        # Reduce the 63 -> -1 -> 0 -> ... -> 40 path to 2 -> -1 -> 0 -> 1.
        # Start with a dirty marker. The column temporary must overwrite it.
        ds, arena, sp = self.ds, 0x5000, 0xf000
        mark = sp - 2 - 0x5a2
        data = [
            MemoryWrite(ds, mark - 1, b"\xff"),
            MemoryWrite(ds, 0x8e78, b"\x1a"),  # player column 26
            MemoryWrite(ds, 0x8e80, b"\x10"),  # row 29 - 16
            MemoryWrite(ds, 0xa660, struct.pack("<H", 3)),
            MemoryWrite(ds, 0xb000, struct.pack("<hh", 2, 0)),
            MemoryWrite(arena, 0, struct.pack("<hhh", 1, 2, -1)),
            MemoryWrite(arena, 0x708, struct.pack("<4h", -1, -1, -1, -1)),
            MemoryWrite(arena, 0x64b9 + 1, bytes([26])),
            MemoryWrite(arena, 0x683e + 1, bytes([13])),
        ]
        for pointer, offset in ((0x75b2, 0), (0x8178, 0x70a), (0x9264, 0x527e),
                                (0x9ecc, 0x64b9), (0xa26a, 0x683e)):
            data.append(MemoryWrite(ds, pointer, struct.pack("<HH", offset, arena)))
        # Change only the word at arena:fffe for a negative control.
        for wrapped, expected in ((0, (1, -1)), (2, (2, -2))):
            with self.subTest(wrapped=wrapped):
                result = self.runner.call(RoutineCase(
                    "missing route link", "findcar", args=[0xb000, 0xb002],
                    registers={"sp": sp},
                    memory=data + [MemoryWrite(arena, 0xfffe, struct.pack("<H", wrapped))],
                    compare=[MemoryRegion("outputs", ds, 0xb000, 4),
                             MemoryRegion("sentinel", ds, mark - 1, 1)]))
                self.assertEqual(result.registers["ax"], 1)
                self.assertEqual(result.memory["sentinel"], b"\x01")
                self.assertEqual(struct.unpack("<hh", result.memory["outputs"]), expected)


class NativeReplayTests(unittest.TestCase):
    """Uses build/sdl3/stunts.exe or STUNTS_TEST_EXECUTABLE. No DOSBox required."""

    def states(self, name, frames):
        exe = Path(os.environ.get("STUNTS_TEST_EXECUTABLE", ROOT / "build/sdl3/stunts.exe")).resolve()
        assets = exe.parent / "runtime/assets"
        tape = ROOT / "build/replays/zak" / name
        if (os.name != "nt" or not exe.is_file() or not (assets / "FONTDEF.FNT").is_file()
                or not (exe.parent / "SDL3.dll").is_file() or not tape.is_file()):
            self.skipTest("requires STUNTS_TEST_EXECUTABLE, SDL3, runtime assets and local Zak replays")
        WORK.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=WORK) as tmp:
            out = Path(tmp)
            shutil.copytree(assets, out / "assets", ignore=shutil.ignore_patterns("diagnostics"))
            shutil.copyfile(tape, out / "assets/CORPUS.RPL")
            replay.replay_script(out / "input.json")
            (out / "config.json").write_text(json.dumps({"manual_word_check": True}))
            env = dict(os.environ, SDL_VIDEODRIVER="dummy", SDL_AUDIODRIVER="dummy")
            cmd = [exe, "--assets=assets", "--config=config.json", "--diagnostics-dir=diagnostics",
                   "--trace=trace.jsonl", "--input-script=input.json", "--seed=1",
                   f"--test-startup-seed={ROOT / 'tests/fixtures/sdl3/startup-seed.json'}",
                   "--clock=manual", "--run-ticks=80000", "--audio=ad15", "--audio-output=none",
                   f"--stop-after-sim-steps={max(frames)}"]
            subprocess.run(cmd, cwd=out, env=env, check=True, timeout=120, capture_output=True)
            found = {n: raw for epoch, n, raw in replay.snapshots(out / "trace.jsonl")
                     if epoch == 1 and n in frames}
            self.assertEqual(set(found), set(frames))
            return found

    def test_jaguar_impact(self):
        states = self.states("ZCT049_22CHULK.RPL", [899, 912])
        self.assertEqual(struct.unpack_from("<4h", states[899], 422), (256, 8261, 384, 384))
        self.assertEqual(struct.unpack_from("<iii", states[899], 338), (1100543, 25751, 427269))
        self.assertEqual(struct.unpack_from("<iii", states[912], 338), (1066926, 63819, 418641))

    def test_route_guidance_and_finish(self):
        states = self.states("ZCT076_01CTG.RPL", [1231, 1449, 2597, 2598, 2604, 2605, 2625])
        self.assertEqual(struct.unpack_from("<h", states[1231], 756)[0], 40)
        self.assertEqual(struct.unpack_from("<h", states[1231], 410)[0], 351)
        self.assertEqual(struct.unpack_from("<hhh", states[1231], 502), (27778, -1, 14865))
        self.assertEqual(states[1231][1117], 1)
        self.assertEqual(struct.unpack_from("<hh", states[1449], 754), (47, 47))
        self.assertEqual([states[n][543] for n in (2597, 2598)], [0, 1])
        self.assertEqual([struct.unpack_from("<H", states[n], 322)[0] for n in (2604, 2605, 2625)],
                         [0, 2605, 2605])
