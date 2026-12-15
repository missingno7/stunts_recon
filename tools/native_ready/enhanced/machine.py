"""Stateful read probes on the diffharness image. No guest code changes."""

from hashlib import sha256
import os
from pathlib import Path
from struct import pack_into, unpack, unpack_from

from tools.native_ready.track.machine import (
    COLLISION, DS, MAP, PLANE, ROOT, Machine, Track, asset_chunks, words,
)
from tools.native_ready.physics.model import s
from tools.porting.diffharness.emulator import REGS, linear
from unicorn import Uc, UC_ARCH_X86, UC_HOOK_CODE, UC_MODE_16

from .fixtures import BOX, ORIGIN, SECONDS, SEED, WHEELS


def world(position):
    x, y, z = position
    return (ORIGIN*64 + x, y, ORIGIN*64 + z)


def local(position):
    x, y, z = position
    return [x - ORIGIN*64, y, z - ORIGIN*64]


def initial(position, angles, speed, fall, grounded):
    car = bytearray(208)
    pack_into('<6i3h', car, 0, *world(position), *world(position), *angles)
    pack_into('<2H', car, 42, speed, speed)
    pack_into('<4h', car, 76, *fall)
    x, _, z = world(position)
    for i, (dx, dz) in enumerate(WHEELS):
        # The air start has no wall. Only X/Z history matters for the barn.
        for start, y in ((116, position[1]//64 - 6), (140, position[1]//64 + BOX[1])):
            pack_into('<3h', car, start + 6*i, x//64 + dx, y, z//64 + dz)
    if grounded:
        car[191:198] = bytes([8, 8, 16, 4, 4, 4, 4])
    return bytes(car)


class Observer:
    """One bounded run, same stack and data between original far calls."""
    def __init__(self, machine, case, hz):
        if hz not in (10, 20):
            raise ValueError('guest supports only 10 or 20 Hz')
        self.case, self.hz = case, hz
        self.runner = machine.runner
        self.base = self.runner.load_segment
        self.addr = machine.address
        self.uc = Uc(UC_ARCH_X86, UC_MODE_16)
        self.uc.mem_map(0, 1 << 20)
        self.uc.mem_write(self.base << 4, machine.oracle.relocated(self.base))
        self.routines = {name: self.runner.symbols.resolve(name)
                         for name in ('movecar', 'makematrix', 'xformy')}
        for angle in range(0, 1024, 256):
            dest = self.call('makematrix', 0, 0, angle, 0)
            self.call('xformy', dest, angle)

        maps = bytearray(2*PLANE)
        maps[30*10+10] = case.code
        for item in machine.input_cells(Track.from_bytes(maps)):
            self.uc.mem_write(linear(item.segment, item.offset), bytes(item.data))
        chunks = asset_chunks(machine.oracle.asset_dir / 'GAME.PRE')
        if len(chunks['plan']) != 536*34 or len(chunks['wall']) != 191*6:
            raise ValueError('unexpected collision resources')
        self.uc.mem_write(COLLISION << 4, chunks['plan'])
        self.uc.mem_write((COLLISION << 4)+0x5000, chunks['wall'])
        self.uc.mem_write((MAP << 4)+2*PLANE, bytes([255])*PLANE)
        self.put(self.addr('g_planlist'), words(0, COLLISION))
        self.put(self.addr('wallrecrecord'), words(0x5000, COLLISION))
        self.put(self.addr('td19hdl'), words(2*PLANE, MAP))
        self.put(self.addr('rate_frame'), words(hz))
        self.put(self.addr('inrepflg'), b'\x01')
        self.put(self.addr('randomseeds'), bytes(SEED))
        self.core = self.addr('core')
        self.put(self.core, bytes(1120))
        self.put(self.core + 0x3f5, b'\x01')
        self.car = self.core + 0x152
        self.simd = self.addr('simdp7')
        self.put(self.simd+200, words(*BOX))
        for i, (x, z) in enumerate(WHEELS):
            self.put(self.simd+210+6*i, words(x*64, 0, z*64))
        self.put(self.car, initial(case.position, case.angles, case.speed, case.fall,
                                   case.parked is not None))
        self.put(self.addr('globalgamesettings')+6, bytes([int(case.parked is not None)]))
        if case.parked:
            self.put(self.car+208, initial(case.parked, (0,)*3, 0, (0,)*4, True))

        self.entries = {self.runner.symbols.resolve(n).start: n for n in
                        ('myrandom', 'rand', 'calccoll', 'finishgame', 'init_explode')}
        for pc in (*self.entries, 0x51a2, 0x525a, 0x54e5, 0x56f9, 0x5ce8, 0x5e6a, 0x5e6d,
                   0x6531, 0x58a3, 0x59cf, 0x5b7d):
            where = linear(self.base, pc)
            self.uc.hook_add(UC_HOOK_CODE, self.observe, pc, where, where)

    def put(self, offset, raw):
        self.uc.mem_write(linear(DS, offset), raw)

    def read(self, offset, size):
        return bytes(self.uc.mem_read(linear(DS, offset), size))

    def word(self, name):
        return unpack('<h', self.read(self.addr(name), 2))[0]

    def reg(self, name):
        return self.uc.reg_read(REGS[name]) & 65535

    def call(self, name, *args):
        cs, ip = self.routines[name].far_at(self.base)
        sp = 0xf000
        self.put(sp, words(0, 0x7000, *args))
        for reg, value in dict(cs=cs, ip=ip, ds=DS, ss=DS, es=0xa000, sp=sp,
                               bp=0, ax=0, bx=0, cx=0, dx=0, si=0, di=0).items():
            self.uc.reg_write(REGS[reg], value)
        self.uc.emu_start(linear(cs, ip), 0x70000, count=200000, timeout=1000000)
        if linear(self.reg('cs'), self.reg('ip')) != 0x70000 or self.reg('sp') != sp+4:
            raise RuntimeError(f'{name} failed to return within call budget')
        return self.reg('ax')

    def observe(self, uc, address, size, pc):
        name = self.entries.get(pc)
        if name == 'myrandom':
            self.draws += 1
        elif name == 'rand':
            raise AssertionError('unexpected MSC random draw')
        elif name == 'calccoll':
            self.events.append(['pair'])
        elif name == 'finishgame':
            self.events.append(['finish', *unpack('<2h', self.read(self.reg('sp')+4, 4))])
        elif name == 'init_explode':
            self.events.append(['burst', unpack('<h', self.read(self.reg('sp')+4, 2))[0],
                                self.draws])
        elif pc == 0x6531:
            self.events.append(['overlap'])
        elif pc == 0x51a2:
            self.passes.append([])
        elif pc in (0x58a3, 0x59cf, 0x5b7d):
            slot = self.reg('di')
            value = unpack('<h', self.read(self.reg('bp') - 0x140 + slot, 2))[0]
            self.angle_reads.append([pc, slot//2, value])
        elif pc == 0x5e6a:
            # doshock can rewrite its own value argument. Read before the call.
            car, h, wheel = unpack('<Hhh', self.read(self.reg('sp')+2, 6))
            if car != self.active or wheel != len(self.response):
                raise AssertionError('unexpected shock arguments')
            self.response.append([h])
        elif pc == 0x5e6d:
            self.response[-1].append(s(self.reg('ax')))
        else:
            i = self.read(self.reg('bp') - 0xe8, 1)[0]
            if pc == 0x525a:
                self.passes[-1].append([i, self.word('pl_i'), self.word('hgthgt'),
                                        self.word('nextpos_normalip'), self.word('wall')])
            elif pc == 0x54e5:
                self.events.append(['wall', i, self.word('wall'), self.reg('ax')])
            elif pc == 0x56f9:
                self.passes[-1][-1].append(s(self.reg('ax')))
            elif pc == 0x5ce8:
                v = unpack('<h', self.read(self.active+76+2*i, 2))[0]
                self.events.append(['support', i, v])

    def move(self, actor):
        self.active = self.car + actor*208
        self.put(self.active+207, b'\x01')
        self.events, self.passes, self.response, self.draws = [], [], [], 0
        self.angle_reads = []
        self.call('movecar', self.active, self.simd, self.car+(1-actor)*208, self.simd, actor)
        raw = self.read(self.active, 208)
        last = self.passes[-1]
        if len(last) != 4 or len(self.response) != 4 or any(
                q[0] != i or len(q) != 6 or q[5] != self.response[i][0]
                for i, q in enumerate(last)):
            raise AssertionError('incomplete wheel pass or shock mismatch')
        proposed = [unpack('<i', self.read(self.addr(n), 4))[0]
                    for n in ('centerpos', 'veh_position', 'veh_z')]
        return dict(events=self.events, passes=self.passes, draws=self.draws,
                    angle_reads=self.angle_reads, slip=unpack_from('<h', raw, 54)[0],
                    seed=self.read(self.addr('randomseeds'), 6).hex(),
                    position=local(unpack_from('<3i', raw)), proposed=local(proposed),
                    angles=list(unpack_from('<3h', raw, 24)), speed=unpack_from('<H', raw, 44)[0],
                    fall=list(unpack_from('<4h', raw, 76)), offset=list(unpack_from('<4h', raw, 84)),
                    surface=list(raw[194:198]), latch=raw[200], crash=raw[201], audio=raw[207],
                    heights=[v[0] for v in self.response], response=[v[1] for v in self.response],
                    wheel_y=[unpack_from('<h', raw, 118+6*i)[0] for i in range(4)],
                    iterations=len(self.passes))

    def run(self, seconds=SECONDS):
        for step in range(seconds*self.hz):
            self.put(self.core+0x140, words(step+1))
            if self.case.stop(step*20//self.hz):
                self.put(self.car+42, words(0, 0))
            row = self.move(0)
            if self.case.parked:
                row['other'] = self.move(1)
            row['step'] = step+1
            row['core_sha256'] = sha256(self.read(self.core, 1120)).hexdigest()
            yield row


def original():
    return Machine(Path(os.environ.get('STUNTS_ASSET_DIR', ROOT/'assets')))
