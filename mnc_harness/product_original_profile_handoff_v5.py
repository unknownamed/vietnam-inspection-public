"""Trusted recent native-result handoff; no transport/model/original DB writes.

The owning factory supplies discovery of actual recent ORIGINAL records, fixed
readers and the reviewed profile/store callbacks. This is not the finite saved
PDF catalogue. No visitor URL/path/callable or owner selection is accepted.
"""
from html import escape
import hashlib
import json
import re
from uuid import UUID

PROFILES = ('thread', 'surface')
NATIVE = {'thread': 'thread-conditional', 'surface': 'surface-native9'}
ORIGINAL_UI = {'thread': 'http://127.0.0.1:8801/', 'surface': 'http://127.0.0.1:8901/'}
LABELS = {'ko': {'thread': '나사산 검사', 'surface': '표면 검사'},
          'vi': {'thread': 'Kiểm tra ren', 'surface': 'Kiểm tra bề mặt'}}


def require(value, code):
    if value is not True:
        raise ValueError('original_profile_handoff_' + code)


def digest(value):
    raw = json.dumps(value, sort_keys=True, separators=(',', ':'),
                     ensure_ascii=False, allow_nan=False).encode('utf-8')
    return hashlib.sha256(raw).hexdigest()


class RecentOriginalResults:
    """Factory-owned callbacks; never instantiate from HTTP or a PDF catalogue.

    read_recent_readers(profile) returns <=50 guarded navigation metadata rows.
    It does not qualify results or claim current/generation readiness.
    read_token_reader resolves one token and fully verifies ONLY its native reader.
    It must preserve owner/store/source checks and cannot call inspect/preload.
    For named Surface it discovers actual saved mappings, not a fabricated ROI.
    Every reader retains its selected record/map; only freshness is mutable.
    bind_callbacks(reader) is the factory's compose_profile_callbacks binding to
    the same host repo, operating request ledger, source and exact operation grant.
    """
    def __init__(self, *, reader_type, read_recent_readers, read_selected_reader, read_token_reader, bind_callbacks,
                 verify_sources, verify_owners, authorized=False):
        require(authorized is True and isinstance(reader_type, type)
                and all(callable(v) for v in (read_recent_readers, read_selected_reader, read_token_reader, bind_callbacks,
                    verify_sources, verify_owners)), 'trusted_factory_authority')
        self.reader_type, self.discover, self.lookup, self.bind = reader_type, read_recent_readers, read_selected_reader, bind_callbacks
        self.verify, self.owners = verify_sources, verify_owners
        self.token_lookup = read_token_reader

    def recent(self, profile, language):
        require(profile in PROFILES and language in LABELS, 'registered_navigation_profile_language')
        self.verify(); require(self.owners(profile) is True, 'current_original_owner')
        rows = self.discover(profile)
        require(type(rows) is list and len(rows) <= 50, 'bounded_actual_recent_results')
        items = []
        for row in rows:
            require(type(row) is dict and set(row) == {'fixed_reader_identity','selection_token',
                'name','metadata_sha256','current','generation_eligible','actual_result_qualified'}
                and row['current'] is None and row['generation_eligible'] is None
                and row['actual_result_qualified'] is False, 'navigation_is_not_qualification')
            fixed = row['fixed_reader_identity']; token = row['selection_token']
            require(fixed['native_profile'] == NATIVE[profile]
                and str(UUID(token)) == token
                and str(UUID(hex=digest({'profile':profile,'owner':fixed['owner'],
                    'store':fixed['store'],'registration':fixed['registration'],
                    'selection':fixed['selection']})[:32],version=5)) == token, 'source_bound_navigation_identity')
            name = row['name'][language]
            require(type(name) is str and 0 < len(name) <= 800 and all(ord(c) >= 32 for c in name)
                and re.search(r'https?://|file:|[A-Za-z]:[\\/]|[0-9a-f]{32,64}|'
                    r'[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}|<[^>]*>',name,re.I) is None,
                'human_navigation_label_no_private_fields')
            items.append({'selection_token':token,'name':name,'current':None,
                          'generation_eligible':None,'actual_result_qualified':False})
        require(len({v['selection_token'] for v in items}) == len(items), 'unique_native_selection')
        self.verify(); require(self.owners(profile) is True, 'final_navigation_original_owner')
        return {'profile':profile,'original_ui':ORIGINAL_UI[profile],'items':items,
                'actual_result_qualified':False}

    @staticmethod
    def _label(reader, language):
        callback = getattr(reader, 'public_label', None)
        require(callable(callback), 'source_bound_native_public_label')
        value = callback(language)
        require(type(value) is str and 0 < len(value.strip()) <= 800
                and all(ord(c) >= 32 for c in value)
                and re.search(r'https?://|file:|[A-Za-z]:[\\/]|[0-9a-f]{32,64}|'
                    r'[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}|<[^>]*>', value, re.I) is None,
                'human_native_label_no_private_fields')
        return value.strip()

    @staticmethod
    def _token(profile, reader):
        return str(UUID(hex=digest({'profile': profile, 'owner': reader.owner,
            'store': reader.store_id, 'registration': reader.registration,
            'selection': reader.selection})[:32], version=5))

    @staticmethod
    def _identity(reader):
        return {'native_profile': reader.profile, 'owner': reader.owner,
            'store': reader.store_id, 'registration': dict(reader.registration),
            'selection': dict(reader.selection)}

    def select(self, profile, token):
        require(profile in PROFILES and type(token) is str and str(UUID(token)) == token,
                'opaque_selection_token')
        self.verify(); require(self.owners(profile) is True, 'current_selected_original_owner')
        reader = self.token_lookup(profile, token)
        require(isinstance(reader, self.reader_type) and reader.profile == NATIVE[profile]
                and self._token(profile, reader) == token, 'same_selected_native_reader')
        snapshot = reader.read()  # Chosen original private proof and before/final CAS remain mandatory.
        return self._bind_selected(profile, token, reader, snapshot)

    def restore(self, profile, token, fixed_reader_identity):
        """Internal durable request/history lookup, NOT a visitor identity DTO.

        The source-owned operating installer reads this exact identity from its
        immutable host request row. Original lookup is by exact registered keys,
        independent of the recent-50 window; no search/POST/reclassification.
        """
        require(profile in PROFILES and type(token) is str and str(UUID(token)) == token,
                'durable_registered_profile_token')
        require(type(fixed_reader_identity) is dict and set(fixed_reader_identity) ==
                {'native_profile','owner','store','registration','selection'}, 'closed_durable_original_identity')
        self.verify(); require(self.owners(profile) is True, 'durable_current_original_owner')
        reader = self.lookup(profile, fixed_reader_identity)
        require(isinstance(reader, self.reader_type) and reader.profile == NATIVE[profile]
                and self._identity(reader) == fixed_reader_identity
                and self._token(profile, reader) == token, 'same_durable_original_reader')
        return self._bind_selected(profile, token, reader, reader.read())

    def _bind_selected(self, profile, token, reader, snapshot):
        callbacks = self.bind(reader)
        require(type(callbacks) is dict and callbacks.get('profile') == profile
                and callbacks.get('native_profile') == NATIVE[profile]
                and callbacks.get('original_database_writes') is False
                and callbacks.get('model_or_transport_authority') is False
                and getattr(callbacks.get('store'), 'reader', None) is reader,
                'same_source_bound_profile_callbacks')
        self.verify(); require(self.owners(profile) is True, 'final_original_owner')
        require(self._token(profile, reader) == token and digest(reader.read()) == digest(snapshot),
                'final_selected_native_CAS')
        # The operating host uses canonical UUID photo/key identities. Both
        # values come from this qualified reader, never a visitor path/URL.
        photo = reader.selection['photo_id']
        def current(selected_photo, selected_key):
            require(selected_photo == photo and selected_key == token, 'same_selected_photo_key')
            return {'snapshot': callbacks['store'].current(), 'notes': {}}
        # Original authored notes remain untouched in original_saved_snapshot;
        # they are not silently rewritten or treated as machine facts.
        return {**callbacks, 'read_current': current, 'repo': callbacks['store'].repo,
            'selected_photo': photo, 'selected_key': token,
            'subject_identity': callbacks['store'].subject(snapshot),
            'fixed_reader_identity': self._identity(reader)}

    def render_recent(self, profile, language):
        """Small server-renderable chooser for the common host; no inline script.

        The operating API owns same-owner guarded routes. Only an explicit GET
        selection passes a token to select(); generation remains a separate POST.
        """
        value = self.recent(profile, language)
        title = LABELS[language][profile]
        back = '원 검사 화면에서 새 사진 검사' if language == 'ko' else 'Kiểm tra ảnh mới trên giao diện gốc'
        pieces = ['<section><h2>' + escape(title) + '</h2><a href="'
                  + ORIGINAL_UI[profile] + '">' + back + '</a><ul>']
        for row in value['items']:
            href = '/product-profile-reports/' + profile + '/' + row['selection_token'] + '?lang=' + language
            pieces.append('<li><a href="' + href + '">' + escape(row['name']) + '</a></li>')
        return ''.join(pieces) + '</ul></section>'
