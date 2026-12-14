"""Bounds and independent arithmetic controls for the isolated timing experiments."""
import importlib.util
import json
import os
from pathlib import Path
import unittest

from tools.native_ready.timestep import model as m

ROOT = Path(__file__).resolve().parents[1]


class TimingTests(unittest.TestCase):
    def test_acceleration_before_travel(self):
        for rate in m.RATES:
            e = m.Engine()
            for phase in range(max(1, rate // 20)):
                e.advance(rate, False, phase)
            # ((96*60 >> 4)*25/30)>>1 = 150 counts.
            self.assertEqual(e.speed, 300 if rate == 10 else 150)
            self.assertEqual(e.rpm, 900)
        self.assertEqual(m.distance(300, 10), 55)
        self.assertEqual(m.distance(150, 20), 13)
        self.assertEqual(6 * m.distance(150, 120), 13.75)

    def test_ratio_engages_one_call_after_arrival(self):
        for rate, steps in ((10, 3), (20, 5)):
            engine = m.Engine(rpm=4500)
            for _ in range(steps):
                engine.control(rate)
                self.assertEqual((engine.gear, engine.ratio, engine.shifting), (2, 24576, 1))
            self.assertEqual(engine.y, 14)
            engine.control(rate)
            self.assertEqual((engine.ratio, engine.shifting), (16384, 0))
            self.assertEqual(engine.hold, 3 * rate // 2)
            engine.rpm = 3000  # Below next upshift after engagement.
            engine.control(rate)
            self.assertEqual(engine.hold, 3 * rate // 2 - 1)

    def test_steering_bands_and_snap(self):
        self.assertEqual(m.steering(-2, 0, 1, 10), 62)
        self.assertEqual(m.steering(-1, 0, 1, 20), 7)
        self.assertEqual(m.steering(0, 208*256-1, 1, 10), 2)
        for rate in (10, 20):
            self.assertEqual(m.steering(0, 208*256, 1, rate), 1)
            self.assertEqual(m.steering(0, 245*256, 2, rate), -1)
            self.assertEqual(m.steering(10, 245*256, 3, rate), 8)
            self.assertEqual(m.steering(9, 245*256, 3, rate), 0)

    def test_shock_sign_threshold_and_return(self):
        for rate in (10, 20):
            self.assertEqual(m.shock(130, 0, -129, rate), (2, 0, 258))
            self.assertEqual(m.shock(130, 0, -130, rate), (0, 0, 130))
            self.assertEqual(m.shock(-187, 0, -101, rate), (-263, 0, -212))
            self.assertEqual(m.shock(350, -3, 300, rate), (384, 0, 350))

    def test_exact_flight_samples(self):
        for g in (15, 19, 21):
            for rate in m.RATES:
                y, fall = 0, -420
                for i in range(1, rate * 2 + 1):
                    y, fall = m.flight(y, fall, g, rate)
                    if i * 20 % rate == 0:
                        t = i * 20 // rate
                        self.assertEqual((y, fall), (420*t - g*t*(t+1)//2, -420 + g*t))

    def test_damping_semigroup_and_integer_floor(self):
        self.assertEqual(m.surface(63, 20), 63)
        for rate in (40, 60, 120, 240):
            v = 64
            for _ in range(rate // 20):
                v = m.surface(v, rate)
            self.assertAlmostEqual(v, 63)

    def test_trajectory_comparison(self):
        ref = list(m.trajectory(20))
        for rate in m.RATES:
            rows = list(m.trajectory(rate))
            self.assertEqual(len(rows), 8*rate)
            self.assertEqual(len(list(m.compare(rate, rows, ref))), 9)
            self.assertEqual(rows[rate*2-1]['jump'], -420/64)
            self.assertEqual([x['gear'] for x in rows[rate-1::rate]], [1,1,1,1,2,2,2,1])
            if rate > 20:
                for a, b in zip(rows[rate//20-1::rate//20], ref, strict=True):
                    self.assertEqual((a['gear'], a['ratio']), (b['gear'], b['ratio']))
                    self.assertLess(abs(a['mph']-b['mph']), 0.125)

    def test_quantization_controls(self):
        from tools.native_ready.timestep.quantization import probe
        # 60 mph covers 28160 P/s. 120 * floor(28160/120) = 28080.
        self.assertEqual(probe(120)['lost_P'], 80)
        self.assertEqual(probe(120)['naive_P'], 21 * 10 * 5 // 6)
        self.assertTrue(probe(40)['sample_hit'])
        self.assertFalse(probe(60)['sample_hit'])

    def test_inventory(self):
        rows = json.loads((ROOT/'docs/native-ready/data/timestep-inventory.json').read_text())
        self.assertEqual(set('ABCDEFGHIJ'), {r['classification'] for r in rows})
        sources = {}
        for r in rows:
            for field in ('location', 'symbol', 'expression', 'hz_10', 'hz_20',
                          'evidence_class', 'observable_consequence', 'higher_frequency',
                          'must_stay_discrete'):
                self.assertTrue(r[field].strip(), field)
            path, lines = r['location'].split(':')
            if path not in sources:
                sources[path] = (ROOT/path).read_text(encoding='utf-8')
            self.assertIn(r['symbol'].split('.')[0], sources[path])
            self.assertRegex(lines, r'^\d+(-\d+)?$')
        self.assertTrue({'game/rpmrand.ASM', 'lib/timerint.ASM', 'game/race.c',
                         'game/carsim.c', 'lib/audioply.c'} <= sources.keys())

    def test_original_steps(self):
        assets = Path(os.environ.get('STUNTS_ASSET_DIR', ROOT/'assets'))
        if not all((assets/name).is_file() for name in ('MCGA.HDR','EGA.CMN','MCGA.DIF','MCGA.COD')):
            self.skipTest('Original assets unavailable')
        from tools.native_ready.timestep.verify import verify
        if importlib.util.find_spec('unicorn') is None:
            self.skipTest('Unicorn unavailable')
        counts = verify()
        self.assertEqual(counts['dosteering@087b2'], 368)
        self.assertEqual(counts['doengine@07a78'], 244)
        self.assertEqual(counts['doshock@085f6'], 240)
        self.assertEqual(counts['movecar@04da2'], 8)
        self.assertEqual(counts['movesim@07008'], 2)
        self.assertEqual(counts['gameint@12596'], 96)
        self.assertEqual(sum(counts.values()), 972)


if __name__ == '__main__':
    unittest.main()
