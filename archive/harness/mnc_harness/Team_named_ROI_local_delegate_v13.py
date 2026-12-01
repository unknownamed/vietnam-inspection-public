"""Reuse only source pins freshly read in this SAME verify invocation.

The inherited original/native/owner/STOP/query contracts are unchanged. There
is no request cache, TTL, saved timestamp or deferred final verification.
"""
from pathlib import Path

from .Team_named_ROI_local_delegate_v12 import (
    Authority as OriginalAuthority, Delegate, NAMES, PORT, TEAM,
)
from .team_amf_anmf_contract_v4 import ROOT, read, require


def _same_phase_pin(row):
    # Lexical comparison only: the original read already checked the real file,
    # FD/path stability, ancestors and SHA. Do not repeat that filesystem walk.
    require(type(row) is dict and set(row) == {'path', 'sha256', 'bytes'}
            and type(row['path']) is str and type(row['sha256']) is str
            and type(row['bytes']) is int and row['bytes'] > 0,
            'same_phase_closed_source_pin')
    p = Path(row['path'])
    p = p if p.is_absolute() else ROOT / p
    require('..' not in p.parts, 'same_phase_plain_registered_path')
    return str(p), row['sha256'], row['bytes']


class Authority(OriginalAuthority):
    def verify(self):
        require(read(self.ref) == self.raw
                and read(self.data['Team_ready']) == self.ready_raw
                and read(self.worker_ready_ref) == self.worker_ready_raw,
                'immutable_local_authority')
        # Unchanged CachedAuthority.verify freshly verifies its own metadata,
        # original registration/policy, every original source, and bridge rows.
        # Any exception stops here; a prior invocation is never evidence.
        self.cached.verify()
        known = {}
        for row in (*self.cached.original.data['source_pins'], *self.cached.rows):
            value = _same_phase_pin(row)
            require(value[0] not in known or known[value[0]] == value,
                    'same_phase_cached_pin_conflict')
            known[value[0]] = value
        live = {}
        for row in self.rows:
            value = _same_phase_pin(row)
            require(value[0] not in live, 'same_phase_unique_live_sources')
            live[value[0]] = value
        require(all(live.get(name) == value for name, value in known.items()),
                'same_phase_cached_sources_in_live_union')
        for row in self.rows:
            if _same_phase_pin(row)[0] not in known:
                read(row)
