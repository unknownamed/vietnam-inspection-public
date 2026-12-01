"""Source-only exact capture-GET admission regression; Root OS isolation required.

Loads only pinned class ASTs and a dummy ASGI app. No product imports, database,
network, image decode, model, GPU, service or subprocess is used by this fixture.
One finite asynchronous control group; it does not qualify real browser behavior.
"""
from pathlib import Path
from threading import Lock
from types import SimpleNamespace
from uuid import UUID
import ast
import asyncio
import hashlib
import json
import unittest


ROOT = Path(__file__).resolve().parents[1]
SOURCE_PINS = (
    ('mnc_harness/Team_named_ROI_operator_factory_v22.py',
     '69d5056a052c2af3630d0d63125efa3a8289705524b7b1994124c6db08f522b0', 9635),
    ('mnc_harness/product_submission_drain_v1.py',
     '96e3b3add8c29c5beee7559ffd09ef4017367766215406180105c7708c902edc', 4698),
    ('mnc_harness/team_amf_anmf_session_v3.py',
     'dbe7bf6c78d313222e0200cf9d0b6abd805624986b9548bdceb27c706a1574d6', 8698),
)
PHOTO = '00000000-0000-4000-8000-684094613c1d'
OWNER = '00000000-0000-4000-8000-303617b97302'
CAPTURE = '/api/product-capture-advisory/' + PHOTO


def fixed_tree(name):
    relative, expected_sha, expected_size = next(row for row in SOURCE_PINS
                                                 if row[0] == name)
    raw = (ROOT / relative).read_bytes()
    if len(raw) != expected_size or hashlib.sha256(raw).hexdigest() != expected_sha:
        raise ValueError('capture_drain_fixed_source_changed')
    return ast.parse(raw, filename=relative)


def loaded_classes():
    """Actual pinned gate, Team shield/drain and new adapter; no app construction."""
    env = dict(Lock=Lock, UUID=UUID, asyncio=asyncio, json=json)
    drain = 'mnc_harness/product_submission_drain_v1.py'
    selected = [node for node in fixed_tree(drain).body
                if ((isinstance(node, ast.FunctionDef) and node.name == 'require')
                    or (isinstance(node, ast.ClassDef)
                        and node.name in ('AdmissionGate', 'SubmissionDrainASGI')))]
    if len(selected) != 3:
        raise ValueError('capture_drain_exact_original_classes')
    exec(compile(ast.Module(body=selected, type_ignores=[]), drain, 'exec'), env)
    team = 'mnc_harness/team_amf_anmf_session_v3.py'
    selected = [node for node in fixed_tree(team).body
                if isinstance(node, ast.ClassDef) and node.name == 'TeamDrainASGI']
    if len(selected) != 1:
        raise ValueError('capture_drain_exact_Team_class')
    exec(compile(ast.Module(body=selected, type_ignores=[]), team, 'exec'), env)
    factory = 'mnc_harness/Team_named_ROI_operator_factory_v22.py'
    selected = [node for node in fixed_tree(factory).body
                if isinstance(node, ast.ClassDef) and node.name == 'CaptureAdmissionASGI']
    if len(selected) != 1:
        raise ValueError('capture_drain_exact_new_adapter')
    exec(compile(ast.Module(body=selected, type_ignores=[]), factory, 'exec'), env)
    return env['TeamDrainASGI'], env['CaptureAdmissionASGI']


