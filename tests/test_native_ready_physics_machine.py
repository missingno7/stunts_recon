"""Direct, deterministic comparisons to FAR routines in the locked image."""
import json
import os
from pathlib import Path
from random import Random
from struct import pack, pack_into, unpack_from
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT/'build/python')]
from tools.native_ready.physics import model as m

ASSETS = Path(os.environ.get('STUNTS_ASSET_DIR', ROOT/'assets'))
CAR, SPEC, DRAG = 0xc000, 0xc100, 0xc500


def words(*values):
    return pack('<'+'H'*len(values), *(m.u(x) for x in values))


def field(data, off, fmt='h'):
    return unpack_from('<'+fmt, data, off)[0]


class PhysicsMachine(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not all((ASSETS/f).is_file() for f in ('MCGA.HDR','MCGA.DIF','MCGA.COD','EGA.CMN')):
            raise unittest.SkipTest('local MCGA assets required')
        try:
            from tools.porting.diffharness.emulator import RealModeRunner
        except ImportError as exc:
            if exc.name in ('unicorn', 'capstone'):
                raise unittest.SkipTest(str(exc))
            raise
        from tools.porting.diffharness.oracle import dgroup_segment
        cls.runner = RealModeRunner()
        cls.ds = dgroup_segment(cls.runner.load_segment)

    def call(self, name, args, data=None, result=CAR):
        from tools.porting.diffharness.model import RoutineCase, MemoryRegion, MemoryWrite
        writes = [MemoryWrite(self.ds, addr, value) for addr, value in (data or {}).items()]
        case = RoutineCase(name, name, args, memory=writes,
                           compare=[MemoryRegion('record', self.ds, result, 0xd0)])
        r = self.runner.call(case)
        return r.registers['ax'], r.memory['record']

    def test_rpm(self):
        rand = Random(501)
        for i in range(40):
            args = (rand.randrange(65536), [0, 1, 32768, 65535, rand.randrange(65536)][i%5],
                    rand.randrange(65536), i%2, 800)
            self.assertEqual(self.call('calcrpm', args)[0], m.rpm(*args), args)

    def check_drive(self, setup, d, hz, buttons, rear, front, slope, auto, ai):
        spec = m.Setup.from_simd(setup)
        raw = bytearray(setup)
        raw[0x304:0x308] = words(DRAG, self.ds)
        car = bytearray(0xd0)
        for off, value in [(30,slope),(34,d.rpm),(42,d.speed),(44,d.road),(48,d.ratio),
                           (50,d.ratio >> 8),(52,d.knob[0]),(56,d.knob[1]),
                           (58,spec.knobs[d.gear][0]),(60,spec.knobs[d.gear][1])]:
            car[off:off+2] = words(value)
        car[190:194] = bytes([d.gear,front,rear,front+rear])
        car[198] = d.limiter
        car[202:205] = bytes([d.changing,d.timer,auto])
        _, new = self.call('doengine', [buttons, ai is not None, CAR, SPEC], {
            CAR: car, SPEC: raw, DRAG: words(*(spec.drag*i*i >> 9 for i in range(64))),
            0x9260: words(hz), 0x95e0: bytes([ai or 0])})
        actual = m.Drive(field(new,42,'H'), field(new,44,'H'), field(new,34), new[190],
                         field(new,48,'H'), (field(new,52), field(new,56)),
                         bool(new[202]), new[203], new[198])
        self.assertEqual(actual, m.engine(d, spec, hz, buttons, rear, front, slope, auto, ai),
                         (d, hz, buttons, rear, front, slope, auto, ai))
        return actual

    def test_engine_and_shifts(self):
        raw = bytearray(0x308)
        pack_into('<BB13H', raw, 0, 3, 0, 15, 320, 800, 2000, 7000, 8500, 0, 49000, 22000,
                  11000, 0, 0, 0)
        pack_into('<8h', raw, 28, 12,24,12,12,12,36,30,12)
        raw[56:59] = bytes([25,0,180])
        raw[59:163] = bytes(range(150,46,-1))
        spec = m.Setup.from_simd(raw)
        rand = Random(502)
        for i in range(130):
            gear = rand.randint(1,3)
            v = rand.choice([0, 32767, 32768, 62720, 65535, rand.randrange(65536)])
            w = rand.choice([v, m.u(v+5120), m.u(v-5121), rand.randrange(65536)])
            r = rand.choice([1999,2000,2599,2600,4999,5000,7000,7001,8500,8501,rand.randrange(8500)])
            d = m.Drive(v, w, r, gear, spec.ratios[gear], spec.knobs[gear], limiter=i%6)
            self.check_drive(raw, d, rand.choice([10,20]), rand.choice([0,1,1,1,2,3,17,33,49]),
                             rand.choice([0,2,2]), 2, rand.randint(-130,130), i%2,
                             rand.choice([None, 156, 200, 201]))
        for hz in (10,20):
            d = m.Drive(23000,23000,7600,2,22000,(12,36))
            for j in range(10):
                d = self.check_drive(raw,d,hz,17 if not j else 1,2,2,0,False,None)
            self.assertFalse(d.changing)
            self.assertEqual(d.ratio,11000)

    def test_steer(self):
        rand = Random(503)
        for hz in (10,20):
            for i in range(80):
                v = i//4*4096 if i < 64 else rand.randrange(65536)
                a = rand.choice([-240,-2,-1,0,1,2,239,rand.randint(-240,240)])
                _, data = self.call('dosteering', [i%4], {
                    0x9260: words(hz), 0x9278: words(1610 if hz == 10 else 1546),
                    0x8e96: words(a), 0x8ea2: words(v)}, 0x8e96)
                self.assertEqual(field(data,0), m.steer(hz,v,a,i%4), (hz,v,a,i%4))

    def test_grip(self):
        rand = Random(504)
        spec = bytearray(0x308)
        sliding = [0,256,192,64,128]
        pack_into('<h', spec,164,420)
        pack_into('<5h',spec,180,*sliding)
        for i in range(96):
            car = bytearray(208)
            v = rand.choice([0,32768,62720,rand.randrange(65536)])
            a, d, spin = rand.randint(-240,240), rand.randint(-512,512), rand.choice([0,1,-1,20])
            surf = [i//2]*4 if i < 10 else rand.choices(range(5), k=4)
            for off, value in [(32,a),(42,v),(44,v),(54,d),(62,spin)]:
                car[off:off+2] = words(value)
            car[193:198] = bytes([sum(surf)]+surf)
            _, out = self.call('dohandling', [CAR,SPEC,i%2], {CAR:car,SPEC:spec})
            actual = (field(out,42,'H'),field(out,44,'H'),*(field(out,k) for k in (54,62,64,68,70)),
                      bool(out[199]))
            self.assertEqual(actual, m.grip(v,v,a,d,spin,surf,420,sliding,i%2),
                             (i,v,a,d,spin,surf))

    def test_shock(self):
        rand = Random(505)
        for i in range(80):
            j = i%4
            o, t = rand.randint(-384,384), rand.randint(-384,384)
            h = rand.choice([-289-o,-288-o,-287-o,-1,0,1,192,193,rand.randint(-32768,32767)])
            ax, data = self.call('doshock', [CAR,h,j], {
                CAR+84+2*j: words(o), CAR+108+2*j: words(t)})
            self.assertEqual((m.s(ax),field(data,84+2*j),field(data,108+2*j)),
                             m.shock(o,t,h), (o,t,h))

    def mover_fixture(self, wheels):
        spec = bytearray(0x308)
        for i, (x,z) in enumerate(wheels):
            pack_into('<3h',spec,210+6*i,x,0,z)
        # Reproduce polygon.c's startup cache with the guest's own xformy.
        matrices = {}
        for angle in range(0,1024,256):
            dest = self.call('makematrix', [0,0,angle,0])[0]
            matrices[dest] = self.call('xformy', [dest,angle], result=dest)[1][:18]
        self.assertEqual(len(matrices),4)
        return {**matrices,SPEC:spec,0x9119:b'\x02'}

    def test_airborne_orientation(self):
        rand = Random(506)
        wheels = [(-960,1856),(960,1856),(960,-1856),(-960,-1856)]
        fixture = self.mover_fixture(wheels)
        for i in range(48):
            hz = (10,20)[i%2]
            v = rand.choice([0,32768,62720,rand.randrange(65536)])
            fall = [0]*4 if i < 8 else [rand.randint(0,2000) for _ in wheels]
            yaw = i//2*256 if i < 8 else rand.randrange(1024)
            car = bytearray(208)
            pack_into('<3i',car,0,655360,65536,655360)
            pack_into('<h',car,24,yaw)
            pack_into('<H',car,44,v)
            pack_into('<4h',car,76,*fall)
            _, out = self.call('movecar', [CAR,SPEC,0,0,0], {
                **fixture,CAR:car,0x9260:words(hz)})
            x,y,z = unpack_from('<3i',out)
            self.assertEqual(((x-655360,y,z-655360),unpack_from('<4h',out,76),
                              unpack_from('<3h',out,24)),
                             m.flight(hz,v,wheels,fall,65536,yaw), (i,hz,v,fall,yaw))

    def test_powergear(self):
        from tools.native_ready.physics.powergear import records, top
        setups = list(records())
        if not setups:
            self.skipTest("local CAR*.RES required")
        for name, raw in setups:
            spec = m.Setup.from_simd(raw)
            for hz in (10,20):
                for mph in (192,220,224,225,245):
                    with self.subTest(car=name,hz=hz,mph=mph):
                        d = top(spec,256*mph)
                        self.check_drive(raw,d,hz,1,2,2,0,False,None)

    def test_retention_and_landing(self):
        from tools.native_ready.physics.powergear import records, top
        setups = dict(records())
        if not setups:
            self.skipTest("local CAR*.RES required")
        for car, start, airborne in [('CARPMIN',220,0), ('CARFGTO',224,0),
                                     ('CARFGTO',225,0), ('CARVETT',245,0),
                                     ('CARPMIN',213,6), ('CARANSX',180,0)]:
            if car not in setups:
                continue
            raw = setups[car]
            d = top(m.Setup.from_simd(raw),256*start)
            for i in range(airborne+6):
                contact = 2 if i >= airborne else 0
                d = self.check_drive(raw,d,20,1,contact,contact,0,False,None)

    def test_car_contact(self):
        from tools.native_ready.physics.contact import collision
        rand = Random(507)
        for i in range(60):
            if i < 10:
                a,b,x,y = 0, [0,1,9,10,30,31,42,43,127,245][i]*256, 512,0
            else:
                a,b,x,y = (rand.randrange(k) for k in (65536,65536,1024,1024))
            ax, data = self.call('calccoll',[CAR,SPEC],{
                CAR+24:words(x), CAR+44:words(a), SPEC+24:words(y), SPEC+44:words(b)})
            expected = collision(a,b,x,y)
            self.assertEqual((field(data,44,'H'),field(data,54),bool(ax & 255),data[200]),
                             (expected[0],expected[2],expected[4],1), (a,b,x,y))
            self.assertEqual(field(data,42,'H'),expected[0])

    def test_plane_normal(self):
        rand = Random(508)
        for i in range(48):
            normal = [rand.randint(-8192,8192) for _ in range(3)]
            point = [rand.randint(-32768,32767) for _ in range(3)]
            if i < 5:
                normal, point = [0,8191,0],[0,i-2,0]
            ax, _ = self.call('vec_normalInnerProduct', [*point,CAR,self.ds], {CAR:words(*normal)})
            self.assertEqual(m.s(ax),m.s(m.trunc(sum(a*b for a,b in zip(normal,point)),8192)))

    def test_tables_and_polar_origin(self):
        data = json.loads((ROOT/'docs/native-ready/data/physics-constants.json').read_text(encoding='utf-8-sig'))
        constants = {r['name']: r['value'] for r in data['constants']}
        base = (self.ds-self.runner.load_segment)*16
        image = self.runner.oracle.load_image
        for offset, key in [(1546,'steer_20'),(1610,'steer_10'),(1672,'steer_10_tail')]:
            values = constants[key]
            self.assertEqual(tuple(values),unpack_from('<'+str(len(values))+'b',image,base+offset))
        from math import atan, pi
        self.assertEqual(tuple(round(atan(i/256)*512/pi) for i in range(257)),
                         unpack_from('<257B',image,base+14672))
        self.assertEqual(tuple(m.sine(i) for i in range(257)),
                         unpack_from('<257H',image,base+19588))
        from tools.porting.diffharness.model import RoutineCase
        for initial in (0,0x8492):
            case = RoutineCase('polar origin','intatan',[0,0],registers={'ax':initial})
            self.assertEqual(self.runner.call(case).registers['ax'],initial)

    def test_mixed_water_reads_word_after_sliding(self):
        car = bytearray(208)
        car[193:198] = bytes([8,1,1,1,5])
        spec = bytearray(0x308)
        pack_into('<h', spec,164,512)
        for word in (0, 17, -19):
            pack_into('<6h',spec,180,0,256,192,64,128,word)
            _, out = self.call('dohandling', [CAR,SPEC,1], {CAR:car,SPEC:spec})
            self.assertEqual(field(out,70),768+word)

    def test_car_record_geometry(self):
        from tools.native_ready.physics.powergear import records
        setups = list(records())
        if not setups:
            self.skipTest("local CAR*.RES required")
        for name, raw in setups:
            self.assertEqual(field(raw,190),0,name)
            self.assertEqual([(field(raw,210+6*i)>0, field(raw,214+6*i)>0) for i in range(4)],
                             [(False,True),(True,True),(True,False),(False,False)],name)

    def test_inversion_and_touchdown(self):
        fixture = self.mover_fixture([(-960,1856),(960,1856),(960,-1856),(-960,-1856)])
        player = 0x8e76
        for speed, height, expected_y, expected_fall in [
            (7680,640,430,(21,21,15,15)), (7681,640,832,(0,0,0,0)),
            (7681,1151,1343,(0,0,0,0)), (7681,1152,1134,(21,21,15,15))]:
            car = bytearray(208)
            pack_into('<3i',car,0,655360,height,655360)
            pack_into('<h',car,28,512)
            pack_into('<H',car,44,speed)
            car[193] = 4
            _, out = self.call('movecar', [player,SPEC,0,0,0], {
                **fixture,player:car,0x9260:words(20)},player)
            self.assertEqual(field(out,4,'i'), expected_y)
            self.assertEqual(unpack_from('<4h',out,76), expected_fall)
        for fall in (250,251,23275,23276):
            car = bytearray(208)
            pack_into('<3i',car,0,655360,384,655360)
            pack_into('<h',car,76,fall)
            _, out = self.call('movecar', [player,SPEC,0,0,0], {
                **fixture,player:car,0x9260:words(20)},player)
            self.assertEqual(field(out,76),0)
            self.assertEqual(bool(out[207]&32),fall>250)
            self.assertEqual(out[201],int(fall>23275))
