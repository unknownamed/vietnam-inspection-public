"""Exact identity/unavailable fallback contracts, not feature alignment QA."""
from copy import deepcopy
import io
from uuid import uuid4

from PIL import Image, PngImagePlugin
import pytest

from mnc_harness.manual_roi import ROIError
from mnc_harness.roi_alignment_proposal_v1 import alignment_backend_status, propose_roi_alignment


def png(*, color='white', size=(100, 80), comment=None):
    output = io.BytesIO()
    metadata = PngImagePlugin.PngInfo()
    if comment is not None:
        metadata.add_text('Comment', comment)
    Image.new('RGB', size, color).save(output, format='PNG', pnginfo=metadata)
    return output.getvalue()


def regions():
    return [{'id': str(uuid4()), 'label': '검사 범위', 'x': 10, 'y': 10, 'width': 20, 'height': 15}]


def test_exact_decoded_identity_can_propose_but_cannot_confirm():
    source = png(); target = png(comment='Different encoding; identical pixels')
    original = regions(); before = deepcopy(original)
    result = propose_roi_alignment(source, target, original)
    assert result['proposal']['alignment_status'] == 'aligned'
    assert result['proposal']['reference_photo_sha256'] != result['proposal']['target_photo_sha256']
    assert result['reference']['decoded_pixel_sha256'] == result['target']['decoded_pixel_sha256']
    assert result['regions'] == original == before
    assert result['automatic_confirmation'] is False and result['operator_confirmation_required']
    assert result['inspection_ROIs_are_defect_GT'] is False
    assert result['feature_alignment_implemented'] is False
    result['regions'][0]['x'] = 1
    assert original == before


@pytest.mark.parametrize('target', [png(color='black'), png(size=(200, 160)), png(size=(80, 100))])
def test_different_pixels_or_geometry_never_copy_source_ROI(target):
    result = propose_roi_alignment(png(), target, regions())
    assert result['state'] == 'unavailable_manual_ROI_required'
    assert result['proposal']['alignment_status'] == 'failed' and result['regions'] == []
    assert result['automatic_confirmation'] is False and result['operator_confirmation_required']
    assert result['diagnostics']['nonidentity_alignment_available'] is False
    assert result['alignment_accuracy_measured'] is False


def test_missing_opencv_explicitly_reports_unavailable_without_install(monkeypatch):
    monkeypatch.setattr('mnc_harness.roi_alignment_proposal_v1.importlib.util.find_spec', lambda name: None)
    assert alignment_backend_status() == {'opencv_installed': False, 'nonidentity_alignment_available': False,
                                          'reason': 'opencv_not_installed'}
    result = propose_roi_alignment(png(), png(color='gray'), regions())
    assert result['diagnostics']['reason'] == 'opencv_not_installed'


def test_installed_module_alone_does_not_claim_alignment_implementation(monkeypatch):
    monkeypatch.setattr('mnc_harness.roi_alignment_proposal_v1.importlib.util.find_spec', lambda name: object())
    result = propose_roi_alignment(png(), png(color='gray'), regions())
    assert result['diagnostics']['reason'] == 'ORB_backend_not_registered'
    assert result['regions'] == [] and result['feature_alignment_implemented'] is False


def test_invalid_photo_or_reference_geometry_rejected():
    for raw in (b'', b'not-an-image'):
        with pytest.raises(ROIError):
            propose_roi_alignment(raw, png(), regions())
    for boxes in ([], [{**regions()[0], 'x': 99}], [{**regions()[0], 'id': regions()[0]['id']}] * 2):
        with pytest.raises(ROIError):
            propose_roi_alignment(png(), png(), boxes)
