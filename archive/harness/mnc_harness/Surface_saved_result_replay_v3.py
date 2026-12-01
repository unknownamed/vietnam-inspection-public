"""Read-only saved Surface verification outside a live cancellation context.

The real engine, its execution _parent hook and source registration stay intact.
Only the original pure closed-result replay receives a fixed local verifier.
"""
from pathlib import Path
from types import MethodType, SimpleNamespace
import hashlib

from .dino7b_surface_location_contract_v1 import ROOT, read_pin, require
from .dino7b_surface_location_engine_v1 import SurfaceLocationEngine as OriginalEngine
from .Surface_location_engine_v2 import BASE, same_ref
from .Surface_native9_query_verifier_v1 import load_parent

SELF = 'mnc_harness/Surface_saved_result_replay_v3.py'


def install_saved_result_replay(engine, *, source_pin):
    require(type(engine).__module__ == 'mnc_harness.Surface_location_engine_v2'
            and type(engine).__name__ == 'SurfaceLocationEngine', 'Surface_exact_existing_engine2')
    require(not getattr(engine, '_saved_result_replay_v3', False), 'Surface_replay_installed_once')
    require(source_pin['path'] == SELF, 'Surface_replay_exact_registered_source')
    raw = read_pin(SELF, source_pin['sha256'])
    require(len(raw) == source_pin['bytes'], 'Surface_replay_source_bytes')
    previous = engine.verify_result

    def verify_saved(self, result, request, image_path):
        now = read_pin(SELF, source_pin['sha256'])
        require(now == raw, 'Surface_replay_source_unchanged')
        self.verify_sources()
        if same_ref(result['source_registration'], BASE):
            return previous(result, request, image_path)
        require(same_ref(result['source_registration'], self.source_pin), 'Surface_replay_exact_new_registration')
        # No temporary mutation of self._parent: concurrent execution continues to
        # require its original controller authorization, lock and ownership.
        replay = SimpleNamespace(source_pin=self.source_pin, recipe=self.recipe, verify_sources=self.verify_sources,
                                 _project=self._project, _parent=lambda: load_parent(self.sources))
        return OriginalEngine.verify_result(replay, result, request, image_path)

    engine.verify_result = MethodType(verify_saved, engine)
    engine._saved_result_replay_v3 = True
    return engine
