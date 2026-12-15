"""Independent arithmetic and state invariants for the contact trials."""

from fractions import Fraction
import unittest

from tools.native_ready.enhanced import impact, landing, report
from tools.native_ready.enhanced.fixtures import IMPACT, RATES, SEED, TIE


class ContactTests(unittest.TestCase):
    def test_suspension_rate_and_depth_controls(self):
        s = landing.S
        for hz in RATES:
            n = hz//20
            for policy in ('entry', 'scaled'):
                o = 0
                for _ in range(n):
                    o, _ = landing.suspension(policy, o, 201, n, False)
                self.assertEqual(o, 192*s)
                for _ in range(n):
                    o, _ = landing.suspension(policy, o, 0, n, False)
                self.assertEqual(o, 64*s)
            o, _ = landing.suspension('entry', 0, -12, n, True)
            self.assertEqual(o, -12*s)
            self.assertEqual(landing.suspension('entry', o, -12, n, False)[0], o)
            self.assertEqual(landing.suspension('scaled', 0, -12, n, True)[0], -12*s//n)
        # Equality at -288 selects 3/4 compression, including its response.
        self.assertEqual(landing.suspension('clocked', -280*s, -8, 2, True), (-286*s, -282*s))

    def test_coupled_air_and_boundary_control(self):
        for hz in RATES:
            n = hz//20
            rows = list(landing.run(hz, 'clocked', seconds=3))
            self.assertEqual(rows[n-1]['fall'], [-69, -69, -75, -75])
            self.assertTrue(all(r['offset'] == [0]*4 for r in rows[:n-1]))
            self.assertTrue(all(r['speed'] == 12*256 for r in rows[:2*hz]))
            self.assertTrue(all(r['speed'] == 0 for r in rows[2*hz:]))
            first = [next(r['step'] for r in rows if r['heights'][i] <= 0) for i in range(4)]
            self.assertEqual(sorted(range(4), key=first.__getitem__), [1, 0, 2, 3])
            self.assertEqual(len(set(first)), 4)
            self.assertLess(rows[min(first)-1]['angles'][1], 0)
            self.assertTrue(all(r['fall'][i] == 0 for r in rows
                                for i, h in enumerate(r['heights']) if h <= 0))

    def test_repeated_height_control_and_replay(self):
        a = list(landing.run(240, 'repeat'))
        b = list(landing.run(240, 'clocked'))
        self.assertGreater(report.spread(a[-480:])[1], 0)
        self.assertEqual(report.spread(b[-480:]), [0, 0, 0])
        self.assertEqual(report.stream(b), report.stream(landing.run(240, 'clocked')))

    def test_analytic_first_hit_and_control(self):
        for hz in RATES:
            for case, gap in ((IMPACT, 1), (TIE, 14)):
                rows = list(impact.run(case, hz, 'batch', seconds=1))
                hit, = [r for r in rows if r['events']]
                # 40 mph = 880/3 W/s. Pair approach > 30 mph, 30 mph speed loss.
                self.assertEqual(Fraction(*hit['event_time']), Fraction(3*gap, 880))
                self.assertEqual(hit['speed'], 10*256)
                self.assertEqual(hit['iterations'], 2)
                self.assertEqual(sum(r['draws'] for r in rows), 24*3)
                self.assertEqual(rows[-1]['position'][2], case.position[2]+64*gap)
                self.assertEqual(rows[-1]['speed'], 0)
                self.assertEqual(report.stream(rows), report.stream(
                    impact.run(case, hz, 'batch', seconds=1, reverse=True)))
                quantized = next(r for r in impact.run(case, hz, 'endpoint') if r['events'])
                self.assertEqual(Fraction(*quantized['event_time']), Fraction(hit['step'], hz))

    def test_tie_break_and_first_only_counterexample(self):
        planes = list(impact.barriers(TIE))
        for order in (planes, reversed(planes)):
            hits = impact.hits(order, TIE.position[2], TIE.position[2]+14*64)
            self.assertEqual(hits, [(1, 'wall', 0, 161), (1, 'pair', -1, 1)])
        hit = next(r for r in impact.run(TIE, 120, 'first') if r['events'])
        self.assertEqual((hit['draws'], hit['other_crash']), (54, 0))

    def test_rng_increment_wrap(self):
        seed = [0, 0, 0, 0, 0, 255]
        self.assertEqual(impact.draw(seed), 0)
        self.assertEqual(seed, [0]*6)
        seed = list(SEED)
        self.assertEqual(impact.draw(seed), sum(SEED))
        self.assertEqual(seed, [56, 53, 48, 41, 30, 18])

    def test_truncated_or_reordered_stream_rejected(self):
        rows = list(landing.run(40, 'clocked'))
        with self.assertRaises(ValueError):
            report.check_window(rows[:-1], 40)
        rows[1], rows[2] = rows[2], rows[1]
        with self.assertRaises(ValueError):
            report.check_window(rows, 40)

    def test_metrics_use_only_common_landing_endpoints(self):
        def sample(i, y):
            return dict(step=i, position=[0, y, 0], angles=[0]*3, offset=[0]*4)
        reference = [sample(i, i) for i in range(1, 161)]
        for hz in (10, *RATES):
            points = []
            for i in range(1, hz*8+1):
                whole, remainder = divmod(i*20, hz)
                keep = not remainder and hz < i <= 2*hz
                points.append(sample(i, whole+3 if keep else -10000))
            self.assertEqual(report.errors(points, hz, reference)['y'], [3, 3])
