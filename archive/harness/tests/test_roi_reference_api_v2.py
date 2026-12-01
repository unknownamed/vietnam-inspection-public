"""Real REST/store integration, with synthetic photos and no inference backend."""
from fastapi.testclient import TestClient

from mnc_harness.manual_roi_api import create_app
from mnc_harness.roi_reference_api_v2 import attach_reference_routes_v2
from test_roi_alignment_proposal_v2 import move, png, region, texture


def test_explicit_v2_endpoint_keeps_v1_default_and_CAS_confirmation_gate(tmp_path):
    app = create_app(tmp_path)
    attach_reference_routes_v2(app)
    client = TestClient(app)
    image = texture()

    def upload(raw):
        response = client.post('/api/inspections', data={'part_number': 'P-01', 'product_family': 'unspecified'},
                               files={'file': ('synthetic.png', raw, 'image/png')})
        assert response.status_code == 201
        return response.json()

    source = upload(png(image))
    target = upload(png(move(image, 7, -5)))
    response = client.post('/api/roi-references', json={
        'source_inspection_id': source['id'], 'expected_source_revision': source['revision'],
        'scope': {'customer': 'synthetic', 'product': 'P-01', 'view': 'front'}, 'regions': [region()],
        'provenance': {'source': 'synthetic geometry test', 'permitted_use': 'unit test only'},
        'name': 'synthetic reference', 'actor': 'operator'})
    assert response.status_code == 201
    reference = response.json()
    base = f"/api/inspections/{target['id']}/roi-reference-review"

    def cas():
        value = client.get(base).json()['workflow']
        return {'expected_revision': value['inspection_revision'],
                'expected_roi_version': value['roi']['roi_version'],
                'expected_review_revision': value['review']['review_revision'], 'actor': 'operator'}

    selected = client.post(base+'/select', json={**cas(), 'reference_id': reference['reference_id'], 'version': 1})
    assert selected.status_code == 200
    legacy = client.post(base+'/propose', json=cas())
    assert legacy.status_code == 200
    assert legacy.json()['workflow']['roi']['regions'] == []
    assert client.get('/api/roi-reference-capabilities').json()['nonidentity_alignment']['nonidentity_alignment_available'] is False
    assert client.get('/api/roi-reference-translation-capabilities-v2').json()['nonidentity_alignment_available'] is True

    stale = cas()
    response = client.post(base+'/propose-translation-v2', json=stale)
    assert response.status_code == 200, response.text
    value = response.json()['workflow']
    assert value['roi']['regions'][0]['x'] == reference['regions'][0]['x']+7
    assert value['roi']['regions'][0]['y'] == reference['regions'][0]['y']-5
    assert value['review']['confirmation'] is None
    assert value['confirmation_current'] is False
    assert value['execution_authorized_by_this_module'] is False
    assert client.post(base+'/propose-translation-v2', json=stale).status_code in (409, 422)
    assert client.post(base+'/confirm', json=cas()).json()['workflow']['confirmation_current'] is True
    # A new proposal after explicit confirmation invalidates it again.
    response = client.post(base+'/propose-translation-v2', json=cas())
    assert response.status_code == 200
    assert response.json()['workflow']['confirmation_current'] is False
    assert client.get(f"/api/roi-references/{reference['reference_id']}/1").json() == reference
