from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
if not (ROOT / 'tools/context.py').is_file():
    ROOT = Path.cwd()
sys.path.insert(0, str(ROOT / 'tools'))

import context
from common import write_json


class SourceHandoffCurrentNamesTest(unittest.TestCase):
    def test_current_code_names_use_exact_machine_starts_and_preserve_aliases(self):
        scratch = ROOT / 'build/workers/nr-handoff2'
        scratch.mkdir(parents=True, exist_ok=True)
        inventory = {'functions': [dict(name='update_player_state', stable_id='load_04da2',
                                        start=19874, end=19900)]}
        with TemporaryDirectory(dir=scratch) as temp:
            root = Path(temp)
            write_json(root / 'evidence/functions.json', inventory)
            write_json(root / 'layout/manifest.json', {'owners': []})
            write_json(root / 'layout/names-registry.json', {'names': {
                '19874': dict(kind='code', name='movecar', inventory_name='update_player_state'),
                '19875': dict(kind='code', name='interior_label'),
                '19876': dict(kind='data', name='data_label'),
                '19877': dict(kind='code', name='update_player_state'),
            }})
            with patch.object(context, 'ROOT', root):
                stable = context.packet('load_04da2')
                self.assertEqual(stable, context.packet('movecar'))
                self.assertEqual(stable, context.packet('update_player_state'))
                for name in ('interior_label', 'data_label'):
                    with self.subTest(name=name), self.assertRaisesRegex(ValueError, 'Unknown or ambiguous'):
                        context.packet(name)


if __name__ == '__main__':
    unittest.main()
