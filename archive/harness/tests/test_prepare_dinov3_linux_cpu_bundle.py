"""Tiny local ZIP/FD/fake-HTTP fixtures; no packages/native/WSL are run."""
from copy import deepcopy
import hashlib,io,json,runpy,stat,sys,zipfile
from pathlib import Path
from types import ModuleType
import pytest

ROOT=Path(__file__).resolve().parents[1]

def module():
    p=ROOT/'tools/prepare-dinov3-linux-cpu-bundle.py';m=ModuleType('_explicit_DINO_CPU_builder_test');m.__file__=str(p)
    exec(compile(p.read_bytes(),str(p),'exec'),m.__dict__);return m

def test_actual_lock_exact_CPU_dependency_closure_no_Windows_native():
    m=module();raw=m.LOCK.read_bytes();assert m.sha(raw)==m.LOCK_SHA;lock=m.validate_lock(json.loads(raw))
    assert len(lock['packages'])==27 and not any('win_' in p['filename'] for p in lock['packages'])
    for role in ('base_lock','base_bundle','universal_source_lock'):
        pin=lock[role];assert m.sha((ROOT/pin['path']).read_bytes())==pin['sha256']
    from packaging.requirements import Requirement
    versions={p['name']:p['version'] for p in lock['packages']}
    for edge in lock['dependency_edges']:assert Requirement(edge['requirement']).specifier.contains(versions[edge['to']])
    assert versions['hf-xet']=='1.1.3'  # Linux's required marker differs from Windows AMD64.
    assert all(n not in sys.modules for n in ('torch','torchvision','transformers'))

@pytest.mark.parametrize('change',['Windows','url','version','cache'])
def test_bad_lock_platform_source_version_or_cache_rejected(change):
    m=module();lock=json.loads(m.LOCK.read_bytes());p=lock['packages'][0]
    if change=='Windows':p['filename']='torch-cp312-win_amd64.whl'
    elif change=='url':p['url']='https://unknown.example/torch.whl'
    elif change=='version':p['version']='2.9.0+cpu'
    else:p['cache']='runtime/os-isolation/../../bad.whl'
    with pytest.raises(ValueError):m.validate_lock(lock)

def test_budget_counts_actual_IO_and_never_accumulates_idle_burst_credit():
    m=module();now=[0.];checks=[]
    b=m.Budget(lambda:checks.append(now[0]),clock=lambda:now[0],sleep=lambda sec:now.__setitem__(0,now[0]+sec))
    b.consume(m.RATE);assert now[0]==1 and b.bytes==m.RATE
    now[0]=100.;b.consume(m.RATE);assert now[0]==101. and checks

def tiny_root(m,tmp_path,monkeypatch):
    monkeypatch.setattr(m,'ROOT',tmp_path);monkeypatch.setattr(m,'WHEELS',tmp_path/'runtime/os-isolation/new-wheels')
    m.WHEELS.mkdir(parents=True);return m.Budget(lambda:None,clock=lambda:100.,sleep=lambda _:None)

def test_large_Torch_cache_reused_and_missing_cache_never_redownloads(tmp_path,monkeypatch):
    m=module();monkeypatch.setattr(m,'ROOT',tmp_path);monkeypatch.setattr(m,'WHEELS',tmp_path/'runtime/os-isolation/new-wheels')
    source=tmp_path/'runtime/os-isolation/linux-ml-wheelhouse-v1/torch.whl';source.parent.mkdir(parents=True);source.write_bytes(b'CPU-package-fixture')
    b=m.Budget(lambda:None,clock=lambda:0.,sleep=lambda _:None);monkeypatch.setattr(b,'consume',lambda size:None)
    p={'name':'torch','filename':source.name,'cache':str(source.relative_to(tmp_path)).replace('\\','/'),'sha256':m.sha(source.read_bytes())}
    monkeypatch.setattr(m.urllib.request,'urlopen',lambda *a,**k:pytest.fail('cached Torch must never download'))
    assert m.wheel_path(p,b)==source and source.read_bytes()==b'CPU-package-fixture'
    p['cache']='runtime/os-isolation/linux-ml-wheelhouse-v1/missing.whl'
    with pytest.raises(ValueError,match='existing_CPU_Torch_cache_required'):m.wheel_path(p,b)

def test_small_official_download_is_streamed_and_hashchecked(tmp_path,monkeypatch):
    m=module();monkeypatch.setattr(m,'ROOT',tmp_path);monkeypatch.setattr(m,'WHEELS',tmp_path/'runtime/os-isolation/new-wheels');m.WHEELS.mkdir(parents=True)
    raw=b'explicit-fake-wheel';counts=[];b=m.Budget(lambda:None);monkeypatch.setattr(b,'consume',lambda size:counts.append(size))
    class Response(io.BytesIO):url='https://files.pythonhosted.org/fake.whl'
    monkeypatch.setattr(m.urllib.request,'urlopen',lambda *a,**k:Response(raw))
    p={'name':'tiny','filename':'fake.whl','url':Response.url,'sha256':m.sha(raw),'bytes':len(raw)}
    path=m.wheel_path(p,b);assert path.read_bytes()==raw and counts==[2*len(raw)]
    p['sha256']='0'*64
    with pytest.raises(ValueError,match='prepared_wheel_changed'):m.wheel_path(p,b)

def archive(rows):
    stream=io.BytesIO()
    with zipfile.ZipFile(stream,'w') as z:
        for name,raw in rows:z.writestr(name,raw)
    return zipfile.ZipFile(io.BytesIO(stream.getvalue()))

@pytest.mark.parametrize('names',[['../bad.py'],['/absolute.py'],['d/a.py','d/A.py'],['a:b.py']])
def test_member_traversal_aliases_and_ADS_rejected(names):
    m=module()
    with archive([(name,b'x') for name in names]) as z:
        with pytest.raises(ValueError):m.extraction_plan(z,set())

def test_real_raw_backslash_ZIP_and_symlink_rejected():
    m=module();out=io.BytesIO()
    with zipfile.ZipFile(out,'w') as z:z.writestr('d/a.py',b'x')
    raw=out.getvalue().replace(b'd/a.py',b'd\\a.py')
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        assert z.infolist()[0].orig_filename=='d\\a.py'
        with pytest.raises(ValueError):m.extraction_plan(z,set())
    info=zipfile.ZipInfo('link.py');info.external_attr=(stat.S_IFLNK|0o777)<<16
    with archive([(info,b'target')]) as z:
        with pytest.raises(ValueError):m.extraction_plan(z,set())

def test_purelib_empty_file_and_inert_pth_preserved_scripts_ignored():
    m=module()
    with archive([('a.data/purelib/mod.py',b''),('inert.pth',b'import untrusted'),('a.data/scripts/run',b'ignored')]) as z:
        plan,ignored=m.extraction_plan(z,set())
        assert [(item.file_size,name) for item,name in plan]==[(0,'mod.py'),(16,'inert.pth')]
        assert ignored==['a.data/scripts/run']

def test_default_inert_before_any_native_control_or_package_work(monkeypatch,capsys):
    m=module();monkeypatch.setattr(m,'execute',lambda:pytest.fail('default executed'))
    assert m.main([])==0 and json.loads(capsys.readouterr().out)=={'state':'not_executed','model_GPU_or_fixture_executed':False}
