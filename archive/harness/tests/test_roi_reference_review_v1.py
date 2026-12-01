"""Reference/review state contracts; synthetic photos, no model or alignment."""
from copy import deepcopy
import io
from uuid import uuid4

from PIL import Image
from pydantic import ValidationError
import pytest

from mnc_harness.manual_roi import ManualROIStore, ModelBinding, ROIError, digest
from mnc_harness.roi_reference_review_v1 import ROIReferenceReviewStore
from mnc_harness.storage import RevisionConflict, Store


def png(color='white', width=100, height=80):
    out = io.BytesIO()
    Image.new('RGB', (width, height), color).save(out, format='PNG')
    return out.getvalue()


def region(**changes):
    return {'id': str(uuid4()), 'label': '검사 범위', 'x': 5, 'y': 5, 'width': 20, 'height': 20, **changes}


def versions(journal, identity):
    state = journal.get(identity)
    return {'expected_revision': state['inspection_revision'], 'expected_roi_version': state['roi']['roi_version'],
            'expected_review_revision': state['review']['review_revision']}


def reference(journal, inspection, **changes):
    return journal.save_reference(
        source_inspection_id=inspection.id, expected_source_revision=inspection.revision,
        scope={'customer': '개발 거래처', 'product': 'P-01', 'view': 'front'},
        regions=[region()], provenance={'source': 'Synthetic test image', 'permitted_use': 'state-contract tests only'},
        name='개발 기준', actor='작업자', **changes)


@pytest.fixture
def fixture(tmp_path):
    store = Store(tmp_path)
    manual = ManualROIStore(store)
    journal = ROIReferenceReviewStore(manual)
    source = store.create_inspection({'part_number': 'P-01'}, png(), 'reference.png', 100, 80)
    target = store.create_inspection({'part_number': 'P-01'}, png('black'), 'target.png', 100, 80)
    ref = reference(journal, source)
    return store, manual, journal, source, target, ref


def select(journal, target, ref):
    return journal.select(target.id, reference_id=ref['reference_id'], version=ref['version'],
                          actor='작업자', **versions(journal, target.id))


def edit_confirm(journal, target, regions=None):
    journal.edit(target.id, regions=[region()] if regions is None else regions,
                 actor='작업자', **versions(journal, target.id))
    return journal.confirm(target.id, actor='작업자', **versions(journal, target.id))


def proposal(journal, target, ref, status='aligned', **changes):
    return {'method': 'explicit_synthetic_alignment_fixture', 'alignment_status': status,
            'reference_photo_sha256': ref['photo']['image_sha256'],
            'target_photo_sha256': journal.get(target.id)['roi']['image']['image_sha256'], **changes}


def model():
    return ModelBinding(model_id='metadata-only-test-no-engine', model_sha256='a' * 64,
                        policy_sha256='b' * 64, catalog_sha256='c' * 64)


def test_reference_source_bytes_geometry_provenance_and_parent_versions_preserved(fixture):
    store, _, journal, source, _, first = fixture
    assert journal.reference_photo(first['reference_id'], 1) == png()
    assert first['photo']['width'] == 100 and first['photo']['height'] == 80
    assert len(first['photo']['decoded_pixel_sha256']) == 64
    assert first['photo_provenance']['permitted_use'] == 'state-contract tests only'
    assert first['photo_provenance']['development_reference']
    assert first['factory_approval_asserted'] is False
    assert first['inspection_ROIs_are_defect_GT'] is False
    second = reference(journal, source, reference_id=first['reference_id'], expected_latest_version=1, parent_version=1)
    assert second['version'] == 2
    assert second['parent'] == {key: first[key] for key in ('reference_id', 'version', 'document_sha256')}
    assert journal.reference(first['reference_id'], 1) == first
    assert len(journal.references(first['scope'])) == 2
    assert store.get_inspection(source.id).revision == source.revision


def test_older_parent_can_be_saved_as_new_version_without_overwrite(fixture):
    _, _, journal, source, _, first = fixture
    reference(journal, source, reference_id=first['reference_id'], expected_latest_version=1, parent_version=1)
    third = reference(journal, source, reference_id=first['reference_id'], expected_latest_version=2, parent_version=1)
    assert third['version'] == 3 and third['parent']['version'] == 1
    assert journal.reference(first['reference_id'], 1) == first


def test_stale_source_or_latest_version_rejected_without_new_reference(fixture):
    store, _, journal, source, _, first = fixture
    with pytest.raises(ROIError, match='latest_version_conflict'):
        reference(journal, source, reference_id=first['reference_id'], expected_latest_version=0)
    store.replace_analysis(source.id, source.revision, [], 'state-fixture-no-engine', '1')
    with pytest.raises(RevisionConflict):
        reference(journal, source)
    assert len(journal.references()) == 1


