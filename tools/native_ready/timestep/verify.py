"""Bounded original-image checks. No compiler, host DLL or generated oracle."""
import sys
from pathlib import Path
from struct import pack, pack_into, unpack_from

from . import model as m

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / 'build/python'))

# load offsets relative to DGROUP 2b770, layout/names-registry.json.
DS = 0x3B77
CORE = 214164 - 0x2B770
CAR = CORE + 0x152
SIMD = 220762 - 0x2B770
RATE = 215504 - 0x2B770
TABLE = 215528 - 0x2B770
CACHED = 219680 - 0x2B770
INTERVAL = 219648 - 0x2B770
REPLAY = 218670 - 0x2B770


def setup():
    s = bytearray(0x308)
    pack_into('<Bx6H', s, 0, 3, m.MASS, m.BRAKE, m.IDLE, m.DOWN, m.UP, m.MAX)
    pack_into('<4H', s, 14, *m.RATIOS)
    for i, point in enumerate(m.KNOB):
        pack_into('<hh', s, 28 + 4*i, *point)
    pack_into('<HB', s, 56, m.AERO, m.TORQUE)
    s[59:163] = bytes(map(m.torque, range(104)))
    pack_into('<HH', s, 0x304, 0, 0x6000)
    return s


def check(label, actual, expected):
    if actual != expected:
        raise AssertionError(f'{label}: machine {actual} vs model {expected}')


