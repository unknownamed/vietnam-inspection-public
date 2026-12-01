"""New evaluator contracts only: no ML runtime, model, photos or old validators."""
import ast
from collections import Counter
import math
from pathlib import Path
import random
from types import SimpleNamespace as N
import unittest

SOURCE = Path(__file__).resolve().parents[1]/'tools/rtdetr-r18-focus-eval-worker-v1.py'
namespace = {'Counter': Counter, 'math': math, 'random': random}
tree = ast.parse(SOURCE.read_text('utf-8'))
selected = [node for node in tree.body if isinstance(node, ast.FunctionDef)
            and node.name in ('require', 'project_box', 'checkpoint_state')]
exec(compile(ast.Module(body=selected, type_ignores=[]), str(SOURCE), 'exec'), namespace)


class Tensor:
    dtype = 'float32'
    def __init__(self, value=0., shape=(2,), finite=True): self.value, self.shape, self.finite = value, shape, finite
    def item(self): return self.value
    def all(self): return self
    def numpy(self): return self
    def astype(self, _): return self


class Param(Tensor):
    def __init__(self, name): super().__init__(); self.name = name


class Setter:
    def set_state(self, _): return self


class AdamW:
    def __init__(self, groups, betas, eps):
        self.param_groups = [{**group, 'betas': betas, 'eps': eps} for group in groups]
    def load_state_dict(self, incoming):
        self.state = {p: incoming[p.name] for group in self.param_groups for p in group['params']}


def fixture():
    params = [Param('encoder.weight'), Param('decoder.denoising_class_embed.weight')]
    anchors, valid = Tensor(finite=False), Tensor()
    model = N(decoder=N(_generate_anchors=lambda: (anchors, valid)), modules=lambda: [],
              named_parameters=lambda: [(p.name, p) for p in params])
    torch = N(is_tensor=lambda t: isinstance(t, Tensor), isfinite=lambda t: Tensor(t.finite),
              equal=lambda a, b: a is b, nn=N(LayerNorm=type('LayerNorm', (), {})),
              optim=N(AdamW=AdamW), Generator=lambda device: Setter(), float32='float32')
    np = N(random=N(RandomState=lambda _: Setter()))
    result = {'run_id': 'new', 'plan_sha256': 'plan', 'worker_sha256': 'worker'}
    exposures = [{'step': i+1, 'kind': ('positive', 'hard_negative', 'uniform_normal')[i % 3],
                  'sample_id': f'{i:064x}', 'crop': [0, 0, 512, 512],
                  'target_id': 'target-'+str((i//3) % 56) if i % 3 == 0 else None} for i in range(600)]
    value = {**result, 'state': 'complete', 'completed_updates': 600, 'next_cursor': 600,
             'seed': 42, 'optimizer_RNG_inherited': False,
             'model': {'encoder.weight': Tensor(), 'decoder.anchors': anchors, 'decoder.valid_mask': valid},
             'optimizer': {p.name: {'step': Tensor(600 if index == 0 else 200, ()),
                                   'exp_avg': Tensor(), 'exp_avg_sq': Tensor()}
                           for index, p in enumerate(params)},
             'python_rng': random.Random(42).getstate(), 'numpy_rng': ['MT19937', Tensor(), 0, 0, 0.],
             'torch_rng': Tensor(), 'cuda_rng': [Tensor()], 'exposures': exposures,
             'mining': [{'sample_id': f'{i:064x}', 'score': .2} for i in range(499)]}
    return torch, np, value, result, model


class EvalContract(unittest.TestCase):
    def test_native_offset_last_tile_and_clamp(self):
        row = {'width': 2448, 'height': 2048}
        project = namespace['project_box']
        self.assertEqual(project(row, [1936, 1536, 2448, 2048], [0, 0, 512, 512]),
                         [1936/2448, 1536/2048, 1., 1.])
        self.assertEqual(project(row, [0, 0, 512, 512], [-1, -2, 6000, 6000]), [0, 0, 1, 1])

    def test_conditional_AdamW_and_intentional_anchor_inf(self):
        torch, np, value, result, model = fixture()
        proof = namespace['checkpoint_state'](torch, np, value, result, {}, model)
        self.assertEqual(proof['AdamW_step_distribution'], {200: 1, 600: 1})
        self.assertTrue(proof['native_anchor_cache_verified'])
        value['optimizer']['encoder.weight']['exp_avg_sq'] = Tensor(shape=(3,))
        with self.assertRaisesRegex(ValueError, 'AdamW_tensor_invalid'):
            namespace['checkpoint_state'](torch, np, value, result, {}, model)

    def test_failed_or_incomplete_checkpoint_is_never_evaluated(self):
        for state, cursor in [('failed_unqualified', 600), ('complete', 599)]:
            with self.subTest(state=state, cursor=cursor):
                value = {'state': state, 'completed_updates': 600, 'next_cursor': cursor}
                with self.assertRaisesRegex(ValueError, 'complete_training_state_required'):
                    namespace['checkpoint_state'](None, None, value, {}, {}, None)


if __name__ == '__main__': unittest.main()
