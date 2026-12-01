"""Source/shape fixtures only: no packages, WSL or model run."""
import ast,hashlib,json,sys
from pathlib import Path
from types import ModuleType
import pytest

ROOT=Path(__file__).resolve().parents[1]
def subject():
    p=ROOT/'tools/run-dinov3-tiny-head-fixture.py';m=ModuleType('_DINO_CPU_fixture_source_test');m.__file__=str(p)
    exec(compile(p.read_bytes(),str(p),'exec'),m.__dict__);return m

def test_default_is_inert(monkeypatch,capsys):
    m=subject();monkeypatch.setattr(m,'execute',lambda:pytest.fail('implicit fixture execution'))
    assert m.main([])==0 and json.loads(capsys.readouterr().out)['model_or_fixture_executed'] is False
    assert all(n not in sys.modules for n in ('torch','torchvision','transformers'))

def test_supervisor_derivative_only_trusted_preload_before_unchanged_audit():
    m=subject();original=m.pinned(m.BASE);raw=m.derive_supervisor(original)
    old=ast.parse(original);new=ast.parse(raw)
    changed=[a.name for a,b in zip(old.body,new.body) if ast.dump(a,include_attributes=False)!=ast.dump(b,include_attributes=False)]
    assert changed==['_sandbox_worker']
    assert b'            import torchvision\n' in raw and b'from transformers import DINOv3ViTConfig, DINOv3ViTModel' in raw
    assert raw.count(b'worker.run(request, manifest, Path("/work"), trusted_library_roots=libraries)')==1
    assert m.pinned(m.WORKER)==(ROOT/m.WORKER[0]).read_bytes()
    assert b'event.startswith(("socket.", "ctypes."' in m.pinned(m.WORKER)

def test_changed_supervisor_rejected_before_profile_created():
    m=subject()
    with pytest.raises(ValueError,match='reviewed_supervisor_required'):m.derive_supervisor(m.pinned(m.BASE)+b'\n')

def test_staging_uses_same_head_only_explicit_tiny_wrapper_and_owned_output(tmp_path):
    m=subject();head=m.pinned(m.HEAD);request,manifest,executor=m.stage_invocation(tmp_path,head)
    staged=Path(manifest['source_root'])/'src/algorithm.py'
    assert staged.read_bytes()==head+m.FIT_WRAPPER
    assert ast.parse(m.FIT_WRAPPER).body[0].name=='fit'
    assert b"'_readonly_assets': {}" in m.FIT_WRAPPER and b'os.chdir(output_dir)' in m.FIT_WRAPPER
    assert manifest['readonly_assets']==[] and manifest['artifact'] is None
    assert len(request['samples'])==1 and request['samples'][0]['is_defect'] is False
    assert request['samples'][0]['boxes']==[] and request['phase']=='fit' and request['device']=='cpu'
    assert executor.memory_limit_mb==4096 and executor.timeout_seconds==120 and executor.max_cpu_threads==4
    assert manifest['file_hashes']['src/algorithm.py']==hashlib.sha256(staged.read_bytes()).hexdigest()

def test_missing_actual_bundle_registration_blocks_before_work(monkeypatch):
    m=subject();monkeypatch.setattr(m.os,'name','nt');monkeypatch.setattr(m,'BUNDLE_MANIFEST_SHA256',None)
    monkeypatch.setattr(m,'pinned',lambda _:pytest.fail('unregistered attempted filesystem/source work'))
    with pytest.raises(ValueError,match='completed_CPU_bundle_registration_required'):m.execute()
