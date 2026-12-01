"""Real reference/manual journals with an explicit fake owned backend only."""
from copy import deepcopy
import hashlib
import io
import json
from pathlib import Path
from uuid import uuid4

from PIL import Image
import pytest

from mnc_harness.manual_roi import ManualROIStore, ModelBinding, ROIError, canonical, digest, request_for
from mnc_harness.roi_inspection_provider import (
    OwnedROIBackend, ROIInspectionJournal, VerifiedROIAdmission, VerifiedROIExecution,
)
from mnc_harness.roi_reference_execution_v1 import ReferenceConfirmedBackend
from mnc_harness.roi_reference_review_v1 import ROIReferenceReviewStore
from mnc_harness.storage import RevisionConflict, Store


def png(color='white'):
    out = io.BytesIO()
    Image.new('RGB', (100, 80), color).save(out, format='PNG')
    return out.getvalue()


def region(**changes):
    return {'id': str(uuid4()), 'label': '검사 영역', 'x': 10, 'y': 10,
            'width': 40, 'height': 30, **changes}


def write(path, document):
    path.parent.mkdir(parents=True, exist_ok=True)
    raw = (canonical(document) + '\n').encode()
    path.write_bytes(raw)
    return {'path': str(path), 'sha256': hashlib.sha256(raw).hexdigest()}


class FakeOwnedBackend(OwnedROIBackend):
    """A CPU-only explicit fake. Successful verification proves fake cleanup.

    No verify_failure override: the wrapper must preserve a successful proof
    already obtained before rejecting a concurrently changed confirmation.
    """
    test_fixture = True

    def __init__(self, root):
        self.root = root
        self.calls = []
        self.hook = None
        self.cleanup = True
        self.verified = []
        self.value = VerifiedROIAdmission('a' * 64,
            ModelBinding(model_id='explicit-reference-test-fake', model_sha256='b' * 64,
                         policy_sha256='c' * 64, catalog_sha256='d' * 64),
            ('unspecified',), ('front',), ('surface_defect_suspected',),
            {'path': 'explicit-reference-test-qualification-no-model', 'sha256': 'e' * 64})

    def admission(self):
        return self.value

    def execute(self, request, image_path):
        self.calls.append(deepcopy(request))
        self.actual = write(self.root / str(uuid4()) / 'operator-execution.json',
                            {'request': request, 'image_path': str(image_path), 'explicit_fake': True})
        if self.hook:
            self.hook()
        return self.actual

    def verify(self, receipt_pin, request):
        raw = Path(receipt_pin['path']).read_bytes()
        assert hashlib.sha256(raw).hexdigest() == receipt_pin['sha256']
        assert json.loads(raw)['request'] == request
        self.verified.append(deepcopy(receipt_pin))
        predictions = {'role': 'OPERATOR_ROI_CROP_PREDICTIONS', 'request_sha256': digest(request),
            'crops': [{'roi_id': r['id'], 'region': r, 'crop_pixel_sha256': '1' * 64,
                'input_width': r['width'], 'input_height': r['height'],
                'resize_policy': 'affine_resize_without_padding_clip_to_ROI_v1',
                'detections': [{'xyxy': [1, 1, 10, 10], 'defect_type': 'surface_defect_suspected'}]}
                for r in request['regions']]}
        return VerifiedROIExecution(digest(request), self.value.registration_sha256, predictions,
                                    deepcopy(receipt_pin), self.cleanup, 0)


def expected(review, identity):
    state = review.get(identity)
    return {'expected_revision': state['inspection_revision'],
            'expected_roi_version': state['roi']['roi_version'],
            'expected_review_revision': state['review']['review_revision']}


def new_reference(review, source, **extra):
    return review.save_reference(source_inspection_id=source.id,
        expected_source_revision=source.revision,
        scope={'customer': '개발 거래처', 'product': 'PART-ROI', 'view': 'front'},
        regions=[region()], provenance={'source': 'Synthetic test photo', 'permitted_use': 'offline test only'},
        name='시험 기준', actor='작업자', **extra)


@pytest.fixture
def setup(tmp_path):
    store = Store(tmp_path / 'store')
    manual = ManualROIStore(store)
    review = ROIReferenceReviewStore(manual)
    source = store.create_inspection({'part_number': 'PART-ROI'}, png(), 'reference.png', 100, 80)
    target = store.create_inspection({'part_number': 'PART-ROI'}, png('black'), 'query.png', 100, 80)
    ref = new_reference(review, source)
    backend = FakeOwnedBackend(tmp_path / 'actual-fake-receipts')
    wrapped = ReferenceConfirmedBackend(backend, review, tmp_path / 'reference-receipts')
    journal = ROIInspectionJournal(manual, wrapped, allow_test_fixtures=True)
    return {'store': store, 'manual': manual, 'review': review, 'source': source,
            'target': target, 'reference': ref, 'backend': backend, 'wrapped': wrapped, 'journal': journal}


