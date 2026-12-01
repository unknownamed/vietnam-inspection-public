"""Pure retained verifier registration/FD checks; no model or WSL run."""
import hashlib,subprocess,sys
from pathlib import Path
from types import ModuleType
import pytest

ROOT=Path(__file__).resolve().parents[1]
def subject():
    path=ROOT/'tools/verify-dinov3-tiny-head-fixture.py';module=ModuleType('_DINO_CPU_retained_replay_test');module.__file__=str(path)
    exec(compile(path.read_bytes(),str(path),'exec'),module.__dict__);return module

def test_constructor_recreates_actual_fingerprint_without_process_or_model(monkeypatch):
    m=subject()
    def forbidden(*a,**k):pytest.fail('retained verifier started a process')
    monkeypatch.setattr(subprocess,'run',forbidden);monkeypatch.setattr(subprocess,'Popen',forbidden)
    provider=m.retained_provider(m.load_launcher())
    assert provider.ml_bundle.manifest_sha256=='2670955b1e7140f8e6e177f747a3882640a3accf300c3175fcdd7572e77d6841'
    assert provider.supervisor_sha256==m.DERIVED_SHA256
    assert provider.readiness()['ml_runtime_registered'] is True
    assert all(n not in sys.modules for n in ('torch','torchvision','transformers'))

def test_checked_metadata_and_opaque_artifact_are_pinned_without_import(tmp_path):
    m=subject();p=tmp_path/'opaque.bin';raw=b'not_deserialized';p.write_bytes(raw);pin=hashlib.sha256(raw).hexdigest()
    assert m.checked(p,pin)==raw and m.checked(p,pin,retain=False)==len(raw)
    with pytest.raises(ValueError,match='bounded_single_file_required'):m.checked(p,pin,limit=1)
    with pytest.raises(ValueError,match='frozen_bytes_changed'):m.checked(p,'0'*64)

def test_retained_actual_invocation_hashes_are_independent_fixed_literals():
    m=subject()
    assert m.REQUEST_SHA256=='c0db434a9211c1241c5766a91e280a52dec319f2ebe0b9bfb070b1865274bf33'
    assert m.MANIFEST_SHA256=='cc9580847a6d7bb7d0d233b8e85a2cc45e0d5a3df93f4fc9fc97f737032d629c'
