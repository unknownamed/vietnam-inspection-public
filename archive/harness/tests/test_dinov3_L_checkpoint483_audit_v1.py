"""Source and journal metadata only; no Torch, model, LAB, WSL, or checkpoint."""
import ast
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import sys
from types import ModuleType, SimpleNamespace
import unittest
from uuid import uuid4


ROOT = Path(__file__).resolve().parents[1]
WORKER = 'tools/lab-dinov3-L-checkpoint483-audit-v1.py'
PARENT = 'tools/run-lab-dinov3-L-checkpoint483-audit-v1.py'
CPU_GUARD = '3aa7ee2b750655e01b2cb3e3dfac9448c0e986d91ec876eddbfebc7cec09c7d0'
PROGRESS = {'optimizer_steps': 483, 'next_cursor': {'epoch': 0, 'index': 3864},
            'tile_forwards': 3864, 'complete': False}


def source_module(relative):
    path = ROOT / relative; name = '_pure_L483_' + uuid4().hex
    module = ModuleType(name); module.__file__ = str(path); sys.modules[name] = module
    exec(compile(path.read_bytes(), str(path), 'exec'), module.__dict__)
    return module


def events(*, final_update=483, tail_update=False, tail_complete=0, pending=False):
    rows = [{'event': 'chunk_started', 'phase': 'final', 'durable_optimizer_updates_before': 426}]
    sequence = 0
    for update in range(427, final_update + 1):
        for _ in range(8):
            sequence += 1
            rows.extend([{'event': 'forward_started', 'sequence': sequence},
                         {'event': 'forward_completed', 'sequence': sequence}])
        rows.append({'event': 'completed_accumulation', 'optimizer_steps': update, 'tile_forwards': 3408 + sequence})
    if tail_update:
        for _ in range(8):
            sequence += 1
            rows.extend([{'event': 'forward_started', 'sequence': sequence},
                         {'event': 'forward_completed', 'sequence': sequence}])
        rows.append({'event': 'completed_accumulation', 'optimizer_steps': final_update + 1, 'tile_forwards': 3408 + sequence})
    for _ in range(tail_complete):
        sequence += 1
        rows.extend([{'event': 'forward_started', 'sequence': sequence},
                     {'event': 'forward_completed', 'sequence': sequence}])
    if pending:
        rows.append({'event': 'forward_started', 'sequence': sequence + 1})
    return rows


def encode(rows, trailing=b''):
    return b''.join(json.dumps(row, sort_keys=True, separators=(',', ':')).encode() + b'\n' for row in rows) + trailing


