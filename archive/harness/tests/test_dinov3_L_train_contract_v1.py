"""Pure source/metadata tests. No Torch, weights, SSH, workers, or GPU."""
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import unittest
from unittest.mock import patch
from uuid import uuid4

from mnc_harness import dinov3_L_train_contract_v1 as c


class TrainContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.root = Path(__file__).resolve().parents[1]
        cls.manifest, cls.groups = c.load_training_inputs(cls.root)
        cls.reg = c.create_registration(cls.manifest, cls.groups, run_id=str(uuid4()),
                                       asset_bundle_sha256='a' * 64, overall_wall_seconds=86400, max_chunks=100)
        cls.plan = cls.reg['phases']['final']

    def callback(self, *, epoch=0, index=8, plan=None, steps=None):
        plan = plan or self.plan
        return {'candidate_id': c.CANDIDATE_ID, 'optimizer_steps': epoch * plan['per_epoch_updates'] + index // 8 if steps is None else steps,
                'next_cursor': {'epoch': epoch, 'visit_index': index}, 'gradients_pending': False}

    def reserve(self, ledger=None, *, phase='final', predecessor=None, seconds=1800, max_updates=500):
        return c.reserve_attempt(ledger or c.new_ledger(self.reg), self.reg, attempt_id=str(uuid4()), phase=phase,
                                 owner={'uid': 1015, 'start_ticks': 12345, 'cwd': '/owned/candidate', 'pgid': 567},
                                 requested_wall_seconds=seconds, predecessor_sha256=predecessor, max_updates=max_updates)

    def finish(self, ledger, *, progress=None, checkpoint=None, cleanup=True, outcome='failed', elapsed=12.5):
        return c.finish_attempt(ledger, self.reg, attempt_id=ledger['active']['attempt_id'], elapsed_wall_seconds=elapsed,
                                outcome=outcome, cleanup_verified=cleanup, report_sha256='b' * 64,
                                progress=progress, checkpoint_sha256=checkpoint)

    def test_registration_original_train_and_no_dev(self):
        self.assertEqual(self.reg['source_pins'], c.SOURCE_PINS)
        self.assertFalse(self.reg['DEV_used_in_training'])
        self.assertEqual(self.plan['per_epoch_visits'], 4257)
        self.assertEqual(self.plan['total_optimizer_steps'], 6396)
        self.assertEqual(self.plan['total_tile_forwards'], 51084)
        self.assertEqual(len(self.plan['selected_positive_ids']), 43)
        self.assertNotIn('samples', json.dumps(self.reg))

    def test_registration_compact_and_all_four_distinct_schedules(self):
        self.assertLess(len(c.canonical(self.reg)), 30000)
        self.assertEqual(len({p['schedule_sha256'] for p in self.reg['phases'].values()}), 4)
        self.assertEqual(sum(p['total_tile_forwards'] for p in self.reg['phases'].values()), 153252)
        for phase in ('fold0', 'fold1', 'fold2'):
            self.assertLess(len(self.reg['phases'][phase]['selected_positive_ids']), 43)

    def test_plan_matches_unmodified_head_schedule(self):
        head = c._head()
        self.assertEqual(self.plan['epoch_schedule_sha256'][0], head.digest(head.epoch_visits(self.manifest['samples'], 0)))
        self.assertEqual(head.__file__, str(self.root / 'mnc_harness/dinov3_detection_candidate.py'))

    def test_source_manifest_and_groups_are_pinned(self):
        bad = deepcopy(self.manifest); bad['samples'][0]['is_defect'] = True
        with self.assertRaises(ValueError):
            c.create_registration(bad, self.groups, run_id=str(uuid4()), asset_bundle_sha256='a' * 64, overall_wall_seconds=86400, max_chunks=1)
        bad = deepcopy(self.groups); bad[next(iter(bad))] = 'part_number_999'
        with self.assertRaises(ValueError): c._validate_inputs(self.manifest, bad)

    def test_head_mutation_blocks_import(self):
        with patch.object(c, 'HEAD_SHA256', '0' * 64):
            with self.assertRaises(ValueError): c._head()

    def test_registration_tamper_and_rebudget_rejected(self):
        for key in ('settings', 'execution', 'budget'):
            bad = deepcopy(self.reg); bad[key] = {}
            with self.assertRaises(ValueError): c.validate_registration(bad)

    def test_register_requires_finite_explicit_budget(self):
        for wall, chunks in ((0, 1), (7 * 86400 + 1, 1), (True, 1), (10, 0), (10, True)):
            with self.assertRaises(ValueError):
                c.create_registration(self.manifest, self.groups, run_id=str(uuid4()), asset_bundle_sha256='a' * 64,
                                      overall_wall_seconds=wall, max_chunks=chunks)

    def test_callback_progress_derives_exact_forwards(self):
        p = c.validate_progress(self.callback(epoch=1, index=16), self.plan)
        self.assertEqual(p, {'optimizer_steps': 535, 'tile_forwards': 4273,
                             'next_cursor': {'epoch': 1, 'index': 16}, 'complete': False})

    def test_epoch_tail_remainder_maps_to_next_epoch(self):
        p = c.validate_progress(self.callback(epoch=1, index=0), self.plan)
        self.assertEqual((p['optimizer_steps'], p['tile_forwards']), (533, 4257))
        with self.assertRaises(ValueError): c.validate_progress(self.callback(index=4257), self.plan)

    def test_completed_cursor_is_valid_but_not_resumable(self):
        p = c.validate_progress(self.callback(epoch=12, index=0), self.plan)
        self.assertTrue(p['complete'])
        self.assertEqual(p['optimizer_steps'], 6396)
        for epoch, index in ((12, 8), (13, 0), (0, 1), (-1, 0), (True, 0), (0, True)):
            with self.assertRaises(ValueError): c.validate_progress(self.callback(epoch=epoch, index=index), self.plan)

    def test_callback_step_forgery_rejected(self):
        for steps in (0, 2, True, 1.0):
            with self.assertRaises(ValueError): c.validate_progress(self.callback(steps=steps), self.plan)

    def test_live_evidence_counter_and_fold_must_match(self):
        meta = self.callback(); meta['evidence'] = {'optimizer_steps': 1, 'tile_forwards': 8, 'epochs_completed': 0, 'held_out_fold': None}
        self.assertEqual(c.validate_progress(meta, self.plan)['tile_forwards'], 8)
        for key, value in (('optimizer_steps', 2), ('tile_forwards', 9), ('epochs_completed', 1), ('held_out_fold', 0)):
            bad = deepcopy(meta); bad['evidence'][key] = value
            with self.assertRaises(ValueError): c.validate_progress(bad, self.plan)

    def test_incomplete_accumulation_or_wrong_candidate_rejected(self):
        for key, value in (('gradients_pending', True), ('candidate_id', 'dinov3-7b-lvd-boxhead-v1')):
            bad = self.callback(); bad[key] = value
            with self.assertRaises(ValueError): c.validate_progress(bad, self.plan)

    def test_registration_validation_does_not_recompute_visits(self):
        with patch.object(c._head(), 'epoch_visits', side_effect=AssertionError('schedule recomputation')):
            c.validate_registration(self.reg)
            self.finish(self.reserve())

    def test_reserve_and_failure_preserve_cost_and_inputs(self):
        original = c.new_ledger(self.reg); before = deepcopy(original)
        reserved = self.reserve(original)
        closed = self.finish(reserved)
        self.assertEqual(original, before)
        self.assertEqual(closed['chunks_reserved'], 1)
        self.assertEqual(closed['elapsed_wall_seconds'], 12.5)
        self.assertIsNone(closed['active'])
        self.assertIsNone(closed['tips']['final'])
        c.validate_ledger(closed, self.reg)

    def test_active_attempt_blocks_any_candidate_phase_duplicate(self):
        reserved = self.reserve()
        with self.assertRaises(ValueError): self.reserve(reserved, phase='fold0')

    def test_same_attempt_id_cannot_be_reused(self):
        closed = self.finish(self.reserve())
        with self.assertRaises(ValueError):
            c.reserve_attempt(closed, self.reg, attempt_id=closed['attempts'][0]['attempt_id'], phase='final', owner={'uid': 1015},
                              requested_wall_seconds=10, predecessor_sha256=None)

    def test_unknown_cleanup_retains_owner_and_cost(self):
        held = self.finish(self.reserve(), cleanup=False, elapsed=77.25, outcome='timeout')
        self.assertIsNotNone(held['active'])
        self.assertEqual(held['elapsed_wall_seconds'], 77.25)
        with self.assertRaises(ValueError): self.reserve(held)
        with self.assertRaises(ValueError): self.finish(held)

    def test_durable_progress_then_exact_predecessor_resume(self):
        progress = c.validate_progress(self.callback(index=4000), self.plan)
        closed = self.finish(self.reserve(), progress=progress, checkpoint='c' * 64, outcome='paused')
        with self.assertRaises(ValueError): self.reserve(closed)
        resumed = self.reserve(closed, predecessor='c' * 64)
        self.assertEqual(resumed['attempts'][-1]['predecessor_progress'], progress)

    def test_rewind_or_chunk_overrun_rejected(self):
        for index in (0, 4008):
            progress = c.validate_progress(self.callback(index=index), self.plan)
            with self.assertRaises(ValueError): self.finish(self.reserve(), progress=progress, checkpoint='c' * 64, outcome='paused')

    def test_chunk_bounds_and_missing_owner_rejected(self):
        for seconds in (0, 1801, True):
            with self.assertRaises(ValueError): self.reserve(seconds=seconds)
        for steps in (0, 501, True):
            with self.assertRaises(ValueError): self.reserve(max_updates=steps)
        with self.assertRaises(ValueError):
            c.reserve_attempt(c.new_ledger(self.reg), self.reg, attempt_id=str(uuid4()), phase='final', owner={},
                              requested_wall_seconds=10, predecessor_sha256=None)

    def test_failures_consume_immutable_total_wall_budget(self):
        reg = deepcopy(self.reg); reg['budget']['overall_wall_seconds'] = 10
        reg['registration_sha256'] = c.digest({k: v for k, v in reg.items() if k != 'registration_sha256'})
        old = self.reg
        try:
            self.reg = reg
            closed = self.finish(self.reserve(seconds=10), elapsed=11, outcome='timeout')
            self.assertEqual(closed['elapsed_wall_seconds'], 11)
            with self.assertRaises(ValueError): self.reserve(closed, seconds=1)
        finally: self.reg = old

    def test_failure_count_consumes_max_chunks(self):
        reg = deepcopy(self.reg); reg['budget']['max_chunks'] = 1
        reg['registration_sha256'] = c.digest({k: v for k, v in reg.items() if k != 'registration_sha256'})
        old = self.reg
        try:
            self.reg = reg
            closed = self.finish(self.reserve())
            with self.assertRaises(ValueError): self.reserve(closed)
        finally: self.reg = old

    def test_tampered_cost_tip_or_fingerprint_rejected(self):
        closed = self.finish(self.reserve())
        for key, value in (('elapsed_wall_seconds', 0), ('chunks_reserved', 0), ('active', {'fake': 1})):
            bad = deepcopy(closed); bad[key] = value
            bad = c._seal(bad)
            with self.assertRaises(ValueError): c.validate_ledger(bad, self.reg)

    def test_fold_tip_cannot_resume_final(self):
        plan = self.reg['phases']['fold0']
        progress = c.validate_progress(self.callback(index=8, plan=plan), plan)
        closed = self.finish(self.reserve(phase='fold0'), progress=progress, checkpoint='d' * 64, outcome='paused')
        self.assertIsNone(closed['tips']['final'])
        with self.assertRaises(ValueError): self.reserve(closed, predecessor='d' * 64)
        self.reserve(closed, phase='fold0', predecessor='d' * 64)

    def test_boolean_fold_and_type_coercion_rejected(self):
        plan = self.reg['phases']['fold1']
        meta = self.callback(plan=plan); meta['evidence'] = {'held_out_fold': True}
        with self.assertRaises(ValueError): c.validate_progress(meta, plan)
        bad = deepcopy(self.reg); bad['execution']['publication_interval_updates'] = 25.0
        bad['registration_sha256'] = c.digest({k: v for k, v in bad.items() if k != 'registration_sha256'})
        with self.assertRaises(ValueError): c.validate_registration(bad)

    def test_complete_phase_cannot_be_reserved_or_head_resumed(self):
        ledger = c.new_ledger(self.reg); steps = 0
        while steps < self.plan['total_optimizer_steps']:
            predecessor = None if ledger['tips']['final'] is None else ledger['tips']['final']['checkpoint_sha256']
            reserved = self.reserve(ledger, predecessor=predecessor)
            steps += reserved['attempts'][-1]['max_updates']
            if steps == self.plan['total_optimizer_steps']:
                epoch, index = 12, 0
            else:
                epoch, rem = divmod(steps, self.plan['per_epoch_updates']); index = rem * 8
            progress = c.validate_progress(self.callback(epoch=epoch, index=index), self.plan)
            ledger = self.finish(reserved, progress=progress, checkpoint=hashlib.sha256(str(steps).encode()).hexdigest(),
                                 outcome='complete' if progress['complete'] else 'paused')
        self.assertTrue(ledger['tips']['final']['progress']['complete'])
        with self.assertRaises(ValueError): self.reserve(ledger, predecessor=ledger['tips']['final']['checkpoint_sha256'])

    def test_admission_denial_cannot_publish_training_progress(self):
        progress = c.validate_progress(self.callback(), self.plan)
        with self.assertRaises(ValueError):
            self.finish(self.reserve(), progress=progress, checkpoint='c' * 64, outcome='admission_denied')


if __name__ == '__main__':
    unittest.main()
