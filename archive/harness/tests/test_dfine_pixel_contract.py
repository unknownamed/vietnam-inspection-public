"""Data-only RGB digest regression; no Torch/model import or execution.

The source generator inspect_original at prepare_solidair_manifest.py:177
hashes ASCII ``RGB:<width>x<height>:`` then native RGB bytes, without EXIF
transposition or resizing. The registered original pins remain immutable.
"""

import hashlib
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
from uuid import uuid4

from PIL import Image
import pytest


ROOT = Path(__file__).resolve().parent.parent
RGB_THREE_PIXELS = bytes([255, 0, 0, 0, 255, 0, 0, 0, 255])
CANONICAL_3X1 = "683266e7e01c15b252faf9d9d33ce27536fe8caf93201c537d5c1674b0cfa2a9"
RAW_RGB_ONLY = "87a1a8a4e141150682ce4fa7bc6bc131af71dddf1f1a2f5b7cf5d86e70938a20"
CANONICAL_1X3 = "e2229ea1781172e595c041151d859ed8ce1bc4f1d30b7ab6e81fe47b7cd34667"


def pin(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


@pytest.fixture
def worker():
    path = ROOT / "mnc_harness/adapters/dfine_worker_v2.py"
    spec = importlib.util.spec_from_file_location("dfine_pixel_contract_" + uuid4().hex, path)
    module = importlib.util.module_from_spec(spec);sys.modules[spec.name] = module;spec.loader.exec_module(module)
    return module


def sample_file(tmp_path, *, size=(3, 1), orientation=None):
    path = tmp_path / ("0" * 64 + ".image")
    with Image.frombytes("RGB", size, RGB_THREE_PIXELS) as image:
        options = {}
        if orientation is not None:
            exif = Image.Exif();exif[274] = orientation;options["exif"] = exif
        image.save(path, format="PNG", **options)
    return dict(image_path=str(path), image_sha256=pin(path), decoded_pixel_sha256=CANONICAL_3X1,
                width=size[0], height=size[1])


def test_original_three_pixel_digest_fixture_is_fixed():
    # Both geometry and the precise prefix are part of the original contract.
    assert hashlib.sha256(b"RGB:3x1:" + RGB_THREE_PIXELS).hexdigest() == CANONICAL_3X1
    assert hashlib.sha256(RGB_THREE_PIXELS).hexdigest() == RAW_RGB_ONLY
    assert hashlib.sha256(b"RGB:1x3:" + RGB_THREE_PIXELS).hexdigest() == CANONICAL_1X3
    assert len({CANONICAL_3X1, RAW_RGB_ONLY, CANONICAL_1X3}) == 3


def test_actual_v2_photo_accepts_source_canonical_three_pixels(worker, tmp_path):
    sample = sample_file(tmp_path);before = Path(sample["image_path"]).read_bytes()
    image = worker._photo(sample)
    try:assert image.mode == "RGB" and image.size == (3, 1) and image.tobytes() == RGB_THREE_PIXELS
    finally:image.close()
    assert Path(sample["image_path"]).read_bytes() == before


def test_raw_only_digest_is_rejected_even_when_image_bytes_and_size_match(worker, tmp_path):
    sample = sample_file(tmp_path);sample["decoded_pixel_sha256"] = RAW_RGB_ONLY
    with pytest.raises(ValueError, match="dfine_decoded_pixels_changed"):worker._photo(sample)


def test_equal_raw_pixels_with_different_geometry_have_different_canonical_digest(worker, tmp_path):
    sample = sample_file(tmp_path, size=(1, 3))
    with pytest.raises(ValueError, match="dfine_decoded_pixels_changed"):worker._photo(sample)
    sample["decoded_pixel_sha256"] = CANONICAL_1X3
    image = worker._photo(sample)
    try:assert image.size == (1, 3) and image.tobytes() == RGB_THREE_PIXELS
    finally:image.close()


def test_source_contract_does_not_auto_rotate_exif_or_resize(worker, tmp_path):
    sample = sample_file(tmp_path, orientation=6)
    with Image.open(sample["image_path"]) as source:assert source.getexif()[274] == 6
    image = worker._photo(sample)
    try:assert image.size == (3, 1) and image.tobytes() == RGB_THREE_PIXELS
    finally:image.close()


def test_existing_byte_and_dimension_guards_are_preserved(worker, tmp_path):
    sample = sample_file(tmp_path);sample["width"] = 2
    with pytest.raises(ValueError, match="dfine_image_dimensions_changed"):worker._photo(sample)
    sample["width"] = 3;sample["image_sha256"] = "0" * 64
    with pytest.raises(ValueError, match="dfine_image_bytes_changed"):worker._photo(sample)


def test_v2_is_exact_digest_correction_and_original_registry_source_unchanged():
    original = ROOT / "mnc_harness/adapters/dfine_worker.py"
    corrected = ROOT / "mnc_harness/adapters/dfine_worker_v2.py"
    records = ROOT / "configs/data/solidair-surface-v1.records.json"
    manifest = ROOT / "configs/data/solidair-surface-v1.manifest.json"
    before = {str(path): pin(path) for path in (original, corrected, records, manifest)}
    assert before[str(original)] == "be1ac33a10495ff0c23024b39e40faef7811f223a136178c9eafd0cc78f60948"
    assert before[str(corrected)] == "83ad4bfff67231ac0e851d4d389aa733622bec7efa8eb68a06ece0ce3654d3a7"
    assert before[str(records)] == "00492fb2bb9308dc045f54cbae68e93cc5478e939104b1f381421d15c9b2dc95"
    raw = original.read_text(encoding="utf-8")
    old = '''    # The project records decoded RGB pixel SHA as raw RGB bytes.
    if hashlib.sha256(image.tobytes()).hexdigest() != sample["decoded_pixel_sha256"]:'''
    new = '''    # Original source contract: ASCII RGB:<width>x<height>: followed by raw RGB.
    header = f"RGB:{image.width}x{image.height}:".encode("ascii")
    if hashlib.sha256(header + image.tobytes()).hexdigest() != sample["decoded_pixel_sha256"]:'''
    assert raw.count(old) == 1
    assert corrected.read_text(encoding="utf-8") == "# Version 2 of frozen worker be1ac33a: preserve source canonical pixel digest.\n" + raw.replace(old, new)
    rows = json.loads(records.read_bytes())
    assert sum(row["effective_role"] == "TRAIN" for row in rows) == 542
    assert sum(row["effective_role"] == "DEV" for row in rows) == 175
    assert all(row["original_split"] == {"TRAIN": "train", "DEV": "validation"}[row["effective_role"]] for row in rows)
    assert before == {str(path): pin(path) for path in (original, corrected, records, manifest)}


def test_import_of_corrected_worker_loads_no_ml_package():
    source = "import sys;import mnc_harness.adapters.dfine_worker_v2;assert not ({'torch','torchvision','numpy','transformers'} & sys.modules.keys())"
    result = subprocess.run([sys.executable, "-B", "-c", source], cwd=ROOT, capture_output=True, text=True, timeout=10)
    assert result.returncode == 0, result.stderr
