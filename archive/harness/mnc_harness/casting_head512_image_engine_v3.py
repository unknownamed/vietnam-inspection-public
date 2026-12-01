"""Current A512 execution with an exact read-only API12 history registration."""
from pathlib import Path

from .casting_head512_image_engine_v2 import CastingHeadImageEngine as OriginalEngine
from .casting_A512_mean_query1_verifier_v1 import ROOT, pin
from .casting_head512_cal128_profile_v1 import require

HISTORICAL_PATH = 'qa-output/casting-A512-product-preparation-v1/source-freeze-API12-Root-final-v1.json'
HISTORICAL_SHA = 'c1fca304c66829239768b9c93d47e3a41d284ddc47f728ebdb7810ccdaa9d849'


class CastingHeadImageEngine(OriginalEngine):
    def __init__(self, review_store, source_freeze, *, catalog_sha256):
        super().__init__(review_store, source_freeze, catalog_sha256=catalog_sha256)
        self._history = {}
        self._catalog_sha256 = catalog_sha256
        require(str(Path(__file__).resolve()) in self.verifier.static_sources,
                'historical_engine_source_registration')
        refs = self.static.get('allowed_historical_source_registrations', [])
        require(type(refs) is list and len(refs) <= 1, 'one_explicit_API12_history_registration')
        for ref in refs:
            require(type(ref) is dict and set(ref) == {'path', 'sha256', 'bytes'},
                    'historical_registration_exact_pin')
            path = (ROOT / ref['path']).resolve()
            require(path == (ROOT / HISTORICAL_PATH).resolve() and ref['sha256'] == HISTORICAL_SHA,
                    'only_original_API12_history_registration')
            current_pin = self.verifier.static_sources.get(str(path))
            require(current_pin is not None and current_pin['sha256'] == ref['sha256']
                    and current_pin['bytes'] == ref['bytes'] and pin(path)['sha256'] == ref['sha256'],
                    'historical_registration_frozen_as_source')
            self._history[ref['sha256']] = (dict(ref), None)

    def verify_result(self, result, request, image_path):
        self.verify_sources()
        origin = result['source_registration']
        if origin == self.source_pin:
            return super().verify_result(result, request, image_path)
        require(type(origin) is dict and set(origin) == {'path', 'sha256'},
                'historical_result_registration_shape')
        ref, engine = self._history.get(origin['sha256'], (None, None))
        require(ref is not None and Path(origin['path']).resolve() == (ROOT / ref['path']).resolve()
                and pin(origin['path']) == origin, 'historical_registration_not_authorized')
        if engine is None:
            engine = OriginalEngine(self.review, origin['path'], catalog_sha256=self._catalog_sha256)
            require(engine.recipe.binding == self.recipe.binding, 'historical_recipe_binding_changed')
            self._history[ref['sha256']] = (ref, engine)
        # Original verifier checks retained result bytes, original request/photo,
        # confirmation history, fixed recipe and closed owned parent receipt.
        verified = engine.verify_result(result, request, image_path)
        self.verify_sources()
        return verified
