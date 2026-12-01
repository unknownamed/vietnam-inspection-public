"""v2 display/registration regressions; explicit v1 fake, no real query."""
import ast
import json

from fastapi.testclient import TestClient
import pytest

from mnc_harness import thread_type_api_v2 as api
from test_thread_type_api_v1 import FixtureEngine, png


def frozen(tmp_path):
    value = {'review_state': 'Root_reviewed_frozen', 'test_fixture': True,
             'source_pins': [{'path': n, 'sha256': api.core.sha((api.ROOT/n).read_bytes()),
                              'bytes': (api.ROOT/n).stat().st_size} for n in sorted(api.REQUIRED)]}
    path = tmp_path/'v2-fixture-freeze.json'
    path.write_text(json.dumps(value), encoding='utf8')
    return path


def test_v2_brand_roi_and_localized_evidence_preserve_conditional_API(tmp_path):
    engine = FixtureEngine()
    app = api.create_app(tmp_path/'data', engine=engine, source_freeze=frozen(tmp_path),
                         allow_test_fixtures=True)
    with TestClient(app) as client:
        page = client.get('/').text
        assert '/thread-type-v2.js' in page and '/thread-type-v2.css' in page
        assert '/thread-type-v1.js' not in page
        css = client.get('/thread-type-v2.css').text
        assert '#E35929' in css and '#231F20' in css
        assert '#inspect{background:#B94014;color:#fff' in css
        assert 'stroke:#1D4ED8' in css and 'stroke-dasharray:10 7' in css
        assert engine.calls == 0
        state = client.post('/api/thread/inspections', content=png()).json()
        base = '/api/thread/inspections/'+state['inspection_id']
        assert client.post(base+'/inspect', json={'expected_revision':1}).status_code == 409
        state = client.put(base+'/roi', json={'expected_revision':1,'roi_xyxy':[100,120,420,380]}).json()
        state = client.post(base+'/confirm', json={'expected_revision':state['revision'],'actor':'fixture'}).json()
        record = client.post(base+'/inspect', json={'expected_revision':state['revision']}).json()['record']
        assert engine.calls == 1
        assert client.post(base+'/inspect', json={'expected_revision':state['revision']}).json()['state'] == 'reused_exact_binding'
        assert engine.calls == 1
        for lang in ('ko', 'vi'):
            report = client.get(base+'/results/'+record['result_id']+'/report?lang='+lang).text
            assert 'stroke:#1D4ED8;stroke-width:6;stroke-dasharray:24 16' in report
            for raw, label in api.EVIDENCE_LABELS[lang].items():
                assert '<dt>'+label+'</dt>' in report and '<dt>'+raw+'</dt>' not in report
            assert record['labels'][lang] in report
        assert client.get('/api/thread/inspections/'+state['inspection_id']).json()['current_result_id'] == record['result_id']


def test_v2_asset_registration_failure_precedes_store(tmp_path):
    path = frozen(tmp_path)
    value = json.loads(path.read_text())
    next(ref for ref in value['source_pins'] if ref['path'].endswith('thread-type-v2.css'))['sha256'] = '0'*64
    path.write_text(json.dumps(value))
    with pytest.raises(ValueError):
        api.create_app(tmp_path/'not-created', engine=FixtureEngine(), source_freeze=path,
                       allow_test_fixtures=True)
    assert not (tmp_path/'not-created').exists()


def test_v2_contract_and_source_verifier_function_AST_preserved():
    def functions(name):
        tree = ast.parse((api.ROOT/'mnc_harness'/name).read_bytes())
        return {n.name:ast.dump(n, include_attributes=False) for n in tree.body
                if isinstance(n, (ast.FunctionDef, ast.ClassDef))}
    old, new = functions('thread_type_api_v1.py'), functions('thread_type_api_v2.py')
    for name in ('CAS', 'Edit', 'Confirm', 'source_verifier', 'validate_result', 'public_record'):
        assert old[name] == new[name]
