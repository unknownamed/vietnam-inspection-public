"""Pure metadata/source checks only; no ML, LAB, WSL, process, or qualification."""
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import sys
import tempfile
from types import FunctionType, ModuleType, SimpleNamespace
import unittest
from unittest.mock import Mock, patch
from uuid import uuid4


ROOT = Path(__file__).resolve().parents[1]


def source_module(relative):
    path = ROOT / relative
    name = '_pure_DINO_comparison_' + uuid4().hex
    module = ModuleType(name)
    module.__file__ = str(path)
    sys.modules[name] = module
    exec(compile(path.read_bytes(), str(path), 'exec'), module.__dict__)
    return module


class ComparisonConnectionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.worker = source_module('tools/lab-dinov3-comparison-v1.py')
        cls.parent = source_module('tools/run-lab-dinov3-comparison-v1.py')
        cls.wrapper = source_module('mnc_harness/dinov3_comparison_guard_v1.py')

    def registration(self, *, candidate=None, size=3):
        cid = candidate or next(iter(self.worker.CANDIDATES))
        inputs = {}
        for phase in self.parent.PHASES:
            prefix = '/tmp/mnc-harness-1015/assets/' + ('dfine-dev175-v1' if phase == 'final' else 'dfine-train-seed42-v2/train') + '/inputs/'
            rows = {}
            for index in range(size):
                identity = hashlib.sha256((phase + ':' + str(index)).encode()).hexdigest()
                rows[identity] = {'sample_id': identity, 'image_path': prefix + identity + '.image',
                                  'image_sha256': hashlib.sha256(('image:' + identity).encode()).hexdigest(),
                                  'decoded_pixel_sha256': hashlib.sha256(('pixels:' + identity).encode()).hexdigest(),
                                  'width': 2448, 'height': 2048}
            inputs[phase] = rows
        return {'candidate_id': cid, 'evaluation_run_id': str(uuid4()), 'inputs': inputs,
                'heads': {phase: {'bundle_sha256': hashlib.sha256((cid + phase).encode()).hexdigest()}
                          for phase in self.parent.PHASES}, 'batch_size': 2}

    def request(self, r, phase='fold0'):
        return {'schema_version': 1, 'purpose': self.worker.SCOPE, 'job_id': str(uuid4()),
                'evaluation_run_id': r['evaluation_run_id'], 'candidate_id': r['candidate_id'],
                'phase': phase, 'batch_index': 0, 'registration_sha256': 'a' * 64,
                'model_bundle_sha256': r['heads'][phase]['bundle_sha256'],
                'samples': list(r['inputs'][phase].values())[:2]}

    def test_valid_six_field_request_for_both_candidates_all_phases(self):
        for cid in self.worker.CANDIDATES:
            r = self.registration(candidate=cid)
            for phase in self.parent.PHASES:
                request = self.request(r, phase)
                before = deepcopy(request)
                self.assertIs(self.worker.validate_request(request, r), request)
                self.assertEqual(request, before)

    def test_extra_or_missing_top_level_fields_rejected(self):
        r = self.registration()
        for key in ('labels', 'head_state', 'optimizer'):
            request = self.request(r); request[key] = {}
            with self.assertRaises(ValueError): self.worker.validate_request(request, r)
        request = self.request(r); del request['registration_sha256']
        with self.assertRaises(ValueError): self.worker.validate_request(request, r)

    def test_all_label_and_source_cue_fields_forbidden(self):
        r = self.registration()
        for field in ('boxes', 'is_defect', 'source_class', 'source_sample_id', 'group_id', 'image_ref', 'annotation'):
            request = deepcopy(self.request(r)); request['samples'][0][field] = []
            with self.assertRaises(ValueError): self.worker.validate_request(request, r)

    def test_missing_six_field_or_changed_fixed_geometry_rejected(self):
        r = self.registration()
        for field in ('decoded_pixel_sha256', 'width', 'image_path'):
            request = deepcopy(self.request(r)); del request['samples'][0][field]
            with self.assertRaises(ValueError): self.worker.validate_request(request, r)
        for key, value in (('width', 1024), ('height', 64), ('width', 2448.0), ('image_sha256', 'not-a-hash')):
            request = deepcopy(self.request(r)); request['samples'][0][key] = value
            with self.assertRaises(ValueError): self.worker.validate_request(request, r)

    def test_candidate_phase_and_bundle_are_bound(self):
        r = self.registration()
        mutations = [('candidate_id', 'unknown'), ('candidate_id', 'dinov3-7b-lvd-boxhead-v1'),
                     ('phase', 'TRAIN'), ('phase', 'DEV'), ('model_bundle_sha256', 'f' * 64),
                     ('evaluation_run_id', str(uuid4())), ('registration_sha256', None), ('batch_index', True), ('batch_index', -1)]
        for key, value in mutations:
            request = self.request(r); request[key] = value
            with self.assertRaises(ValueError): self.worker.validate_request(request, r)

    def test_exact_registered_phase_path_and_row_required(self):
        for phase in ('fold0', 'final'):
            r = self.registration(); request = deepcopy(self.request(r, phase)); original = request['samples'][0]['image_path']
            for path in ('/etc/passwd', original.replace('/inputs/', '/inputs/../inputs/'), original + '.bak',
                         original.replace('dfine-dev175-v1', 'dfine-train-seed42-v2/train') if phase == 'final'
                         else original.replace('dfine-train-seed42-v2/train', 'dfine-dev175-v1')):
                changed = deepcopy(request); changed['samples'][0]['image_path'] = path
                with self.assertRaises(ValueError): self.worker.validate_request(changed, r)
            changed = deepcopy(request); changed['samples'][0]['image_sha256'] = '0' * 64
            with self.assertRaises(ValueError): self.worker.validate_request(changed, r)

    def test_empty_duplicate_and_overlarge_batch_rejected(self):
        r = self.registration(); request = self.request(r)
        for rows in ([], [request['samples'][0], request['samples'][0]], [request['samples'][0]] * 65):
            changed = deepcopy(request); changed['samples'] = rows
            with self.assertRaises(ValueError): self.worker.validate_request(changed, r)

    def test_missing_registered_identity_and_self_consistent_arbitrary_path_rejected(self):
        r = self.registration(); request = deepcopy(self.request(r)); identity = request['samples'][0]['sample_id']
        del r['inputs']['fold0'][identity]
        with self.assertRaises(ValueError): self.worker.validate_request(request, r)
        r = self.registration(); request = deepcopy(self.request(r)); identity = request['samples'][0]['sample_id']
        r['inputs']['fold0'][identity]['image_path'] = '/tmp/arbitrary/' + identity + '.image'
        request['samples'][0]['image_path'] = r['inputs']['fold0'][identity]['image_path']
        with self.assertRaises(ValueError): self.worker.validate_request(request, r)

    def test_next_batch_skips_completed_and_preserves_ledger(self):
        r = self.registration(size=7); ledger = self.parent.empty_ledger(r)
        phase, first = self.parent.next_batch(r, ledger)
        self.assertEqual(phase, 'fold0'); self.assertEqual(len(first), 2)
        ledger['completed'][phase] = {row['sample_id']: {'explicit_metadata_fixture': True} for row in first}
        original = deepcopy(ledger)
        phase, second = self.parent.next_batch(r, ledger)
        self.assertEqual(phase, 'fold0')
        self.assertTrue({r['sample_id'] for r in first}.isdisjoint({r['sample_id'] for r in second}))
        self.assertEqual(ledger, original)

    def test_oof_folds_are_completed_before_next_fold_and_DEV(self):
        r = self.registration(); ledger = self.parent.empty_ledger(r)
        for index, phase in enumerate(self.parent.PHASES[:-1]):
            selected, _ = self.parent.next_batch(r, ledger)
            self.assertEqual(selected, phase)
            ledger['completed'][phase] = {identity: {} for identity in r['inputs'][phase]}
        with self.assertRaisesRegex(ValueError, 'OOF_policy_must_precede_DEV'):
            self.parent.next_batch(r, ledger)
        ledger['policy'] = {'explicit_metadata_fixture_not_qualified_policy': True}
        self.assertEqual(self.parent.next_batch(r, ledger)[0], 'final')

    def test_all_complete_returns_no_new_work(self):
        r = self.registration(); ledger = self.parent.empty_ledger(r)
        ledger['policy'] = {'explicit_metadata_fixture': True}
        for phase in self.parent.PHASES:
            ledger['completed'][phase] = {identity: {} for identity in r['inputs'][phase]}
        self.assertEqual(self.parent.next_batch(r, ledger), (None, []))

    def test_failed_started_and_unknown_attempts_hold_without_reset(self):
        r = self.registration(); ledger = self.parent.empty_ledger(r)
        ledger['total_wall_seconds'] = 78.25
        for state in ('started', 'failed', 'cleanup_unknown'):
            ledger['attempts'] = [{'state': state, 'elapsed_wall_seconds': 78.25}]
            before = deepcopy(ledger)
            with self.assertRaisesRegex(ValueError, 'previous_unknown_or_failed_attempt_held'):
                self.parent.next_batch(r, ledger)
            self.assertEqual(ledger, before)
        ledger['attempts'][-1]['state'] = 'complete'
        self.assertEqual(self.parent.next_batch(r, ledger)[0], 'fold0')

    def test_different_evaluation_run_cannot_reuse_ledger(self):
        r = self.registration(); ledger = self.parent.empty_ledger(r); ledger['evaluation_run_id'] = str(uuid4())
        with self.assertRaises(ValueError): self.parent.next_batch(r, ledger)

    def raw(self, r, phase, row):
        return {'schema_version': 1, 'purpose': 'DINOv3_native512_fixed63_raw_detections_v1',
                'candidate_id': r['candidate_id'], 'model_bundle_sha256': r['heads'][phase]['bundle_sha256'],
                'proposal_recipe_sha256': self.worker.RECIPE_SHA,
                'samples': {row['sample_id']: {'raw_detections': [], 'detections': [], 'tile_count': 63,
                                            'image_sha256': row['image_sha256'], 'image_score': 0.}},
                'score_floor': .005, 'global_nms_iou': .5, 'global_top_k': 100,
                'coordinate_system': 'normalized_original_xyxy', 'scores_are_calibrated_probabilities': False,
                'confidence': None, 'execution_qualified': False,
                'numeric_profile': {'backbone': 'bfloat16_frozen_no_grad', 'head': 'float32', 'TF32': False,
                                    'float32_matmul_precision': 'highest', 'autocast': False}}

    def staged_raw(self, folder, r, phase):
        ledger = self.parent.empty_ledger(r)
        for row in r['inputs'][phase].values():
            path = Path(folder) / (row['sample_id'] + '.json')
            raw = self.parent.canonical(self.raw(r, phase, row)); path.write_bytes(raw)
            ledger['completed'][phase][row['sample_id']] = {'path': str(path), 'sha256': self.parent.sha(raw), 'bytes': len(raw)}
        return ledger

    def test_merge_phase_requires_once_only_full_coverage_with_same_bundle(self):
        r = self.registration(); phase = 'fold0'
        with tempfile.TemporaryDirectory() as folder:
            ledger = self.staged_raw(folder, r, phase)
            merged = self.parent.merge_phase({'registration': r, 'w': self.worker}, ledger, phase)
            self.assertEqual(set(merged['samples']), set(r['inputs'][phase]))
            self.assertFalse(merged['execution_qualified'])
            self.assertFalse(merged['scores_are_calibrated_probabilities'])
            del ledger['completed'][phase][next(iter(ledger['completed'][phase]))]
            with self.assertRaises(ValueError): self.parent.merge_phase({'registration': r, 'w': self.worker}, ledger, phase)

    def test_merge_phase_rejects_changed_bytes_and_wrong_bundle(self):
        r = self.registration(); phase = 'final'
        with tempfile.TemporaryDirectory() as folder:
            ledger = self.staged_raw(folder, r, phase)
            artifact = next(iter(ledger['completed'][phase].values())); path = Path(artifact['path'])
            value = json.loads(path.read_bytes()); value['model_bundle_sha256'] = 'f' * 64
            path.write_bytes(self.parent.canonical(value))
            with self.assertRaises(ValueError): self.parent.merge_phase({'registration': r, 'w': self.worker}, ledger, phase)
            artifact['sha256'] = self.parent.sha(path.read_bytes())
            with self.assertRaises(ValueError): self.parent.merge_phase({'registration': r, 'w': self.worker}, ledger, phase)

    def test_guard_keeps_all_existing_function_code_except_explicit_module_binding(self):
        for cid, pin in self.wrapper.BASES.items():
            base = source_module(pin[0])
            adapted = self.wrapper.load_namespace(ROOT / pin[0], ROOT / 'mnc_harness/dinov3_comparison_guard_v1.py', cid)
            changed = []
            for name, function in vars(base).items():
                if isinstance(function, FunctionType) and function.__module__ == base.__name__:
                    if function.__code__ != getattr(adapted, name).__code__:
                        changed.append(name)
            self.assertEqual(changed, ['_quiescence_modules'])
            for name in ('pressure_reasons', 'admit_shared_job', 'read_cgroup_evidence', 'systemd_launch_arguments',
                         'assert_owned_identity', '_stop_owned', 'finalize_cleanup', 'verify_linux_runtime'):
                self.assertEqual(getattr(base, name).__code__, getattr(adapted, name).__code__)
            self.assertEqual(base.TrainingAuditMonitor.__call__.__code__, adapted.TrainingAuditMonitor.__call__.__code__)
            self.assertEqual(base.GuardPolicy.__post_init__.__code__, adapted.GuardPolicy.__post_init__.__code__)

    def test_both_candidate_registrations_remain_unbound_and_guard_fails_before_IO(self):
        for cid, pin in self.wrapper.BASES.items():
            self.assertIsNone(self.wrapper.REGISTRATIONS[cid])
            g = self.wrapper.load_namespace(ROOT / pin[0], ROOT / 'mnc_harness/dinov3_comparison_guard_v1.py', cid)
            self.assertIsNone(g.EVALUATION_REGISTRATION_SHA256)
            self.assertEqual(g.TRAINING_WORKER_SHA256, self.wrapper.WORKER_SHA256)
            self.assertEqual(g.EVALUATION_CANDIDATE_ID, cid)
            self.assertEqual(g.QUIESCENCE_GPU_UUID, pin[3])
            with self.assertRaisesRegex(ValueError, 'four_completed_phase_registration_pending'):
                self.worker.validate_approval(None, guard=g)

    def test_guard_rejects_nonfixed_candidate_and_changed_base_source(self):
        with self.assertRaises(ValueError): self.wrapper.load_namespace('', '', 'other-model')
        cid, pin = next(iter(self.wrapper.BASES.items()))
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'changed-base.py'; path.write_bytes((ROOT / pin[0]).read_bytes() + b'\n')
            with self.assertRaisesRegex(ValueError, 'frozen_base_changed'):
                self.wrapper.load_namespace(path, Path(folder) / 'wrapper.py', cid)

    def receipt_replay_fixture(self):
        """Synthetic receipts only; never manufacture an actual execution result."""
        r = self.registration(size=185); r['batch_size'] = 64
        for phase, count in zip(self.parent.PHASES, (185, 181, 176, 175)):
            r['inputs'][phase] = dict(list(r['inputs'][phase].items())[:count])
        ledger = self.parent.empty_ledger(r); records = {}; indexes = {}
        for phase in self.parent.PHASES:
            identities = sorted(r['inputs'][phase])
            for start in range(0, len(identities), 64):
                job = str(uuid4()); batch = identities[start:start + 64]
                record = {'spec': {'pure_test_fixture_job': job}, 'pure_test_fixture': True}
                raw = self.parent.canonical(record); path = '/synthetic-only/' + job + '.json'
                records[path] = raw
                outputs = {identity: {'sha256': hashlib.sha256(('fixture_prediction:' + identity).encode()).hexdigest(),
                                      'bytes': 345} for identity in batch}
                indexes[job] = {'outputs': deepcopy(outputs)}
                ledger['completed'][phase].update({identity: {**output, 'path': '/synthetic-only/prediction-' + identity + '.json'}
                                                   for identity, output in outputs.items()})
                ledger['attempts'].append({'job_id': job, 'phase': phase, 'state': 'complete',
                                           'requested_ids': batch, 'completed_ids': batch,
                                           'report_path': path, 'report_sha256': self.parent.sha(raw)})
        reconstruct = Mock(side_effect=lambda guard, spec: SimpleNamespace(pure_test_fixture_spec=spec))
        ctx = {'registration': r, 'registration_sha256': 'a' * 64, 'w': self.worker,
               'g': object(), 'tr': SimpleNamespace(reconstruct=reconstruct)}
        def local_only(path, expected=None, limit=None):
            self.assertIn(path, records)
            raw = records[path]
            self.assertEqual(expected, self.parent.sha(raw))
            return raw
        def metadata_verifier(context, record, spec, request):
            self.assertIs(context, ctx)
            self.assertTrue(record['pure_test_fixture'])
            self.assertEqual(spec.pure_test_fixture_spec, record['spec'])
            self.assertEqual(record['spec']['pure_test_fixture_job'], request['job_id'])
            return deepcopy(indexes[request['job_id']])
        return ctx, ledger, reconstruct, local_only, metadata_verifier

    def test_complete_receipt_replay_covers717_images45171_tiles_without_new_execution(self):
        ctx, ledger, reconstruct, reader, verifier = self.receipt_replay_fixture()
        before = deepcopy(ledger)
        modules = {name: sys.modules.get(name) for name in ('torch', 'torchvision', 'transformers')}
        with patch.object(self.parent, 'local', side_effect=reader) as reads, \
             patch.object(self.parent, 'verify_chunk', side_effect=verifier) as verifies:
            proof = self.parent.validate_complete_execution(ctx, ledger)
        self.assertEqual((proof['image_count'], proof['tile_forwards']), (717, 45171))
        self.assertEqual(len(proof['stage_receipts']), 12)
        self.assertTrue(proof['no_new_inference_performed_by_validator'])
        self.assertFalse(proof['factory_qualified'])
        self.assertEqual((reads.call_count, verifies.call_count, reconstruct.call_count), (12, 12, 12))
        requested = [(call.args[3]['phase'], row['sample_id']) for call in verifies.call_args_list
                     for row in call.args[3]['samples']]
        self.assertEqual((len(requested), len(set(requested))), (717, 717))
        self.assertEqual(ledger, before)
        self.assertEqual(modules, {name: sys.modules.get(name) for name in modules})

    def test_complete_receipt_replay_rejects_missing_duplicate_and_failed_attempts(self):
        for problem in ('missing', 'duplicate', 'failed'):
            with self.subTest(problem=problem):
                ctx, ledger, _, reader, verifier = self.receipt_replay_fixture()
                if problem == 'missing': ledger['attempts'].pop()
                elif problem == 'duplicate': ledger['attempts'].insert(1, deepcopy(ledger['attempts'][0]))
                else: ledger['attempts'][0]['state'] = 'failed'
                with patch.object(self.parent, 'local', side_effect=reader) as reads, \
                     patch.object(self.parent, 'verify_chunk', side_effect=verifier) as verifies:
                    with self.assertRaises(ValueError): self.parent.validate_complete_execution(ctx, ledger)
                if problem == 'failed':
                    self.assertEqual((reads.call_count, verifies.call_count), (0, 0))

    def test_complete_receipt_replay_rejects_raw_binding_change_and_DEV_before_OOF(self):
        for problem in ('sha256', 'bytes', 'DEV_first'):
            with self.subTest(problem=problem):
                ctx, ledger, _, reader, verifier = self.receipt_replay_fixture()
                if problem == 'DEV_first':
                    ledger['attempts'].insert(0, ledger['attempts'].pop())
                else:
                    artifact = next(iter(ledger['completed']['fold0'].values()))
                    artifact[problem] = '0' * 64 if problem == 'sha256' else artifact['bytes'] + 1
                with patch.object(self.parent, 'local', side_effect=reader) as reads, \
                     patch.object(self.parent, 'verify_chunk', side_effect=verifier) as verifies:
                    with self.assertRaises(ValueError): self.parent.validate_complete_execution(ctx, ledger)
                if problem == 'DEV_first':
                    self.assertEqual((reads.call_count, verifies.call_count), (0, 0))


if __name__ == '__main__':
    unittest.main()
