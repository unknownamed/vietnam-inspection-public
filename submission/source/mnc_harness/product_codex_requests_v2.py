"""One active owned product call, append-only events in the ORIGINAL bundle DB.

No scheduler, expiry, heartbeat, process control, retry or background work.
The trusted installer supplies a closed scope and current native-sealed reader.
"""
from copy import deepcopy
from datetime import datetime, timezone
from threading import Event, RLock
from uuid import UUID

from .product_codex_report_v4 import binding, canonical, digest, generation_key, require


def identity(value):
    require(type(value) is str and str(UUID(value)) == value, 'operation_request_identity')
    return value


class Requests:
    def __init__(self, repo, scope, *, service_owner):
        require(type(scope)is dict and set(scope)=={'owner','profile','store_identity_sha256','source_group_sha256',
            'model','reasoning_effort','prompt_version','evidence_revision','transport_fingerprint'},'closed_operation_scope')
        identity(scope['owner'])
        require(scope['profile']in('team-amf-anmf','surface','thread')and scope['model']=='gpt-6.1-sol'
            and scope['reasoning_effort']=='medium'and type(scope['prompt_version'])is str
            and 0<len(scope['prompt_version'])<=120 and type(scope['evidence_revision'])is int
            and scope['evidence_revision']>0,'operation_scope_profile_model')
        for key in('store_identity_sha256','source_group_sha256','transport_fingerprint'):
            require(type(scope[key])is str and len(scope[key])==64 and all(c in'0123456789abcdef'for c in scope[key]),'operation_scope_digest')
        self.repo, self.scope = repo, deepcopy(scope)
        self.service_owner=identity(service_owner)
        self.namespace = digest(scope)
        with repo.lock, repo.connect() as c:
            c.execute('''CREATE TABLE IF NOT EXISTS bundle_codex_requests(
                scope TEXT NOT NULL,attempt TEXT NOT NULL,binding_key TEXT NOT NULL,
                body TEXT NOT NULL,sha TEXT NOT NULL,
                PRIMARY KEY(scope,attempt),UNIQUE(binding_key))''')
            c.execute('''CREATE TABLE IF NOT EXISTS bundle_codex_request_events(
                scope TEXT NOT NULL,attempt TEXT NOT NULL,sequence INTEGER NOT NULL,
                body TEXT NOT NULL,sha TEXT NOT NULL,PRIMARY KEY(scope,attempt,sequence))''')
            c.execute('''CREATE TABLE IF NOT EXISTS bundle_codex_active(
                singleton INTEGER PRIMARY KEY CHECK(singleton=1),scope TEXT NOT NULL,attempt TEXT NOT NULL)''')

    def _get(self, c, attempt):
        raw = c.execute('SELECT body,sha FROM bundle_codex_requests WHERE scope=? AND attempt=?',
                        (self.namespace, attempt)).fetchone()
        if raw is None:
            return None
        original = self.repo.decoded(raw)
        require(type(original)is dict and set(original)=={'schema_version','scope','claimed_service_owner','binding_key','request','prepared'}
            and type(original['schema_version'])is int and original['schema_version']==1
            and original['scope']==self.scope and original['request']['attempt']==attempt,'durable_request_exact_scope')
        identity(original['claimed_service_owner'])
        request=original['request'];require(set(request)=={'photo','key','binding','attempt'},'closed_durable_request')
        identity(request['photo']);identity(request['key']);identity(request['attempt'])
        require(binding(request['binding'])==original['prepared']['binding']
            and generation_key(original['prepared'])==original['binding_key'],'durable_prepared_input_join')
        event = c.execute('SELECT body,sha FROM bundle_codex_request_events WHERE scope=? AND attempt=? '
                          'ORDER BY sequence DESC LIMIT 1', (self.namespace, attempt)).fetchone()
        require(event is not None, 'durable_request_has_event')
        state = self.repo.decoded(event)
        require(type(state)is dict and set(state)=={'sequence','request_sha256','recorded_UTC','state','terminal','result','cancel_requested','closure'}
            and type(state['sequence'])is int and state['sequence']>=1
            and type(state['terminal'])is bool and type(state['cancel_requested'])is bool
            and state['request_sha256']==digest(original),'durable_event_request_join')
        require((state['terminal']and state['closure']in('not_started','owned_cleanup_verified'))
            or(not state['terminal']and state['closure']is None),'durable_terminal_is_real_closure')
        return {'original': original, **state}

    def get(self, attempt):
        identity(attempt)
        with self.repo.lock, self.repo.connect() as c:
            return self._get(c, attempt)

    def by_binding(self, key):
        with self.repo.lock, self.repo.connect() as c:
            row = c.execute('SELECT attempt FROM bundle_codex_requests WHERE scope=? AND binding_key=?',
                            (self.namespace, key)).fetchone()
            return self._get(c, row[0]) if row else None

    def has_binding(self, key):
        with self.repo.lock,self.repo.connect()as c:
            return c.execute('SELECT 1 FROM bundle_codex_requests WHERE binding_key=?',(key,)).fetchone()is not None

    def active(self):
        with self.repo.lock, self.repo.connect() as c:
            row = c.execute('SELECT scope,attempt FROM bundle_codex_active WHERE singleton=1').fetchone()
            if row is None:
                return None
            # Another registered owner/scope is never silently cleared or adopted.
            if row[0] != self.namespace:
                return {'foreign_registered_operation': True, 'terminal': False}
            record = self._get(c, row[1])
            require(record is not None and record['terminal'] is False, 'active_unknown_is_not_idle')
            return record

    def _event(self, c, original, state, terminal, result, cancel_requested, closure):
        attempt = original['request']['attempt']
        previous = self._get(c, attempt)
        sequence = previous['sequence'] + 1 if previous else 1
        if terminal:
            require(closure in ('not_started', 'owned_cleanup_verified'), 'terminal_requires_real_closure')
        else:
            require(closure is None, 'unknown_has_no_closure')
        value = {'sequence': sequence, 'request_sha256': digest(original),
                 'recorded_UTC': datetime.now(timezone.utc).isoformat(), 'state': state,
                 'terminal': terminal, 'result': deepcopy(result),
                 'cancel_requested': cancel_requested, 'closure': closure}
        c.execute('INSERT INTO bundle_codex_request_events VALUES(?,?,?,?,?)',
                  (self.namespace, attempt, sequence, canonical(value).decode(), digest(value)))
        return {'original': original, **value}

    def reserve(self, request, prepared):
        """One SQL transaction for idempotency, binding-once and global active."""
        attempt = identity(request['attempt'])
        key = generation_key(prepared)
        with self.repo.lock, self.repo.connect() as c:
            c.execute('BEGIN IMMEDIATE')
            existing = self._get(c, attempt)
            if existing is not None:
                require(existing['original']['request'] == request, 'same_attempt_same_original_request')
                return existing, False
            row = c.execute('SELECT scope,attempt FROM bundle_codex_requests WHERE binding_key=?',(key,)).fetchone()
            if row:
                require(row[0]==self.namespace,'binding_once_under_other_reviewed_operation')
                return self._get(c, row[1]), False
            require(c.execute('SELECT 1 FROM bundle_codex_active WHERE singleton=1').fetchone() is None,
                    'active_or_unknown_blocks_new_call')
            original = {'schema_version': 1, 'scope': deepcopy(self.scope),'claimed_service_owner':self.service_owner, 'binding_key': key,
                        'request': deepcopy(request), 'prepared': deepcopy(prepared)}
            require(len(canonical(original))<=512*1024,'bounded_durable_original_request')
            c.execute('INSERT INTO bundle_codex_requests VALUES(?,?,?,?,?)',
                      (self.namespace, attempt, key, canonical(original).decode(), digest(original)))
            # Initial event cannot call _get() until that event exists.
            initial = {'sequence': 1, 'request_sha256': digest(original),
                       'recorded_UTC': datetime.now(timezone.utc).isoformat(),
                       'state': 'reserved_unknown_no_retry', 'terminal': False,
                       'result': None, 'cancel_requested': False, 'closure': None}
            c.execute('INSERT INTO bundle_codex_request_events VALUES(?,?,?,?,?)',
                      (self.namespace, attempt, 1, canonical(initial).decode(), digest(initial)))
            c.execute('INSERT INTO bundle_codex_active VALUES(1,?,?)', (self.namespace, attempt))
            return {'original': original, **initial}, True

    def advance_in(self, c, attempt, *, state, terminal, result=None, cancel=False, closure=None):
        previous = self._get(c, identity(attempt))
        require(previous is not None, 'durable_original_request_required')
        if previous['terminal']:
            # Final event/result is immutable; delayed cancel/status cannot relabel it.
            return previous
        active = c.execute('SELECT scope,attempt FROM bundle_codex_active WHERE singleton=1').fetchone()
        require(active is not None and tuple(active) == (self.namespace, attempt), 'exact_active_request_CAS')
        updated = self._event(c, previous['original'], state, terminal, result,
                              previous['cancel_requested'] or cancel, closure)
        if terminal:
            c.execute('DELETE FROM bundle_codex_active WHERE singleton=1 AND scope=? AND attempt=?',
                      (self.namespace, attempt))
        return updated

    def advance(self, attempt, **kwargs):
        with self.repo.lock, self.repo.connect() as c:
            c.execute('BEGIN IMMEDIATE')
            return self.advance_in(c, attempt, **kwargs)

    @staticmethod
    def public(record):
        require(record is not None, 'original_request_required')
        return {'state': record['state'], 'terminal': record['terminal'],
                'cancel_requested': record['cancel_requested'],
                'report_revision': (record['result'] or {}).get('report_revision'),
                'original_attempt': record['original']['request']['attempt']}


