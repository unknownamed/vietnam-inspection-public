"""One HTTP response's original-profile read phase; never a proof cache.

The selected capability, generated row and native Rn are fixed before rendering.
The original reader performs its complete source/owner/private/native checks at
both boundaries. Final fresh source, native digest and host SQL row CAS precede
return. No phase escapes into a shared callback, global table or later request.
"""
from copy import deepcopy
import hashlib
import json
import re


def require(value, code):
    if value is not True:
        raise ValueError('profile_read_phase_' + code)


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'),
                      ensure_ascii=False, allow_nan=False).encode('utf-8')


def digest(value):
    return hashlib.sha256(canonical(value)).hexdigest()


class ProfileReadPhase:
    """Trusted API/factory-only per-response object, not a visitor DTO.

    render_fragment is the ORIGINAL checked adapter2 render_profile_fragment.
    verify is the same API qualified source closure. The callback has already
    passed select()'s durable identity and fixed original namespace checks.
    """
    def __init__(self, callbacks, *, profile, revision, language, verify, render_fragment):
        require(profile in ('thread', 'surface', 'team-followup')
                and language in ('ko', 'vi')
                and (revision is None or type(revision) is int and 1 <= revision <= 1000000)
                and callable(verify) and callable(render_fragment), 'closed_read_request')
        require(type(callbacks) is dict and callbacks.get('original_database_writes') is False
                and callbacks.get('model_or_transport_authority') is False, 'readonly_selected_capability')
        self.cb, self.store = callbacks, callbacks['store']
        self.repo, self.reader = callbacks['repo'], self.store.reader
        require(self.repo is self.store.repo and self.reader.selection == callbacks['fixed_reader_identity']['selection'],
                'same_selected_repo_reader')
        self.profile, self.revision, self.language = profile, revision, language
        self.verify, self.render_fragment = verify, render_fragment
        self.subject = callbacks['subject_identity']
        require(type(self.subject) is str and re.fullmatch('[0-9a-f]{64}', self.subject) is not None,
                'fixed_generated_subject')
        self.token = callbacks['selected_key']
        self.fixed = deepcopy(callbacks['fixed_reader_identity'])
        self.closed, self.document_called = False, False
        self.row = None
        self.native_revision = None
        self.verify()
        with self.repo.lock, self.repo.connect() as connection:
            self.selection_pin = self._selection(connection)
            if revision is not None:
                rows = self.store._rows(connection, self.subject)
                require(1 <= revision <= len(rows), 'selected_generated_Rn')
                self.row = deepcopy(rows[revision-1])
                self.native_revision = self.row['prepared']['original_saved_Rn_provenance']['native_report_revision']
                require(type(self.native_revision) is int and self.native_revision >= 0,
                        'stored_original_native_Rn')
        # Subject lookup uses the already private-qualified fixed capability;
        # the selected native revision is then checked by the ORIGINAL reader.
        self.before = self.reader.read(self.native_revision)
        require(self.store.subject(self.before) == self.subject, 'before_same_original_subject')
        if self.row is not None:
            require(self.row['subject'] == self.subject and self.row['revision'] == revision
                    and self.row['profile'] == self.before['profile']
                    and self.row['prepared']['original_saved_Rn_provenance']
                        == self.before['original_saved_Rn_provenance'], 'same_saved_original_native_Rn')

    def _selection(self, connection):
        retained = connection.execute('SELECT body,sha FROM profile_codex_selections_v1 '
            'WHERE profile=? AND token=?', (self.profile, self.token)).fetchone()
        require(retained is not None and self.repo.decoded(retained) == self.fixed,
                'same_durable_selected_identity')
        return tuple(retained)

    def saved_value(self):
        require(not self.closed and self.row is not None, 'open_saved_phase')
        fragment = self.render_fragment(self.row['prepared'], self.row['validated'], self.language)
        if self.before['current'] is not True:
            fragment = ('<p>과거 검사·보고서 차수 · 현재 판정에 사용하지 않음</p>' if self.language == 'ko' else
                        '<p>Phiên bản kiểm tra và báo cáo trước · Không dùng cho kết quả hiện tại</p>') + fragment
        return {'profile': self.row['profile'], 'report_revision': self.revision,
            'report_sha256': digest(self.row),
            'original_saved_Rn_provenance': deepcopy(self.row['prepared']['original_saved_Rn_provenance']),
            'generated_provenance': deepcopy(self.row['provenance']), 'current': self.before['current'],
            'original_snapshot': deepcopy(self.before['original_saved_snapshot']), 'html': fragment}

    def native_value(self):
        require(not self.closed, 'open_native_phase')
        if self.row is not None:
            return {**self.saved_value(), 'html': ''}
        return {'profile': self.before['profile'], 'current': self.before['current'],
            'original_snapshot': deepcopy(self.before['original_saved_snapshot']),
            'original_saved_Rn_provenance': deepcopy(self.before['original_saved_Rn_provenance']), 'html': ''}

    def native_document(self, *, static_document):
        """The factory calls this instead of nesting a second read-phase pair.

        The ORIGINAL document callback and exact native snapshot/image binding
        are unchanged. finish() must run after full composition/renderer cleanup.
        """
        require(not self.closed and not self.document_called and callable(static_document)
                and callable(getattr(self.reader, 'read_native_document', None)),
                'one_source_owned_native_document')
        self.document_called = True
        value = self.reader.read_native_document(self.language, self.native_revision)
        require(type(value) is dict and set(value) == {'html', 'native_snapshot', 'photo_png', 'image_sha256'}
                and type(value['html']) is str and type(value['photo_png']) is bytes
                and value['native_snapshot'] == self.before['original_saved_snapshot']
                and value['image_sha256'] == self.before['binding']['photo_sha256']
                and hashlib.sha256(value['photo_png']).hexdigest() == value['image_sha256'],
                'same_native_photo_map_Rn_document')
        document = static_document(value['html'])
        require(type(document) is bytes and len(document) > 0, 'selfcontained_native_document')
        return {'document': document, 'snapshot_sha256': digest(self.before),
            'original_saved_Rn_provenance': deepcopy(self.before['original_saved_Rn_provenance'])}

    def finish(self):
        """No reuse after success OR failure; never retries native work."""
        require(not self.closed, 'phase_already_closed')
        self.closed = True
        self.verify()  # Fresh full source FD/path/SHA check, never a cached flag.
        require(self.cb['store'] is self.store and self.store.reader is self.reader
                and self.cb['fixed_reader_identity'] == self.fixed, 'final_same_callback_capability')
        final = self.reader.read(self.native_revision)  # ORIGINAL source/owner/private seal and final native CAS.
        require(self.store.subject(final) == self.subject and digest(final) == digest(self.before),
                'final_original_native_CAS')
        with self.repo.lock, self.repo.connect() as connection:
            require(self._selection(connection) == self.selection_pin, 'final_selection_row_CAS')
            if self.row is not None:
                rows = self.store._rows(connection, self.subject)
                require(len(rows) >= self.revision and digest(rows[self.revision-1]) == digest(self.row),
                        'final_generated_row_CAS')
