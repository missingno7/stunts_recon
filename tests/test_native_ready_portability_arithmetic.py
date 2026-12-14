"""Fixed-width primitives checked in C, C++, and the relocated MCGA image."""
from __future__ import annotations

import json
import os
from pathlib import Path
import random
import shutil
import struct
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
TOOLS = ROOT / "tools/native_ready/portability"
SCRATCH = ROOT / "build/workers/nr-portability"
sys.path.insert(0, str(ROOT / "build/python"))

MASK = 0xffffffff


def compiler(variable, name):
    supplied = os.environ.get(variable)
    if supplied:
        return shutil.which(supplied) or (supplied if Path(supplied).is_file() else None)
    for platform in ("mingw64", "mingw32"):
        path = Path(f"C:/msys64/{platform}/bin/{name}.exe")
        if path.is_file():
            return str(path)
    return shutil.which(name)


def words(value):
    return value & 0xffff, (value >> 16) & 0xffff


class PortableArithmeticTests(unittest.TestCase):
    def build_program(self, cxx=False):
        cc = compiler("CXX", "g++") if cxx else compiler("CC", "gcc")
        if cc is None:
            self.skipTest("C++ compiler unavailable" if cxx else "C compiler unavailable")
        SCRATCH.mkdir(parents=True, exist_ok=True)
        temporary = tempfile.TemporaryDirectory(dir=SCRATCH, prefix="arithmetic-")
        self.addCleanup(temporary.cleanup)
        exe = Path(temporary.name) / ("arithmetic.exe" if os.name == "nt" else "arithmetic")
        env = dict(os.environ, PATH=str(Path(cc).resolve().parent) + os.pathsep +
                   os.environ.get("PATH", ""))
        language = ("-x", "c++", "-std=c++20") if cxx else ("-std=c11",)
        build = subprocess.run([cc, *language, "-O2", "-Wall", "-Wextra", "-Werror",
                                "-Wconversion", "-Wsign-conversion", "-pedantic",
                                "-I", str(TOOLS / "include"), str(TOOLS / "arithmetic_probe.c"),
                                "-o", str(exe)], env=env, capture_output=True, text=True, timeout=30)
        self.assertEqual(build.returncode, 0, build.stderr)
        return exe, env

    def execute(self, exe, env, inputs=None):
        args = [str(exe)] if inputs is None else [str(exe), "machine"]
        result = subprocess.run(args, input=inputs, env=env, capture_output=True,
                                text=True, timeout=30)
        self.assertEqual(result.returncode, 0, result.stderr)
        return result.stdout.splitlines()

    def test_exhaustive_words_c(self):
        self.execute(*self.build_program())

    def test_exhaustive_words_cpp(self):
        self.execute(*self.build_program(cxx=True))

    def test_original_audio_far_bound(self):
        try:
            from tools.porting.diffharness.oracle import OracleImage, SymbolMap
            from tools.porting.diffharness.emulator import REGS
            from unicorn import Uc, UC_ARCH_X86, UC_MODE_16, UC_HOOK_CODE
        except ModuleNotFoundError as error:
            if error.name in {"unicorn", "capstone"}:
                self.skipTest(f"{error.name} unavailable")
            raise
        try:
            image = OracleImage.load(Path(os.environ.get("STUNTS_ASSET_DIR", ROOT / "assets")))
        except FileNotFoundError as error:
            self.skipTest(f"locked image input missing: {error.filename or error}")
        routine = SymbolMap().resolve("audio_map_song_tracks")
        cs, ip = routine.far_at(0x1010)
        # Source passes &cur to get_dword. The original adds only returned AX
        # to cur.offset, reloads the old segment, then stores track_end.
        start, stop = 164857, 164881
        self.assertEqual(image.load_image[start:start + 3], bytes.fromhex("8d46ec"))
        self.assertEqual(image.load_image[164869:164875], bytes.fromhex("0346ec8b56ee"))
        pairs = [(offset, segment) for offset in (0, 1, 0x7fff, 0x8000, 0xfffc, 0xffff)
                 for segment in (0, 0x1000, 0xffff)]
        output = self.execute(*self.build_program(), "".join(
            f"p {(segment << 16) | offset:x} 0\n" for offset, segment in pairs))
        for (offset, segment), portable in zip(pairs, output):
            with self.subTest(offset=offset, segment=segment):
                machine = Uc(UC_ARCH_X86, UC_MODE_16)
                machine.mem_map(0, 0x100000)
                machine.mem_write(0x10100, image.relocated(0x1010))
                ss, bp = 0x7000, 0x8000
                for name, value in dict(cs=cs, ip=ip + start - routine.start,
                                        ss=ss, sp=0xe000, bp=bp).items():
                    machine.reg_write(REGS[name], value)
                machine.mem_write((ss << 4) + bp - 0x14, struct.pack("<HH", offset, segment))
                reached = []

                def stop_at_boundary(uc, address, _size, _data):
                    if address == 0x10100 + stop:
                        reached.append(True)
                        uc.emu_stop()

                machine.hook_add(UC_HOOK_CODE, stop_at_boundary)
                machine.emu_start(0x10100 + start, 0, count=100)
                self.assertTrue(reached, "original audio bound window did not finish")
                actual = bytes(machine.mem_read((ss << 4) + bp - 0x1a, 4))
                self.assertEqual(int(portable, 16), int.from_bytes(actual, "little"))

    def test_relocated_machine_arithmetic(self):
        try:
            from tools.porting.diffharness.emulator import RealModeRunner
            from tools.porting.diffharness.model import RoutineCase, TrapError
            from tools.porting.diffharness.oracle import OracleImage, RoutineAddress
            from tests.test_sdl3_engine_arithmetic import original_delta
            from tests.test_sdl3_word_arithmetic import run_locked_window
        except ModuleNotFoundError as error:
            if error.name in {"unicorn", "capstone"}:
                self.skipTest(f"{error.name} unavailable")
            raise
        assets = Path(os.environ.get("STUNTS_ASSET_DIR", ROOT / "assets"))
        try:
            image = OracleImage.load(assets)
        except FileNotFoundError as error:
            self.skipTest(f"locked image input missing: {error.filename or error}")

        runner = RealModeRunner(image)
        # The current resolver omits pinned runtime entries. Bind each target
        # through all recorded far-call anchors and the frozen owner extent.
        owners = {row["id"]: row for row in json.loads(
            (ROOT / "layout/manifest.json").read_text(encoding="utf-8"))["owners"]}
        helpers = {}
        for op, name in {"m": "__aFlmul", "s": "__aFldiv", "u": "__aFuldiv",
                         "a": "__aFNalshr"}.items():
            record = runner.symbols.code[name]
            owner = owners[record["owner"]]
            frame = record["frame_load_address"]
            for anchor in record["anchors"]:
                site = anchor["site"]
                call = image.load_image[site:site + 5]
                self.assertEqual(call.hex(), anchor["hex"])
                self.assertEqual(call[0], 0x9a)
                offset, segment = struct.unpack_from("<HH", call, 1)
                self.assertEqual(segment * 16, frame)
                self.assertEqual(frame + offset, owner["start"])
            start, end = owner["start"], owner["end"]
            if op == "a":
                # __aFNalshr is the near-data assignment wrapper. Its far
                # call targets the DX:AX/CL helper in the adjacent member.
                call = image.load_image[start + 14:start + 19]
                self.assertEqual(call[0], 0x9a)
                offset, segment = struct.unpack_from("<HH", call, 1)
                self.assertEqual(segment * 16, frame)
                start = frame + offset
                end = next(row["end"] for row in owners.values() if row["start"] == start)
            helpers[op] = RoutineAddress(name, start, end, frame)
        helpers["f"] = runner.symbols.resolve("multiply_and_scale")

        edge = (0, 1, 2, 0x7fff, 0x8000, 0xffff, 0x10000, 0x10001,
                0x7fffffff, 0x80000000, 0x80000001, 0xfffffffe, 0xffffffff)
        rng = random.Random(0x1e83c)
        pairs = [(left, right) for left in edge for right in edge]
        pairs += [(rng.getrandbits(32), rng.getrandbits(32)) for _ in range(64)]
        cases = [(op, left, right) for op in ("m", "u", "s") for left, right in pairs]
        cases += [("a", left, count) for left in edge
                  for count in (0, 1, 15, 16, 31, 32, 33, 255, 256, 257, 65535)]
        cases += [("e", delta & 0xffff, mass)
                  for delta in (-32768, -500, -43, -1, 0, 1, 43, 32767)
                  for mass in (1, 15, 1000, 32767, 32768, 65535)]
        cases += [("w", angle & 0xffff, speed)
                  for angle in (-32768, -468, -1, 0, 1, 468, 32767)
                  for speed in (0, 0x7fff, 0x8000, 0xffff)]
        word_edges = (0, 1, 2, 0x1fff, 0x2000, 0x2001, 0x3fff, 0x4000,
                      0x7fff, 0x8000, 0x8001, 0xfffe, 0xffff)
        cases += [("f", left, right) for left in word_edges for right in word_edges]
        cases += [("f", rng.getrandbits(16), rng.getrandbits(16)) for _ in range(64)]

        outputs = self.execute(*self.build_program(), "".join(
            f"{op} {left:x} {right:x}\n" for op, left, right in cases))
        self.assertEqual(len(outputs), len(cases))
        signed = lambda bits: bits if bits < 0x80000000 else bits - 0x100000000
        for (op, left, right), output in zip(cases, outputs):
            with self.subTest(op=op, left=hex(left), right=hex(right)):
                if op == "e":
                    delta = left if left < 32768 else left - 65536
                    self.assertEqual(int(output, 16), original_delta(image, delta, right))
                    continue
                if op == "w":
                    _, flags, threshold = run_locked_window(
                        image.load_image, 21706, 21736, 21736, si=left, speed=right)
                    self.assertEqual(output, f"{threshold:04x} {int(not (flags & 0x41))}")
                    continue

                args = ((left, right) if op == "f" else
                        (*words(left), *words(right)) if op != "a" else ())
                registers = ({"ax": words(left)[0], "dx": words(left)[1], "cx": right}
                             if op == "a" else {})
                case = RoutineCase(f"{op}({left:#x}, {right:#x})", op,
                                   args=args, registers=registers)
                with patch.object(runner.symbols, "resolve", helpers.__getitem__):
                    if op in {"s", "u"} and right == 0:
                        with self.assertRaisesRegex(TrapError, r"INT 0x00"):
                            runner.call(case)
                        self.assertEqual(output, "1 00000000 00000000")
                        continue
                    result = runner.call(case).registers
                machine = result["ax"] | (result["dx"] << 16)
                if op == "f":
                    self.assertEqual(int(output, 16), machine & 0xffff)
                elif op == "s":
                    # The locked quotient determines the remainder identity.
                    # MSC stores the overflow quotient as 0x80000000.
                    quotient = (1 << 31) if (left, right) == (0x80000000, MASK) else signed(machine)
                    remainder = (signed(left) - quotient * signed(right)) & MASK
                    self.assertEqual(output, f"0 {machine:08x} {remainder:08x}")
                elif op == "u":
                    remainder = left - machine * right
                    self.assertEqual(output, f"0 {machine:08x} {remainder:08x}")
                else:
                    self.assertEqual(int(output, 16), machine)


if __name__ == "__main__":
    unittest.main()
