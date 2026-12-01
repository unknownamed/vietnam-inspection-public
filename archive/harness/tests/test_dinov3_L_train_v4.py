"""Pure recovery metadata tests over pinned retained JSON; no runtime execution."""
from copy import deepcopy
from dataclasses import dataclass
import hashlib
import json
from pathlib import Path
import sys
from types import ModuleType, SimpleNamespace
import unittest
from unittest.mock import Mock
from uuid import uuid4

from mnc_harness import dinov3_L_train_contract_v2 as contract


ROOT = Path(__file__).resolve().parents[1]


def subject():
    path = ROOT / 'tools/run-lab-dinov3-L-train-v4.py'
    module = ModuleType('_pure_L_v4_' + uuid4().hex); module.__file__ = str(path)
    sys.modules[module.__name__] = module
    exec(compile(path.read_bytes(), str(path), 'exec'), module.__dict__)
    return module


def pinned_json(path, expected):
    raw = Path(path).read_bytes()
    if hashlib.sha256(raw).hexdigest() != expected:
        raise AssertionError('Retained fixture bytes changed: ' + Path(path).name)
    return json.loads(raw)


class LTrainV4MetadataTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.m = subject(); values = {}
        for name, pin in cls.m.ORIGINAL.items():
            path = cls.m.PLAN.parent / ('original-' + name)
            if not path.exists(): path = ROOT / 'runtime/dinov3-L-train-v1' / name
            values[name] = pinned_json(path, pin)
        cls.registration, cls.ledger, cls.tips = (values[name] for name in ('registration.json', 'ledger.json', 'phase-pointers.json'))
        cls.cpu_outer = pinned_json(ROOT / cls.m.CPU_OUTER[0], cls.m.CPU_OUTER[1])
        cls.qualified = cls.cpu_outer['qualified']

    def publication(self):
        return self.m.build_publication(contract, deepcopy(self.registration), deepcopy(self.ledger),
                                        deepcopy(self.tips), deepcopy(self.qualified))

    def test_publication_preserves_all_original_rows_outcome_report_and_cost(self):
        inputs = (deepcopy(self.registration), deepcopy(self.ledger), deepcopy(self.tips), deepcopy(self.qualified))
        before_inputs = deepcopy(inputs)
        ledger, tips, supplement = self.m.build_publication(contract, *inputs)
        self.assertEqual(inputs, before_inputs)
        self.assertEqual(ledger['attempts'][:-1], self.ledger['attempts'][:-1])
        before, after = self.ledger['attempts'][-1], ledger['attempts'][-1]
        self.assertEqual({k: v for k, v in before.items() if k not in ('progress', 'checkpoint_sha256')},
                         {k: v for k, v in after.items() if k not in ('progress', 'checkpoint_sha256')})
        self.assertEqual((after['outcome'], after['report_sha256'], after['elapsed_wall_seconds']),
                         ('failed', before['report_sha256'], 495.89000000001397))
        self.assertEqual(ledger['elapsed_wall_seconds'], self.ledger['elapsed_wall_seconds'])
        self.assertEqual(ledger['chunks_reserved'], self.ledger['chunks_reserved'])
        self.assertEqual(after['progress']['optimizer_steps'], 483)
        self.assertEqual(ledger['tips']['final']['checkpoint_sha256'], self.qualified['recovered_payload_sha256'])
        self.assertEqual(tips['final'], {'predecessor': self.qualified['predecessor'], 'final_head': None})
        for phase in contract.PHASES:
            if phase != 'final': self.assertEqual(tips[phase], self.tips[phase])
        contract.validate_ledger(ledger, self.registration)
        self.assertFalse(supplement['TRAIN_success']); self.assertFalse(supplement['GPU_continuation_started'])
        self.assertEqual(supplement['new_optimizer_steps'], 0)

    def test_CPU_cost_and_original_report_refs_are_separate_and_truthful(self):
        ledger, tips, supplement = self.publication()
        self.assertEqual(supplement['CPU_elapsed_wall_seconds'], 135.35313987731934)
        self.assertEqual(supplement['CPU_outer_elapsed_wall_seconds'], 135.35899999999674)
        self.assertEqual(supplement['CPU_report'], dict(zip(('path', 'sha256'), self.m.CPU_RAW)))
        self.assertEqual(supplement['CPU_qualification'], dict(zip(('path', 'sha256'), self.m.CPU_OUTER)))
        self.assertEqual(supplement['original_file_sha256'], self.m.ORIGINAL)
        self.assertEqual(supplement['after_ledger_sha256'], self.m.sha(self.m.canonical(ledger)))
        self.assertEqual(supplement['after_phase_pointers_sha256'], self.m.sha(self.m.canonical(tips)))
        self.assertEqual(supplement['journal']['uncommitted_completed_optimizer_updates'], 11)
        self.assertEqual(supplement['journal']['exposed_after_durable_completed_lower_bound'], 94)
        self.assertEqual(supplement['journal']['exposed_after_durable_started_lower_bound'], 95)
        self.assertNotIn('no_worker', json.dumps(supplement))

    def test_publication_rejects_changed_failed_row_and_original_tip(self):
        for key, value in (('attempt_id', str(uuid4())), ('outcome', 'paused'), ('report_sha256', '0' * 64),
                           ('elapsed_wall_seconds', 0.), ('cleanup_verified', False)):
            ledger = deepcopy(self.ledger); ledger['attempts'][-1][key] = value; contract._seal(ledger)
            with self.subTest(key=key), self.assertRaises(ValueError):
                self.m.build_publication(contract, self.registration, ledger, self.tips, self.qualified)
        tips = deepcopy(self.tips); tips['final']['predecessor']['payload_sha256'] = '0' * 64
        with self.assertRaises(ValueError):
            self.m.build_publication(contract, self.registration, self.ledger, tips, self.qualified)

    def test_publication_rejects_wrong_recovered_progress_cost_or_exposure_tail(self):
        for key, value in (('recovered_progress', {'optimizer_steps': 482}), ('CPU_elapsed_wall_seconds', 0),
                           ('recovered_payload_sha256', '0' * 64), ('recovered_pointer_sha256', '0' * 64),
                           ('TRAIN_success', True), ('new_optimizer_steps', 57), ('GPU_used', True),
                           ('cleanup_verified', False), ('actual_GPU_continuation_started', True)):
            qualified = deepcopy(self.qualified); qualified[key] = value
            with self.subTest(key=key), self.assertRaises(ValueError):
                self.m.build_publication(contract, self.registration, self.ledger, self.tips, qualified)
        qualified = deepcopy(self.qualified); qualified['journal']['exposed_after_durable_completed_lower_bound'] = 0
        with self.assertRaises(ValueError):
            self.m.build_publication(contract, self.registration, self.ledger, self.tips, qualified)

    def test_publication_is_not_applied_twice_or_to_an_active_run(self):
        ledger, tips, _ = self.publication()
        with self.assertRaises(ValueError):
            self.m.build_publication(contract, self.registration, ledger, tips, self.qualified)
        ledger = deepcopy(self.ledger); ledger['active'] = {'attempt_id': str(uuid4())}; contract._seal(ledger)
        with self.assertRaises(ValueError):
            self.m.build_publication(contract, self.registration, ledger, self.tips, self.qualified)

    def test_exact_failure_gate_accepts_only_the_recovered483_row(self):
        ledger, tips, supplement = self.publication(); c = {'recovery483': supplement}
        self.assertTrue(self.m.recovery_allowed(c, ledger, self.registration, tips))
        self.assertFalse(self.m.recovery_allowed(c, self.ledger, self.registration, self.tips))
        for key, value in (('attempt_id', str(uuid4())), ('outcome', 'stopped'), ('status', 'cleanup_unknown'),
                           ('cleanup_verified', False), ('report_sha256', '0' * 64), ('elapsed_wall_seconds', 0),
                           ('checkpoint_sha256', '0' * 64), ('progress', None)):
            changed = deepcopy(ledger); changed['attempts'][-1][key] = value
            with self.subTest(key=key): self.assertFalse(self.m.recovery_allowed(c, changed, self.registration, tips))
        registration = deepcopy(self.registration); registration['run_id'] = str(uuid4())
        self.assertFalse(self.m.recovery_allowed(c, ledger, registration, tips))

    def test_CPU_budget_is_charged_once_without_changing_TRAIN_ledger_or_reset(self):
        _, _, supplement = self.publication()
        reserve = Mock(return_value={'explicit_pure_reservation_fixture': True})
        bounded = self.m.charge_CPU_budget(reserve, supplement)
        ledger = {'elapsed_wall_seconds': 100.}
        registration = {'budget': {'overall_wall_seconds': 100. + self.m.CPU_COST + 1800}}
        before = deepcopy((ledger, registration))
        self.assertEqual(bounded(ledger, registration, requested_wall_seconds=1800), reserve.return_value)
        self.assertEqual((ledger, registration), before)
        self.assertEqual(reserve.call_count, 1)
        # Rechecking the same cumulative state adds the fixed CPU cost once, not twice.
        bounded(ledger, registration, requested_wall_seconds=1800)
        self.assertEqual(reserve.call_count, 2)
        registration['budget']['overall_wall_seconds'] -= .01
        with self.assertRaisesRegex(ValueError, 'CPU_recovery_cost_exhausts_overall_budget'):
            bounded(ledger, registration, requested_wall_seconds=1800)
        self.assertEqual(reserve.call_count, 2)

    def test_JSON_tuple_normalization_occurs_only_after_exact_serialized_spec_match(self):
        @dataclass(frozen=True)
        class Spec:
            job_id: str
            arguments: tuple
            readonly_file_pins: tuple
        spec = Spec(job_id='synthetic_CPU_spec', arguments=('--request-sha256', 'a' * 64),
                    readonly_file_pins=(('/owned/source.py', 'b' * 64),))
        audit = SimpleNamespace(documents=Mock(return_value={'explicit_pure_metadata': b''}), cpu_spec=Mock(return_value=spec))
        serialized = json.loads(self.m.canonical({'job_id': spec.job_id, 'arguments': spec.arguments,
                                                 'readonly_file_pins': spec.readonly_file_pins}))
        record = {'job_id': spec.job_id, 'spec': serialized, 'unchanged_receipt': {'state': 'synthetic_not_execution'}}
        before = deepcopy(record); normalized = self.m.normalized_stage(audit, {}, record)
        self.assertEqual(record, before)
        self.assertIsInstance(normalized['spec']['arguments'], tuple)
        self.assertIsInstance(normalized['spec']['readonly_file_pins'], tuple)
        self.assertEqual(normalized['unchanged_receipt'], record['unchanged_receipt'])
        changed = deepcopy(record); changed['spec']['arguments'][1] = 'c' * 64
        with self.assertRaisesRegex(ValueError, 'serialized_CPU_spec_changed'):
            self.m.normalized_stage(audit, {}, changed)
        changed = deepcopy(record); changed['spec']['extra'] = True
        with self.assertRaises(ValueError): self.m.normalized_stage(audit, {}, changed)


if __name__ == '__main__':
    unittest.main()
