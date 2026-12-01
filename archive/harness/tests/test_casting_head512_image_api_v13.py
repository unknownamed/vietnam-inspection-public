"""Actual API13 routes and JS DOM contract; synthetic photos, explicit fake engine."""
import hashlib
import json
import shutil
import subprocess

from fastapi.testclient import TestClient
import pytest

from mnc_harness import casting_head512_image_api_v13 as api13
from mnc_harness.manual_roi import ROIError
from test_casting_head512_image_api_v12_delta import FakeEngine
from test_roi_alignment_proposal_v2 import move, png, region, texture


def freeze_file(tmp_path):
    root = api13.previous.ROOT
    value = {'review_state': 'Root_reviewed_frozen', 'test_fixture': True,
             'source_pins': [{'path': name, 'sha256': hashlib.sha256((root/name).read_bytes()).hexdigest(),
                              'bytes': (root/name).stat().st_size} for name in sorted(api13.REQUIRED)]}
    path = tmp_path/'explicit-fake-freeze.json'
    path.write_text(json.dumps(value), encoding='utf-8')
    return path


def test_extra_pin_failure_precedes_engine_and_store_construction(tmp_path):
    path = freeze_file(tmp_path)
    value = json.loads(path.read_text())
    value['source_pins'] = [p for p in value['source_pins'] if p['path'] != api13.SCRIPT]
    path.write_text(json.dumps(value))
    calls = []
    with pytest.raises(ROIError, match='extra_source_pins'):
        api13.create_app(tmp_path/'must-not-exist', source_freeze=path,
                         engine_factory=lambda *a, **k: calls.append(True), allow_test_fixtures=True)
    assert not calls and not (tmp_path/'must-not-exist').exists()
    path = freeze_file(tmp_path)
    value = json.loads(path.read_text())
    next(p for p in value['source_pins'] if p['path'] == api13.SCRIPT)['sha256'] = '0'*64
    path.write_text(json.dumps(value))
    with pytest.raises(ROIError, match='source_changed'):
        api13.create_app(tmp_path/'must-not-exist', source_freeze=path,
                         engine_factory=lambda *a, **k: calls.append(True), allow_test_fixtures=True)
    assert not calls and not (tmp_path/'must-not-exist').exists()


