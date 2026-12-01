"""Pure L5 ordering/lineage regressions; no model, LAB, runtime, or OS action."""
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import sys
from types import FunctionType, ModuleType, SimpleNamespace
import unittest
from unittest.mock import Mock, patch
from uuid import uuid4

from mnc_harness import lab_gpu_quiescence_v2 as protocol


ROOT = Path(__file__).resolve().parents[1]
GUARD = 'mnc_harness/dinov3_L_train_guard_v5.py'


def source_module(relative):
    path = ROOT / relative; name = '_pure_L5_' + uuid4().hex
    module = ModuleType(name); module.__file__ = str(path); sys.modules[name] = module
    exec(compile(path.read_bytes(), str(path), 'exec'), module.__dict__)
    return module


class L5QuietOrderingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.g = source_module(GUARD)
        cls.parent = source_module('tools/run-lab-dinov3-L-train-v5.py')
        if hashlib.sha256(Path(protocol.__file__).read_bytes()).hexdigest() != 'fffb37fcb4cd3f8ea29104ee9494b5beac9dc16853e5272d83c840b3e1b5995b':
            raise AssertionError('Frozen protocol changed')

    def fixture(self):
        clock = SimpleNamespace(now=10.2)
        job = str(uuid4())
        binding = {'job_id': job, 'cwd': '/tmp/mnc-harness-1015/' + job, 'boot_id': 'fixture_boot_id',
                   'gpu_uuid': 'GPU-fixture-12345678',
                   'worker': {'pid': 1001, 'uid': 1015, 'start_ticks': 1234, 'pgid': 1001},
                   'guardian_key': [1000, 1015, 1233], 'policy_sha256': 'a' * 64, 'profile_sha256': 'b' * 64}
        ack = {'schema_version': 1, 'purpose': protocol.PURPOSE, 'binding': binding, 'sequence': 1,
               'stage': 'initializing', 'synchronize_started_monotonic': 10.05, 'drained_monotonic': 10.1,
               'synchronize_completed': True, 'no_launch_until_release': True}
        writes = []; mailbox = {protocol.ack_name(1): ack}
        pacer = protocol.GuardianPacer(binding, write_once=lambda name, value: writes.append((name, deepcopy(value))),
                                       read_optional=lambda name: mailbox.get(name), initial_selected_utilization=0,
                                       clock=lambda: clock.now)
        return self.g.wrap_pacer(pacer, protocol), clock, binding, mailbox, writes

    def snapshot(self, binding, observed=10., *, complete=True, boot=None, utilization=90):
        return SimpleNamespace(gpu_telemetry_complete=complete, boot_id=binding['boot_id'] if boot is None else boot,
                               observed_monotonic=observed,
                               gpus=[SimpleNamespace(uuid=binding['gpu_uuid'], utilization_percent=utilization)],
                               gpu_processes=[])

    def owned(self, binding):
        return {tuple(binding['worker'][key] for key in ('pid', 'uid', 'start_ticks'))}

    def test_preACK_sample_is_deferred_without_count_or_early_release(self):
        pacer, _, binding, _, writes = self.fixture()
        result = pacer.observe(self.snapshot(binding), owned_gpu_keys=self.owned(binding))
        self.assertIsNone(result)
        self.assertIsNotNone(pacer.ack)
        self.assertEqual((pacer.samples, pacer.window_count, pacer.sequence), (0, 0, 1))
        self.assertIsNone(pacer.first); self.assertIsNone(pacer.last)
        self.assertIsNone(pacer.last_release); self.assertEqual(writes, [])

    def test_next_fresh_poll_requires_full_original_settle_and_quiet_window(self):
        pacer, clock, binding, _, writes = self.fixture(); keys = self.owned(binding)
        self.assertIsNone(pacer.observe(self.snapshot(binding), owned_gpu_keys=keys))
        clock.now = 10.4
        self.assertIsNone(pacer.observe(self.snapshot(binding, observed=10.4), owned_gpu_keys=keys))
        self.assertEqual(pacer.samples, 0); self.assertEqual(writes, [])
        first_quiet = 11.25
        for index in range(9):
            clock.now = first_quiet + index * .25
            self.assertIsNone(pacer.observe(self.snapshot(binding, observed=clock.now, utilization=0), owned_gpu_keys=keys))
            self.assertEqual(writes, [])
        clock.now = first_quiet + 2.25
        released = pacer.observe(self.snapshot(binding, observed=clock.now, utilization=0), owned_gpu_keys=keys)
        self.assertIsNotNone(released)
        self.assertEqual((pacer.window_count, pacer.sequence), (1, 2))
        self.assertEqual(released['quiet_sample_count'], 10)
        self.assertEqual(released['quiet_first_monotonic'], first_quiet)
        self.assertGreaterEqual(released['quiet_last_monotonic'] - released['quiet_first_monotonic'], protocol.QUIET_SECONDS)
        self.assertEqual(len(writes), 1)

    def test_true_unknown_stale_future_boot_or_missing_GPU_remains_fatal(self):
        cases = ('incomplete', 'stale', 'future', 'boot', 'nan', 'missing_gpu', 'invalid_util')
        for problem in cases:
            with self.subTest(problem=problem):
                pacer, _, binding, _, writes = self.fixture(); snapshot = self.snapshot(binding)
                if problem == 'incomplete': snapshot.gpu_telemetry_complete = False
                elif problem == 'stale': snapshot.observed_monotonic = 9.5
                elif problem == 'future': snapshot.observed_monotonic = 10.3
                elif problem == 'boot': snapshot.boot_id = 'other_boot'
                elif problem == 'nan': snapshot.observed_monotonic = float('nan')
                elif problem == 'missing_gpu': snapshot.gpus = []
                else: snapshot.gpus[0].utilization_percent = 1.5
                with self.assertRaisesRegex(ValueError, 'quiet_gpu_snapshot_unknown'):
                    pacer.observe(snapshot, owned_gpu_keys=self.owned(binding))
                self.assertEqual(writes, []); self.assertEqual(pacer.samples, 0)

    def test_wrong_worker_or_extra_owned_producer_is_not_swallowed(self):
        pacer, _, binding, _, writes = self.fixture()
        with self.assertRaisesRegex(ValueError, 'exact_worker_key_not_owned'):
            pacer.observe(self.snapshot(binding), owned_gpu_keys=set())
        pacer, _, binding, _, writes = self.fixture(); snapshot = self.snapshot(binding)
        snapshot.gpu_processes = [SimpleNamespace(pid=1002, uid=1015, start_ticks=2345, gpu_uuid=binding['gpu_uuid'])]
        keys = self.owned(binding) | {(1002, 1015, 2345)}
        with self.assertRaisesRegex(ValueError, 'additional_owned_gpu_producer_unquiet'):
            pacer.observe(snapshot, owned_gpu_keys=keys)
        self.assertEqual(writes, [])

    def test_only_the_exact_ordering_error_is_swallowed(self):
        for error in ('lab_quiescence_ack_changed_during_quiet', 'lab_quiescence_guardian_clock_invalid', 'some_other_error'):
            pacer = SimpleNamespace(observe=Mock(side_effect=ValueError(error)))
            wrapped = self.g.wrap_pacer(pacer, protocol)
            with self.assertRaisesRegex(ValueError, error): wrapped.observe(object(), owned_gpu_keys=set())

    def test_global_namespace_preserves_resource_kernel_lease_and_cleanup_code(self):
        base = source_module(self.g.BASE[0]); loaded = self.g.load_namespace(ROOT / self.g.BASE[0], ROOT / GUARD)
        changed = [name for name, function in vars(base).items()
                   if isinstance(function, FunctionType) and function.__module__ == base.__name__
                   and function.__code__ != getattr(loaded, name).__code__]
        self.assertEqual(changed, ['_quiescence_load', '_create_quiescence_pacer'])
        self.assertEqual(base.TrainingAuditMonitor.__call__.__code__, loaded.TrainingAuditMonitor.__call__.__code__)
        self.assertEqual(base.GuardPolicy.__post_init__.__code__, loaded.GuardPolicy.__post_init__.__code__)
        self.assertEqual(loaded.L5_CHECKPOINT_LINEAGE_GUARD_SHA256, self.g.BASE[1])

    def test_lazy_getattr_ABI_caches_namespace_and_rejects_dunder(self):
        namespace = SimpleNamespace(GuardPolicy=object(), ProcessIdentity=object())
        with patch.object(self.g, '_IMPORTED_NAMESPACE', None), patch.object(self.g, 'load_namespace', return_value=namespace) as load:
            self.assertIs(getattr(self.g, 'GuardPolicy'), namespace.GuardPolicy)
            self.assertIs(getattr(self.g, 'ProcessIdentity'), namespace.ProcessIdentity)
            self.assertEqual(load.call_count, 1)
            self.assertEqual(load.call_args.args, (Path(self.g.__file__).with_name('frozen-training-guard.py'), Path(self.g.__file__)))
            with self.assertRaises(AttributeError): getattr(self.g, '__not_an_ABI_field__')
            self.assertEqual(load.call_count, 1)

    def test_bridge_is_exact_idempotent_lineage_only(self):
        original = Mock(side_effect=lambda registration, phase_plan, **kwargs: kwargs)
        state = SimpleNamespace(make_binding=original); execution = 'c' * 64
        self.g.bridge_state(state, execution); once = state.make_binding
        self.g.bridge_state(state, execution)
        self.assertIs(state.make_binding, once)
        for guard_sha in (execution, self.g.BASE[1]):
            result = state.make_binding({'run_id': self.g.RUN}, {}, worker_sha256=self.g.WORKER, guard_sha256=guard_sha,
                                        state_source_sha256='d' * 64, contract_source_sha256='e' * 64)
            self.assertEqual(result['guard_sha256'], self.g.BASE[1])
            self.assertEqual(result['worker_sha256'], self.g.WORKER)
        self.assertEqual(original.call_count, 2)
        for key, value in (('worker_sha256', '0' * 64), ('guard_sha256', '0' * 64)):
            args = {'worker_sha256': self.g.WORKER, 'guard_sha256': execution,
                    'state_source_sha256': 'd' * 64, 'contract_source_sha256': 'e' * 64}; args[key] = value
            with self.assertRaises(ValueError): state.make_binding({'run_id': self.g.RUN}, {}, **args)
        with self.assertRaises(ValueError):
            state.make_binding({'run_id': str(uuid4())}, {}, worker_sha256=self.g.WORKER, guard_sha256=execution,
                               state_source_sha256='d' * 64, contract_source_sha256='e' * 64)
        with self.assertRaises(ValueError): self.g.bridge_state(state, 'f' * 64)
        self.assertEqual(original.call_count, 2)

    def failure_gate_fixture(self):
        """Project the preserved historical row, never claim current ownership."""
        home = ROOT / 'runtime/dinov3-L-train-v1'
        registration_raw = (home / 'registration.json').read_bytes()
        self.assertEqual(hashlib.sha256(registration_raw).hexdigest(), 'ef7810d3db0a7e84ef5e2539c34e9c0337c25295dd565c7e54997d493fe0b989')
        registration = json.loads(registration_raw)
        actual_ledger = json.loads((home / 'ledger.json').read_bytes())
        supplement_raw = (home / 'checkpoint483-recovery.json').read_bytes()
        self.assertEqual(hashlib.sha256(supplement_raw).hexdigest(), 'e0608e57f8eca5c6c88604aaff5d8f3d934a9f134586cae0e27eee15818eccda')
        supplement = json.loads(supplement_raw)
        row = next(deepcopy(value) for value in actual_ledger['attempts'] if value['attempt_id'] == self.parent.FAILED)
        self.assertEqual(row['report_sha256'], self.parent.OUTER[1])
        ledger = {'attempts': [row], 'tips': {'final': {'progress': deepcopy(supplement['recovered_progress'])}}}
        tips = {'final': {'predecessor': deepcopy(supplement['predecessor']), 'final_head': None}}
        return {'recovery483': supplement, 'L5_run': registration['run_id']}, ledger, registration, tips

    def test_exact_clean_zero_forward_failure_gate_preserves_row_and_cost(self):
        c, ledger, registration, tips = self.failure_gate_fixture()
        before = deepcopy((c, ledger, registration, tips))
        self.assertTrue(self.parent.quiet_failure_allowed(c, ledger, registration, tips))
        self.assertEqual((c, ledger, registration, tips), before)
        self.assertEqual(ledger['attempts'][-1]['elapsed_wall_seconds'], 246.6710000000021)
        self.assertEqual(ledger['attempts'][-1]['outcome'], 'failed')
        self.assertIsNone(ledger['attempts'][-1]['progress'])

    def test_failure_gate_rejects_other_failure_cost_report_owner_or_predecessor(self):
        c, ledger, registration, tips = self.failure_gate_fixture()
        mutations = [('attempt_id', str(uuid4())), ('phase', 'fold0'), ('operation', 'finalize'),
                     ('status', 'cleanup_unknown'), ('outcome', 'stopped'), ('cleanup_verified', False),
                     ('report_sha256', '0' * 64), ('elapsed_wall_seconds', 0), ('progress', {}),
                     ('checkpoint_sha256', '0' * 64), ('predecessor_sha256', '0' * 64), ('predecessor_progress', {})]
        for key, value in mutations:
            changed = deepcopy(ledger); changed['attempts'][-1][key] = value
            with self.subTest(key=key):
                self.assertFalse(self.parent.quiet_failure_allowed(c, changed, registration, tips))
        changed = deepcopy(registration); changed['run_id'] = str(uuid4())
        self.assertFalse(self.parent.quiet_failure_allowed(c, ledger, changed, tips))
        changed = deepcopy(ledger); changed['tips']['final']['progress'] = {}
        self.assertFalse(self.parent.quiet_failure_allowed(c, changed, registration, tips))
        changed = deepcopy(tips); changed['final']['final_head'] = {'synthetic': True}
        self.assertFalse(self.parent.quiet_failure_allowed(c, ledger, registration, changed))


if __name__ == '__main__':
    unittest.main()
