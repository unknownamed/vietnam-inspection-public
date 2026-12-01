"""Synthetic geometry guards; these do not measure public/factory accuracy."""
from copy import deepcopy
import io
import random
from uuid import uuid4

from PIL import Image, ImageChops
import pytest

from mnc_harness.roi_alignment_proposal_v2 import propose_roi_alignment


def png(image):
    raw = io.BytesIO()
    image.save(raw, format='PNG')
    return raw.getvalue()


def texture(size=(160, 128)):
    rng = random.Random(731)
    return Image.frombytes('RGB', size, rng.randbytes(size[0]*size[1]*3))


def move(image, dx, dy):
    target = Image.new('RGB', image.size)
    target.paste(image, (dx, dy))
    return target


def region(**changes):
    return {'id': str(uuid4()), 'label': 'inspection', 'x': 50, 'y': 40,
            'width': 30, 'height': 20, **changes}


@pytest.mark.parametrize('dx,dy', [(7, -5), (-8, 6), (0, 9)])
def test_native_translation_preserves_size_identity_and_requires_confirmation(dx, dy):
    image = texture()
    regions = [region()]
    original = deepcopy(regions)
    result = propose_roi_alignment(png(image), png(move(image, dx, dy)), regions)
    assert result['proposal']['alignment_status'] == 'aligned', result['diagnostics']
    assert result['regions'] == [{**original[0], 'x': 50+dx, 'y': 40+dy}]
    assert regions == original
    assert result['diagnostics']['dx'] == dx and result['diagnostics']['dy'] == dy
    assert result['automatic_confirmation'] is False
    assert result['operator_confirmation_required'] is True
    assert result['inspection_ROIs_are_defect_GT'] is False
    assert result['alignment_accuracy_measured'] is False


@pytest.mark.parametrize('kind', ['rotation', 'scale', 'different', 'blank', 'repeated', 'boundary', 'outside'])
def test_unsupported_or_ambiguous_geometry_returns_no_coordinates(kind):
    image = texture()
    regions = [region()]
    if kind == 'rotation':
        target = image.rotate(3, resample=Image.Resampling.BILINEAR)
    elif kind == 'scale':
        target = image.resize((176, 140)).crop((8, 6, 168, 134))
    elif kind == 'different':
        target = ImageChops.invert(image)
    elif kind == 'blank':
        image = Image.new('RGB', image.size, 'white')
        target = move(image, 7, 0)
    elif kind == 'repeated':
        tile = texture((8, 8))
        image = Image.new('RGB', image.size)
        for x in range(0, image.width, 8):
            for y in range(0, image.height, 8):
                image.paste(tile, (x, y))
        target = ImageChops.offset(image, 3, 2)
    elif kind == 'boundary':
        target = move(image, 32, 0)
    else:
        regions = [region(x=2)]
        target = move(image, -7, 0)
    result = propose_roi_alignment(png(image), png(target), regions)
    assert result['proposal']['alignment_status'] == 'failed', result['diagnostics']
    assert result['regions'] == []
    assert not result['automatic_confirmation']


def test_changed_canvas_and_large_input_fail_closed():
    for size in ((80, 64), (1025, 128)):
        image = texture(size)
        target = move(image, 3, 2) if size[0] > 1024 else image.resize((81, 64))
        assert propose_roi_alignment(png(image), png(target), [region(x=3, y=3)])['regions'] == []


def test_exact_identity_retains_v1_behavior_even_for_low_texture():
    raw = png(Image.new('RGB', (100, 80), 'white'))
    result = propose_roi_alignment(raw, raw, [region()])
    assert result['proposal']['method'] == 'exact_canonical_RGB_identity_v1'
    assert result['proposal']['alignment_status'] == 'aligned'
    assert result['automatic_confirmation'] is False


def test_coarse_to_fine_keeps_non_grid_native_shift_with_small_lighting_change():
    image = texture((512, 384))
    target = move(ImageChops.add(image, Image.new('RGB', image.size, (1, 1, 1))), 7, -5)
    original = region()
    result = propose_roi_alignment(png(image), png(target), [original])
    assert result['regions'] == [{**original, 'x': 57, 'y': 35}], result['diagnostics']


@pytest.mark.parametrize('angle', [.25, 1, 90])
def test_small_and_large_rotations_are_not_approximated_by_translation(angle):
    image = texture()
    result = propose_roi_alignment(png(image), png(image.rotate(angle, resample=Image.Resampling.BILINEAR)), [region()])
    assert result['regions'] == []
