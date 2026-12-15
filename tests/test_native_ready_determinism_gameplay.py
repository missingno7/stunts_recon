"""Execute the native opponent policy and bounded track mapper in the PE."""
import os
from pathlib import Path
import struct
import sys
import unittest

from tests.test_native_ready_determinism_parity import GCC, NativeImage
from tools.native_ready.determinism.harness import ROOT, layout


class NativeRoundThreeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        executable = Path(os.environ.get(
            "STUNTS_TEST_EXECUTABLE", ROOT / "build/sdl3/stunts.exe"))
        if not (GCC.is_file() and executable.is_file()):
            raise unittest.SkipTest("requires i686 MinGW and a built native executable")
        sys.path.insert(0, str(ROOT / "build/python"))
        cls.addClassCleanup(sys.path.remove, str(ROOT / "build/python"))
        try:
            import unicorn
        except ImportError as error:
            raise unittest.SkipTest("requires local Unicorn") from error
        cls.native = NativeImage(executable, unicorn)
        cls.fields = {field.name: field.offset for field in layout("GAMESTATE")[0]}

    def stub_allocation_span(self, machine, offset, size):
        # Return fixture allocator metadata without running SDL or importing
        # the native C runtime in the isolated PE mapping.
        span = (b"\x8b\x44\x24\x08\xc7\x00" + struct.pack("<I", offset) +
                b"\x8b\x44\x24\x0c\xc7\x00" + struct.pack("<I", size) +
                b"\xb8\x01\x00\x00\x00\xc3")
        machine.mem_write(self.native.symbols["port_memory_span"], span)

    def test_moveopponent_passes_unsigned_policy_to_doengine(self):
        from unicorn import UC_HOOK_CODE
        from unicorn.x86_const import UC_X86_REG_ESP

        native = self.native
        cases = (
            (1, 120, 0, 1), (1, 127, 0, 1), (1, 128, 0, 1),
            (1, 150, 0, 1), (1, 170, 0, 1), (1, 200, 0, 1),
            (1, 200, 0xc6ff, 1), (1, 200, 0xc700, 0),
            (1, 200, 0xcb00, 0), (1, 200, 0xcb01, 2),
            (1, 0, 0, 1), (1, 255, 0xffff, 2), (2, 200, 0x4301, 2),
        )
        for input_mode, limit, speed, expected in cases:
            with self.subTest(input_mode=input_mode, limit=limit, speed=speed):
                machine = native.map()
                core = native.symbols["core"]
                result = []

                def put(name, value, size=1):
                    machine.mem_write(core + self.fields[name], value.to_bytes(size, "little"))

                def before_engine(uc, _address, _size, _data):
                    result.append(uc.mem_read(uc.reg_read(UC_X86_REG_ESP) + 4, 1)[0])
                    uc.emu_stop()

                native.put(machine, "rate_frame", 20)
                put("game_inputmode", input_mode)
                put("game_opponent_speed_limit", limit)
                put("opponentstate.car_speed", speed, 2)
                put("opponentstate.car_sumSurfRearWheels", 1)
                put("playerstate.car_posWorld1.lz", 1024 << 6, 4)
                put("opponentstate.car_route_center.z", 1024, 2)
                engine = native.symbols["doengine"]
                machine.hook_add(UC_HOOK_CODE, before_engine, begin=engine, end=engine)
                machine.mem_write(0x30007000, struct.pack("<I", 0x30008000))
                machine.reg_write(UC_X86_REG_ESP, 0x30007000)
                machine.emu_start(native.symbols["moveopponent"], 0x30008000, count=100000)
                self.assertEqual(result, [expected])

    def test_song_mapper_bounds_call_reference_by_far_word_and_owned_span(self):
        native = self.native
        song = 0x30001000
        # One track at song+14; each CALL can name that track. A bound of
        # song+28 permits the first CALL and SELECT, then stops the scan.
        event = b"\x00\xe6\x00trk0"
        header = struct.pack("<IH4sI", 0, 1, b"trk0", 0) + bytes(4)
        fixture = header + event + b"\x00\xdc\x00" + event
        for offset, size, relocates in ((0, 40, True), (0x8000, 40, False), (0, 24, False)):
            with self.subTest(offset=offset, size=size):
                machine = native.map()
                machine.mem_write(song, fixture)
                self.stub_allocation_span(machine, offset, size)
                native.call(machine, "audio_map_song_tracks", song)
                expected = struct.pack("<I", song + 14) if relocates else b"trk0"
                self.assertEqual(machine.mem_read(song + 21, 4), expected)
                self.assertEqual(machine.mem_read(song + 31, 4), b"trk0")
        # An event started below the numeric bound may finish above it.
        machine = native.map()
        machine.mem_write(song, header + event * 2)
        self.stub_allocation_span(machine, 0, 40)
        native.call(machine, "audio_map_song_tracks", song)
        self.assertEqual(machine.mem_read(song + 28, 4), struct.pack("<I", song + 14))

        # A continuation sequence at the end of an owned page has no
        # terminating byte. An unchecked read hits unmapped memory.
        machine = native.map()
        machine.mem_map(0x31000000, 0x1000)
        edge = 0x31000fe0
        machine.mem_write(edge, header + b"\x80" * 14)
        self.stub_allocation_span(machine, 0, 32)
        native.call(machine, "audio_map_song_tracks", edge)

    def test_wrapped_route_word_uses_logical_paragraphs_and_owned_bytes(self):
        native = self.native
        first, second = 0x31000000, 0x32000000
        resources = 0x30001000
        for size, expected in ((0x8001, 247), (0x7ffe, 0)):
            with self.subTest(size=size):
                machine = native.map()
                machine.mem_map(first, 0x9000)
                machine.mem_map(second, 0x9000)
                machine.mem_write(resources, struct.pack("<4I", first, 1, second, 0))
                machine.mem_write(second + 0x7ffe, struct.pack("<H", 247))
                self.stub_allocation_span(machine, 0, size)
                native.call(machine, "port_classic_route_setup", resources, 2)
                bits = machine.mem_read(native.symbols["port_classic_route_wrap"], 2)
                self.assertEqual(int.from_bytes(bits, "little"), expected)

    def test_findcar_can_report_a_matching_pseudo_node(self):
        native = self.native
        machine = native.map()
        primary, alternate, columns, replay, appendix = (
            0x30001000, 0x30002000, 0x30003000, 0x30004000, 0x30009000)
        node, penalty = 0x3000a000, 0x3000a002
        native.put(machine, "g_trackpiecescounter", 1)
        for symbol, address in (
                ("g_td01_track_filecpy", primary), ("trackdata_penalty_related", alternate),
                ("g_column_of_trkdata21_pth", columns), ("g_tdreplay16buf", replay),
                ("coursedataappend_address", appendix)):
            native.put(machine, symbol, address, 4)
        machine.mem_write(primary, b"\xff\xff")
        machine.mem_write(alternate, b"\xff\xff")
        core = native.symbols["core"]
        machine.mem_write(core + self.fields["playerstate.car_posWorld1.lz"], struct.pack("<i", 29 << 16))
        machine.mem_write(core + self.fields["game_startcol"], struct.pack("<4h", 1, 1, 1, 1))
        self.assertEqual(native.call(machine, "findcar", node, penalty) & 0xff, 1)
        self.assertEqual(struct.unpack("<2h", machine.mem_read(node, 4)), (-1, 0))


if __name__ == "__main__":
    unittest.main()
