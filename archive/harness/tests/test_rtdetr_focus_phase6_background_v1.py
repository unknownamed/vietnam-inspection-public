"""Pure changed-background selection contract; no Torch, images or model loads."""
from __future__ import annotations

import ast
from collections import Counter
import hashlib
from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[1]


def definitions(path, names):
    tree = ast.parse(path.read_text('utf-8'))
    selected = [node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name in names]
    if {node.name for node in selected} != set(names):
        raise AssertionError('Exact requested pure definitions required')
    namespace = {'hashlib': hashlib}
    exec(compile(ast.Module(body=selected, type_ignores=[]), str(path), 'exec'), namespace)
    return namespace


class Phase6BackgroundContract(unittest.TestCase):
    def test_unseen_cyclic_background_and_continued_stream(self):
        worker = definitions(ROOT/'tools/rtdetr-r18-focus-phase6-worker-v1.py',
                             {'require', 'salt', 'phase6_step', 'select_uniform_grid_crop',
                              'phase6_uniform_cohort'})
        step = worker['phase6_step']
        select = worker['select_uniform_grid_crop']
        preview = worker['phase6_uniform_cohort']
        schedule = [step(i) for i in range(400)]
        self.assertEqual(Counter(row['kind'] for row in schedule),
                         {'positive': 200, 'hard_negative': 100, 'uniform_normal': 100})
        for offset in range(0, 400, 4):
            self.assertEqual([row['kind'] for row in schedule[offset:offset+4]],
                             ['positive', 'hard_negative', 'positive', 'uniform_normal'])
        positive = [row for row in schedule if row['kind'] == 'positive']
        hard = [row for row in schedule if row['kind'] == 'hard_negative']
        uniform = [row for row in schedule if row['kind'] == 'uniform_normal']
        self.assertEqual([row['sampling_ordinal'] for row in positive], list(range(1200, 1400)))
        self.assertEqual([row['positive_support_ordinal'] for row in positive], list(range(350, 550)))
        self.assertEqual([row['sampling_ordinal'] for row in hard], list(range(1000, 1100)))
        self.assertEqual([row['hard_pool_generation_ordinal'] for row in hard], list(range(325, 425)))
        self.assertEqual([row['sampling_ordinal'] for row in uniform], list(range(800, 900)))
        self.assertTrue(all(row['positive_support_ordinal'] is None for row in hard+uniform))
        self.assertTrue(all(row['hard_pool_generation_ordinal'] is None for row in positive+uniform))
        for invalid in (-1, 400, True, 0.0):
            with self.assertRaises(ValueError):
                step(invalid)

        grid = [(index*10, 0, index*10+512, 512) for index in range(30)]
        sample_id, ordinal = 'a'*64, 800
        start = (int(worker['salt']('uniform_crop', sample_id), 16)+ordinal//499) % 30
        seen = {(sample_id, grid[start]), (sample_id, grid[(start+1) % 30]),
                ('b'*64, grid[(start+2) % 30])}
        inherited = set(seen)
        selected = select(sample_id, ordinal, grid, seen)
        self.assertEqual(selected['tile_index'], (start+2) % 30)
        self.assertEqual(selected['crop'], list(grid[(start+2) % 30]))
        self.assertFalse(selected['was_previously_gradient_seen'])
        self.assertEqual(selected['selection'], 'first_cyclic_native_grid_not_previously_gradient_seen_v1')
        self.assertEqual(seen, inherited)  # Selection itself cannot imply a returned optimizer step.
        self.assertEqual(select(sample_id, ordinal, grid, seen), selected)
        seen.add((sample_id, tuple(selected['crop'])))
        self.assertEqual(select(sample_id, ordinal, grid, seen)['tile_index'], (start+3) % 30)
        full = {(sample_id, crop) for crop in grid}
        fallback = select(sample_id, ordinal, grid, full)
        self.assertEqual(fallback['tile_index'], start)
        self.assertTrue(fallback['was_previously_gradient_seen'])
        self.assertEqual(fallback['selection'], 'all_native_grid_gradient_seen_cyclic_start_fallback_v1')
        # Absolute ordinal advances the cyclic start after one full499-photo stream.
        self.assertEqual(select(sample_id, 499, grid, set())['tile_index'],
                         (select(sample_id, 498, grid, set())['tile_index']+1) % 30)

        normal_ids = [f'{index:064x}' for index in range(499)]
        hard_pool = [{'sample_id': normal_ids[index], 'crop': list(grid[index % 30])}
                     for index in range(250)]
        first_id = normal_ids[800 % 499]
        first_start = (int(worker['salt']('uniform_crop', first_id), 16)+800//499) % 30
        # The hard update immediately before the firstU must be seen by its choice.
        hard_pool[325 % 250] = {'sample_id': first_id, 'crop': list(grid[first_start])}
        prior = {(normal_ids[0], grid[0])}
        preview_rows = preview(normal_ids, grid, hard_pool, prior)
        self.assertEqual(len(preview_rows), 100)
        self.assertEqual(preview_rows[0], {'sample_id': first_id,
                         'crop': list(grid[(first_start+1) % 30]), 'tile_index': (first_start+1) % 30,
                         'absolute_uniform_ordinal': 800})
        self.assertEqual([row['absolute_uniform_ordinal'] for row in preview_rows], list(range(800, 900)))
        self.assertEqual(prior, {(normal_ids[0], grid[0])})
        self.assertEqual(preview_rows, preview(normal_ids, grid, hard_pool, prior))


if __name__ == '__main__':
    unittest.main()
