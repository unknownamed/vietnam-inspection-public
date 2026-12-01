"""Opt-in bounded integer translation, using Pillow only; never confirms ROIs.

Near-identical capture appearance is required. This is not general registration:
changed lighting, perspective, scale, rotation or uncertain matches require manual
review. Fixed residual gates are engineering guards, not measured accuracy.
"""
from copy import deepcopy
import math

from PIL import Image, ImageChops, ImageFilter, ImageStat

from .manual_roi import ROIError, validate_regions
from .roi_alignment_proposal_v1 import _photo, propose_roi_alignment as identity_proposal

MAX_SHIFT = 32
MAX_SIDE = 1024
RGB_RMS_LIMIT = 3.0
EDGE_RMS_LIMIT = 4.0


def alignment_backend_status():
    return {'nonidentity_alignment_available': True, 'backend': 'Pillow_bounded_translation_v2',
            'max_shift_pixels': MAX_SHIFT, 'max_side_pixels': MAX_SIDE,
            'rotation_supported': False, 'scale_supported': False,
            'field_accuracy_measured': False, 'automatic_confirmation': False}


def _overlap(a, b, dx, dy):
    w, h = a.size
    x, y = max(0, -dx), max(0, -dy)
    right, bottom = min(w, w - dx), min(h, h - dy)
    return (a.crop((x, y, right, bottom)),
            b.crop((x + dx, y + dy, right + dx, bottom + dy)))


def _rms(a, b):
    return max(ImageStat.Stat(ImageChops.difference(a, b)).rms)


def _coarse_score(a, b, dx, dy):
    a, b = _overlap(a, b, dx, dy)
    size = (min(64, a.width), min(64, a.height))
    return _rms(a.resize(size, Image.Resampling.BILINEAR), b.resize(size, Image.Resampling.BILINEAR))


def propose_roi_alignment(reference_png, target_png, reference_regions):
    reference, pixels = _photo(reference_png)
    target, target_pixels = _photo(target_png)
    regions = validate_regions(reference_regions, reference['width'], reference['height'])
    if not regions:
        raise ROIError('roi_alignment_nonempty_reference_regions_required')
    result = identity_proposal(reference_png, target_png, regions)
    result['schema_version'] = 2
    result['diagnostics'] = alignment_backend_status()
    result['translation_alignment_implemented'] = True
    result['diagnostics']['reason'] = 'exact_identity' if result['regions'] else 'manual_review_required'
    if result['regions']:
        return result

    def fail(reason):
        result['diagnostics']['reason'] = reason
        result['proposal']['method'] = 'bounded_translation_rejected_v2'
        return result

    size = (reference['width'], reference['height'])
    if size != (target['width'], target['height']):
        return fail('same_native_dimensions_required')
    if min(size) < 64 or max(size) > MAX_SIDE:
        return fail('outside_bounded_translation_dimensions')
    a = Image.frombytes('RGB', size, pixels)
    b = Image.frombytes('RGB', size, target_pixels)
    # A blank area or a single stripe cannot establish a unique 2-D displacement.
    gray = a.convert('L')
    if (ImageStat.Stat(gray).stddev[0] < 12
            or ImageStat.Stat(ImageChops.difference(gray.crop((1, 0, size[0], size[1])),
                                                       gray.crop((0, 0, size[0]-1, size[1])))).rms[0] < 3
            or ImageStat.Stat(ImageChops.difference(gray.crop((0, 1, size[0], size[1])),
                                                       gray.crop((0, 0, size[0], size[1]-1)))).rms[0] < 3):
        return fail('insufficient_two_dimensional_texture')
    stride = max(1, math.ceil(max(size) / 256))
    grid = range(-MAX_SHIFT, MAX_SHIFT + 1, stride)
    coarse = sorted((_coarse_score(a, b, x, y), x, y) for x in grid for y in grid)
    # Keep all tied coarse peaks so repeated patterns cannot be called unique.
    candidates = set()
    for score, x, y in coarse:
        if score > coarse[0][0] + 2 and len(candidates) >= 8 * stride * stride:
            break
        for dx in range(max(-MAX_SHIFT, x-stride+1), min(MAX_SHIFT, x+stride-1)+1):
            for dy in range(max(-MAX_SHIFT, y-stride+1), min(MAX_SHIFT, y+stride-1)+1):
                candidates.add((dx, dy))
        if len(candidates) > 1024:
            return fail('ambiguous_coarse_matches')
    matches = sorted((_rms(*_overlap(a, b, x, y)), x, y) for x, y in candidates)
    score, dx, dy = matches[0]
    if score > RGB_RMS_LIMIT:
        return fail('translation_photometric_residual')
    if any(s <= RGB_RMS_LIMIT + 1 and (x, y) != (dx, dy) for s, x, y in matches[1:]):
        return fail('ambiguous_translation_matches')
    if max(abs(dx), abs(dy)) == MAX_SHIFT:
        return fail('translation_at_search_boundary')
    left, right = _overlap(a, b, dx, dy)
    if left.width * left.height < size[0] * size[1] * .8:
        return fail('insufficient_overlap')
    # Native pixels and distributed local checks prevent average similarity from
    # hiding rotation/scale/deformation of only one part of the photo.
    for x0, x1 in ((0, left.width//2), (left.width//2, left.width)):
        for y0, y1 in ((0, left.height//2), (left.height//2, left.height)):
            bounds = (x0, y0, x1, y1)
            if _rms(left.crop(bounds), right.crop(bounds)) > RGB_RMS_LIMIT:
                return fail('local_translation_inconsistent')
    if _rms(left.filter(ImageFilter.FIND_EDGES), right.filter(ImageFilter.FIND_EDGES)) > EDGE_RMS_LIMIT:
        return fail('edge_translation_inconsistent')
    shifted = deepcopy(regions)
    for region in shifted:
        region['x'] += dx
        region['y'] += dy
        if (region['x'] < 0 or region['y'] < 0
                or region['x'] + region['width'] > size[0]
                or region['y'] + region['height'] > size[1]):
            return fail('translated_ROI_outside_native_image')
    result['regions'] = validate_regions(shifted, *size)
    result['state'] = 'proposal_ready_for_operator_review'
    result['proposal'].update(method='Pillow_bounded_integer_translation_v2', alignment_status='aligned')
    result['diagnostics'].update(reason='translation_requires_operator_review', dx=dx, dy=dy,
                                 overlap_RGB_RMS=score)
    return result
