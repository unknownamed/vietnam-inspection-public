"""Casting API14 fixed A512 head with the explicit sampled-stop parent/verifier only."""
from pathlib import Path
from types import ModuleType
from uuid import uuid4
import sys

from .casting_head512_image_engine_v3 import CastingHeadImageEngine as HistoryEngine
from .casting_A512_mean_query1_verifier_v2 import ClosedCastingMeanQueryVerifier, SOURCE_PINS
from .casting_head512_cal128_profile_v1 import ROOT, read, require
from .adapters.casting_head512_cal128_v1 import CastingHeadAssessmentAdapter

PARENT = 'tools/run-lab-dinov3-7b-casting-A512-mean-query1-v2.py'


class CastingHeadImageEngine(HistoryEngine):
    def __init__(self, review_store, source_freeze, *, catalog_sha256):
        super().__init__(review_store, source_freeze, catalog_sha256=catalog_sha256)
        reviewed = ClosedCastingMeanQueryVerifier(source_freeze)
        require(reviewed.static_pin == self.source_pin and reviewed.static == self.static,
                'same_registered_fixed_Casting_engine')
        require(str(Path(__file__).resolve()) in reviewed.static_sources,
                'sampled_stop_Casting_engine_registered')
        self.verifier = reviewed
        self.adapter = CastingHeadAssessmentAdapter(self.recipe, review_store, reviewed)

    def _parent(self):
        raw = read(PARENT, SOURCE_PINS[PARENT])
        module = ModuleType('_Casting_A512_sampled_stop_parent_' + uuid4().hex)
        module.__file__ = str(ROOT / PARENT)
        sys.modules[module.__name__] = module
        exec(compile(raw, module.__file__, 'exec'), module.__dict__)
        return module
