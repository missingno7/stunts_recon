"""Check both PRNGs against the locked runtime and the native implementations."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from tools.native_ready.determinism.harness import ROOT

HOST_PROBE = r"""
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include "port_runtime.h"

void port_guest_unwind(const char *reason) { fputs(reason, stderr); abort(); }

int main(void)
{
    char kind;
    while (scanf(" %c", &kind) == 1) {
        if (kind == 'K') {
            uint8_t seed[6];
            for (size_t i = 0; i < sizeof(seed); ++i) {
                unsigned value;
                if (scanf("%x", &value) != 1) return 1;
                seed[i] = (uint8_t)value;
            }
            mysetseeds(seed);
            printf("%u", (unsigned)myrandom());
            mygetseeds(seed);
            for (size_t i = 0; i < sizeof(seed); ++i)
                printf(" %02x", (unsigned)seed[i]);
            putchar('\n');
        } else if (kind == 'M') {
            unsigned seed;
            if (scanf("%x", &seed) != 1) return 1;
            port_random_test_set_state(seed);
            printf("%u\n", (unsigned)port_random_test_rand());
        } else return 1;
    }
    return 0;
}
"""


class DeterminismMachineTests(unittest.TestCase):
    def test_locked_generators_match_native(self):
        compiler = Path(r"C:\msys64\mingw32\bin\gcc.exe")
        paths = ["MCGA.HDR", "EGA.CMN", "MCGA.DIF", "MCGA.COD"]
        if not compiler.is_file() or not all((ROOT / "assets" / p).is_file() for p in paths):
            self.skipTest("requires i686 GCC and the locked local original assets")
        sys.path.insert(0, str(ROOT / "build/python"))
        self.addCleanup(sys.path.remove, str(ROOT / "build/python"))
        try:
            from tools.porting.diffharness.emulator import RealModeRunner
            from tools.porting.diffharness.model import MemoryRegion, MemoryWrite, RoutineCase
            from tools.porting.diffharness.oracle import OracleImage, dgroup_segment
        except ModuleNotFoundError as error:
            self.skipTest(f"requires local diffharness dependencies ({error})")

        oracle = OracleImage.load()
        machine = RealModeRunner(oracle, instruction_budget=1000)
        dg = dgroup_segment()
        dg_base = 0x2B770
        kevin = 219466 - dg_base
        msc = 0x3930
        self.assertEqual(oracle.load_image[dg_base + msc:dg_base + msc + 4], b"\x01\0\0\0")
        expected, calls = [], []
        for seed in (b"kevin\0", bytes(6), bytes([255]) * 6, bytes([0, 0, 0, 0, 1, 255])):
            for _ in range(16):
                calls.append("K " + seed.hex(" "))
                result = machine.call(RoutineCase(
                    "Kevin seed and return", "myrandom",
                    memory=[MemoryWrite(dg, kevin, seed)],
                    compare=[MemoryRegion("seed", dg, kevin, 6)]))
                seed = result.memory["seed"]
                expected.append(f"{result.registers['ax']} {seed.hex(' ')}")
        for initial in (0, 1, 0xFFFFFFFF, 0x80000000):
            state = initial
            for _ in range(16):
                calls.append(f"M {state:x}")
                result = machine.call(RoutineCase(
                    "MSC seed and return", "rand",
                    memory=[MemoryWrite(dg, msc, state.to_bytes(4, "little"))],
                    compare=[MemoryRegion("seed", dg, msc, 4)]))
                state = (state * 0x343FD + 0x269EC3) & 0xFFFFFFFF
                self.assertEqual(int.from_bytes(result.memory["seed"], "little"), state)
                expected.append(str(result.registers["ax"]))

        env = dict(os.environ)
        env["PATH"] = str(compiler.parent) + os.pathsep + env.get("PATH", "")
        with tempfile.TemporaryDirectory() as temporary:
            source, executable = [Path(temporary) / name for name in ("probe.c", "probe.exe")]
            source.write_text(HOST_PROBE, encoding="ascii")
            generated = subprocess.run(
                [str(compiler), "-std=c11", "-I", str(ROOT / "port"), str(source),
                 str(ROOT / "port/random.c"), "-o", str(executable)],
                capture_output=True, text=True, timeout=30, env=env)
            self.assertEqual(generated.returncode, 0, generated.stderr)
            actual = subprocess.run([str(executable)], input="\n".join(calls) + "\n",
                                    capture_output=True, text=True, timeout=10, env=env)
            self.assertEqual(actual.returncode, 0, actual.stderr)
            self.assertEqual(actual.stdout.splitlines(), expected)
