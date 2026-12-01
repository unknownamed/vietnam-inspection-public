"""Metadata/source tests only. Never import ML libraries or run the fixture."""
import ast
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import random
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from mnc_harness import dinov3_tiny_resume_fixture_v1 as f


class TinyResumeSourceTests(unittest.TestCase):
    def test_import_inert_and_wrong_config_cannot_import_libraries(self):
        before = {name: sys.modules.get(name) for name in ('torch', 'torchvision', 'transformers')}
        with patch.object(f, '_verified_head', side_effect=AssertionError('head reached before opt-in')):
            with self.assertRaises(ValueError): f.fit([], '.', {})
        self.assertEqual(before, {name: sys.modules.get(name) for name in before})

    def test_real_or_missing_image_sentinel_blocks_before_libraries(self):
        with patch.object(f, '_verified_head', side_effect=AssertionError('head reached for nonfixture input')):
            for samples in ([], [{'sample_id': 'actual_photo'}], [{'sample_id': hashlib.sha256(f.SENTINEL).hexdigest()}]):
                with self.assertRaises(ValueError):
                    f.fit(samples, '.', {'purpose': f.PURPOSE, '_readonly_assets': {}})

    def test_readonly_asset_mount_forbidden_for_synthetic_fixture(self):
        with self.assertRaises(ValueError):
            f.fit([], '.', {'purpose': f.PURPOSE, '_readonly_assets': {'real_weights': '/some/file'}})

    def test_synthetic_schedule_exact_restore_prefix(self):
        phases = f.synthetic_phases()
        self.assertEqual((len(phases), {len(rows) for rows in phases}), (12, {16}))
        prefix = phases[0][:8]
        self.assertEqual(sum(bool(v['targets']) for v in prefix), 4)
        self.assertEqual(sum(len(v['targets']) for v in prefix), 4)
        self.assertEqual(len({v['sample_id'] for v in prefix if v['targets']}), 1)
        self.assertEqual(phases, f.synthetic_phases())
        self.assertNotIn('image_path', json.dumps(phases))

    def test_only_verified_fixed_package_sources_are_used(self):
        head = f._verified_head()
        self.assertEqual(hashlib.sha256(Path(head.__file__).read_bytes()).hexdigest(), f.HEAD_PIN[1])
        with patch.object(f, 'HEAD_PIN', (f.HEAD_PIN[0], '0' * 64)):
            with self.assertRaises(ValueError): f._verified_head()

    def test_capture_has_exact_fixed_restore_fields_and_cloned_state(self):
        class RNG:
            def clone(self): return {'explicit_fake_rng': 1}
        live_head = {'weight': [1, 2, 3]}; live_optim = {'state': {0: [7, 8]}}
        head = SimpleNamespace(RECIPE_SHA='r' * 64, head_state=lambda _: live_head,
                               _cpu_tree=lambda value, _: deepcopy(value),
                               _resume_fingerprint=lambda value, _torch, _monitor: {'sha256': hashlib.sha256(f.canonical(value)).hexdigest()})
        torch = SimpleNamespace(get_rng_state=lambda: RNG())
        model = SimpleNamespace(_dinov3_backbone_sha256='a' * 64)
        optimizer = SimpleNamespace(state_dict=lambda: live_optim)
        evidence = {'optimizer_steps': 1, 'tile_forwards': 8}
        positive = {'b' * 64}; cursor = {'epoch': 0, 'visit_index': 8}
        state = f._capture(torch, head, model, optimizer, evidence, positive, cursor, 's' * 64)
        self.assertEqual(set(state), {'schema_version', 'purpose', 'candidate_id', 'proposal_recipe_sha256', 'backbone_sha256',
                                     'schedule_sha256', 'held_out_fold', 'next_cursor', 'head', 'optimizer', 'python_rng',
                                     'torch_rng', 'cuda_rng', 'evidence', 'positive_images', 'gradients_pending', 'state_fingerprint'})
        before = deepcopy(state)
        live_head['weight'][0] = 999; live_optim['state'][0][0] = 999
        evidence['tile_forwards'] = 999; cursor['visit_index'] = 999
        self.assertEqual(state, before)
        self.assertEqual(state['cuda_rng'], [])
        self.assertFalse(state['gradients_pending'])
        self.assertEqual(state['python_rng'], random.getstate())

    def test_source_invokes_fixed_resume_and_weights_only_reader(self):
        tree = ast.parse(Path(f.__file__).read_bytes())
        calls = [node for node in ast.walk(tree) if isinstance(node, ast.Call)]
        self.assertTrue(any(isinstance(n.func, ast.Attribute) and n.func.attr == '_restore_resume' for n in calls))
        self.assertTrue(any(isinstance(n.func, ast.Attribute) and n.func.attr == '_checkpoint_reader' for n in calls))
        loads = [n for n in calls if isinstance(n.func, ast.Attribute) and n.func.attr == 'load']
        self.assertEqual(len(loads), 1)
        self.assertTrue(any(k.arg == 'weights_only' and isinstance(k.value, ast.Constant) and k.value.value is True for k in loads[0].keywords))
        self.assertFalse(any(isinstance(n.func, ast.Attribute) and n.func.attr in ('from_pretrained', 'cuda') for n in calls))

    def test_output_contract_has_no_unregistered_files(self):
        tree = ast.parse(Path(f.__file__).read_bytes())
        fit = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == 'fit')
        result = fit.body[-1].value
        self.assertEqual([key.value for key in result.keys], ['checkpoint', 'fit_metrics'])
        self.assertEqual(f.FIXTURE_ID, 'fixture_only_not_L_or_7B_resume_v1')


if __name__ == '__main__':
    unittest.main()
