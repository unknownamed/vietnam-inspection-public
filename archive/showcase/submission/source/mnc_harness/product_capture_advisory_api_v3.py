"""Optional read-only canonical-photo advice; no model, mutation or retry.

Root composition verifies/serves the four pinned sources and appends the two JS
assets to the existing manual root page. This installer adds only the GET below.
"""
from collections import OrderedDict
import hashlib
import io
import json
import os
from pathlib import Path
import stat
from threading import Lock
from uuid import UUID
import warnings

from fastapi.responses import JSONResponse, Response
from PIL import Image

from .product_capture_advisory_v3 import analyze_registered_png_rgb
from .storage import Store

FILES = (
    'mnc_harness/product_capture_advisory_api_v3.py',
    'mnc_harness/product_capture_advisory_v3.py',
    'mnc_harness/roi_inspection_static/product-capture-advisory-v1.js',
    'mnc_harness/roi_inspection_static/product-capture-advisory-binding-v1.js',
)
MAX_BYTES = 64 * 1024**2
HEADERS = {'Cache-Control': 'no-store'}


def _plain(path):
    path = Path(path).absolute()
    for part in (path, *path.parents):
        info = part.lstat()
        if stat.S_ISLNK(info.st_mode) or getattr(info, 'st_file_attributes', 0) & 0x400:
            raise ValueError('capture_path_alias')
    return path


def _stat_key(info):
    return (info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns,
            info.st_ctime_ns, info.st_nlink, stat.S_IFMT(info.st_mode),
            getattr(info, 'st_file_attributes', 0))


def _join_key(info):
    # Windows Path.lstat ctime is creation time; CRT fstat ctime can be
    # metadata-change time. Keep ctime strict within each API, omit it only
    # when joining Path and FD identities, as in the existing team contract.
    return (info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns,
            info.st_nlink, stat.S_IFMT(info.st_mode),
            getattr(info, 'st_file_attributes', 0))


def _digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(',', ':'),
                                    ensure_ascii=False).encode()).hexdigest()


