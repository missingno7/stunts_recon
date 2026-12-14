"""Locked instruction evidence for the opponent speed-limit branch."""
import struct
import sys
import unittest

from tools.porting.replay_corpus import ROOT


class OpponentPolicyMachineTests(unittest.TestCase):
    def test_moveopponent_compares_wrapped_threshold_as_an_unsigned_word(self):
        required = ('MCGA.HDR', 'EGA.CMN', 'MCGA.DIF', 'MCGA.COD')
        if any(not (ROOT / 'assets' / name).is_file() for name in required):
            self.skipTest('original MCGA assets absent')
        sys.path.insert(0, str(ROOT / 'build/python'))
        try:
            from unicorn import Uc, UC_ARCH_X86, UC_MODE_16
        except ImportError:
            self.skipTest('Unicorn absent')
        from tools.porting.diffharness.emulator import REGS, linear
        from tools.porting.diffharness.oracle import OracleImage, SymbolMap

        load_segment = 0x1000
        image = OracleImage.load(ROOT / 'assets')
        routine = SymbolMap().resolve('moveopponent')
        start, stop = 19391, 19450
        cs, ip = routine.far_at(load_segment)
        self.assertEqual(linear(cs, ip + start - routine.start), linear(load_segment, start))
        machine = Uc(UC_ARCH_X86, UC_MODE_16)
        machine.mem_map(0, 1 << 20)
        machine.mem_write(linear(load_segment, 0), image.relocated(load_segment))
        ds, bp = 0x8000, 0xe100
        for name, value in {'cs': cs, 'ds': ds, 'ss': ds, 'bp': bp}.items():
            machine.reg_write(REGS[name], value)
        mode = linear(ds, bp - 0x0e)
        cases = [
            (1, 120, 0, 1), (1, 127, 0, 1), (1, 128, 0, 1),
            (1, 150, 0, 1), (1, 170, 0, 1), (1, 200, 0, 1),
            (1, 200, 0xc6ff, 1), (1, 200, 0xc700, 0),
            (1, 200, 0xcb00, 0), (1, 200, 0xcb01, 2),
            (1, 0, 0, 1), (1, 255, 0xffff, 2), (2, 200, 0x4301, 2),
        ]
        for input_mode, limit, speed, expected in cases:
            with self.subTest(input_mode=input_mode, limit=limit, speed=speed):
                machine.mem_write(linear(ds, 0x9119), bytes([input_mode]))
                machine.mem_write(linear(ds, 0x911d), bytes([limit]))
                machine.mem_write(linear(ds, 0x8f70), struct.pack('<H', speed))
                machine.mem_write(mode, b'\0')
                machine.emu_start(linear(load_segment, start), linear(load_segment, stop), count=30)
                self.assertEqual(linear(cs, machine.reg_read(REGS['ip'])), linear(load_segment, stop))
                self.assertEqual(machine.mem_read(mode, 1)[0], expected)


if __name__ == '__main__':
    unittest.main()