def test_actual_API13_review_flow_history_and_unchanged_fullframe_gate(tmp_path):
    app = api13.create_app(tmp_path/'explicit-fake-store', source_freeze=freeze_file(tmp_path),
                           engine_factory=FakeEngine, allow_test_fixtures=True)
    journal = app.state.roi_reference_review
    assert app.state.casting_image_journal.reviews is journal
    paths = [getattr(route, 'path', '') for route in app.routes]
    assert paths.count('/api/roi-references') == 2  # One GET, one POST; no duplicate attachment.
    with TestClient(app) as client:
        assert '/casting-head512-image-ui-v13.js' in client.get('/').text
        script = client.get('/casting-head512-image-ui-v13.js').text
        assert 'rrTranslationV13' in script and 'propose-translation-v2' in script
        assert 'function chScopeOK()' in script and 'regions[0].width===512' in script
        combined = tmp_path/'actual-served-api13.js'
        combined.write_text(script, encoding='utf-8')
        subprocess.run([shutil.which('node'), '--check', str(combined)], check=True, capture_output=True, text=True)
        image = texture((512, 512))

        def upload(raw):
            response = client.post('/api/inspections', data={'part_number': 'CASTING512-DEV', 'product_family': 'other'},
                                   files={'file': ('synthetic.png', raw, 'image/png')})
            assert response.status_code == 201
            return response.json()

        source = upload(png(image))
        target = upload(png(move(image, 7, -5)))
        base = f"/api/inspections/{target['id']}/roi-reference-review"

        def cas():
            state = client.get(base).json()['workflow']
            return {'expected_revision': state['inspection_revision'], 'expected_roi_version': state['roi']['roi_version'],
                    'expected_review_revision': state['review']['review_revision'], 'actor': 'explicit-test-operator'}

        body = {'source_inspection_id': source['id'], 'expected_source_revision': source['revision'],
                'scope': {'customer': 'synthetic', 'product': 'CASTING512-DEV', 'view': 'front'},
                'regions': [region()], 'name': 'synthetic version', 'actor': 'explicit-test-operator',
                'provenance': {'source': 'synthetic geometry', 'permitted_use': 'test only'}}
        first = client.post('/api/roi-references', json=body).json()
        second = client.post('/api/roi-references', json={**body, 'regions': [region(x=0,y=0,width=512,height=512)],
            'reference_id': first['reference_id'], 'parent_version': 1, 'expected_latest_version': 1}).json()

        def select(version):
            response = client.post(base+'/select', json={**cas(), 'reference_id': first['reference_id'], 'version': version})
            assert response.status_code == 200
            return response.json()['workflow']

        select(1)
        proposal = client.post(base+'/propose-translation-v2', json=cas())
        assert proposal.status_code == 200, proposal.text
        proposed = proposal.json()['workflow']
        assert proposed['roi']['regions'][0]['x'] == 57 and not proposed['confirmation_current']
        assert client.post(base+'/confirm', json=cas()).json()['workflow']['confirmation_current']
        # A confirmed partial ROI is never promoted to supported Casting inference.
        inference_cas = {k:v for k,v in cas().items() if k != 'actor'}
        response = client.post(f"/api/inspections/{target['id']}/casting-image-analyze", json=inference_cas)
        assert response.status_code == 422
        assert 'confirmed_native512_fullframe_only' in response.text
        edited = [{**proposed['roi']['regions'][0], 'x': 60}]
        assert client.put(base+'/edit', json={**cas(), 'regions': edited}).status_code == 200
        assert not client.get(base).json()['workflow']['confirmation_current']
        assert client.post(base+'/confirm', json=cas()).json()['workflow']['confirmation_current']
        assert not select(2)['confirmation_current']
        failed = client.post(base+'/propose-translation-v2', json=cas()).json()
        assert failed['workflow']['roi']['regions'] == []
        assert failed['proposal_diagnostics']['diagnostics']['reason'] == 'translated_ROI_outside_native_image'
        assert client.post(base+'/confirm', json=cas()).status_code == 422
        assert client.put(base+'/edit', json={**cas(), 'regions': second['regions']}).status_code == 200
        assert client.post(base+'/confirm', json=cas()).json()['workflow']['confirmation_current']
        # Restore old reference, without silently restoring its old photo confirmation.
        assert not select(1)['confirmation_current']
        assert client.get(f"/api/roi-references/{first['reference_id']}/1").json() == first
        history = client.get(base+'/history').json()['items']
        assert [row['reference']['version'] for row in history if row['event'] == 'reference_selected_manual_review_required'] == [1, 2, 1]
        assert sum(row['event'] == 'photo_ROI_confirmed' for row in history) == 3
        assert client.get(f"/api/inspections/{target['id']}/casting-image-history").json() == {'items': []}
        # Changing the reviewed freeze invalidates wrapper UI and proposal routes.
        freeze = tmp_path/'explicit-fake-freeze.json'
        freeze.write_bytes(freeze.read_bytes()+b'\n')
        assert client.get('/').status_code == 409
        assert client.post(base+'/propose-translation-v2', json=cas()).status_code == 409


def test_UI_overlay_syntax_and_DOM_click_contract(tmp_path):
    node = shutil.which('node')
    assert node, 'existing Node runtime required for JS syntax/DOM verification'
    script = api13.previous.ROOT/api13.SCRIPT
    subprocess.run([node, '--check', str(script)], check=True, capture_output=True, text=True)
    # Minimal explicit DOM double: execute the real overlay, exercise its button
    # and render callback. This is not a browser visual inspection.
    harness = r'''
const fs=require('fs'),vm=require('vm'),assert=require('assert');
const nodes={rrPropose:{disabled:false,insertAdjacentElement(where,node){assert.equal(where,'afterend');nodes.button=node}}};
const note={textContent:''},calls=[];
const c={document:{createElement(){return {}}},$:id=>nodes[id],rrPanel:{querySelector(){return note}},
 lang:'ko',dirty:false,render(){},rrNotice(){},rrMutation(name){calls.push(name);return Promise.resolve({workflow:{review:{proposal:{alignment_status:'aligned'}}}})}};
vm.createContext(c);vm.runInContext(fs.readFileSync(process.argv[2],'utf8'),c);
assert.equal(nodes.button.id,'rrTranslationV13');assert(nodes.button.textContent.includes('이동'));
nodes.button.onclick();assert.deepEqual(calls,['propose-translation-v2']);
nodes.rrPropose.disabled=true;c.render();assert(nodes.button.disabled);nodes.button.onclick();assert.equal(calls.length,1);
c.lang='vi';c.render();assert(nodes.button.textContent.includes('dịch chuyển'));
assert(note.textContent.includes('xác nhận'));
console.log('overlay DOM contract passed');
'''
    path = tmp_path/'explicit-DOM-double.cjs'
    path.write_text(harness, encoding='utf-8')
    result = subprocess.run([node, str(path), str(script)], check=True, capture_output=True, text=True)
    assert 'overlay DOM contract passed' in result.stdout
