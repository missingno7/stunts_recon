"""Focused regressions for DOS layout aliases and bounded compatibility policies."""
import os
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import unittest

from tools.native_ready.determinism.harness import ROOT, WORK, compare, layout, run, read_rows

GCC = Path(r"C:\msys64\mingw32\bin\gcc.exe")
SDK = Path(r"C:\tools\sdl3-3.4.16-i686")
DLL_BUILD = WORK / "parity-sdl3-accept"
ASSETS = ROOT / "assets"
REPLAY = ASSETS / "DEFAULT.RPL"


def compiler_env():
    return dict(os.environ, PATH=os.pathsep.join((str(GCC.parent), str(SDK / "bin"),
                                                os.environ.get("PATH", ""))))


class NativeImage:
    """Map the production executable for isolated calls without starting SDL."""
    def __init__(self, path, unicorn):
        self.unicorn = unicorn
        self.symbols = {}
        nm = subprocess.run([str(GCC.with_name("nm.exe")), "-n", str(path)], text=True,
                            capture_output=True, check=True, timeout=15, env=compiler_env())
        for line in nm.stdout.splitlines():
            parts = line.split()
            if len(parts) == 3 and parts[2].startswith("_"):
                self.symbols[parts[2][1:]] = int(parts[0], 16)
        self.image = path.read_bytes()
        pe, = struct.unpack_from("<I", self.image, 0x3c)
        self.sections, = struct.unpack_from("<H", self.image, pe + 6)
        optional, = struct.unpack_from("<H", self.image, pe + 20)
        self.base, = struct.unpack_from("<I", self.image, pe + 24 + 28)
        self.extent, = struct.unpack_from("<I", self.image, pe + 24 + 56)
        self.table = pe + 24 + optional

    def map(self):
        u = self.unicorn
        machine = u.Uc(u.UC_ARCH_X86, u.UC_MODE_32)
        machine.mem_map(self.base, (self.extent + 0xfff) & ~0xfff)
        for i in range(self.sections):
            _, rva, size, offset = struct.unpack_from("<4I", self.image, self.table + i * 40 + 8)
            if size:
                machine.mem_write(self.base + rva, self.image[offset:offset + size])
        machine.mem_map(0x30000000, 0x10000)
        return machine

    def call(self, machine, name, *arguments):
        from unicorn.x86_const import UC_X86_REG_EAX, UC_X86_REG_EIP, UC_X86_REG_ESP
        stack = 0x30007000
        sentinel = 0x30008000
        machine.mem_write(stack, struct.pack(f"<{1+len(arguments)}I", sentinel,
                                             *(x & 0xffffffff for x in arguments)))
        machine.reg_write(UC_X86_REG_ESP, stack)
        machine.emu_start(self.symbols[name], sentinel, count=100000)
        if machine.reg_read(UC_X86_REG_EIP) != sentinel:
            raise AssertionError(f"{name} did not return")
        return machine.reg_read(UC_X86_REG_EAX)

    def put(self, machine, name, bits, size=2):
        machine.mem_write(self.symbols[name], bits.to_bytes(size, "little"))


class NativeParityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.exe = Path(os.environ.get("STUNTS_TEST_EXECUTABLE", DLL_BUILD / "stunts.exe"))
        if not (GCC.is_file() and cls.exe.is_file()):
            raise unittest.SkipTest("requires i686 MinGW and the isolated port parity build")
        sys.path.insert(0, str(ROOT / "build/python"))
        cls.addClassCleanup(sys.path.remove, str(ROOT / "build/python"))
        try:
            import unicorn
        except ImportError as error:
            raise unittest.SkipTest("requires local Unicorn") from error
        cls.native = NativeImage(cls.exe, unicorn)
        cls.fields = {f.name: f.offset for f in layout("GAMESTATE")[0]}

    def test_native_10hz_last_steering_row(self):
        n = self.native
        native = []
        for command in range(4):
            machine = n.map()
            n.put(machine, "rate_frame", 10)
            n.put(machine, "table_lookup", n.symbols["steerWhlRespTable_10fps"], 4)
            core = n.symbols["core"]
            machine.mem_write(core + self.fields["playerstate.car_speed2"], b"\x00\xf0")
            n.call(machine, "dosteering", command)
            word = machine.mem_read(core + self.fields["playerstate.car_steeringAngle"], 2)
            native.append(int.from_bytes(word, "little", signed=True))
        self.assertEqual(native, [0, 1, -1, 0])

    def test_mixed_wheels_read_the_water_word(self):
        n = self.native
        machine = n.map()
        car, simd = 0x30001000, 0x30002000
        fields = {f.name: f.offset for f in layout("CARSTATE")[0]}

        def put(name, value, size=1):
            machine.mem_write(car + fields[name], value.to_bytes(size, "little"))

        put("car_sumSurfAllWheels", 4)
        put("car_speed", 20 << 8, 2)
        for i, surface in enumerate((5, 1, 1, 3)):
            put(f"car_surfaceWhl[{i}]", surface)
        machine.mem_write(simd + 0xa4, struct.pack("<h", 512))
        machine.mem_write(simd + 0xb4, struct.pack("<6h", 10, 20, 30, 40, 50, 70))
        n.put(machine, "rate_frame", 20)
        n.call(machine, "dohandling", car, simd, 0)
        grip = machine.mem_read(car + fields["car_surfacegrip_sum"], 2)
        self.assertEqual(int.from_bytes(grip, "little"), 150)

    def test_polar_zero_preserves_matrix_ax_at_the_affected_call_site(self):
        n = self.native
        machine = n.map()
        matrix = 0x30002000
        machine.mem_write(matrix + 16, struct.pack("<H", 0x1234))
        for input_z, expected in ((0, 0x1234), (0x123, (0x1234 * 0x123 * 4) & 0xffff)):
            found = n.call(machine, "port_intatan_after_matrix", 0, 0, matrix, input_z)
            self.assertEqual(found & 0xffff, expected)
        self.assertEqual(n.call(machine, "port_intatan_after_matrix", 0, 1, matrix, 0) & 0xffff, 0)

    def test_penalty_search_treats_missing_edges_as_terminal(self):
        n = self.native
        machine = n.map()
        primary, index, penalty = 0x30001010, 0x30001020, 0x30001028
        n.put(machine, "g_trackpiecescounter", 1)
        n.put(machine, "g_td01_track_filecpy", primary, 4)
        machine.mem_write(primary, b"\xff\xff")
        car_position = self.fields["playerstate.car_posWorld1.lx"]
        machine.mem_write(n.symbols["core"] + car_position, struct.pack("<iii", 1 << 16, 0, 1 << 16))
        found = n.call(machine, "findcar", index, penalty)
        self.assertEqual(found & 0xff, 1)
        self.assertEqual(int.from_bytes(machine.mem_read(penalty, 2), "little", signed=True), -2)

    def test_row_29_auxiliary_geometry_uses_the_logical_audio_offset(self):
        n = self.native
        machine = n.map()
        elements, terrain, points = 0x30001000, 0x30002000, 0x30003000
        n.put(machine, "td14tb", elements, 4)
        n.put(machine, "td15p_9", terrain, 4)
        machine.mem_write(elements + 7, b"\xfe")
        machine.mem_write(elements + 37, b"\x55")
        for table, values in (
                ("lnoffsets", (30 * (29 - j) for j in range(30))),
                ("gterrtrk", (30 * j for j in range(30))),
                ("trackctrpos2", (1024 * j + 512 for j in range(30))),
                ("row_ctr_zs", (1024 * (29 - j) + 512 for j in range(30))),
                ("xcols", (1024 * j for j in range(30)))):
            machine.mem_write(n.symbols[table], struct.pack("<30h", *values))
        for seed in (128, 640):
            n.put(machine, "port_classic_chht_offset", seed)
            count = n.call(machine, "getwpinfo", 7, 29, points)
            actual = list(struct.iter_unpack("<3h", machine.mem_read(points, 12)))
            self.assertEqual(count & 0xffff, 2)
            self.assertEqual(actual, [(7620, 0, seed - 512), (7740, 0, seed + 512)])

    def test_extra_checkpoints_have_separate_storage(self):
        n = self.native
        machine = n.map()
        start = 0x30000000
        n.put(machine, "cvxs_a", start, 4)
        self.assertEqual(n.call(machine, "port_classic_checkpoint", 19), start + 19 * 1120)
        slot20 = n.call(machine, "port_classic_checkpoint", 20)
        slot39 = n.call(machine, "port_classic_checkpoint", 39)
        self.assertNotEqual(slot20, start + 20 * 1120)
        self.assertEqual(slot39, slot20 + 19 * 1120)


class NativeParityRaceTests(unittest.TestCase):
    def setUp(self):
        self.exe = Path(os.environ.get("STUNTS_TEST_EXECUTABLE", DLL_BUILD / "stunts.exe"))
        if not self.exe.is_file() or not REPLAY.is_file() or not (ASSETS / "FONTDEF.FNT").is_file():
            self.skipTest("requires the isolated port build and original assets")
        temporary = tempfile.TemporaryDirectory(dir=WORK if WORK.is_dir() else None)
        self.addCleanup(temporary.cleanup)
        self.folder = Path(temporary.name)

    def test_driver_disabled_with_stock_assets_and_camera_changes(self):
        a = self.folder / "baseline"
        b = self.folder / "no_driver"
        run(self.exe, REPLAY, a, mode="race", steps=32)
        receipt = run(self.exe, REPLAY, b, mode="race", steps=32, audio="none", host_trace=True)
        self.assertIsNone(receipt["audio_bank_alias"])
        self.assertEqual(receipt["audio_sink"]["submitted_frames"], 0)
        c = self.folder / "track_camera"
        run(self.exe, REPLAY, c, mode="race", steps=32, camera=3)
        for variant in (b, c):
            self.assertTrue(compare(a / "steps.jsonl", variant / "steps.jsonl", profile="raw")["equal"])

    def test_10hz_replay_passes_the_historical_twentieth_slot(self):
        tape = bytearray(REPLAY.read_bytes())
        tape[22] = 10
        path = self.folder / "classic10.rpl"
        path.write_bytes(tape)
        output = self.folder / "long"
        receipt = run(self.exe, path, output, steps=6302)
        self.assertEqual(receipt["last"], 6302)
        last = None
        for last in read_rows(output / "steps.jsonl"):
            pass
        self.assertEqual(last["step"], 6302)
