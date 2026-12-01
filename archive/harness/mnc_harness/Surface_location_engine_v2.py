"""Original native9 model/policy and original-base history; sampled-stop executor."""
from pathlib import Path
import json

from .dino7b_surface_location_engine_v1 import SurfaceLocationEngine as OriginalEngine
from .dino7b_surface_location_contract_v1 import ROOT, read_pin, require
from .Surface_native9_query_verifier_v1 import load_parent, PARENT, GUARD

BASE = {'path': 'qa-output/surface7b-location-product-preparation-v1/Root-source-freeze-v1.json',
        'sha256': '4962d63de22bdb539468be65432474fb2c40d809d189d67a3df8f417e0057a09', 'bytes': 11538}
BRIDGE = (GUARD, PARENT, 'mnc_harness/Surface_native9_query_verifier_v1.py', 'mnc_harness/Surface_location_engine_v2.py')
PURPOSE = 'finite_Surface_native9_functional_cancel_and_distinct_photo_v1'


def same_ref(a, b):
    return (ROOT / a['path']).resolve() == (ROOT / b['path']).resolve() and a['sha256'] == b['sha256'] and a['bytes'] == b['bytes']


class SurfaceLocationEngine(OriginalEngine):
    def __init__(self, reviews, source_freeze, *, catalog_sha256):
        super().__init__(reviews, source_freeze, catalog_sha256=catalog_sha256)
        base = json.loads(read_pin(BASE['path'], BASE['sha256']))
        require(len(read_pin(BASE['path'], BASE['sha256'])) == BASE['bytes'], 'Surface_original_base_size')
        require(self.static.get('purpose') == PURPOSE and same_ref(self.static['original_base_freeze'], BASE)
                and self.static.get('new_model_QUERY_budget') == 2 and self.static.get('new_optimizer_updates') == 0,
                'Surface_explicit_two_query_functional_authority')
        rows = self.static['source_pins']
        require(rows[:57] == base['source_pins'] and len(rows) == 61
                and {r['path'] for r in rows[57:]} == set(BRIDGE), 'Surface_original57_plus_four_bridge_only')
        require(self.static.get('allowed_historical_source_registrations') == [BASE], 'Surface_only_original_base_readonly_history')
        self.catalog_sha256 = catalog_sha256
        load_parent(self.sources)  # Pure source/namespace binding; prepare is never called.

    def _parent(self):
        return load_parent(self.sources)

    def verify_result(self, result, request, image_path):
        self.verify_sources()
        if same_ref(result['source_registration'], BASE):
            old = OriginalEngine(self.reviews, ROOT / BASE['path'], catalog_sha256=self.catalog_sha256)
            return old.verify_result(result, request, image_path)
        require(same_ref(result['source_registration'], self.source_pin), 'Surface_same_new_or_exact_original_history')
        return super().verify_result(result, request, image_path)
