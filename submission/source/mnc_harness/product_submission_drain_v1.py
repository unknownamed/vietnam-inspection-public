"""Fixed product-session admission/drain; preserves the reviewed Surface shield semantics."""
from threading import Lock
from uuid import UUID
import asyncio
import json

QUERY_ROUTES = {
    'casting-api14': ('api', 'inspections', 'casting-image-analyze'),
    'surface-native9': ('api', 'inspections', 'surface-location-analyze'),
    'thread-conditional': ('api', 'thread', 'inspections', 'inspect'),
}


def require(value, code):
    if value is not True:
        raise ValueError('Submission_session_' + code)


class AdmissionGate:
    def __init__(self):
        self.lock = Lock()
        self.draining = False
        self.active = 0

    def admit(self):
        with self.lock:
            if self.draining:
                return False
            self.active += 1
            return True

    def leave(self):
        with self.lock:
            require(self.active > 0, 'balanced_active_request')
            self.active -= 1

    def drain(self):
        with self.lock:
            self.draining = True
            return {'admission_closed': True, 'active_requests': self.active}


class SubmissionDrainASGI:
    def __init__(self, app, session_id, *, scope, validate_sources, queries_authorized=True,
                 controller_state=None):
        require(str(UUID(session_id)) == session_id, 'canonical_session_UUID')
        require(scope in QUERY_ROUTES, 'fixed_product_scope')
        self.app = app
        self.session_id = session_id
        self.product_scope = scope
        self.control = '/_SubmissionSession/' + session_id + '/drain'
        self.gate = AdmissionGate()
        self.tasks = set()
        self.validate_sources = validate_sources
        require(type(queries_authorized) is bool, 'explicit_query_authority')
        self.queries_authorized = queries_authorized
        self.controller_state = controller_state

    async def reply(self, send, status, value):
        body = json.dumps(value, sort_keys=True).encode()
        await send({'type': 'http.response.start', 'status': status,
                    'headers': [(b'content-type', b'application/json'), (b'cache-control', b'no-store')]})
        await send({'type': 'http.response.body', 'body': body})

    async def __call__(self, scope, receive, send):
        if scope['type'] != 'http':
            return await self.app(scope, receive, send)
        self.validate_sources()
        path = scope.get('path', '')
        method = scope.get('method', '')
        if path.startswith('/_SubmissionSession/'):
            if (path != self.control or method != 'POST'
                    or scope.get('client', ('', 0))[0] not in ('127.0.0.1', '::1')):
                return await self.reply(send, 404, {'state': 'not_found'})
            self.gate.drain()
            controller = (self.controller_state() if self.controller_state is not None
                          else {'query_controller_idle': True, 'cancel_controller_state': None})
            return await self.reply(send, 200, {'session_id': self.session_id,
                                               **self.gate.drain(), **controller})
        pieces = path.split('/')
        pattern = QUERY_ROUTES[self.product_scope]
        query = (method == 'POST' and len(pieces) == len(pattern) + 2
                 and tuple(pieces[1:-2]) == pattern[:-1] and bool(pieces[-2])
                 and pieces[-1] == pattern[-1])
        # A reserved cancellation token must also settle before Job shutdown.
        # Counting/shielding begin closes the begin-versus-drain scheduling race.
        query = query or (self.controller_state is not None and method == 'POST'
                          and path == '/api/product-query/begin')
        if not query:
            return await self.app(scope, receive, send)
        if not self.queries_authorized:
            return await self.reply(send, 423, {'code': 'Submission_readonly_registration_query_budget_zero'})
        if not self.gate.admit():
            return await self.reply(send, 503, {'code': 'Submission_session_draining'})

        async def actual_request():
            try:
                return await self.app(scope, receive, send)
            finally:
                self.gate.leave()
        try:
            task = asyncio.create_task(actual_request())
        except BaseException:
            self.gate.leave()
            raise
        # Keep the real endpoint alive and counted even if its HTTP client disappears.
        self.tasks.add(task)

        def completed(done):
            self.tasks.discard(done)
            if not done.cancelled():
                done.exception()
        task.add_done_callback(completed)
        return await asyncio.shield(task)