def select(s, reference=None):
    ref = s['reference'] if reference is None else reference
    return s['review'].select(s['target'].id, reference_id=ref['reference_id'], version=ref['version'],
        actor='작업자', **expected(s['review'], s['target'].id))


def edit(s, regions=None):
    return s['review'].edit(s['target'].id, regions=[region()] if regions is None else regions,
        actor='작업자', **expected(s['review'], s['target'].id))


def confirm(s):
    return s['review'].confirm(s['target'].id, actor='검토자', **expected(s['review'], s['target'].id))


def ready(s):
    select(s)
    edit(s)
    return confirm(s)


def analyze(s):
    state = s['manual'].get(s['target'].id)
    return s['journal'].analyze(s['target'].id, state['inspection']['revision'], state['roi']['roi_version'])


def record(s):
    with s['store']._connection() as connection:
        row = connection.execute('SELECT document FROM roi_provider_results ORDER BY revision DESC').fetchone()
    return json.loads(row[0])


@pytest.mark.parametrize('selection', [False, True])
def test_unconfirmed_photo_never_dispatches_and_preflight_cleanup_releases_owner(setup, selection):
    s = setup
    if selection:
        select(s)
        edit(s)
    else:
        state = s['manual'].get(s['target'].id)
        s['manual'].save(s['target'].id, {'expected_revision': state['inspection']['revision'],
            'expected_roi_version': state['roi']['roi_version'], 'view': 'front', 'regions': [region()]})
    with pytest.raises(ROIError, match='selection_required|confirmation_required'):
        analyze(s)
    assert s['backend'].calls == []
    assert s['journal'].readiness()['ready'] is True
    with s['store']._connection() as connection:
        row = connection.execute('SELECT state,document FROM roi_provider_attempts').fetchone()
        assert row['state'] == 'failed_cleanup_verified'
        assert json.loads(row['document'])['cleanup_verified'] is True
        assert connection.execute('SELECT token FROM roi_provider_owner').fetchone()[0] is None


def test_confirmed_reference_delegates_exact_request_and_wraps_actual_receipt(setup):
    s = setup
    confirmed = ready(s)
    expected_binding = s['review'].execution_binding(s['target'].id, model=s['backend'].value.model_binding,
                                                    **expected(s['review'], s['target'].id))
    current = s['store'].get_inspection(s['target'].id)
    request = {**expected_binding['request'], 'provider_registration_sha256': s['backend'].value.registration_sha256,
               'inspection_snapshot_sha256': digest(current.model_dump(mode='json'))}
    result = analyze(s)
    assert s['backend'].calls == [request]
    saved = record(s)
    pin = saved['execution_receipt']
    receipt = json.loads(Path(pin['path']).read_bytes())
    assert receipt['request_sha256'] == digest(request)
    assert receipt['reference_binding'] == expected_binding
    assert receipt['actual_execution'] == s['backend'].actual
    confirmation = receipt['reference_binding']['confirmation']
    assert confirmation['reference'] == {k: s['reference'][k] for k in ('reference_id', 'version', 'document_sha256')}
    assert confirmation['image'] == request['image']
    assert confirmation['regions'] == request['regions']
    assert confirmation['confirmed_by'] == '검토자'
    assert receipt['reference_binding']['confirmation_sha256'] == digest(confirmation)
    proof = s['wrapped'].verify(pin, request)
    assert proof.receipt_pin == pin and proof.cleanup_verified is True
    assert proof.request_sha256 == digest(request)
    assert result['inspection']['status'] == 'analyzed'
    assert result['model_result']['receipt_sha256'] == pin['sha256']
    assert confirmed['confirmation_current'] is True


@pytest.mark.parametrize('mutation', ['ROI_edit', 'reference_select', 'confirmation_repeat'])
def test_change_during_actual_execution_blocks_commit_but_retains_known_cleanup(setup, mutation):
    s = setup
    ready(s)
    if mutation == 'ROI_edit':
        s['backend'].hook = lambda: edit(s, [region(x=20)])
    elif mutation == 'reference_select':
        s['backend'].hook = lambda: select(s)
    else:
        s['backend'].hook = lambda: confirm(s)
    with pytest.raises((ROIError, RevisionConflict)):
        analyze(s)
    assert len(s['backend'].calls) == 1
    assert s['store'].get_inspection(s['target'].id).model_id is None
    with s['store']._connection() as connection:
        assert connection.execute('SELECT COUNT(*) FROM roi_provider_results').fetchone()[0] == 0
        row = connection.execute('SELECT state,document FROM roi_provider_attempts').fetchone()
        assert row['state'] == 'failed_cleanup_verified'
        document = json.loads(row['document'])
        assert document['cleanup_verified'] is True and document['receipt'] is not None
        assert connection.execute('SELECT token FROM roi_provider_owner').fetchone()[0] is None


