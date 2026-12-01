"""Core input/evidence regressions. Candidate tests are run only by Root.

The one real saved-head qualification has a separate explicit CLI; these tests
start no model, network, server, subprocess or experiment evaluation.
"""
import io

import pytest
from PIL import Image

from mnc_harness import thread_context25_type_v1 as core


def sample():
    image = Image.new('RGB', (128, 96), (31, 63, 127))
    out = io.BytesIO()
    image.save(out, format='PNG')
    raw = out.getvalue()
    confirmation = {'inspection_id': 'dev-thread-1', 'image_sha256': core.sha(raw),
                    'decoded_RGB_sha256': core.sha(image.tobytes()), 'image_size': [128, 96],
                    'roi_id': 'roi-1', 'inspection_revision': 3, 'roi_revision': 2,
                    'roi_xyxy': [20.25, 12.5, 60.75, 48.25], 'confirmed_by': 'reviewer',
                    'suspected_defect_roi_confirmed': True}
    confirmation['confirmation_sha256'] = core.sha(core.canonical(confirmation))
    return raw, confirmation


def test_original_fractional_GT_geometry_reproduces_saved_context_box():
    assert core.context_box([2448, 2048],
        [1085.370984, 926.1588479999999, 1272.8412720000001, 984.809472]) == [1038, 911, 1320, 1000]


def test_context_clamps_to_original_photo_and_rejects_outside_roi():
    assert core.context_box([128, 96], [0, 0, 128, 96]) == [0, 0, 128, 96]
    with pytest.raises(ValueError, match='contained_ROI'):
        core.context_box([128, 96], [-1, 0, 30, 40])


@pytest.mark.parametrize('roi', [[1, 1, 1, 2], [1, float('nan'), 2, 3], [True, 1, 2, 3]])
def test_rejects_empty_nonfinite_or_boolean_roi(roi):
    with pytest.raises(ValueError):
        core.context_box([128, 96], roi)


def test_same_pixels_crop_is_deterministic_but_revision_changes_binding():
    raw, c = sample()
    encoded, binding = core.prepare_confirmed_crop(raw, c)
    assert (encoded, binding) == core.prepare_confirmed_crop(raw, c)
    core.verify_crop_binding(binding)
    c['roi_revision'] += 1
    c['confirmation_sha256'] = core.sha(core.canonical({k:v for k,v in c.items()
                                                      if k != 'confirmation_sha256'}))
    encoded2, binding2 = core.prepare_confirmed_crop(raw, c)
    assert encoded2 == encoded
    assert binding2['binding_sha256'] != binding['binding_sha256']
    assert binding2['operator_ROI_performance_qualified'] is False
    assert binding2['original_size_matches_measured_cohort'] is False


def test_changed_photo_or_stale_confirmation_is_rejected_before_crop():
    raw, c = sample()
    with pytest.raises(ValueError, match='original_image_SHA'):
        core.prepare_confirmed_crop(raw+b'x', c)
    c['roi_revision'] += 1
    with pytest.raises(ValueError, match='confirmation_digest'):
        core.prepare_confirmed_crop(raw, c)


def test_false_confirmation_is_not_inference_authority():
    raw, c = sample()
    c['suspected_defect_roi_confirmed'] = False
    with pytest.raises(ValueError, match='confirmed_suspect_ROI'):
        core.prepare_confirmed_crop(raw, c)


def test_rehashed_wrong_crop_recipe_is_still_rejected():
    raw, c = sample()
    _, binding = core.prepare_confirmed_crop(raw, c)
    binding['context_xyxy'][0] += 1
    binding['binding_sha256'] = core.sha(core.canonical({k:v for k,v in binding.items()
                                                       if k != 'binding_sha256'}))
    with pytest.raises(ValueError, match='crop_recipe_binding'):
        core.verify_crop_binding(binding)


def test_missing_evidence_hides_interpretation_and_only_KO_VI_are_supported():
    assert core.conditional_interpretation({}, {}, language='ko', evidence=None) is None
    with pytest.raises(ValueError, match='KO_VI_only'):
        core.conditional_interpretation({}, {}, language='en', evidence=None)