def test_selecting_same_geometry_never_autocopies_or_confirms(fixture):
    _, _, journal, _, target, ref = fixture
    selected = select(journal, target, ref)
    assert selected['roi']['regions'] == []
    assert selected['review_required'] and not selected['confirmation_current']
    assert selected['execution_authorized_by_this_module'] is False
    with pytest.raises(ROIError, match='confirmation_required'):
        journal.execution_binding(target.id, model=model(), **versions(journal, target.id))
    with pytest.raises(ROIError, match='nonempty_review'):
        journal.confirm(target.id, actor='작업자', **versions(journal, target.id))


@pytest.mark.parametrize('status', ['uncertain', 'failed'])
def test_uncertain_and_failed_proposals_require_explicit_manual_resolution(fixture, status):
    _, _, journal, _, target, ref = fixture
    select(journal, target, ref)
    journal.propose(target.id, regions=[region()], proposal=proposal(journal, target, ref, status),
                    actor='proposal-engine-fixture', **versions(journal, target.id))
    with pytest.raises(ROIError, match='manual_resolution_required'):
        journal.confirm(target.id, actor='작업자', **versions(journal, target.id))
    edited = journal.edit(target.id, regions=journal.get(target.id)['roi']['regions'],
                          actor='작업자', **versions(journal, target.id))
    assert edited['review']['manually_resolved']
    confirmed = journal.confirm(target.id, actor='작업자', **versions(journal, target.id))
    assert confirmed['confirmation_current'] and not confirmed['review_required']


def test_aligned_proposal_still_requires_operator_confirmation_and_history(fixture):
    _, _, journal, _, target, ref = fixture
    select(journal, target, ref)
    proposed = journal.propose(target.id, regions=[region()], proposal=proposal(journal, target, ref),
                               actor='proposal-engine-fixture', **versions(journal, target.id))
    assert not proposed['confirmation_current']
    journal.confirm(target.id, actor='검사자', **versions(journal, target.id))
    history = journal.history(target.id)
    assert [item['event'] for item in history] == ['reference_selected_manual_review_required', 'photo_ROI_proposed', 'photo_ROI_confirmed']
    assert history[-1]['confirmation']['confirmed_by'] == '검사자'


def test_proposal_cannot_be_relabelled_for_another_photo_or_extra_probability(fixture):
    _, _, journal, _, target, ref = fixture
    select(journal, target, ref)
    before = journal.get(target.id)
    for changes in ({'target_photo_sha256': 'f' * 64}, {'reference_photo_sha256': 'f' * 64}, {'confidence': 1.0}):
        with pytest.raises(ROIError):
            journal.propose(target.id, regions=[region()], proposal=proposal(journal, target, ref, **changes),
                            actor='fixture', **versions(journal, target.id))
        assert journal.get(target.id) == before


def test_photo_edits_and_new_reference_versions_do_not_change_other_photo(fixture):
    store, _, journal, source, target, ref = fixture
    other = store.create_inspection({'part_number': 'P-01'}, png('blue'), 'other.png', 100, 80)
    select(journal, target, ref); select(journal, other, ref)
    edit_confirm(journal, target); edit_confirm(journal, other)
    other_before = journal.get(other.id)
    journal.edit(target.id, regions=[region(x=50)], actor='작업자', **versions(journal, target.id))
    assert journal.reference(ref['reference_id'], 1) == ref
    reference(journal, source, reference_id=ref['reference_id'], expected_latest_version=1, parent_version=1)
    assert journal.get(other.id) == other_before
    assert journal.get(target.id)['review']['reference']['version'] == 1


def test_existing_analysis_invalidated_by_photo_edit_and_old_binding_rejected(fixture):
    store, _, journal, _, target, ref = fixture
    select(journal, target, ref); edit_confirm(journal, target)
    old = journal.execution_binding(target.id, model=model(), **versions(journal, target.id))
    # This direct storage fixture is not a model/qualification test.
    prior = store.replace_analysis(target.id, versions(journal, target.id)['expected_revision'], [], 'explicit-storage-fixture', '1')
    changed = journal.edit(target.id, regions=[region(x=50)], actor='작업자', **versions(journal, target.id))
    assert changed['reinspection_required'] and not changed['confirmation_current']
    assert store.get_inspection(target.id).model_id is None
    assert any(row['snapshot']['model_id'] == 'explicit-storage-fixture' for row in store.history(target.id))
    assert any(row['revision'] == prior.revision for row in store.history(target.id))
    journal.confirm(target.id, actor='작업자', **versions(journal, target.id))
    with pytest.raises(ROIError, match='binding_changed'):
        journal.validate_current_binding(target.id, old, model=model(), **versions(journal, target.id))


