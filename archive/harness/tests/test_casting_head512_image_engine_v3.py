"""Historical dispatch regressions; mocked original verifier, no model/query."""
from copy import deepcopy
from pathlib import Path
from types import SimpleNamespace

import pytest

from mnc_harness import casting_head512_image_engine_v3 as v3
from mnc_harness.manual_roi import ROIError


@pytest.fixture
def engine_fixture(monkeypatch):
    old_path = str((v3.ROOT / v3.HISTORICAL_PATH).resolve())
    current_path = str((v3.ROOT / 'qa-output/explicit-fake-current-freeze.json').resolve())
    old = {'path': old_path, 'sha256': v3.HISTORICAL_SHA}
    current = {'path': current_path, 'sha256': 'a'*64}
    ref = {**old, 'bytes': 123}
    calls = []
    registration = [ref]

    def fake_init(self, review, source_freeze, *, catalog_sha256):
        calls.append(('construct', str(source_freeze)))
        self.review = review
        self.source_pin = old if str(source_freeze) == old_path else current
        self.static = {'allowed_historical_source_registrations': deepcopy(registration)}
        self.verifier = SimpleNamespace(static_sources={old_path: deepcopy(ref),
            str(Path(v3.__file__).resolve()): {'path': v3.__file__, 'bytes': 1, 'sha256': 'b'*64}})
        self.recipe = SimpleNamespace(binding={'model': 'fixed-A512', 'catalog': catalog_sha256})

    def original_verify(self, result, request, image):
        calls.append(('verify', self.source_pin['sha256'], request, image))
        assert result['source_registration'] == self.source_pin
        if not result['original_closed_receipt_valid']:
            raise ROIError('explicit_original_parent_receipt_rejected')
        return deepcopy(result)

    monkeypatch.setattr(v3.OriginalEngine, '__init__', fake_init)
    monkeypatch.setattr(v3.OriginalEngine, 'verify_sources', lambda self: calls.append(('sources', self.source_pin['sha256'])))
    monkeypatch.setattr(v3.OriginalEngine, 'verify_result', original_verify)
    monkeypatch.setattr(v3.OriginalEngine, 'assess', lambda self, *args: self.source_pin)
    monkeypatch.setattr(v3, 'pin', lambda path: deepcopy(old if str(Path(path).resolve()) == old_path else current))
    engine = v3.CastingHeadImageEngine(object(), current_path, catalog_sha256='catalog')
    return engine, old, current, calls, registration, current_path


def test_exact_historical_read_only_dispatch_and_current_query_unchanged(engine_fixture):
    engine, old, current, calls, _refs, _path = engine_fixture
    request = {'original': 'request'}
    result = {'source_registration': old, 'original_closed_receipt_valid': True}
    assert engine.verify_result(result, request, 'original-photo.png') == result
    assert ('verify', old['sha256'], request, 'original-photo.png') in calls
    assert engine.source_pin == current and engine.assess({}, 'current-photo.png') == current
    assert engine.verify_result({'source_registration': current, 'original_closed_receipt_valid': True}, request,
                                'current-photo.png')['source_registration'] == current
    assert len([c for c in calls if c[0] == 'construct']) == 2
    engine.verify_result(result, request, 'original-photo.png')
    assert len([c for c in calls if c[0] == 'construct']) == 2  # Read-only verifier reused.


def test_unknown_origin_path_tamper_and_original_proof_failure_fail_closed(engine_fixture):
    engine, old, _current, _calls, _refs, _path = engine_fixture
    for origin in ({**old, 'sha256': 'c'*64}, {**old, 'path': 'wrong-freeze.json'},
                   {**old, 'bytes': 123}):
        with pytest.raises(ValueError):
            engine.verify_result({'source_registration': origin, 'original_closed_receipt_valid': True}, {}, 'photo.png')
    with pytest.raises(ROIError, match='original_parent_receipt_rejected'):
        engine.verify_result({'source_registration': old, 'original_closed_receipt_valid': False}, {}, 'photo.png')


def test_arbitrary_history_registration_cannot_be_admitted(engine_fixture):
    _engine, _old, _current, _calls, refs, current_path = engine_fixture
    refs[0]['sha256'] = 'c'*64
    with pytest.raises(ValueError, match='only_original_API12_history_registration'):
        v3.CastingHeadImageEngine(object(), current_path, catalog_sha256='catalog')
