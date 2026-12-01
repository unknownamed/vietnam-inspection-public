"""Conservative ROI proposal fallback; no feature alignment backend is registered.

The current application environment has no OpenCV. Identical canonical RGB
pixels permit an identity proposal only. Different photos require manual ROI
review; reference coordinates are never copied merely because dimensions match.
This module starts no model, process, download or database operation.
"""
from __future__ import annotations

from copy import deepcopy
import hashlib
import importlib.util
import io

from PIL import Image

from .manual_roi import ROIError, validate_regions


def alignment_backend_status():
    """Availability is separate from implementation/qualification."""
    installed = importlib.util.find_spec('cv2') is not None
    return {'opencv_installed': installed, 'nonidentity_alignment_available': False,
            'reason': 'ORB_backend_not_registered' if installed else 'opencv_not_installed'}


def _photo(raw):
    if type(raw) is not bytes or not 0 < len(raw) <= 64 * 1024**2:
        raise ROIError('roi_alignment_bounded_canonical_PNG_required')
    try:
        with Image.open(io.BytesIO(raw)) as image:
            if (image.format != 'PNG' or image.mode != 'RGB' or getattr(image, 'n_frames', 1) != 1
                    or image.width > 8192 or image.height > 8192 or image.width * image.height > 20_000_000
                    or image.getexif().get(274) not in (None, 1)):
                raise ROIError('roi_alignment_canonical_RGB_PNG_required')
            image.load()
            pixels = image.tobytes()
            identity = {'image_sha256': hashlib.sha256(raw).hexdigest(),
                        'decoded_pixel_sha256': hashlib.sha256(('RGB:%dx%d:' % image.size).encode() + pixels).hexdigest(),
                        'width': image.width, 'height': image.height}
    except ROIError:
        raise
    except (OSError, ValueError, Image.DecompressionBombError) as error:
        raise ROIError('roi_alignment_invalid_canonical_photo') from error
    return identity, pixels


def propose_roi_alignment(reference_png, target_png, reference_regions):
    """Return a proposal compatible with ROIReferenceReviewStore.propose.

    An aligned identity proposal is still unconfirmed. A different photo,
    including a same-size rotated/translated/scaled photo, yields no regions
    until a real feature alignment backend is implemented and verified.
    """
    reference, reference_pixels = _photo(reference_png)
    target, target_pixels = _photo(target_png)
    regions = validate_regions(reference_regions, reference['width'], reference['height'])
    if not regions:
        raise ROIError('roi_alignment_nonempty_reference_regions_required')
    same = (reference['width'] == target['width'] and reference['height'] == target['height']
            and reference_pixels == target_pixels)
    backend = alignment_backend_status()
    method = 'exact_canonical_RGB_identity_v1' if same else 'nonidentity_alignment_unavailable_v1'
    return {'schema_version': 1,
            'state': 'proposal_ready_for_operator_review' if same else 'unavailable_manual_ROI_required',
            'proposal': {'method': method, 'alignment_status': 'aligned' if same else 'failed',
                         'reference_photo_sha256': reference['image_sha256'],
                         'target_photo_sha256': target['image_sha256']},
            'regions': deepcopy(regions) if same else [],
            'reference': reference, 'target': target,
            'diagnostics': {'exact_RGB_pixels_equal': same, **backend},
            'automatic_confirmation': False, 'operator_confirmation_required': True,
            'inspection_ROIs_are_defect_GT': False,
            'feature_alignment_implemented': False,
            'alignment_accuracy_measured': False}