def test_reference_change_invalidates_analysis_and_older_version_is_selectable(fixture):
    store, _, journal, source, target, first = fixture
    second = reference(journal, source, reference_id=first['reference_id'], expected_latest_version=1, parent_version=1)
    select(journal, target, second); edit_confirm(journal, target)
    store.replace_analysis(target.id, versions(journal, target.id)['expected_revision'], [], 'explicit-storage-fixture', '1')
    selected = select(journal, target, first)
    assert selected['review']['reference']['version'] == 1
    assert selected['roi']['regions'] == [] and selected['reinspection_required']
    assert len(journal.references()) == 2 and store.get_inspection(target.id).model_id is None


def test_confirmation_execution_and_report_binding_includes_model_policy_image_and_regions(fixture):
    _, _, journal, _, target, ref = fixture
    select(journal, target, ref); edit_confirm(journal, target)
    binding = journal.execution_binding(target.id, model=model(), **versions(journal, target.id))
    assert binding['confirmation_sha256'] == digest(binding['confirmation'])
    assert binding['request_sha256'] == digest(binding['request'])
    assert binding['confirmation']['reference']['document_sha256'] == ref['document_sha256']
    assert binding['confirmation']['image'] == journal.get(target.id)['roi']['image']
    assert binding['confirmation']['regions'] == binding['request']['regions']
    assert journal.validate_current_binding(target.id, binding, model=model(), **versions(journal, target.id)) == binding
    for key in ('confirmation', 'request', 'confirmation_sha256', 'request_sha256'):
        bad = deepcopy(binding)
        if key == 'confirmation': bad[key]['image']['width'] += 1
        elif key == 'request': bad[key]['model_binding']['policy_sha256'] = 'f' * 64
        else: bad[key] = 'f' * 64
        with pytest.raises(ROIError, match='binding_changed'):
            journal.validate_current_binding(target.id, bad, model=model(), **versions(journal, target.id))


def test_external_manual_roi_edit_revokes_confirmation_and_metadata_binding(fixture):
    _, manual, journal, _, target, ref = fixture
    select(journal, target, ref); edit_confirm(journal, target)
    state = journal.get(target.id)
    manual.save(target.id, {'expected_revision': state['inspection_revision'], 'expected_roi_version': state['roi']['roi_version'],
                            'view': 'front', 'regions': [region(x=60)]})
    state = journal.get(target.id)
    assert state['review_required'] and state['reinspection_required'] and not state['confirmation_current']
    with pytest.raises(ROIError, match='confirmation_required'):
        journal.execution_binding(target.id, model=model(), **versions(journal, target.id))


def test_stale_review_cas_and_invalid_geometry_leave_both_stores_unchanged(fixture):
    _, _, journal, _, target, ref = fixture
    select(journal, target, ref)
    before = journal.get(target.id)
    for changes in ({'expected_review_revision': 0}, {'expected_roi_version': 0}):
        expected = {**versions(journal, target.id), **changes}
        with pytest.raises(ROIError):
            journal.edit(target.id, regions=[region()], actor='작업자', **expected)
        assert journal.get(target.id) == before
    for change in ({'x': 99, 'width': 3}, {'width': True}, {'width': 0}):
        with pytest.raises((ROIError, ValidationError)):
            journal.edit(target.id, regions=[region(**change)], actor='작업자', **versions(journal, target.id))
        assert journal.get(target.id) == before


def test_reference_preview_retained_if_source_changes_and_tampering_is_detected(fixture):
    store, _, journal, source, _, ref = fixture
    store.image_path(source.id).write_bytes(png('red'))
    assert journal.reference_photo(ref['reference_id'], 1) == png()
    with store._connection() as c:
        c.execute('UPDATE roi_reference_versions_v1 SET photo=?', (png('red'),))
    with pytest.raises(ROIError, match='photo_changed'):
        journal.reference_photo(ref['reference_id'], 1)


def test_same_part_number_in_another_catalog_family_cannot_inherit_reference(fixture):
    store, _, journal, _, _, ref = fixture
    other = store.create_inspection({'part_number': 'P-01', 'product_family': 'housing'}, png(), 'other.png', 100, 80)
    before = journal.get(other.id)
    with pytest.raises(ROIError, match='target_product_mismatch'):
        select(journal, other, ref)
    assert journal.get(other.id) == before


def test_external_view_change_remains_readable_but_requires_reference_reselection(fixture):
    _, manual, journal, _, target, ref = fixture
    select(journal, target, ref); edit_confirm(journal, target)
    state = journal.get(target.id)
    manual.save(target.id, {'expected_revision': state['inspection_revision'], 'expected_roi_version': state['roi']['roi_version'],
                            'view': 'back', 'regions': [region()]})
    state = journal.get(target.id)
    assert state['review_required'] and not state['reference_scope_current'] and state['reinspection_required']
    with pytest.raises(ROIError, match='selected_scope_changed'):
        journal.execution_binding(target.id, model=model(), **versions(journal, target.id))
    # A readable stale state lets the UI explicitly choose the prior front view.
    state = select(journal, target, ref)
    assert state['roi']['view'] == 'front' and state['reference_scope_current']