class CaptureDrainBoundary(unittest.TestCase):
    def test_slow_capture_GET_is_counted_shielded_and_exactly_classified(self):
        TeamDrainASGI, CaptureAdmissionASGI = loaded_classes()

        async def exercise():
            entered = asyncio.Event()
            finish = asyncio.Event()
            completed = asyncio.Event()
            inner_calls, delegated, checks = [], [], []
            fail_verify = [False]

            async def inner(scope, receive, send):
                inner_calls.append(scope['path'])
                entered.set()
                await finish.wait()
                await send({'type': 'http.response.start', 'status': 200, 'headers': []})
                await send({'type': 'http.response.body', 'body': b'optional-advice'})
                completed.set()

            def verify():
                checks.append('verified')
                if fail_verify[0]:
                    raise ValueError('fake_source_change')

            controller = SimpleNamespace(drain=lambda: {'query_controller_idle': True})
            original = TeamDrainASGI(inner, OWNER, verify, controller)

            class DummyOuter:
                def __init__(self):
                    self.cached = SimpleNamespace(original=original)
                    self.gate, self.tasks, self.app = original.gate, original.tasks, original.app
                    self.verify, self.reply = verify, original.reply
                    self.control, self.session_id = original.control, original.session_id

                async def __call__(self, scope, receive, send):
                    delegated.append((scope.get('method'), scope.get('path')))
                    if scope.get('path') == self.control:
                        # Exercise the actual original own-drain implementation.
                        return await original._non_query(scope, receive, send)
                    status = 423 if scope.get('method') not in ('GET', 'HEAD') else 418
                    return await original.reply(send, status, {'dummy_outer': True})

            outer = DummyOuter()
            adapter = CaptureAdmissionASGI(outer)
            self.assertIs(adapter.gate, original.gate)
            self.assertIs(adapter.tasks, original.tasks)
            self.assertIs(adapter.app, original.app)
            self.assertEqual(adapter.control, original.control)

            # A different app, gate or task registry must not create a new ownership lane.
            for field in ('gate', 'tasks', 'app'):
                bad = DummyOuter()
                setattr(bad, field, object())
                with self.assertRaises(ValueError, msg=field):
                    CaptureAdmissionASGI(bad)

            async def request(route, method='GET'):
                sent = []

                async def receive():
                    return {'type': 'http.request', 'body': b'', 'more_body': False}

                async def send(value):
                    sent.append(value)

                await adapter({'type': 'http', 'path': route, 'method': method,
                               'query_string': b'', 'client': ('127.0.0.1', 1234),
                               'headers': [(b'host', b'127.0.0.1:8905')]}, receive, send)
                self.assertTrue(sent)
                return sent[0]['status'], sent[-1].get('body', b'')

            # No invalid/extra UUID or different method reaches the shared shield.
            routes = (
                '/api/product-capture-advisory/',
                '/api/product-capture-advisory/not-a-uuid',
                '/api/product-capture-advisory/' + PHOTO.upper(),
                CAPTURE + '/', CAPTURE + '/extra',
                '/api/other', '/product-capture-advisory-binding-v1.js',
            )
            for route in routes:
                count = len(delegated)
                self.assertEqual((await request(route))[0], 418)
                self.assertEqual(delegated[-1], ('GET', route))
                self.assertEqual(len(delegated), count + 1)
                self.assertEqual(original.gate.active, 0)
                self.assertEqual(inner_calls, [])
            for route, method in ((CAPTURE, 'HEAD'), (CAPTURE, 'POST'),
                                  ('/api/product-query/begin', 'POST'),
                                  ('/api/inspections', 'POST')):
                expected = 418 if method == 'HEAD' else 423
                self.assertEqual((await request(route, method))[0], expected)
                self.assertEqual(delegated[-1], (method, route))
                self.assertEqual(original.gate.active, 0)
                self.assertEqual(inner_calls, [])

            fail_verify[0] = True
            self.assertEqual((await request(CAPTURE))[0], 503)
            self.assertEqual(original.gate.active, 0)
            self.assertEqual(inner_calls, [])
            fail_verify[0] = False

            caller = asyncio.create_task(request(CAPTURE))
            try:
                await asyncio.wait_for(entered.wait(), 2)
                self.assertEqual(inner_calls, [CAPTURE])
                self.assertEqual(original.gate.active, 1)
                self.assertEqual(len(original.tasks), 1)
                worker = next(iter(original.tasks))
                status, body = await request(adapter.control, 'POST')
                drained = json.loads(body)
                self.assertEqual(status, 200)
                self.assertTrue(drained['admission_closed'])
                self.assertEqual(drained['session_id'], OWNER)
                self.assertEqual(drained['active_requests'], 1)
                self.assertTrue(drained['query_controller_idle'])

                # Actual shield preserves the endpoint task after its caller disappears.
                caller.cancel()
                with self.assertRaises(asyncio.CancelledError):
                    await caller
                self.assertFalse(worker.done())
                self.assertFalse(completed.is_set())
                self.assertEqual(original.gate.active, 1)
                self.assertEqual((await request(CAPTURE))[0], 503)
                self.assertEqual(inner_calls, [CAPTURE])
                finish.set()
                await asyncio.wait_for(worker, 2)
                await asyncio.sleep(0)  # Let the original task-done callback remove its reference.
                self.assertTrue(completed.is_set())
                self.assertEqual(original.gate.active, 0)
                self.assertEqual(original.tasks, set())
                status, body = await request(adapter.control, 'POST')
                self.assertEqual(status, 200)
                self.assertEqual(json.loads(body)['active_requests'], 0)
                self.assertTrue(checks)
            finally:
                # Dummy control fixture only: release and join our in-memory tasks on assertion failure.
                finish.set()
                if not caller.done():
                    caller.cancel()
                await asyncio.gather(caller, return_exceptions=True)
                pending = tuple(original.tasks)
                if pending:
                    await asyncio.wait_for(asyncio.gather(*pending, return_exceptions=True), 2)

        try:
            asyncio.run(exercise())
        finally:
            # Root's outer fixed native Job also records its own source-post/cleanup.
            for name, _, _ in SOURCE_PINS:
                fixed_tree(name)


if __name__ == '__main__':
    unittest.main()
