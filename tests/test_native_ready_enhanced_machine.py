"""Direct checks of both synthetic workloads against the locked MCGA mover."""

import os
from pathlib import Path
import unittest

from tools.native_ready.enhanced import impact
from tools.native_ready.enhanced.fixtures import IMPACT, LANDING, SEED, TIE
from tools.native_ready.track.catalog import ROOT


class OriginalContactTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        assets = Path(os.environ.get('STUNTS_ASSET_DIR', ROOT/'assets'))
        if not all((assets/n).is_file() for n in
                   ('MCGA.HDR', 'EGA.CMN', 'MCGA.DIF', 'MCGA.COD', 'GAME.PRE')):
            raise unittest.SkipTest('requires original MCGA files and GAME.PRE')
        try:
            from tools.native_ready.enhanced import machine
        except ImportError as exc:
            if exc.name in ('unicorn', 'capstone'):
                raise unittest.SkipTest(f'{exc.name} is unavailable') from exc
            raise
        cls.guest = machine.original()
        cls.observer = machine.Observer

    def test_four_distinct_landings_and_pre_call_heights(self):
        for hz, support, height, y in ((10, [13, 12, 14, 15], [9, -5, 14, 28], 1681),
                                       (20, [26, 24, 27, 28], [9, -5, 13, 27], 1641)):
            rows = list(self.observer(self.guest, LANDING, hz).run(seconds=2))
            self.assertTrue(all(r['draws'] == 0 and r['seed'] == bytes(SEED).hex() for r in rows))
            self.assertEqual([next(r['step'] for r in rows if r['heights'][i] <= 0)
                              for i in range(4)], support)
            hit = rows[min(support)-1]
            self.assertEqual(hit['events'], [['support', 1, 414]])
            self.assertEqual(hit['position'][1], y)
            self.assertEqual(hit['heights'], height)
            self.assertEqual(hit['response'], [384, 512, 384, 384])
            self.assertEqual(hit['offset'], [384, 256, 384, 384])
            self.assertEqual(hit['audio'] & 32, 32)
            self.assertEqual([q[1:3] for q in hit['passes'][0]], [[0, 2]]*4)

    def test_wall_retry_then_pair_and_uncommitted_pose(self):
        for hz, proposed in ((10, [8384, 480, -12395]), (20, [9344, 480, -12374])):
            trial = self.observer(self.guest, IMPACT, hz).run()
            hit = next(trial)
            self.assertEqual([len(p) for p in hit['passes']], [1, 4])
            self.assertEqual(hit['passes'][0], [[0, 0, 1, 0, 161]])
            self.assertEqual(hit['events'][0], ['wall', 0, 161, 30*256])
            self.assertEqual(hit['events'][-5:], [
                ['overlap'], ['pair'], ['finish', 1, 0], ['finish', 1, 1], ['burst', 1, 54]])
            self.assertEqual(hit['position'], list(IMPACT.position))
            self.assertEqual(hit['proposed'], proposed)
            self.assertEqual((hit['speed'], hit['latch'], hit['other']['latch']), (2560, 1, 0))
            self.assertEqual((hit['draws'], hit['other']['draws']), (72, 0))
            self.assertEqual(hit['seed'], 'd5b9ed2bd159')
            again = next(trial)
            self.assertEqual(again['draws'], 0)
            self.assertEqual(again['latch'], int(hz == 20))
            self.assertNotIn(['pair'], again['events'])

    def test_exact_toi_changes_draw_schedule(self):
        for hz in (10, 20):
            hit = next(self.observer(self.guest, TIE, hz).run())
            self.assertEqual((hit['draws'], hit['seed']), (54, 'e0fa44e13a47'))
            self.assertNotIn(['pair'], hit['events'])
            self.assertEqual(hit['other']['crash'], 0)
            seed = list(SEED)
            for _ in range(hit['draws']):
                impact.draw(seed)
            self.assertEqual(bytes(seed).hex(), hit['seed'])
