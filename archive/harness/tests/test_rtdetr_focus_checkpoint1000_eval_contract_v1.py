"""Saved1000 boundary only; synthetic tensors, no ML or old test replay."""
import ast
from collections import Counter
import importlib.util
import math
from pathlib import Path
import random
import unittest

ROOT = Path(__file__).resolve().parents[1]
definition = importlib.util.spec_from_file_location('phase2_fixture_only', ROOT/'tests/test_rtdetr_focus_phase2_eval_contract_v1.py')
fixture = importlib.util.module_from_spec(definition)
definition.loader.exec_module(fixture)
source = ROOT/'tools/rtdetr-r18-focus-checkpoint1000-eval-worker-v1.py'
tree = ast.parse(source.read_text('utf-8'))
nodes = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name in ('require', 'checkpoint_state')]
namespace = {'Counter': Counter, 'math': math, 'random': random}
exec(compile(ast.Module(body=nodes, type_ignores=[]), str(source), 'exec'), namespace)


class Intermediate1000Contract(unittest.TestCase):
    def test_selected1000_is_complete_boundary_but_intermediate_trajectory(self):
        torch, np, value, result, model = fixture.phase2_fixture()
        value.update(state='intermediate', completed_updates=1000, next_cursor=1000, phase_cursor=400)
        value['exposures'] = value['exposures'][:1000]
        value['phase_exposures'] = value['phase_exposures'][:400]
        value['optimizer']['encoder.weight']['step'] = fixture.fixture_module.Tensor(1000, ())
        value['optimizer']['decoder.denoising_class_embed.weight']['step'] = fixture.fixture_module.Tensor(300, ())
        proof = namespace['checkpoint_state'](torch, np, value, result, fixture.PLAN, model)
        self.assertEqual((proof['completed_updates'], proof['exposures'], proof['phase_exposures']), (1000, 1000, 400))
        self.assertEqual(proof['AdamW_step_distribution'], {300: 1, 1000: 1})
        self.assertEqual(proof['snapshot_state'], 'intermediate')
        self.assertEqual(proof['final_TRAIN_tip_preserved'], 1400)
        for key, bad in (('state', 'complete'), ('phase_cursor', 800), ('next_cursor', 1400)):
            with self.subTest(key=key):
                original = value[key]
                value[key] = bad
                with self.assertRaises(ValueError):
                    namespace['checkpoint_state'](torch, np, value, result, fixture.PLAN, model)
                value[key] = original


if __name__ == '__main__':
    unittest.main()
