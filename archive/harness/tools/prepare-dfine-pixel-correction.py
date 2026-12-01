"""Create a versioned worker correcting the original RGB digest contract only."""
from pathlib import Path
import hashlib
import json

PROJECT = Path(__file__).resolve().parent.parent
original = PROJECT / 'mnc_harness/adapters/dfine_worker.py'
raw = original.read_bytes()
assert hashlib.sha256(raw).hexdigest() == 'be1ac33a10495ff0c23024b39e40faef7811f223a136178c9eafd0cc78f60948'
source = raw.decode('utf-8')
old = '''    # The project records decoded RGB pixel SHA as raw RGB bytes.
    if hashlib.sha256(image.tobytes()).hexdigest() != sample["decoded_pixel_sha256"]:'''
new = '''    # Original source contract: ASCII RGB:<width>x<height>: followed by raw RGB.
    header = f"RGB:{image.width}x{image.height}:".encode("ascii")
    if hashlib.sha256(header + image.tobytes()).hexdigest() != sample["decoded_pixel_sha256"]:'''
assert source.count(old) == 1
source = '# Version 2 of frozen worker be1ac33a: preserve source canonical pixel digest.\n' + source.replace(old, new)
target = PROJECT / 'mnc_harness/adapters/dfine_worker_v2.py'
if target.exists():
    assert target.read_bytes() == source.encode('utf-8')
else:
    with target.open('xb') as stream:
        stream.write(source.encode('utf-8'))
print(json.dumps({'worker_sha256': hashlib.sha256(target.read_bytes()).hexdigest(),
    'historical_source_unchanged': hashlib.sha256(original.read_bytes()).hexdigest(),
    'model_imported': False, 'gpu_used': False}))