class Checkpoint483AuditTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.worker = source_module(WORKER); cls.parent = source_module(PARENT)

    def test_import_and_journal_math_do_not_import_torch(self):
        modules = {name: sys.modules.get(name) for name in ('torch', 'torchvision', 'transformers')}
        summary = self.worker.journal_summary(encode(events()), deepcopy(PROGRESS))
        self.assertEqual(modules, {name: sys.modules.get(name) for name in modules})
        self.assertEqual(summary['durable_optimizer_update'], 483)
        self.assertEqual(summary['durable_new_forward_count'], 456)
        self.assertEqual(summary['last_observed_completed_optimizer_update'], 483)
        self.assertEqual((summary['forward_started'], summary['forward_completed']), (456, 456))
        self.assertEqual(summary['exposed_after_durable_completed_lower_bound'], 0)

    def test_honest_exposed_tail_and_partial_bytes_are_not_committed(self):
        trailing = b'{"event":"forward_completed","sequence":'
        raw = encode(events(tail_update=True, tail_complete=3, pending=True), trailing)
        summary = self.worker.journal_summary(raw, deepcopy(PROGRESS))
        self.assertEqual((summary['forward_started'], summary['forward_completed']), (468, 467))
        self.assertEqual(summary['durable_new_forward_count'], 456)
        self.assertEqual(summary['last_observed_completed_optimizer_update'], 484)
        self.assertEqual(summary['uncommitted_completed_optimizer_updates'], 1)
        self.assertEqual(summary['exposed_after_durable_started_lower_bound'], 12)
        self.assertEqual(summary['exposed_after_durable_completed_lower_bound'], 11)
        self.assertEqual(summary['partial_trailing_bytes'], len(trailing))
        self.assertEqual(summary['partial_trailing_sha256'], hashlib.sha256(trailing).hexdigest())
        self.assertEqual(summary['sha256'], hashlib.sha256(raw).hexdigest())
        self.assertTrue(summary['exposure_tail_not_claimed_committed_training'])
        self.assertTrue(summary['tail_may_be_seen_again_after_resume_and_history_is_preserved'])

    def test_missing_durable_coverage_wrong_cursor_and_changed_origin_rejected(self):
        with self.assertRaises(ValueError): self.worker.journal_summary(encode(events(final_update=482)), deepcopy(PROGRESS))
        for key, value in (('optimizer_steps', 482), ('tile_forwards', 3856),
                           ('next_cursor', {'epoch': 0, 'index': 3856}), ('complete', True)):
            changed = deepcopy(PROGRESS); changed[key] = value
            with self.assertRaises(ValueError): self.worker.journal_summary(encode(events()), changed)
        for key, value in (('durable_optimizer_updates_before', 425), ('phase', 'fold0')):
            rows = events(); rows[0][key] = value
            with self.assertRaises(ValueError): self.worker.journal_summary(encode(rows), deepcopy(PROGRESS))

    def test_missing_chunk_origin_or_reordered_forward_sequence_rejected(self):
        rows = events()
        with self.assertRaises(ValueError): self.worker.journal_summary(encode(rows[1:]), deepcopy(PROGRESS))
        for first, second in ((1, 2), (1, 3), (17, 18)):
            changed = deepcopy(rows); changed[first], changed[second] = changed[second], changed[first]
            with self.assertRaises(ValueError): self.worker.journal_summary(encode(changed), deepcopy(PROGRESS))

    def test_accumulation_requires_eight_completed_forwards_and_no_pending_forward(self):
        rows = events(); rows.insert(1, {'event': 'completed_accumulation', 'optimizer_steps': 427, 'tile_forwards': 3408})
        for row in rows[2:]:
            if row['event'] == 'completed_accumulation': row['optimizer_steps'] += 1
        with self.assertRaises(ValueError): self.worker.journal_summary(encode(rows), deepcopy(PROGRESS))
        rows = events()
        # Move the first accumulation past the next forward's started event.
        boundary = rows.pop(17); rows.insert(18, boundary)
        with self.assertRaises(ValueError): self.worker.journal_summary(encode(rows), deepcopy(PROGRESS))

    def test_unknown_events_and_invalid_complete_lines_rejected(self):
        rows = events(); rows.append({'event': 'training_restarted'})
        with self.assertRaises(ValueError): self.worker.journal_summary(encode(rows), deepcopy(PROGRESS))
        with self.assertRaises(ValueError): self.worker.journal_summary(encode(events()) + b'{broken}\n', deepcopy(PROGRESS))
        for raw in (b'', '', b' ' * (4 * 1024**2 + 1)):
            with self.assertRaises(ValueError): self.worker.journal_summary(raw, deepcopy(PROGRESS))

    def test_cpu_spec_reuses_runtime_and_600second_existing3aa_envelope(self):
        g = SimpleNamespace(**{name: (lambda **kwargs: SimpleNamespace(**kwargs)) for name in
                               ('LinuxRuntimeRegistration', 'GuardPolicy', 'ReviewedCommand', 'JobSpec')})
        runtime = {'root': '/owned/existing-runtime', 'manifest_sha256': 'a' * 64, 'requirements_audit_sha256': 'b' * 64}
        c = {'t': {'cpu_guard': g, 'base': SimpleNamespace(PYTHON='/usr/bin/python3.10', PYTHON_SHA='c' * 64),
                   'old': SimpleNamespace(CPU_GUARD_SHA=CPU_GUARD)},
             'raw': {'spec': {'command': {'runtime_registration': deepcopy(runtime)}}},
             'c': {'context': {'evidence': {'preparation_pins': [('/owned/preparation', 'd' * 64)]},
                               'finalizer': {'receipt_sha256': 'e' * 64}}}}
        docs = {'request.json': b'{}', 'audit-worker.py': b'explicit source fixture', 'lab_guard.py': b'fixed guard fixture'}
        before = deepcopy(runtime); job = str(uuid4()); spec = self.parent.cpu_spec(c, job, docs)
        self.assertEqual(spec.guardian_sha256, CPU_GUARD)
        self.assertEqual((spec.policy.mode, spec.policy.cpu_cores, spec.policy.max_runtime_seconds, spec.policy.lease_ttl_seconds),
                         ('cpu', 4, 600, 5))
        self.assertEqual((spec.policy.memory_max_bytes, spec.policy.host_memory_reserve_bytes), (8 * 1024**3, 32 * 1024**3))
        self.assertEqual(vars(spec.command.runtime_registration), before)
        self.assertEqual(spec.command.entrypoint, '/tmp/mnc-harness-1015/' + job + '/audit-worker.py')
        self.assertEqual(spec.command.entrypoint_sha256, self.parent.WORKER[1])
        self.assertIsNone(getattr(spec, 'gpu_uuid', None))
        self.assertEqual(self.worker.CPU_GUARD_SHA, CPU_GUARD)

    def test_worker_has_no_model_learning_image_or_global_RNG_restore_calls(self):
        tree = ast.parse((ROOT / WORKER).read_bytes())
        forbidden = {'build_model', '_build_model', 'fit', 'fit_phase', 'predict', 'from_pretrained', 'load_L', 'load_7B',
                     'load_state_dict', 'step', 'backward', 'set_rng_state', 'set_rng_state_all', 'manual_seed', 'init', 'synchronize'}
        for node in ast.walk(tree):
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
                self.assertNotIn(node.func.attr, forbidden)
                self.assertFalse(isinstance(node.func.value, ast.Name) and node.func.value.id == 'random' and node.func.attr == 'setstate')
            if isinstance(node, ast.ImportFrom):
                self.assertNotIn(node.module, ('PIL', 'torchvision', 'transformers'))
        imports = [node for node in tree.body if isinstance(node, (ast.Import, ast.ImportFrom))]
        self.assertFalse(any(isinstance(node, ast.Import) and any(alias.name == 'torch' for alias in node.names) for node in imports))
        # Local, fresh RNG objects validate serialized payloads; process RNG is not restored.
        text = (ROOT / WORKER).read_text(encoding='utf-8')
        self.assertIn("torch.Generator(device='cpu')", text)
        self.assertIn('generator_python=random.Random()', text)
        self.assertIn('not torch.cuda.is_initialized()', text)

    def test_parent_uses_original_candidate_lock_and_does_not_write_original_ledger(self):
        tree = ast.parse((ROOT / PARENT).read_bytes())
        execute = next(node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name == 'execute')
        locks = [item.context_expr for node in ast.walk(execute) if isinstance(node, ast.With) for item in node.items]
        self.assertEqual(len(locks), 1)
        self.assertEqual(ast.unparse(locks[0]), 'p.own_candidate_and_device_lock()')
        assignments = [node for node in ast.walk(execute) if isinstance(node, ast.Assign)]
        self.assertTrue(any(ast.unparse(target) == 'p.RUNTIME_LOCAL' and ast.unparse(node.value) == "c['tr'].LOCAL"
                            for node in assignments for target in node.targets))
        save_calls = [node for node in ast.walk(tree) if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
                      and isinstance(node.func.value, ast.Name) and node.func.value.id == 'p' and node.func.attr == 'save']
        self.assertEqual(len(save_calls), 3)
        for node in save_calls:
            target = ast.unparse(node.args[0])
            self.assertTrue(target == 'owner' or target == "QA / (job + '-qualification.json')", target)
        self.assertNotIn('ledger.json', (ROOT / PARENT).read_text(encoding='utf-8'))


if __name__ == '__main__':
    unittest.main()