def test_unknown_actual_cleanup_cannot_be_relabelled_clean_after_confirmation_change(setup):
    s = setup
    ready(s)
    s['backend'].cleanup = False
    s['backend'].hook = lambda: edit(s, [region(x=20)])
    with pytest.raises((ROIError, RevisionConflict)):
        analyze(s)
    with s['store']._connection() as connection:
        row = connection.execute('SELECT state,document FROM roi_provider_attempts').fetchone()
        assert row['state'] == 'cleanup_unknown'
        assert json.loads(row['document'])['cleanup_verified'] is False
        assert connection.execute('SELECT token FROM roi_provider_owner').fetchone()[0] is not None
    assert s['journal'].readiness()['ready'] is False


def test_retained_confirmation_replays_after_different_ROI_and_reference_version_selected(setup):
    s = setup
    ready(s)
    analyze(s)
    saved = record(s)
    original_proof = s['wrapped'].verify(saved['execution_receipt'], saved['request'])
    ref = s['reference']
    second = new_reference(s['review'], s['source'], reference_id=ref['reference_id'],
                           expected_latest_version=1, parent_version=1)
    select(s, second)
    edit(s, [region(x=25)])
    confirm(s)
    assert s['review'].get(s['target'].id)['review']['reference']['version'] == 2
    proof = s['wrapped'].verify(saved['execution_receipt'], saved['request'])
    assert proof == original_proof
    assert len(s['backend'].calls) == 1
    assert s['journal'].get(s['target'].id)['model_result'] is None
    with pytest.raises(ROIError, match='current_model_receipt'):
        s['journal'].report_context(s['target'].id)


@pytest.mark.parametrize('mutation', ['operator', 'request', 'reference', 'confirmation_roi', 'reference_version'])
def test_rehashed_but_invented_reference_execution_is_rejected(setup, mutation):
    s = setup
    ready(s)
    analyze(s)
    saved = record(s)
    original_pin = saved['execution_receipt']
    value = json.loads(Path(original_pin['path']).read_bytes())
    binding = value['reference_binding']
    confirmation = binding['confirmation']
    if mutation == 'operator':
        confirmation['confirmed_by'] = 'invented-operator'
    elif mutation == 'request':
        binding['request']['regions'][0]['x'] += 1
        binding['request_sha256'] = digest(binding['request'])
    elif mutation == 'reference':
        confirmation['reference']['document_sha256'] = '0' * 64
    elif mutation == 'confirmation_roi':
        confirmation['regions'][0]['x'] += 1
    else:
        confirmation['reference']['version'] = 999
    binding['confirmation_sha256'] = digest(confirmation)
    tampered = write(s['wrapped'].root / str(uuid4()) / 'reference-execution.json', value)
    with pytest.raises(ROIError):
        s['wrapped'].verify(tampered, saved['request'])


def test_missing_retained_confirmation_history_cannot_be_replaced_by_receipt_metadata(setup):
    s = setup
    ready(s)
    analyze(s)
    saved = record(s)
    with s['store']._connection() as connection:
        connection.execute('DELETE FROM roi_reference_review_history_v1 WHERE inspection_id=?', (s['target'].id,))
        connection.commit()
    with pytest.raises(ROIError, match='retained_operator_confirmation'):
        s['wrapped'].verify(saved['execution_receipt'], saved['request'])


def test_old_raw_receipt_remains_replayable_without_granting_new_execution(setup):
    s = setup
    state = s['manual'].get(s['target'].id)
    s['manual'].save(s['target'].id, {'expected_revision': state['inspection']['revision'],
        'expected_roi_version': state['roi']['roi_version'], 'view': 'front', 'regions': [region()]})
    state = s['manual'].get(s['target'].id)
    current = s['store'].get_inspection(s['target'].id)
    request = request_for(current, state['roi'], state['roi']['image'], s['backend'].value.model_binding)
    request.update(provider_registration_sha256=s['backend'].value.registration_sha256,
                   inspection_snapshot_sha256=digest(current.model_dump(mode='json')))
    raw_receipt = s['backend'].execute(request, s['store'].image_path(s['target'].id))
    assert s['wrapped'].verify(raw_receipt, request).cleanup_verified is True
    with pytest.raises(ROIError, match='selection_required'):
        s['wrapped'].execute(request, s['store'].image_path(s['target'].id))
    assert len(s['backend'].calls) == 1  # Only the explicitly created historical fake execution.
