"""Actual LR-transition helper and continued cursors; no Torch or model loads."""
from __future__ import annotations

import ast
from collections import Counter
from pathlib import Path
import random
from types import SimpleNamespace
import unittest


ROOT = Path(__file__).resolve().parents[1]


def definitions():
    path = ROOT/'tools/rtdetr-r18-focus-phase7-worker-v1.py'
    names = {'require', 'apply_learning_rate_transition', 'phase7_step'}
    selected = [node for node in ast.parse(path.read_text('utf-8')).body
                if isinstance(node, ast.FunctionDef) and node.name in names]
    if {node.name for node in selected} != names:
        raise AssertionError('Exact actual pure worker definitions required')
    namespace = {}
    exec(compile(ast.Module(body=selected, type_ignores=[]), str(path), 'exec'), namespace)
    return namespace


class Phase7LearningRateContract(unittest.TestCase):
    def test_once_only_LR_transition_preserves_state_and_continued_schedule(self):
        worker = definitions()
        transition = worker['apply_learning_rate_transition']
        declaration = {'factor': .1, 'after_optimizer_restore': True,
                       'preserve_moments_steps_RNG': True,
                       'inherited_head_learning_rate': 2e-5,
                       'inherited_backbone_learning_rate': 4e-6,
                       'effect_on_generalization_is_hypothesis_not_proven': True}
        recipes = [(2e-5, 1e-4), (2e-5, 0.), (4e-6, 1e-4), (4e-6, 0.)]
        parameters = [object() for _ in recipes]
        state = {parameter: {'step': object(), 'exp_avg': object(), 'exp_avg_sq': object()}
                 for parameter in parameters}
        groups = [{'params': [parameter], 'lr': lr, 'weight_decay': decay,
                   'betas': (.9, .999), 'eps': 1e-8}
                  for parameter, (lr, decay) in zip(parameters, recipes)]
        optimizer = SimpleNamespace(state=state, param_groups=groups)
        field_ids = {parameter: {key: id(value) for key, value in fields.items()}
                     for parameter, fields in state.items()}
        parameter_lists = [group['params'] for group in groups]
        RNG_before = random.getstate()
        result = transition(optimizer, recipes, declaration)
        self.assertEqual(random.getstate(), RNG_before)
        self.assertIs(optimizer.state, state)
        self.assertIs(optimizer.param_groups, groups)
        self.assertEqual([group['lr'] for group in groups], [2e-6, 2e-6, 4e-7, 4e-7])
        self.assertEqual([row['learning_rate_before'] for row in result['groups']],
                         [2e-5, 2e-5, 4e-6, 4e-6])
        self.assertEqual([row['learning_rate_after'] for row in result['groups']],
                         [2e-6, 2e-6, 4e-7, 4e-7])
        self.assertTrue(result['optimizer_step_and_moment_object_identity_preserved'])
        for parameter, fields in state.items():
            self.assertEqual({key: id(value) for key, value in fields.items()}, field_ids[parameter])
        for index, group in enumerate(groups):
            self.assertIs(group['params'], parameter_lists[index])
            self.assertIs(group['params'][0], parameters[index])
            self.assertEqual(group['weight_decay'], recipes[index][1])
        with self.assertRaisesRegex(ValueError, 'inherited_optimizer_recipe_before_LR_change_required'):
            transition(optimizer, recipes, declaration)
        self.assertEqual([group['lr'] for group in groups], [2e-6, 2e-6, 4e-7, 4e-7])

        # Validate all inherited groups before changing the first: no partial LR mutation.
        for group, (lr, _) in zip(groups, recipes):
            group['lr'] = lr
        groups[-1]['lr'] = 4e-7
        before = [group['lr'] for group in groups]
        with self.assertRaises(ValueError):
            transition(optimizer, recipes, declaration)
        self.assertEqual([group['lr'] for group in groups], before)

        schedule = [worker['phase7_step'](step) for step in range(400)]
        self.assertEqual(Counter(row['kind'] for row in schedule),
                         {'positive': 200, 'hard_negative': 100, 'uniform_normal': 100})
        positive = [row for row in schedule if row['kind'] == 'positive']
        hard = [row for row in schedule if row['kind'] == 'hard_negative']
        uniform = [row for row in schedule if row['kind'] == 'uniform_normal']
        self.assertEqual([row['sampling_ordinal'] for row in positive], list(range(1400, 1600)))
        self.assertEqual([row['positive_support_ordinal'] for row in positive], list(range(550, 750)))
        self.assertEqual([row['sampling_ordinal'] for row in hard], list(range(1100, 1200)))
        self.assertEqual([row['hard_pool_generation_ordinal'] for row in hard], list(range(425, 525)))
        self.assertEqual([row['sampling_ordinal'] for row in uniform], list(range(900, 1000)))
        for invalid in (-1, 400, True, 0.0):
            with self.assertRaises(ValueError):
                worker['phase7_step'](invalid)


if __name__ == '__main__':
    unittest.main()