def install_capture_advisory(app, *, store, verify, source_pins):
    """Install on the existing inner manual app; caller owns source verification.

    source_pins is the exact four-file subset of Root's verified registration.
    No new Store/ROI journal is constructed, and no schema or file is written.
    A global nonblocking gate bounds decode memory to one photo at a time.
    """
    if (type(store) is not Store or app.state.store is not store
            or app.state.manual_roi.store is not store or not callable(verify)):
        raise ValueError('capture_existing_manual_store_required')
    root = Path(__file__).resolve().parents[1]
    rows = {str(Path(row['path']) if Path(row['path']).is_absolute()
                else root / row['path']): row for row in source_pins}
    if len(rows) != 4 or set(rows) != {str(root / name) for name in FILES}:
        raise ValueError('capture_exact_four_source_pins')
    expected = {
        FILES[1]: 'e9ce74403b1e769ee0c7e0a45bec85157fba9e069eacc0a51558bca987501a60',
        FILES[2]: '43533c45b34ecc8d5b44a5d75eb218d9849b8e4f244973b6191e77d158c1cb4b',
    }
    if any(rows[str(root / name)]['sha256'] != pin for name, pin in expected.items()):
        raise ValueError('capture_reuse_qualified_helper_and_display')
    if any(getattr(route, 'path', '') == '/api/product-capture-advisory/{photo}'
           for route in app.routes):
        raise ValueError('capture_already_installed')
    verify()
    gate, cache = Lock(), OrderedDict()
    images = _plain(store.images)
    if images != _plain(store.root) / 'images':
        raise ValueError('capture_existing_images_directory')

    def snapshot(photo):
        # A single read transaction observes inspection and ROI context together.
        with store._connection() as connection:
            connection.execute('BEGIN')
            row = dict(store._row(connection, photo))
            roi = connection.execute('SELECT document FROM manual_roi_state WHERE inspection_id=?',
                                     (photo,)).fetchone()
            identity = connection.execute('SELECT document FROM manual_roi_identity WHERE id=1').fetchone()
            document = json.loads(row['document'])
            context = json.loads(roi['document']) if roi else None
            binding = identity['document'] if identity else None
        if row['image_filename'] != photo + '.png' or not binding:
            raise ValueError('capture_canonical_registered_identity')
        return document, context, _digest([row, context, binding])

    @app.get('/api/product-capture-advisory/{photo}')
    def advisory(photo: str, revision: int | None = None, roi_version: int | None = None,
                 roi_sha256: str | None = None, view: str | None = None,
                 product_key: str | None = None):
        # Optional advice failure never uses the original inspection error path.
        if not gate.acquire(blocking=False):
            return Response(status_code=204, headers=HEADERS)
        try:
            if (str(UUID(photo)) != photo or len(product_key or '') > 120
                    or len(view or '') > 80 or len(roi_sha256 or '') > 64):
                raise ValueError('capture_request_binding')
            verify()
            document, context, context_pin = snapshot(photo)
            expected = (revision, roi_version, roi_sha256, view, product_key)
            has_expected = any(value is not None for value in expected)
            if (document['id'] != photo or (has_expected and (
                    any(value is None for value in expected) or context is None
                    or document['revision'] != revision or context['roi_version'] != roi_version
                    or context['roi_sha256'] != roi_sha256 or context['view'] != view
                    or context['product_key'] != product_key))):
                return Response(status_code=204, headers=HEADERS)
            width, height = document['image_width'], document['image_height']
            if (type(width) is not int or type(height) is not int or not 2 <= width <= 8192
                    or not 2 <= height <= 8192 or width * height > 20_000_000):
                raise ValueError('capture_native_geometry')
            path = _plain(images / (photo + '.png'))
            if store.image_path(photo) != path:
                raise ValueError('capture_same_registered_path')
            before = path.lstat()
            if not stat.S_ISREG(before.st_mode) or before.st_nlink != 1 or not 0 < before.st_size <= MAX_BYTES:
                raise ValueError('capture_regular_bounded_image')
            with path.open('rb') as stream:
                fd_first = os.fstat(stream.fileno())
                if _join_key(fd_first) != _join_key(before):
                    raise ValueError('capture_same_open_file')
                raw = stream.read(MAX_BYTES + 1)
                if len(raw) != before.st_size:
                    raise ValueError('capture_encoded_bounds')
                encoded = hashlib.sha256(raw).hexdigest()
                if (context is None or context['image']['image_sha256'] != encoded
                        or context['image']['width'] != width or context['image']['height'] != height):
                    raise ValueError('capture_same_original_ROI_image_identity')
                key = (encoded, width, height)
                codes = cache.get(key)
                if codes is None:
                    # Same canonical constraints as operator_store.image_identity;
                    # no normalize/convert/resave, crop or model preprocessing.
                    with warnings.catch_warnings():
                        warnings.simplefilter('error', Image.DecompressionBombWarning)
                        with Image.open(io.BytesIO(raw)) as image:
                            if (image.format != 'PNG' or image.mode != 'RGB' or image.size != (width, height)
                                    or getattr(image, 'n_frames', 1) != 1
                                    or image.getexif().get(274) not in (None, 1)):
                                raise ValueError('capture_canonical_RGB_PNG')
                            image.load()
                            result = analyze_registered_png_rgb(image.tobytes(), width=width,
                                                                height=height, registered_png=True)
                            codes = tuple(result['advisory_codes'])
                verify()
                stream.seek(0)
                final_digest = hashlib.sha256()
                remaining = MAX_BYTES + 1
                while remaining:
                    chunk = stream.read(min(1024 * 1024, remaining))
                    if not chunk:
                        break
                    remaining -= len(chunk); final_digest.update(chunk)
                fd_last = os.fstat(stream.fileno())
                path_after = _plain(path).lstat()
                if (remaining == 0 or final_digest.hexdigest() != encoded
                        or _stat_key(fd_last) != _stat_key(fd_first)
                        or _stat_key(path_after) != _stat_key(before)
                        or _join_key(fd_last) != _join_key(path_after)):
                    raise ValueError('capture_image_changed')
                if snapshot(photo)[2] != context_pin:
                    return Response(status_code=204, headers=HEADERS)
                cache[key] = codes; cache.move_to_end(key)
                while len(cache) > 32:
                    cache.popitem(last=False)
                return JSONResponse({'schema': 'product_capture_advisory_v1', 'photo': photo,
                                     'revision': document['revision'],
                                     'roi_version': context['roi_version'] if context else 0,
                                     'image_binding': encoded, 'context_binding': context_pin,
                                     'advisory_codes': list(codes)}, headers=HEADERS)
        except Exception:
            return Response(status_code=204, headers=HEADERS)
        finally:
            gate.release()
