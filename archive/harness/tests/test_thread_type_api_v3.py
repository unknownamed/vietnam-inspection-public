"""Read-only history restoration; synthetic stored fixtures, query budget zero."""
import ast
import json

from fastapi.testclient import TestClient

from mnc_harness import thread_type_api_v3 as api
from test_thread_type_api_v1 import png


class ReadOnlyEngine:
    test_fixture = True

    def __init__(self):
        self.verifications = 0

    def verify_sources(self):
        pass

    def inspect(self, *_args):
        raise AssertionError('history restoration must never query')

    def verify_result(self, result, snapshot, binding):
        api.validate_result(result, snapshot, binding)
        self.verifications += 1


def frozen(tmp_path):
    path = tmp_path/'v3-read-only-fixture-freeze.json'
    path.write_text(json.dumps({'review_state':'Root_reviewed_frozen', 'test_fixture':True,
        'source_pins':[{'path':n, 'sha256':api.core.sha((api.ROOT/n).read_bytes()),
                        'bytes':(api.ROOT/n).stat().st_size} for n in sorted(api.REQUIRED)]}), encoding='utf8')
    return path


def seed(journal):
    raw = png()
    from PIL import Image
    import io
    with Image.open(io.BytesIO(raw)) as image:
        rgb_sha = api.core.sha(image.tobytes())
    value = journal.create(raw, size=[2448,2048], RGB_sha256=rgb_sha, media_type='image/png')
    value = journal.edit(value['inspection_id'], value['revision'], [100,120,420,380])
    value = journal.confirm(value['inspection_id'], value['revision'], 'synthetic-reviewer')
    snapshot = value['confirmation']
    _, binding = api.core.prepare_confirmed_crop(raw, snapshot)
    result = {'role':api.ROLE, 'request_sha256':api.core.sha(api.core.canonical(snapshot)),
        'crop_binding_sha256':binding['binding_sha256'], 'owned_query_verified':True,
        'checkpoint_sha256':api.core.HEAD_SHA, 'head_state_sha256':api.core.STATE_SHA,
        'source_type_id':1, 'type_code':api.core.TYPES[1], 'feature_sha256':'a'*64,
        'owned_receipt':{'path':'synthetic-stored-fixture-only','sha256':'b'*64,'bytes':1},
        'evidence':{'synthetic_only':True}, 'probability':None,'confidence':None,'normal':None,
        'automatic_localization':None,'end_to_end_type_performance':None}
    record, current = journal.retain(value['inspection_id'], snapshot, binding, result)
    assert current
    return journal.state(value['inspection_id']), record


def setup(tmp_path):
    engine = ReadOnlyEngine()
    app = api.create_app(tmp_path/'data', engine=engine, source_freeze=frozen(tmp_path), allow_test_fixtures=True)
    return app, engine, TestClient(app)


def test_restart_restores_photo_confirmed_revision_and_verified_current_without_query(tmp_path):
    app, _, _ = setup(tmp_path)
    state, record = seed(app.state.thread_type_journal)
    engine = ReadOnlyEngine()
    restarted = api.create_app(tmp_path/'data', engine=engine, source_freeze=frozen(tmp_path), allow_test_fixtures=True)
    base = '/api/thread/inspections/'+state['inspection_id']
    with TestClient(restarted) as client:
        recent = client.get('/api/thread/inspections').json()
        assert recent['order'] == 'newest_registered_first' and recent['limit'] == 50
        assert recent['inspections'][0]['inspection_id'] == state['inspection_id']
        restored = client.get(base+'/resume').json()
        assert restored['inspection'] == state
        assert restored['current_record']['result_id'] == record['result_id']
        assert client.get(base+'/photo').content == png()
        assert engine.verifications == 1
        script = client.get('/thread-type-v3.js').text
        assert "safe(loadRecent)()" in script and 'value.current_record' in script
        assert "current&&row.result_id===current.result_id" in script
        for lang in ('ko','vi'):
            report = client.get(base+'/results/'+record['result_id']+'/report?lang='+lang)
            assert report.status_code == 200 and api.core.LABELS[lang][1] in report.text


def test_changed_roi_restores_unconfirmed_without_current_and_keeps_previous_report(tmp_path):
    app, engine, client = setup(tmp_path)
    state, record = seed(app.state.thread_type_journal)
    changed = app.state.thread_type_journal.edit(state['inspection_id'],state['revision'],[200,120,520,380])
    base = '/api/thread/inspections/'+state['inspection_id']
    with client:
        restored = client.get(base+'/resume').json()
        assert restored['inspection'] == changed and restored['current_record'] is None
        assert engine.verifications == 0
        assert client.get(base+'/results').json()[0]['result_id'] == record['result_id']
        assert client.get(base+'/results/'+record['result_id']+'/report').status_code == 200
        assert client.post(base+'/inspect',json={'expected_revision':changed['revision']}).status_code == 409


def test_orphan_or_different_binding_cannot_become_current(tmp_path):
    app, engine, client = setup(tmp_path)
    journal = app.state.thread_type_journal
    state, record = seed(journal)
    base = '/api/thread/inspections/'+state['inspection_id']
    with journal.connection() as c:
        changed = dict(state,current_result_id='missing-result')
        c.execute('UPDATE thread_photos SET document=? WHERE id=?',
                  (api.core.canonical(changed).decode(),state['inspection_id']))
    with client:
        assert client.get(base+'/resume').json()['current_record'] is None
        changed = journal.edit(state['inspection_id'],state['revision'],[200,120,520,380])
        changed = journal.confirm(state['inspection_id'],changed['revision'],'new-reviewer')
        with journal.connection() as c:
            changed['current_result_id'] = record['result_id']
            c.execute('UPDATE thread_photos SET document=? WHERE id=?',
                      (api.core.canonical(changed).decode(),state['inspection_id']))
        assert client.get(base+'/resume').json()['current_record'] is None
        assert engine.verifications == 0


def test_recent_is_bounded_registration_order_and_empty_store_has_no_query(tmp_path):
    app, _, client = setup(tmp_path)
    with client:
        assert client.get('/api/thread/inspections').json()['inspections'] == []
        journal = app.state.thread_type_journal
        first, _ = seed(journal)
        identities = [first['inspection_id']]
        from uuid import uuid4
        with journal.connection() as c:
            for _ in range(51):
                value = dict(first,inspection_id=str(uuid4()),revision=1,roi_revision=0,
                             roi_xyxy=None,confirmation=None,current_result_id=None)
                identities.append(value['inspection_id'])
                c.execute('INSERT INTO thread_photos VALUES(?,?)',
                          (value['inspection_id'],api.core.canonical(value).decode()))
        rows = client.get('/api/thread/inspections').json()['inspections']
        assert len(rows) == 50 and [v['inspection_id'] for v in rows] == identities[-50:][::-1]


def test_original_mutation_handlers_AST_preserved():
    def handlers(name):
        tree = ast.parse((api.ROOT/'mnc_harness'/name).read_bytes())
        app = next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='create_app')
        return {n.name:ast.dump(n,include_attributes=False) for n in app.body
                if isinstance(n,(ast.FunctionDef,ast.AsyncFunctionDef))}
    old,new = handlers('thread_type_api_v2.py'),handlers('thread_type_api_v3.py')
    for name in ('upload','edit','confirm','inspect','history','report','sources','verified'):
        assert old[name] == new[name]