def verify():
    from tools.porting.diffharness.emulator import RealModeRunner
    from tools.porting.diffharness.model import MemoryRegion, MemoryWrite, RoutineCase

    runner = RealModeRunner(instruction_budget=50000)
    counts = {}
    simd = setup()
    aero = MemoryWrite(0x6000, 0, pack('<64h', *map(m.drag, range(64))))

    def call(name, args, data, extra=(), region=None):
        writes = [MemoryWrite(DS, offset, raw) for offset, raw in data.items()]
        writes.append(MemoryWrite(DS, RATE, pack('<H', rate)))
        region = region or MemoryRegion('out', DS, CAR, 208)
        result = runner.call(RoutineCase(name, name, args, memory=writes + list(extra),
                                         compare=[region]))
        counts[name] = counts.get(name, 0) + 1
        return result.memory['out'], result.registers['ax']

    for rate in (10, 20):
        # initsim(-3) configures the original lookup and timing without a race.
        table, _ = call('initsim', [-3], {}, region=MemoryRegion('out', DS, TABLE, 2))
        check('table', table, pack('<H', 0x64A if rate == 10 else 0x60A))
        car = bytearray(208)
        e = m.Engine()
        pack_into('<h', car, 0x22, e.rpm)
        pack_into('<HHhxxh', car, 0x30, e.ratio, e.ratio >> 8, e.x, e.y)
        car[0xbe:0xc2] = bytes([1, 2, 2, 4])
        car[0xcc] = 1
        angle, offset, target = 0, 0, 32
        for i in range(8 * rate):
            brake, key, height = m.stimulus(i, rate)
            car, _ = call('doengine', [2 if brake else 1, 0, CAR, SIMD],
                          {CAR: car, SIMD: simd}, [aero])
            e.advance(rate, brake)
            check(('engine', rate, i), (unpack_from('<HH', car, 42), unpack_from('<H', car, 34)[0],
                                        unpack_from('<Hxxhxxh', car, 48), car[190], car[198],
                                        car[202], car[203]),
                  ((e.speed, e.speed), e.rpm, (e.ratio, e.x, e.y), e.gear, e.limiter,
                   e.shifting, e.hold))
            car, _ = call('dosteering', [key], {CAR: car, TABLE: table})
            angle = m.steering(angle, e.speed, key, rate)
            check(('steer', rate, i), unpack_from('<h', car, 32)[0], angle)
            out, ax = call('doshock', [CAR, height, 0],
                           {CAR+84: pack('<h', offset), CAR+108: pack('<h', target)})
            offset, target, ret = m.shock(offset, target, height, rate)
            check(('shock', rate, i), (*unpack_from('<h22xh', out, 84), ax),
                  (offset, target, ret & 65535))
        for band in range(16):
            for key, old in enumerate((7, -15, 15, 150)):
                speed = (band << 12) + 1
                out, _ = call('dosteering', [key], {CAR+32: pack('<h', old),
                                                   CAR+44: pack('<H', speed), TABLE: table})
                check(('band', rate, band, key), unpack_from('<h', out, 32)[0],
                      m.steering(old, speed, key, rate))
        for wheels in range(1, 5):
            out, _ = call('dohandling', [CAR, SIMD, 1],
                          {CAR+44: pack('<H', 30721), CAR+193: bytes([4] + [4]*wheels), SIMD: simd})
            check(('surface', rate, wheels), unpack_from('<H', out, 44)[0],
                  m.surface(30721, rate, wheels))

        # Logo mode gives a flat height query without track resources. Wheels at
        # zero local X/Z, suspension initially zero. Check all four before refit.
        base = 202814 - 0x2B770  # polygon.c INIT_MATRIX
        identity, _ = call('xformy', [base, 0], {}, region=MemoryRegion('out', DS, base, 18))
        for speed, fall in ((0, -420), (257, 0), (30721, 107), (62720, 200)):
            y = 64000
            z = 200000
            out, _ = call('movecar', [CAR, SIMD, CAR+208, SIMD, 0],
                          {base: identity, CORE+0x3f5: b'\x02', CAR: pack('<iii', 200000, y+384, z),
                           CAR+44: pack('<H', speed), CAR+76: pack('<4h', *([fall]*4)), SIMD: simd})
            for w, gravity in enumerate((21, 21, 15, 15)):
                new_y, new_fall = m.flight(y, fall, gravity, rate)
                check(('flight', rate, speed, w),
                      (unpack_from('<h', out, 76+2*w)[0], *unpack_from('<hh', out, 118+6*w)),
                      (new_fall, new_y >> 6, (z + m.distance(speed, rate)) >> 6))
            check(('travel', rate, speed), unpack_from('<i', out, 8)[0], z + m.distance(speed, rate))

        # Test each landing-free debris axis at rotation zero, plus the
        # asymmetric large-drop limiter with torque either side of its gate.
        out, _ = call('update_crash_debris', [],
                      {base: identity, CORE+0x38e: pack('<h', 500),
                       CORE+0x3be: pack('<h', 120)},
                      region=MemoryRegion('out', DS, CORE, 0x460))
        rise, fall = m.flight(0, -120, 19, rate)
        check(('debris', rate), tuple(unpack_from(fmt, out, loc)[0] for fmt, loc in
                                      [('<i', 96), ('<i', 192), ('<h', 0x2fe),
                                       ('<h', 0x32e), ('<h', 0x3be)]),
              (rise, 500, 16, 16, -fall))
        for idle_torque, expected in ((125, 0), (126, 30)):
            params = simd.copy()
            params[58] = idle_torque
            out, _ = call('doengine', [0, 0, CAR, SIMD],
                          {CAR+34: pack('<H', 5000), CAR+42: pack('<HH', 4096, 4096),
                           CAR+48: pack('<HH', 24576, 96), CAR+192: bytes((2, 4)),
                           SIMD: params}, [aero])
            check(('limiter', rate, idle_torque), out[198], expected)

        # Replay with a long synthetic duration, no pending sound records.
        # Carry callback state between calls, including the slow-mode divider.
        lo = 0x7592
        for mode in (0, 2, 3):
            state = bytearray(0xacfa-lo)
            state[0xa642-lo] = 2  # gm_playmode
            state[0x9276-lo] = mode
            state[0x931a-lo] = 1  # timeraud
            state[0x9dbf-lo] = 2  # slomodiv8
            period = 100 // rate
            pack_into('<H', state, 0x922c-lo, period)
            pack_into('<H', state, 0x9234+24-lo, 100)  # GAMEINFO.game_recordedframes
            for tick in range(2*period + 1):
                state, _ = call('gameint', [], {lo: state},
                                region=MemoryRegion('out', DS, lo, len(state)))
                expiries = 1 + tick // period
                target = {0: expiries, 2: expiries // 2, 3: 2 * expiries}[mode]
                check(('transport', rate, mode, tick),
                      (unpack_from('<H', state)[0], unpack_from('<H', state, 0xacf8-lo)[0],
                       state[0x931a-lo], unpack_from('<H', state, 0x8c84-lo)[0]),
                      (target, expiries, period - tick % period, tick + 1))

        # Synthetic RAM long enough for 40 records. Observe the actual slot
        # touched at the frame 6000 boundary, without testing a host overrun.
        slot = 6000 // (30 * rate)
        out, _ = call('movesim', [], {CORE+0x140: pack('<H', 6000),
                                      INTERVAL: pack('<H', 30 * rate),
                                      REPLAY: pack('<HH', 0, 0x6000),
                                      CACHED: pack('<HH', 0, 0x5000)},
                      region=MemoryRegion('out', 0x5000, slot*1120, 1120))
        check(('snapshot', rate, slot), unpack_from('<H', out, 0x140)[0], 6000)
    return {f'{name}@{runner.symbols.resolve(name).start:05x}': n for name, n in counts.items()}


if __name__ == '__main__':
    print(verify())
