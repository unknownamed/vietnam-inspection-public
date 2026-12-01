"""One pure fresh-run schedule/split guard; no Torch, images or model loads."""
from __future__ import annotations

import ast
from collections import Counter
import hashlib
from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[1]


class FreshCocoRecipeContract(unittest.TestCase):
    def test_fresh_FIT_pair_schedule_warmup_decay_and_VAL_exclusion(self):
        path = ROOT/'tools/rtdetr-r18-fresh-coco-worker-v1.py'
        names = {'require', 'salt', 'learning_rates', 'validate_split', 'training_pair'}
        functions = [node for node in ast.parse(path.read_text('utf-8')).body
                     if isinstance(node, ast.FunctionDef) and node.name in names]
        self.assertEqual({node.name for node in functions}, names)
        ns = {'hashlib': hashlib, 'UPDATES': 600}
        exec(compile(ast.Module(body=functions, type_ignores=[]), str(path), 'exec'), ns)
        rows = []
        for index in range(542):
            count = 2 if index < 11 or index in (35, 36) else 1 if index < 43 else 0
            rows.append({'sample_id': f'{index:064x}', 'boxes': [{} for _ in range(count)],
                         'decoded_pixel_sha256': f'{index+1000:064x}', 'image_sha256': f'{index+2000:064x}',
                         'original_split': 'train', 'effective_role': 'TRAIN'})
        fit_ids = [row['sample_id'] for row in rows[:35]+rows[43:443]]
        val_ids = [row['sample_id'] for row in rows[35:43]+rows[443:]]
        split = {'schema_version': 1, 'proposal_id': 'r18-fresh-coco-split-v1', 'new_run_not_resume': True,
                 'fit_sample_ids': fit_ids, 'internal_val_sample_ids': val_ids,
                 'counts': {'FIT': {'samples': 435, 'positive': 35, 'normal': 400, 'original_GT_boxes': 46},
                            'INTERNAL_VAL': {'samples': 107, 'positive': 8, 'normal': 99, 'original_GT_boxes': 10}}}
        fit, val = ns['validate_split'](rows, split)
        self.assertEqual({row['sample_id'] for row in fit}, set(fit_ids))
        self.assertEqual({row['sample_id'] for row in val}, set(val_ids))
        positive = sorted((row['sample_id']+':gt:'+str(index) for row in fit for index in range(len(row['boxes']))),
                          key=lambda target: (ns['salt']('positive_order', target), target))
        normal = sorted((row['sample_id'] for row in fit if not row['boxes']),
                        key=lambda identity: (ns['salt']('uniform_order', identity), identity))
        grid = [(index*10, 0, index*10+512, 512) for index in range(30)]
        schedule = [ns['training_pair'](step, positive, normal, grid) for step in range(600)]
        visits = [selection for _, pair in schedule for selection in pair]
        self.assertEqual(Counter(item['kind'] for item in visits), {'positive': 600, 'uniform_normal': 600})
        self.assertEqual([item['exposure_ordinal'] for item in visits], list(range(1200)))
        self.assertTrue(all(item['role'] == 'FIT' and item['sample_id'] in fit_ids
                            and item['sample_id'] not in val_ids for item in visits))
        for step, (_, pair) in enumerate(schedule):
            self.assertEqual([item['microstep'] for item in pair], [0, 1])
            self.assertEqual(pair[0]['target_id'], positive[step % 46])
            self.assertEqual(pair[0]['anchor_variant'], (step//46) % 5)
            self.assertEqual(pair[1]['sample_id'], normal[step % 400])
        self.assertEqual(len({pair[1]['sample_id'] for _, pair in schedule[:400]}), 400)
        first, revisited = schedule[0][1][1], schedule[400][1][1]
        self.assertEqual(first['sample_id'], revisited['sample_id'])
        self.assertEqual(revisited['native_grid_tile_index'], (first['native_grid_tile_index']+1) % 30)
        self.assertAlmostEqual(schedule[0][0]['warmup_factor'], .118)
        self.assertEqual(schedule[49][0]['warmup_factor'], 1.)
        self.assertEqual(schedule[50][0]['warmup_factor'], 1.)
        self.assertEqual(schedule[399][0]['decay_factor'], 1.)
        self.assertEqual(schedule[400][0]['decay_factor'], .1)
        self.assertAlmostEqual(schedule[399][0]['head_learning_rate'], 1e-4)
        self.assertAlmostEqual(schedule[400][0]['head_learning_rate'], 1e-5)
        self.assertAlmostEqual(schedule[599][0]['backbone_learning_rate'], 2e-6)
        for invalid in (-1, 600, True, 0.):
            with self.assertRaises(ValueError):
                ns['learning_rates'](invalid)
        rows[35]['decoded_pixel_sha256'] = rows[0]['decoded_pixel_sha256']
        with self.assertRaisesRegex(ValueError, 'exact_content_group_split_across_FIT_and_INTERNAL_VAL'):
            ns['validate_split'](rows, split)
        rows[35]['decoded_pixel_sha256'] = f'{1035:064x}'
        rows[0]['effective_role'] = 'DEV'
        with self.assertRaises(ValueError):
            ns['validate_split'](rows, split)


if __name__ == '__main__':
    unittest.main()
