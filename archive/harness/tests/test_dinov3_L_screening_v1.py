"""Pure screen32/cached-history regressions. No inference or model imports."""
from contextlib import nullcontext, redirect_stdout
import ast
from copy import deepcopy
import hashlib
import io
import json
from pathlib import Path
import sys
import tempfile
from types import FunctionType, ModuleType, SimpleNamespace
import unittest
from unittest.mock import Mock, patch
from uuid import uuid4

from mnc_harness import dinov3_L_screening_v1 as screen


ROOT = Path(__file__).resolve().parents[1]


class LScreen32Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        path = ROOT / 'tools/score-dinov3-screen32-historical-v1.py'
        cls.h = ModuleType('_screen32_historical_test_' + uuid4().hex); cls.h.__file__ = str(path)
        sys.modules[cls.h.__name__] = cls.h
        exec(compile(path.read_bytes(), str(path), 'exec'), cls.h.__dict__)
        cls.cohort = json.loads((ROOT / cls.h.COHORT[0]).read_bytes())
        cls.clean = json.loads((ROOT / 'configs/comparison/common-clean-dev.json').read_bytes())
        records = json.loads((ROOT / 'configs/data/solidair-surface-v1.records.json').read_bytes())
        labels = tuple(SimpleNamespace(sample_id=hashlib.sha256(('solidair-surface-provisional-development-v1\0' + row['sample_id']).encode()).hexdigest(),
                                       is_defect=row['is_defect'], boxes=row['boxes']) for row in records if row['effective_role'] == 'DEV')
        cls.dataset = SimpleNamespace(manifest_sha256=screen.DATASET_SHA, trusted_labels=lambda role: labels if role == 'DEV' else ())
        registry = json.loads((ROOT / 'runtime/dfine-development/dev175-v1/dev-inputs.json').read_bytes())
        cls.rows = registry['samples']
        descriptors = tuple(SimpleNamespace(**{k: row[k] for k in ('sample_id', 'image_sha256', 'width', 'height')}) for row in cls.rows)
        cls.replay_dataset = SimpleNamespace(model_inputs=lambda role: descriptors if role == 'DEV' else ())

    def test_predeclared_cohort_matches_salted12positive20normal_selection(self):
        computed = screen.cohort_document(self.dataset, self.clean)
        self.assertEqual(computed, self.cohort)
        self.assertEqual((computed['positive_images'], computed['normal_images'], computed['ground_truth_instances']), (12, 20, 20))
        self.assertEqual(computed['membership_sha256'], self.h.MEMBERSHIP)
        reversed_dataset = SimpleNamespace(manifest_sha256=screen.DATASET_SHA,
                                          trusted_labels=lambda role: tuple(reversed(self.dataset.trusted_labels(role))))
        self.assertEqual(screen.cohort_document(reversed_dataset, self.clean), computed)
        self.assertFalse(computed['policy']['OOF_calibrated'])
        self.assertFalse(computed['factory_qualified'])

    def test_cohort_or_diagnostic_policy_mutations_rejected(self):
        self.assertEqual(screen.validate_cohort(self.dataset, self.clean, self.cohort), self.cohort)
        for problem in ('member', 'cutoff', 'probability'):
            changed = deepcopy(self.cohort)
            if problem == 'member': changed['sample_ids'][0] = changed['sample_ids'][1]
            elif problem == 'cutoff': changed['policy']['image_threshold'] = .2
            else: changed['policy']['scores_are_calibrated_probabilities'] = True
            with self.assertRaises(ValueError): screen.validate_cohort(self.dataset, self.clean, changed)

    def test_cache_skips_completed_without_repeating_or_changing_inputs(self):
        inputs = deepcopy(self.rows[:3]); original = deepcopy(inputs); bundle = 'a' * 64
        completed = {inputs[0]['sample_id']: {'cache_key': screen.cache_key(bundle_sha256=bundle, sample=inputs[0])}}
        self.assertEqual(screen.pending_inputs(inputs, completed, bundle_sha256=bundle), inputs[1:])
        self.assertEqual(inputs, original)
        with self.assertRaises(ValueError): screen.pending_inputs(inputs, completed, bundle_sha256='b' * 64)
        changed = deepcopy(inputs); changed[0]['image_sha256'] = 'c' * 64
        with self.assertRaises(ValueError): screen.pending_inputs(changed, completed, bundle_sha256=bundle)
        with self.assertRaises(ValueError): screen.pending_inputs(inputs + inputs[:1], {}, bundle_sha256=bundle)

    def test_historical_default_is_inert_and_does_not_load_ML(self):
        before = {name: sys.modules.get(name) for name in ('torch', 'torchvision', 'transformers')}
        with patch.object(self.h, 'score', side_effect=AssertionError('implicit scoring')), redirect_stdout(io.StringIO()) as output:
            self.assertEqual(self.h.main([]), 0)
        self.assertEqual(json.loads(output.getvalue())['state'], 'inert_no_inference_or_scoring')
        self.assertEqual(before, {name: sys.modules.get(name) for name in before})

    def test_changed_metadata_SHA_is_rejected_before_JSON_projection(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'metadata.json'; path.write_text('{}', encoding='utf-8')
            with self.assertRaises(ValueError): self.h.read(path, '0' * 64)

    def test_cached_identity_and_original_candidate_policy_changes_rejected(self):
        original_read = self.h.read
        cache = self.h.CACHES['RT-DETR-R18']
        for problem in ('image_sha256', 'candidate_policy'):
            def changed_read(path, *args, **kwargs):
                value, pin = original_read(path, *args, **kwargs)
                if Path(path).name == 'batch-0000.json':
                    value = deepcopy(value)
                    if problem == 'image_sha256': value['result']['samples'][0]['image_sha256'] = '0' * 64
                    else: value['candidate']['policy']['image_threshold'] = .1
                return value, pin
            with self.subTest(problem=problem), patch.object(self.h, 'read', side_effect=changed_read):
                with self.assertRaises(ValueError): self.h.replay_cache(cache, self.replay_dataset)

    def test_cached_cleanup_or_reconstructed_request_changes_rejected(self):
        original_read = self.h.read; cache = self.h.CACHES['Faster-R-CNN']
        for problem in ('cleanup', 'request'):
            def changed_read(path, *args, **kwargs):
                value, pin = original_read(path, *args, **kwargs)
                if Path(path).name == 'batch-0000.json':
                    value = deepcopy(value)
                    if problem == 'cleanup': value['receipt']['cleanup_verified'] = False
                    else: value['request_sha256'] = '0' * 64
                return value, pin
            with self.subTest(problem=problem), patch.object(self.h, 'read', side_effect=changed_read):
                with self.assertRaises(ValueError): self.h.replay_cache(cache, self.replay_dataset)


def source_module(relative):
    path = ROOT / relative; module = ModuleType('_screen32_adapter_' + uuid4().hex)
    module.__file__ = str(path); sys.modules[module.__name__] = module
    exec(compile(path.read_bytes(), str(path), 'exec'), module.__dict__)
    return module


class LScreen32AdapterTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.worker = source_module('tools/lab-dinov3-L-screen32-v1.py')
        cls.guard = source_module('mnc_harness/dinov3_L_screen32_guard_v1.py')
        cls.parent = source_module('tools/run-lab-dinov3-L-screen32-v1.py')

    def test_source_namespaces_are_final_only_inert_and_reuse_completed_images(self):
        modules = {name: sys.modules.get(name) for name in ('torch', 'torchvision', 'transformers')}
        worker = self.worker.namespace(); parent = self.parent.namespace()
        self.assertEqual(worker.SCOPE, self.worker.SCOPE)
        self.assertIn('load_intermediate_head', worker.run_entrypoint.__code__.co_names)
        self.assertNotIn('load_head', worker.run_entrypoint.__code__.co_names)
        self.assertEqual(parent.PHASES, ('final',))
        inputs = {hashlib.sha256(str(i).encode()).hexdigest(): {'sample_id': hashlib.sha256(str(i).encode()).hexdigest()} for i in range(3)}
        r = {'evaluation_run_id': str(uuid4()), 'inputs': {'final': inputs}, 'batch_size': 32}
        ledger = parent.empty_ledger(r)
        self.assertEqual(ledger['policy'], screen.POLICY)
        self.assertFalse(ledger['policy']['OOF_calibrated'])
        phase, first = parent.next_batch(r, ledger)
        self.assertEqual(phase, 'final'); self.assertEqual(len(first), 3)
        ledger['completed']['final'][first[0]['sample_id']] = {'explicit_metadata_fixture': True}
        _, pending = parent.next_batch(r, ledger)
        self.assertEqual(len(pending), 2)
        self.assertNotIn(first[0]['sample_id'], {row['sample_id'] for row in pending})
        self.assertEqual(modules, {name: sys.modules.get(name) for name in modules})

    def partial_head_fixture(self):
        binding = {'run_id': self.worker.RUN, 'guard_source_sha256': 'a' * 64}
        fingerprint = {'sha256': 'b' * 64, 'tensor_count': 1}
        model = SimpleNamespace(_dinov3_candidate_id='dinov3-l-lvd-same-boxhead-control-v1')
        h = {'path': '/explicit/synthetic_checkpoint_not_read.pth', 'checkpoint_binding': binding,
             'backbone_sha256': 'c' * 64, 'head_fingerprint': fingerprint}
        saved = {'candidate_id': model._dinov3_candidate_id, 'backbone_sha256': h['backbone_sha256'],
                 'proposal_recipe_sha256': screen.RECIPE_SHA, 'held_out_fold': None, 'gradients_pending': False,
                 'next_cursor': {'epoch': 0, 'visit_index': 3864},
                 'evidence': {'optimizer_steps': 483, 'tile_forwards': 3864, 'fit_complete': False},
                 'head': {'explicit_fake_tensor': 'metadata_only'}}
        value = {'schema_version': 1, 'purpose': 'DINOv3_L_bound_supervised_TRAIN_resume_v1', 'binding': binding, 'state': saved}
        torch = SimpleNamespace(serialization=SimpleNamespace(clear_safe_globals=Mock(), get_safe_globals=Mock(return_value=[])),
                                load=Mock(return_value=value))
        head = SimpleNamespace(RECIPE_SHA=screen.RECIPE_SHA,
                               _checkpoint_reader=Mock(side_effect=lambda *_: nullcontext('explicit_in_memory_fixture_stream')),
                               state_fingerprint=Mock(return_value=fingerprint), _load_head_state=Mock())
        registration = {'CPU_qualification_sha256': self.worker.CPU_PROOF}
        return torch, model, h, head, registration, value

    def test_partial483_head_uses_weights_only_CPU_without_optimizer_or_RNG_restore(self):
        torch, model, h, head, registration, value = self.partial_head_fixture()
        before = deepcopy(value)
        loaded = self.worker.load_intermediate_head(torch, model, h, head, registration)
        head._checkpoint_reader.assert_called_once_with(h['path'], self.worker.PAYLOAD)
        torch.load.assert_called_once_with('explicit_in_memory_fixture_stream', map_location='cpu', weights_only=True)
        head._load_head_state.assert_called_once_with(model, value['state']['head'])
        self.assertFalse(loaded['training_evidence']['fit_complete'])
        self.assertFalse(loaded['optimizer_or_RNG_restored']); self.assertTrue(loaded['screening_only'])
        self.assertEqual(value, before)

    def test_partial_head_rejects_wrong_binding_cursor_proof_or_tensor_fingerprint(self):
        for problem in ('binding', 'cursor', 'steps', 'forwards', 'completed_fit', 'candidate', 'backbone', 'proof', 'fingerprint'):
            torch, model, h, head, registration, value = self.partial_head_fixture()
            if problem == 'binding': value['binding'] = {'run_id': 'wrong'}
            elif problem == 'cursor': value['state']['next_cursor']['visit_index'] = 3856
            elif problem == 'steps': value['state']['evidence']['optimizer_steps'] = 484
            elif problem == 'forwards': value['state']['evidence']['tile_forwards'] = 3856
            elif problem == 'completed_fit': value['state']['evidence']['fit_complete'] = True
            elif problem == 'candidate': value['state']['candidate_id'] = 'other'
            elif problem == 'backbone': value['state']['backbone_sha256'] = '0' * 64
            elif problem == 'proof': registration['CPU_qualification_sha256'] = '0' * 64
            else: head.state_fingerprint.return_value = {'sha256': '0' * 64}
            with self.subTest(problem=problem), self.assertRaises(ValueError):
                self.worker.load_intermediate_head(torch, model, h, head, registration)
            head._load_head_state.assert_not_called()

    def test_partial_loader_source_cannot_fit_export_or_restore_training_state(self):
        tree = ast.parse(Path(self.worker.__file__).read_bytes())
        loader = next(node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name == 'load_intermediate_head')
        forbidden = {'_restore_resume', 'save_head', 'fit', 'fit_phase', 'step', 'backward', 'set_rng_state', 'set_rng_state_all', 'setstate'}
        for node in ast.walk(loader):
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
                self.assertNotIn(node.func.attr, forbidden)

    def test_finish_rejects_persisted_wrong_or_missing_cache_key_without_repair(self):
        parent = self.parent.namespace(); identity = 'a' * 64
        sample = {'sample_id': identity, 'image_sha256': 'b' * 64, 'decoded_pixel_sha256': 'c' * 64,
                  'image_path': '/synthetic-only/' + identity + '.image', 'width': 2448, 'height': 2048}
        ctx = {'registration': {'inputs': {'final': {identity: sample}}, 'heads': {'final': {'bundle_sha256': 'd' * 64}}}}
        for artifact in ({'path': '/synthetic-only/not-read.json', 'cache_key': '0' * 64},
                         {'path': '/synthetic-only/not-read.json'}):
            ledger = {'completed': {'final': {identity: deepcopy(artifact)}}, 'score': None}
            before = deepcopy(ledger)
            modules = {name: sys.modules.get(name) for name in ('torch', 'torchvision', 'transformers')}
            with self.assertRaises((ValueError, KeyError)):
                parent.finish_math(ctx, ledger)
            self.assertEqual(ledger, before)
            self.assertEqual(modules, {name: sys.modules.get(name) for name in modules})

    def test_screen_guard_scope_ABI_and_resource_functions_stay_bound(self):
        path = ROOT / 'profiles/dinov3-L-train-v2/mnc_harness/lab_candidate_guard.py'
        base = source_module(str(path.relative_to(ROOT)))
        loaded = self.guard.load_namespace(path, Path(self.guard.__file__))
        self.assertEqual(loaded.TRAINING_SCOPE, self.guard.SCOPE)
        self.assertEqual(loaded.TRAINING_WORKER_SHA256, self.guard.WORKER_SHA256)
        changed = [name for name, function in vars(base).items() if isinstance(function, FunctionType)
                   and function.__module__ == base.__name__ and function.__code__ != getattr(loaded, name).__code__]
        self.assertEqual(changed, ['_quiescence_modules', '_create_quiescence_pacer'])
        self.assertEqual(base.TrainingAuditMonitor.__call__.__code__, loaded.TrainingAuditMonitor.__call__.__code__)
        namespace = SimpleNamespace(GuardPolicy=loaded.GuardPolicy)
        with patch.object(self.guard, '_IMPORTED_NAMESPACE', None), patch.object(self.guard, 'load_namespace', return_value=namespace) as load:
            self.assertIs(getattr(self.guard, 'GuardPolicy'), loaded.GuardPolicy)
            self.assertIs(getattr(self.guard, 'GuardPolicy'), loaded.GuardPolicy)
            self.assertEqual(load.call_count, 1)
            with self.assertRaises(AttributeError): getattr(self.guard, '__not_ABI__')

    def test_screen_guard_installs_race_deferral_without_releasing_or_counting(self):
        from mnc_harness import lab_gpu_quiescence_v2 as protocol
        path = ROOT / 'profiles/dinov3-L-train-v2/mnc_harness/lab_candidate_guard.py'
        guard = self.guard.load_namespace(path, Path(self.guard.__file__))
        worker = SimpleNamespace(pid=1001, uid=1015, start_ticks=1234, pgid=1001)
        gpu = guard.QUIESCENCE_GPU_UUID; clock = SimpleNamespace(now=10.2); writes = []; mailbox = {}
        job = str(uuid4()); spec = SimpleNamespace(job_id=job, cwd='/tmp/mnc-harness-1015/' + job, gpu_uuid=gpu,
                policy=SimpleNamespace(fingerprint='a' * 64), command=SimpleNamespace(quiescence_profile_pin=('unused', 'b' * 64)))
        baseline = SimpleNamespace(boot_id='pure_fixture_boot', gpus=[SimpleNamespace(uuid=gpu, utilization_percent=0)])
        original_pacer = protocol.GuardianPacer
        with patch.object(guard, '_quiescence_modules', return_value=(protocol, None, {})), \
             patch.object(guard, 'read_identity', return_value=SimpleNamespace(key=(1000, 1015, 1233))), \
             patch.object(guard, '_quiescence_write_once', side_effect=lambda _s, n, v, **_k: writes.append((n, v))), \
             patch.object(guard, '_quiescence_read_json', side_effect=lambda _s, n: mailbox.get(n)), \
             patch.object(protocol, 'GuardianPacer', side_effect=lambda *a, **k: original_pacer(*a, **k, clock=lambda: clock.now)):
            pacer = guard._create_quiescence_pacer(spec, worker, baseline)
            mailbox[protocol.ack_name(1)] = {'schema_version': 1, 'purpose': protocol.PURPOSE, 'binding': pacer.binding,
                    'sequence': 1, 'stage': 'initializing', 'synchronize_started_monotonic': 10.05, 'drained_monotonic': 10.1,
                    'synchronize_completed': True, 'no_launch_until_release': True}
            snapshot = SimpleNamespace(gpu_telemetry_complete=True, boot_id=baseline.boot_id, observed_monotonic=10.,
                        gpus=[SimpleNamespace(uuid=gpu, utilization_percent=90)], gpu_processes=[])
            self.assertIsNone(pacer.observe(snapshot, owned_gpu_keys={(worker.pid, worker.uid, worker.start_ticks)}))
            self.assertEqual((pacer.samples, pacer.window_count), (0, 0))
            self.assertFalse(any(name.startswith('quiescence-release-') for name, _ in writes))
            snapshot.gpu_telemetry_complete = False
            with self.assertRaises(ValueError): pacer.observe(snapshot, owned_gpu_keys={(worker.pid, worker.uid, worker.start_ticks)})


if __name__ == '__main__': unittest.main()
