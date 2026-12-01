"""API/CAS tests with explicit synthetic pixels and fake engine; no ML/SSH."""
import io
import json
from pathlib import Path

from fastapi.testclient import TestClient
from PIL import Image
import pytest

from mnc_harness import thread_type_api_v1 as api


class FixtureEngine:
    test_fixture = True

    def __init__(self):
        self.calls = 0
        self.during_query = None

    def verify_sources(self):
        pass

    def inspect(self, snapshot, crop, binding):
        self.calls += 1
        if self.during_query:
            self.during_query()
        return {'role': api.ROLE, 'request_sha256': api.core.sha(api.core.canonical(snapshot)),
                'crop_binding_sha256': binding['binding_sha256'], 'owned_query_verified': True,
                'checkpoint_sha256': api.core.HEAD_SHA, 'head_state_sha256': api.core.STATE_SHA,
                'source_type_id': 1, 'type_code': api.core.TYPES[1], 'feature_sha256': 'a'*64,
                'owned_receipt': {'path': 'explicit-test-fixture-only', 'sha256': 'b'*64, 'bytes': 1},
                'evidence': {'fixture_only': True}, 'probability': None, 'confidence': None,
                'normal': None, 'automatic_localization': None, 'end_to_end_type_performance': None}

    def verify_result(self, result, snapshot, binding):
        api.validate_result(result, snapshot, binding)


def frozen(tmp_path):
    value = {'review_state': 'Root_reviewed_frozen', 'test_fixture': True,
             'source_pins': [{'path': n, 'sha256': api.core.sha((api.ROOT/n).read_bytes()),
                              'bytes': (api.ROOT/n).stat().st_size} for n in sorted(api.REQUIRED)]}
    path = tmp_path/'test-freeze.json'
    path.write_text(json.dumps(value), encoding='utf8')
    return path


def png(size=(2448, 2048)):
    out = io.BytesIO()
    Image.new('RGB', size, (37, 81, 129)).save(out, format='PNG')
    return out.getvalue()


def setup(tmp_path):
    engine = FixtureEngine()
    app = api.create_app(tmp_path/'data', engine=engine, source_freeze=frozen(tmp_path),
                         allow_test_fixtures=True)
    return app, engine, TestClient(app)


def photo(client):
    response = client.post('/api/thread/inspections', content=png(), headers={'Content-Type':'image/png'})
    assert response.status_code == 200
    state = response.json()
    return state, '/api/thread/inspections/'+state['inspection_id']


def confirmed(client, state, base):
    state = client.put(base+'/roi', json={'expected_revision': state['revision'],
                                         'roi_xyxy':[100, 120, 420, 380]}).json()
    return client.post(base+'/confirm', json={'expected_revision':state['revision'], 'actor':'fixture-reviewer'}).json()


def test_confirmation_gate_reuse_invalidation_and_old_report(tmp_path):
    app, engine, client = setup(tmp_path)
    with client:
        state, base = photo(client)
        assert client.post(base+'/inspect', json={'expected_revision':1}).status_code == 409
        assert engine.calls == 0
        state = confirmed(client, state, base)
        value = client.post(base+'/inspect', json={'expected_revision':state['revision']})
        assert value.status_code == 200 and engine.calls == 1
        record = value.json()['record']
        assert 'raw_logits' not in json.dumps(record) and 'explicit-test-fixture-only' not in json.dumps(record)
        assert client.post(base+'/inspect', json={'expected_revision':state['revision']}).json()['state'] == 'reused_exact_binding'
        assert engine.calls == 1
        changed = client.put(base+'/roi', json={'expected_revision':state['revision'], 'roi_xyxy':[200, 120, 520, 380]}).json()
        assert changed['confirmation'] is None and changed['current_result_id'] is None
        assert client.post(base+'/inspect', json={'expected_revision':changed['revision']}).status_code == 409
        for lang in ('ko', 'vi'):
            report = client.get(base+'/results/'+record['result_id']+'/report?lang='+lang)
            assert report.status_code == 200 and record['labels'][lang] in report.text
        assert app.state.thread_type_journal.image_path(state['inspection_id']).name == 'original.png'


def test_inflight_edit_retains_history_without_current_use(tmp_path):
    app, engine, client = setup(tmp_path)
    with client:
        state, base = photo(client)
        state = confirmed(client, state, base)
        engine.during_query = lambda: app.state.thread_type_journal.edit(state['inspection_id'], state['revision'], [1,2,100,200])
        response = client.post(base+'/inspect', json={'expected_revision':state['revision']})
        assert response.status_code == 409 and engine.calls == 1
        assert client.get(base).json()['current_result_id'] is None
        history = client.get(base+'/results').json()
        assert len(history) == 1
        assert client.get(base+'/results/'+history[0]['result_id']+'/report').status_code == 200


def test_new_photo_has_no_old_roi_or_result_and_rejects_bad_inputs(tmp_path):
    _, engine, client = setup(tmp_path)
    with client:
        state, base = photo(client)
        confirmed(client, state, base)
        second, _ = photo(client)
        assert second['inspection_id'] != state['inspection_id']
        assert second['roi_xyxy'] is second['confirmation'] is second['current_result_id'] is None
        assert client.post('/api/thread/inspections', content=png((512,512))).status_code == 422
        assert client.put(base+'/roi', json={'expected_revision':1, 'roi_xyxy':[True,0,100,100]}).status_code == 422
        assert client.put(base+'/roi', json={'expected_revision':1, 'roi_xyxy':[0,0,100,100]}).status_code == 409
        assert engine.calls == 0


def test_default_registration_rejects_fake_and_sources_before_store(tmp_path):
    path = frozen(tmp_path)
    with pytest.raises(ValueError, match='explicit_fixture_only'):
        api.create_app(tmp_path/'not-created', engine=FixtureEngine(), source_freeze=path)
    assert not (tmp_path/'not-created').exists()
    value = json.loads(path.read_text())
    value['source_pins'][0]['sha256'] = '0'*64
    path.write_text(json.dumps(value))
    with pytest.raises(ValueError):
        api.create_app(tmp_path/'not-created', engine=FixtureEngine(), source_freeze=path,
                       allow_test_fixtures=True)
    assert not (tmp_path/'not-created').exists()
