"""One pure changed-support contract; no Torch, image, checkpoint or old tests."""
from __future__ import annotations

import ast
from collections import Counter
import hashlib
import json
import math
from pathlib import Path
import struct
from types import SimpleNamespace
import unittest


ROOT = Path(__file__).resolve().parents[1]


def definitions(path, names, namespace):
    tree = ast.parse(path.read_text('utf-8'))
    selected = [node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name in names]
    if {node.name for node in selected} != set(names):
        raise AssertionError('Exact requested pure definitions required')
    exec(compile(ast.Module(body=selected, type_ignores=[]), str(path), 'exec'), namespace)
    return namespace


class Phase5SupportContract(unittest.TestCase):
    def test_complete_positive_support_and_continued_cursors(self):
        plan = json.loads((ROOT/'configs/training/r18-focus-surface-phase5-v1.plan.json').read_text('utf-8'))
        original = Path(plan['execution']['original_project_root'])/'mc_inspection'
        v2 = definitions(original/'native_detector_v2_worker.py', {'checked_number', 'bbox', 'class_key'},
                         {'math': math, 'CLASS_MAP': [
                             {'model_class': 1, 'family': 'surface', 'source_native_class_id': 0,
                              'source_native_class_name': 'surface defect'}]})
        geometry = definitions(original/'native_v3_geometry.py', {'target_crop', 'float32_box', 'clip_boxes'},
                               {'math': math, 'struct': struct, 'TILE_SIZE': 512,
                                'JITTERS': ((0, 0), (-64, -64), (-64, 64), (64, -64), (64, 64)),
                                'v2': SimpleNamespace(**{key: v2[key] for key in ('checked_number', 'bbox', 'class_key')})})
        geometry = SimpleNamespace(**{key: geometry[key] for key in ('target_crop', 'clip_boxes')})
        worker = definitions(ROOT/'tools/rtdetr-r18-focus-phase5-worker-v1.py',
                             {'require', 'salt', 'opaque', 'source_boxes', 'canonical_sha',
                              'build_positive_support_pool', 'phase5_step'}, {'hashlib': hashlib, 'json': json})
        rows = json.loads(Path(plan['execution']['train_manifest']['path']).read_text('utf-8'))['samples']
        self.assertEqual((len(rows), sum(bool(r['boxes']) for r in rows), sum(len(r['boxes']) for r in rows)),
                         (542, 43, 56))
        self.assertTrue(all(r['original_split'] == 'train' and r['effective_role'] == 'TRAIN' for r in rows))
        axis = lambda span: sorted(set(range(0, span-512+1, 410)) | {span-512})
        grid = [(x, y, x+512, y+512) for y in axis(2048) for x in axis(2448)]
        targets = [(row, index) for row in rows for index in range(len(row['boxes']))]
        pool = worker['build_positive_support_pool'](rows, grid, targets, geometry)
        self.assertEqual(len(pool), 175)
        self.assertEqual(Counter(x['support_kind'] for x in pool), {'grid_positive': 119, 'full_anchor': 56})
        self.assertEqual(worker['canonical_sha'](pool), plan['sampling']['positive']['support_pool_sha256'])
        self.assertEqual(pool, worker['build_positive_support_pool'](list(reversed(rows)), grid,
                                                                   list(reversed(targets)), geometry))
        by_id = {row['sample_id']: row for row in rows}
        full_ids = set()
        partial_seen = thin_seen = multiple_labels_seen = False
        for support in pool:
            row = by_id[support['sample_id']]
            labels = geometry.clip_boxes(worker['source_boxes'](row), 'surface', row['width'], row['height'],
                                         tuple(support['crop']))
            self.assertTrue(labels)
            actual = [{'source_box_index': x['source_box_index'], 'fraction': x['source_retained_area_fraction'],
                       'full_original_box_retained': x['full_original_box_retained']} for x in labels]
            self.assertEqual(actual, support['source_GT_retained_area_fractions'])
            # Independent geometric membership: every original box with positive
            # intersection appears, including non-anchor and tiny partial GT.
            tx1, ty1, tx2, ty2 = support['crop']
            expected_indices = [i for i, box in enumerate(row['boxes'])
                                if min(box['xyxy'][2], tx2) > max(box['xyxy'][0], tx1)
                                and min(box['xyxy'][3], ty2) > max(box['xyxy'][1], ty1)]
            self.assertEqual([x['source_box_index'] for x in actual], expected_indices)
            self.assertTrue(all(math.isfinite(x['fraction']) and 0 < x['fraction'] <= 1 for x in actual))
            partial_seen |= any(not x['full_original_box_retained'] for x in actual)
            thin_seen |= any(x['fraction'] < .25 for x in actual)
            multiple_labels_seen |= len(actual) > 1
            if support['support_kind'] == 'full_anchor':
                index = support['anchor_source_box_index']
                self.assertEqual(support['target_id'], row['sample_id']+':gt:'+str(index))
                self.assertEqual(support['anchor_variant'], 0)
                self.assertTrue(next(x for x in actual if x['source_box_index'] == index)['full_original_box_retained'])
                full_ids.add(support['target_id'])
            else:
                self.assertIsNone(support['target_id'])
                self.assertEqual(support['crop'], list(grid[support['tile_index']]))
        self.assertEqual(len(full_ids), 56)
        self.assertTrue(partial_seen and thin_seen and multiple_labels_seen)
        steps = [worker['phase5_step'](step) for step in range(700)]
        self.assertEqual(Counter(x['kind'] for x in steps), {'positive': 350, 'hard_negative': 175, 'uniform_normal': 175})
        positives = [x for x in steps if x['kind'] == 'positive']
        hard = [x for x in steps if x['kind'] == 'hard_negative']
        normal = [x for x in steps if x['kind'] == 'uniform_normal']
        self.assertEqual([x['positive_support_ordinal'] for x in positives], list(range(350)))
        self.assertEqual([x['sampling_ordinal'] for x in positives], list(range(850, 1200)))
        self.assertEqual(Counter(pool[x['positive_support_ordinal'] % 175]['support_id'] for x in positives),
                         {item['support_id']: 2 for item in pool})
        self.assertEqual([x['sampling_ordinal'] for x in hard], list(range(825, 1000)))
        self.assertEqual([x['hard_pool_generation_ordinal'] for x in hard], list(range(150, 325)))
        self.assertEqual([x['sampling_ordinal'] for x in normal], list(range(625, 800)))
        with self.assertRaises(ValueError):
            worker['phase5_step'](700)
        with self.assertRaises(ValueError):
            worker['phase5_step'](-1)
        # A full anchor and a subpixel-width clipped neighbour must both survive.
        synthetic = {'sample_id': 'a'*64, 'width': 1024, 'height': 1024,
                     'boxes': [{'xyxy': [100., 100., 200., 200.]},
                               {'xyxy': [511.75, 20., 530., 60.]},
                               {'xyxy': [700., 700., 720., 720.]}]}
        synthetic_grid = [(0, 0, 512, 512), (512, 512, 1024, 1024)]
        synthetic_pool = worker['build_positive_support_pool']([synthetic], synthetic_grid,
                                                              [(synthetic, i) for i in range(3)], geometry)
        selected = next(x for x in synthetic_pool if x['support_kind'] == 'grid_positive' and x['tile_index'] == 0)
        self.assertEqual([x['source_box_index'] for x in selected['source_GT_retained_area_fractions']], [0, 1])
        self.assertLess(selected['source_GT_retained_area_fractions'][1]['fraction'], .25)
        self.assertGreater(selected['source_GT_retained_area_fractions'][1]['fraction'], 0)


if __name__ == '__main__':
    unittest.main()
