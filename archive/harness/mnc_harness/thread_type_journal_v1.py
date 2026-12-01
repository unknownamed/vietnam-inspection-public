"""Small revision journal for the separate Thread conditional-type development app."""
from pathlib import Path
from contextlib import contextmanager
from threading import RLock
from uuid import UUID, uuid4
import json
import sqlite3

from . import thread_context25_type_v1 as core


class Conflict(ValueError):
    pass


class ThreadTypeJournal:
    def __init__(self, directory):
        self.root = Path(directory).resolve()
        self.root.mkdir(parents=True, exist_ok=True)
        self.lock = RLock()
        with self.connection() as c:
            c.execute('CREATE TABLE IF NOT EXISTS thread_photos(id TEXT PRIMARY KEY, document TEXT NOT NULL)')
            c.execute('CREATE TABLE IF NOT EXISTS thread_results(id TEXT PRIMARY KEY, photo TEXT NOT NULL, request_sha TEXT UNIQUE NOT NULL, document TEXT NOT NULL)')

    @contextmanager
    def connection(self):
        connection = sqlite3.connect(self.root/'thread-type-v1.sqlite3', timeout=15)
        try:
            with connection:
                yield connection
        finally:
            connection.close()

    def _load(self, c, identity):
        self.image_path(identity)
        row = c.execute('SELECT document FROM thread_photos WHERE id=?', (identity,)).fetchone()
        if row is None:
            raise KeyError('photo_not_found')
        return json.loads(row[0])

    def _save(self, c, state):
        c.execute('UPDATE thread_photos SET document=? WHERE id=?',
                  (core.canonical(state).decode(), state['inspection_id']))

    def create(self, raw, *, size, RGB_sha256, media_type):
        identity = str(uuid4())
        path = self.image_path(identity)
        path.parent.mkdir(exist_ok=False)
        with path.open('xb') as stream:
            stream.write(raw)
        state = {'inspection_id': identity, 'revision': 1, 'roi_revision': 0,
                 'image_sha256': core.sha(raw), 'decoded_RGB_sha256': RGB_sha256,
                 'image_size': list(size), 'media_type': media_type, 'roi_id': str(uuid4()),
                 'roi_xyxy': None, 'confirmation': None, 'current_result_id': None}
        with self.lock, self.connection() as c:
            c.execute('INSERT INTO thread_photos VALUES(?,?)', (identity, core.canonical(state).decode()))
        return state

    def state(self, identity):
        with self.lock, self.connection() as c:
            return self._load(c, identity)

    def image(self, identity):
        state = self.state(identity)
        raw = self.image_path(state['inspection_id']).read_bytes()
        core.require(core.sha(raw) == state['image_sha256'], 'journal_image_changed')
        return raw, state['media_type']

    def image_path(self, identity):
        core.require(type(identity) is str and str(UUID(identity)) == identity, 'canonical_photo_UUID')
        path = self.root/identity/'original.png'
        core.require(not path.is_symlink() and not path.parent.is_symlink(), 'original_no_links')
        return path

    @staticmethod
    def cas(state, revision):
        if type(revision) is not int or revision != state['revision']:
            raise Conflict('revision_changed_reload_required')

    def edit(self, identity, revision, roi):
        with self.lock, self.connection() as c:
            c.execute('BEGIN IMMEDIATE')
            state = self._load(c, identity)
            self.cas(state, revision)
            core.context_box(state['image_size'], roi)
            state.update(revision=state['revision']+1, roi_revision=state['roi_revision']+1,
                         roi_xyxy=list(roi), confirmation=None, current_result_id=None)
            self._save(c, state)
        return state

    def confirm(self, identity, revision, actor):
        with self.lock, self.connection() as c:
            c.execute('BEGIN IMMEDIATE')
            state = self._load(c, identity)
            self.cas(state, revision)
            core.require(state['roi_xyxy'] is not None and bool(actor.strip()), 'explicit_ROI_confirmation')
            if state['confirmation'] is not None:
                return state
            state['revision'] += 1
            snapshot = {k:state[k] for k in ('inspection_id', 'image_sha256',
                        'decoded_RGB_sha256', 'image_size', 'roi_id', 'roi_revision', 'roi_xyxy')}
            snapshot.update(inspection_revision=state['revision'], confirmed_by=actor.strip(),
                            suspected_defect_roi_confirmed=True)
            snapshot['confirmation_sha256'] = core.sha(core.canonical(snapshot))
            state.update(confirmation=snapshot, current_result_id=None)
            self._save(c, state)
        return state

    def confirmed(self, identity, revision):
        with self.lock, self.connection() as c:
            state = self._load(c, identity)
            self.cas(state, revision)
            if state['confirmation'] is None:
                raise Conflict('explicit_ROI_confirmation_required')
            snapshot = state['confirmation']
            key = core.sha(core.canonical(snapshot))
            row = c.execute('SELECT document FROM thread_results WHERE request_sha=?', (key,)).fetchone()
            return snapshot, None if row is None else json.loads(row[0])

    def retain(self, identity, snapshot, binding, result):
        """A query finishing after an edit remains history, never the current result."""
        with self.lock, self.connection() as c:
            c.execute('BEGIN IMMEDIATE')
            state = self._load(c, identity)
            current = state['confirmation'] == snapshot
            record = {'result_id': uuid4().hex, 'snapshot': snapshot, 'crop_binding': binding,
                      'result': result, 'current_at_completion': current}
            c.execute('INSERT INTO thread_results VALUES(?,?,?,?)',
                      (record['result_id'], identity, core.sha(core.canonical(snapshot)),
                       core.canonical(record).decode()))
            if current:
                state['current_result_id'] = record['result_id']
                self._save(c, state)
        return record, current

    def record(self, identity, result_id):
        with self.lock, self.connection() as c:
            self._load(c, identity)
            row = c.execute('SELECT document FROM thread_results WHERE id=? AND photo=?',
                            (result_id, identity)).fetchone()
            if row is None:
                raise KeyError('result_not_found')
            return json.loads(row[0])

    def history(self, identity):
        with self.lock, self.connection() as c:
            self._load(c, identity)
            return [json.loads(row[0]) for row in c.execute(
                'SELECT document FROM thread_results WHERE photo=? ORDER BY rowid DESC', (identity,))]
