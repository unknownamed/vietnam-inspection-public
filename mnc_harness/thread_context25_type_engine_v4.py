"""Fixed TERM-sampled Thread parent/verifier bridge; model, scoring and history stay original."""
from pathlib import Path
from threading import Lock
from types import ModuleType
from uuid import uuid4
import os
import sys

from .thread_context25_type_engine_v2 import ThreadContext25TypeEngine as HistoryEngine
from .thread_context25_type_query_verifier_v3 import (
    ClosedThreadQueryVerifier, ROOT, SOURCE_PINS, pin, read, require,
)
from . import thread_context25_type_v1 as core

PARENT = 'tools/run-lab-thread-context25-type-query1-v3.py'


class ThreadContext25TypeEngine(HistoryEngine):
    def __init__(self, *, data_dir, source_freeze):
        # Keep the original engine state and exact fixed CPU head lazy-load path;
        # only this explicit closed-query verifier and parent are new.
        self.data_dir = Path(data_dir).resolve()
        require(self.data_dir.is_relative_to(ROOT / 'runtime')
                or self.data_dir.is_relative_to(ROOT / 'qa-output'), 'private_server_data_root')
        self.verifier = ClosedThreadQueryVerifier(source_freeze)
        self.static = self.verifier.static
        self.source_pin = self.verifier.static_pin
        self.last = None
        self._torch = None
        self._state = None
        self._dll = None
        names = {str((ROOT / r['path']).resolve()) for r in self.static['source_pins']}
        required = [Path(__file__), ROOT / 'mnc_harness/thread_context25_type_query_verifier_v3.py',
                    ROOT / 'mnc_harness/thread_context25_type_engine_v1.py',
                    ROOT / 'mnc_harness/thread_context25_type_engine_v2.py',
                    ROOT / core.PROFILE, ROOT / 'mnc_harness/thread_context25_type_v1.py']
        require(all(str(p.resolve()) in names for p in required), 'engine_and_core_registered')
        self.verify_sources()
        refs = self.static.get('allowed_historical_source_registrations', [])
        require(type(refs) is list, 'explicit_history_registration_allowlist')
        self._history = {}
        for ref in refs:
            require(set(ref) == {'path', 'sha256', 'bytes'}
                    and all(pin(ref['path'])[k] == ref[k] for k in ('sha256', 'bytes')),
                    'exact_history_source_registration')
            actual = str((ROOT / ref['path']).resolve())
            require(actual in self.verifier.static_sources
                    and self.verifier.static_sources[actual]['sha256'] == ref['sha256'],
                    'history_registration_frozen_as_source')
            require(ref['sha256'] not in self._history, 'unique_history_registration')
            self._history[ref['sha256']] = (dict(ref), None)

    def _parent(self):
        raw = read(PARENT, SOURCE_PINS[PARENT])
        module = ModuleType('_Thread_QUERY1_TERM_sampled_' + uuid4().hex)
        module.__file__ = str(ROOT / PARENT)
        sys.modules[module.__name__] = module
        exec(compile(raw, module.__file__, 'exec'), module.__dict__)
        return module