class ProductCall:
    """No re-execution after reconnect; a new binding needs exact prior closure."""
    def __init__(self, make_agent, *, requests, admit):
        self.make_agent, self.requests, self.admit = make_agent, requests, admit
        self.lock, self.stop = RLock(), Event()
        self.current, self.draining = None, False

    def start(self, photo, key, expected, attempt):
        request = {'photo': identity(photo), 'key': identity(key),
                   'binding': binding(expected), 'attempt': identity(attempt)}
        with self.lock:
            old = self.requests.get(attempt)
            if old is not None:
                require(old['original']['request'] == request, 'same_original_request_no_replay')
                return self.requests.public(old)
            require(not self.draining, 'product_call_draining')
            require(self.current is None or self.current['terminal'] is True, 'owned_call_not_closed')
            prepared = self.admit(photo, key, expected)  # grant/source/native seal BEFORE claim
            record, created = self.requests.reserve(request, prepared)
            if not created:
                return self.requests.public(record)
            self.stop = Event()
            self.current = {'request': request, 'terminal': False, 'agent': None,
                            'promotion_committed': False}
        agent = None
        try:
            agent = self.make_agent(photo, key)
            with self.lock:
                self.current['agent'] = agent
            result = agent.generate_once(expected, stop=self.stop)
            with self.lock:
                closure = 'owned_cleanup_verified' if agent.owned_status == 'closed' else 'not_started'
                terminal = agent.owned_status in ('not_started', 'closed')
                require(terminal, 'returned_call_cleanup_unknown')
                record = self.requests.advance(attempt, state=result['state'], terminal=True,
                    result=result, closure=closure)
                self.current['terminal'] = True
                return self.requests.public(record)
        except BaseException:
            with self.lock:
                terminal = agent is None or agent.owned_status in ('not_started', 'closed')
                closure = ('owned_cleanup_verified' if agent is not None and agent.owned_status == 'closed'
                           else 'not_started') if terminal else None
                record = self.requests.advance(attempt, state='failed_preserved_no_retry',
                    terminal=terminal, closure=closure,result=getattr(agent,'owned_outcome',None)if agent is not None else None)
                self.current['terminal'] = record['terminal']
            raise

    def exact(self, photo, key, attempt):
        with self.lock:
            record = self.requests.get(identity(attempt))
            require(record is not None and all(record['original']['request'][k] == v
                for k, v in (('photo', photo), ('key', key))), 'same_original_product_request')
            return self.requests.public(record)

    def cancel(self, photo, key, attempt):
        with self.lock:
            self.exact(photo, key, attempt)
            record = self.requests.get(attempt)
            if record['terminal']:
                return self.requests.public(record)
            if record['cancel_requested']:
                if self.current and self.current['request']['attempt']==attempt and not self.current['promotion_committed']:self.stop.set()
                return self.requests.public(record)
            record = self.requests.advance(attempt, state=record['state'], terminal=False, cancel=True)
            if self.current and self.current['request']['attempt'] == attempt and not self.current['promotion_committed']:
                self.stop.set()  # Never cancel a different request or a vision model.
            return self.requests.public(record)

    def drain(self):
        with self.lock:
            self.draining = True
            active = self.requests.active()
            if active is None:
                return self.current is None or self.current['terminal'] is True
            if self.current and not self.current['terminal'] and not self.current['promotion_committed']:
                self.cancel(self.current['request']['photo'], self.current['request']['key'],
                            self.current['request']['attempt'])
            return False  # Restart/UNKNOWN is retained; no fake terminal/cleanup.
