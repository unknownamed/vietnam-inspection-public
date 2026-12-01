"""Focused STOP ownership tests; no Codex, model, browser, HTTP client or real DB.

These control tests do not qualify an actual product cancellation. They exercise
the existing durable Requests/ProductCall with a disposable SQLite repository.
"""
import asyncio
from contextlib import contextmanager
from copy import deepcopy
import json
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory, gettempdir
from threading import RLock
from types import SimpleNamespace
import unittest
from uuid import uuid4

from mnc_harness.product_codex_profile_api_v11 import (
    PREFIX, ProfileAdmission, ProfileOperations,
)
from mnc_harness.product_codex_report_v5 import digest
from mnc_harness.product_codex_requests_v3 import ProductCall, Requests


class Repo:
    def __init__(self, path):
        self.path, self.lock = path, RLock()

    @contextmanager
    def connect(self):
        con = sqlite3.connect(self.path)
        try:
            with con:
                yield con
        finally:
            con.close()

    @staticmethod
    def decoded(row):
        raw, sha = row
        value = json.loads(raw)
        if digest(value) != sha:
            raise ValueError('test_repository_seal')
        return value


class ExactOwnedCancel(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory(prefix='mnc-cancel-control-')
        self.assertEqual(Path(self.temp.name).resolve().parent,
                         Path(gettempdir()).resolve())
        self.addCleanup(self.temp.cleanup)
        self.owner, self.photo, self.token, self.attempt = [str(uuid4()) for _ in range(4)]
        self.repo = Repo(Path(self.temp.name) / 'control-only.sqlite3')
        scope = dict(owner=self.owner, profile='surface',
                     store_identity_sha256='a'*64, source_group_sha256='b'*64,
                     model='gpt-6.1-sol', reasoning_effort='medium',
                     prompt_version='control-only', evidence_revision=1,
                     transport_fingerprint='c'*64)
        self.ledger = Requests(self.repo, scope, service_owner=self.owner)
        bound = dict(photo_sha256='1'*64, ROI_revision=1,
                     confirmation_sha256='2'*64, assessment_sha256='3'*64,
                     mapping_sha256='4'*64, report_revision=0, evidence_revision=1)
        self.request = dict(photo=self.photo, key=self.token,
                            binding=bound, attempt=self.attempt)
        prepared = dict(profile='surface', binding=bound,
                        facts_sha256='5'*64, prompt_version='control-only')
        self.ledger.reserve(self.request, prepared)
        self.host = ProductCall(self.forbidden, requests=self.ledger, admit=self.forbidden)
        self.host.current = dict(request=deepcopy(self.request), terminal=False,
                                 agent=None, promotion_committed=False)
        self.ops = object.__new__(ProfileOperations)
        self.ops.lock, self.ops.service_owner = RLock(), self.owner
        self.ops.hosts, self.ops.ledgers = {'surface': self.host}, {'surface': self.ledger}

    @staticmethod
    def forbidden(*args, **kwargs):
        raise AssertionError('no_new_agent_native_reader_or_source_replay')

    def test_exact_registered_stop_uses_durable_owner_and_existing_controller(self):
        value = self.ops.cancel_existing('surface', self.token, self.attempt)
        self.assertTrue(value['cancel_requested'])
        self.assertFalse(value['terminal'])
        self.assertTrue(self.host.stop.is_set())
        self.assertTrue(self.ledger.get(self.attempt)['cancel_requested'])

    def test_foreign_service_and_wrong_token_do_not_stop_or_relabel(self):
        self.ops.service_owner = str(uuid4())
        with self.assertRaises(ValueError):
            self.ops.cancel_existing('surface', self.token, self.attempt)
        self.ops.service_owner = self.owner
        with self.assertRaises(ValueError):
            self.ops.cancel_existing('surface', str(uuid4()), self.attempt)
        self.assertFalse(self.host.stop.is_set())
        self.assertFalse(self.ledger.get(self.attempt)['cancel_requested'])

    def test_absent_host_and_changed_live_request_cannot_be_reconstructed(self):
        self.ops.hosts = {}
        with self.assertRaises(ValueError):
            self.ops.cancel_existing('surface', self.token, self.attempt)
        self.ops.hosts = {'surface': self.host}
        self.host.current['request']['attempt'] = str(uuid4())
        with self.assertRaises(ValueError):
            self.ops.cancel_existing('surface', self.token, self.attempt)
        self.assertFalse(self.host.stop.is_set())

    def test_delayed_cancel_keeps_terminal_result_and_other_work_untouched(self):
        self.ledger.advance(self.attempt, state='already_closed', terminal=True,
                            closure='not_started')
        self.host.current = dict(request={'attempt':str(uuid4())},
                                 terminal=False, promotion_committed=False)
        value = self.ops.cancel_existing('surface', self.token, self.attempt)
        self.assertTrue(value['terminal'])
        self.assertEqual(value['state'], 'already_closed')
        self.assertFalse(value['cancel_requested'])
        self.assertFalse(self.host.stop.is_set())

    def test_admission_STOP_precedes_replay_but_reads_and_foreign_origin_stay_guarded(self):
        observed = []

        async def app(scope, receive, send):
            value = self.ops.cancel_existing('surface', self.token, self.attempt)
            observed.append(('own_stop', value['cancel_requested']))

        async def reply(send, status, body):
            observed.append(('rejected', status))

        def verify():
            observed.append(('normal_source_check', True))
            raise ValueError('normal_proof_temporarily_unavailable')

        outer = SimpleNamespace(app=app, reply=reply, verify=verify)
        admission = ProfileAdmission(outer)
        scope = dict(type='http', method='POST',
                     path=PREFIX+'/surface/'+self.token+'/cancel',
                     client=('127.0.0.1',1234), headers=[
                         (b'host',b'127.0.0.1:8908'),
                         (b'origin',b'http://127.0.0.1:8908'),
                         (b'sec-fetch-site',b'same-origin')])
        asyncio.run(admission(scope, self.forbidden, self.forbidden))
        self.assertEqual(observed, [('own_stop', True)])
        observed.clear()
        foreign = {**scope, 'headers':[(b'host',b'127.0.0.1:8908'),
                                      (b'origin',b'https://foreign.invalid')]}
        asyncio.run(admission(foreign, self.forbidden, self.forbidden))
        self.assertEqual(observed, [('rejected',403)])
        observed.clear()
        normal = {**scope, 'method':'GET',
                  'path':PREFIX+'/surface/'+self.token+'/snapshot'}
        asyncio.run(admission(normal, self.forbidden, self.forbidden))
        self.assertEqual(observed, [('normal_source_check',True),('rejected',503)])
