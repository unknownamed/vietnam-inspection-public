"""A5 AST/entry/resource boundaries only. No Torch or real child/GPU calls."""
from contextlib import contextmanager
from copy import deepcopy
import hashlib
import importlib.util
import json
from pathlib import Path
import sys
from types import CodeType,ModuleType,SimpleNamespace,FunctionType

import pytest

from mnc_harness import dfine_training as geometry
from mnc_harness import dfine_windows_runtime as runtime
from mnc_harness.adapters import dfine_windows_worker_v2 as frontend

ROOT=Path(__file__).parents[1]


def parent():
    spec=importlib.util.spec_from_file_location('_windows_fit_fixture',ROOT/'tools/run-dfine-local-fit-v2.py')
    m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);return m


def test_fit_default_and_unregistered_execution_are_inert(monkeypatch,capsys):
    m=parent();monkeypatch.setattr(m,'MANIFEST_SHA',None);monkeypatch.setattr(m,'support',lambda:pytest.fail('no lock/GPU before runtime registration'))
    assert m.main([])==0 and json.loads(capsys.readouterr().out)['state']=='not_executed'
    assert m.main(['--execute'])==2
    assert json.loads(capsys.readouterr().out)['error_code']=='dfine_windows_fit_runtime_or_source_not_registered'


def code_shape(code):
    return (code.co_code,code.co_names,code.co_varnames,tuple(code_shape(v) if type(v) is CodeType else v for v in code.co_consts))


def test_complete_a5_model_loss_optimizer_fp32_geometry_transaction_ast_unchanged():
    path=ROOT/'mnc_harness/adapters/dfine_worker_v5.py';raw=path.read_bytes()
    assert hashlib.sha256(raw).hexdigest()==frontend.A5_SHA
    original=ModuleType('_unmodified_a5_fixture');original.__file__=str(path)
    exec(compile(raw,str(path),'exec'),original.__dict__)
    before=set(sys.modules)
    value=frontend.load_a5(path,runtime=SimpleNamespace(plain=lambda p:p,native_environment=lambda owner:{'explicit_fixture':True}),owner={},site=Path('unused'))
    changed=[]
    for name,fn in original.__dict__.items():
        if type(fn) is FunctionType and name in value.__dict__ and code_shape(fn.__code__)!=code_shape(value.__dict__[name].__code__):changed.append(name)
    assert sorted(changed)==['_import_runtime','_restore_checkpoint','_runtime_environment']
    for name in ('_make_model','_criterion','_forward_loss','_optimizer','_configure_fp32_runtime','_batch','train',
            '_save_checkpoint','_restore_checkpoint','publish_training_checkpoint','_published_training_payload','predict'):
        actual=getattr(value,name)
        if name=='_restore_checkpoint':actual=next(cell.cell_contents for cell in actual.__closure__ if type(cell.cell_contents) is FunctionType and cell.cell_contents.__name__=='_restore_checkpoint')
        assert code_shape(actual.__code__)==code_shape(getattr(original,name).__code__)
    assert value.CHECKPOINT_PROTOCOL=='immutable_generation_commit_pointer_v1'
    assert 'torch' not in set(sys.modules)-before and 'torchvision' not in set(sys.modules)-before


def fake_torch(tmp_path,*,free=5*1024**3,gpu=runtime.GPU):
    calls=[];site=tmp_path/'site'
    cuda=SimpleNamespace(device_count=lambda:1,get_device_properties=lambda i:SimpleNamespace(uuid=gpu,total_memory=12282*1024**2),
        set_per_process_memory_fraction=lambda fraction,i:calls.append(('cap',fraction,i)),mem_get_info=lambda i:(free,12282*1024**2))
    torch=SimpleNamespace(__version__=runtime.TORCH,__file__=str(site/'torch/__init__.py'),cuda=cuda)
    vision=SimpleNamespace(__version__=runtime.VISION,__file__=str(site/'torchvision/__init__.py'))
    return torch,vision,site,calls


def test_six_gib_allocator_is_before_model_entry_and_physical_context_reserve(tmp_path):
    torch,vision,site,calls=fake_torch(tmp_path)
    facts=runtime.configure_allocator(torch,vision,site);calls.append('model_entry')
    assert calls[0][0]=='cap' and calls[-1]=='model_entry'
    assert facts['allocator_max_bytes']==6*1024**3 and facts['physical_reserve_bytes']==4*1024**3
    assert facts['cap_excludes_non_allocator_cuda_context_memory'] is True
    assert abs(calls[0][1]*(12282*1024**2)-6*1024**3)<1
    torch,vision,site,calls=fake_torch(tmp_path,free=4*1024**3-1)
    with pytest.raises(ValueError,match='physical_gpu_reserve_low'):runtime.configure_allocator(torch,vision,site)


@pytest.mark.parametrize('change',['uuid','version','site','devices'])
def test_no_model_entry_for_wrong_runtime_or_gpu(tmp_path,change):
    torch,vision,site,calls=fake_torch(tmp_path)
    if change=='uuid':torch.cuda.get_device_properties=lambda i:SimpleNamespace(uuid='GPU-foreign',total_memory=12282*1024**2)
    elif change=='version':torch.__version__='2.9.0+cu128'
    elif change=='site':vision.__file__=str(tmp_path/'foreign/torchvision.py')
    else:torch.cuda.device_count=lambda:2
    with pytest.raises(ValueError):runtime.configure_allocator(torch,vision,site)
    assert not calls


def test_tiny_code_stage_keeps_all_actual_train_members_and_opaque_paths(tmp_path,monkeypatch):
    m=parent();monkeypatch.setattr(m,'ASSETS',tmp_path/'dfine-windows-assets-v1')
    m.SOURCES={p:runtime.digest((ROOT/p).read_bytes()) for p in m.SOURCES}
    plan=json.loads(m.PLAN.read_bytes());bulk={str(Path(row['local_path']).resolve()):row['sha256'] for row in plan['files']}
    original_sha=m.sha
    def explicit_bulk_hash_fixture(path):return bulk.get(str(Path(path).resolve()),None) or original_sha(path)
    monkeypatch.setattr(m,'sha',explicit_bulk_hash_fixture)
    pins,train,binding=m.prepare_assets()
    assert len(train['samples'])==542 and train['member_fingerprint']==geometry.ORIGINAL_TRAIN_MEMBER_SHA256
    assert binding['train_member_fingerprint']==geometry.ORIGINAL_TRAIN_MEMBER_SHA256
    assert all(Path(row['image_path']).name==row['sample_id']+'.image' and row['effective_role']=='TRAIN' for row in train['samples'])
    assert pins['code/mnc_harness/adapters/dfine_worker.py']==frontend.A5_SHA
    assert all(runtime.file_hash(m.ASSETS/p)==pin for p,pin in pins.items())
    # A second identical stage is safe; unknown existing bytes are preserved.
    m.prepare_assets();p=m.ASSETS/'code/mnc_harness/adapters/dfine_worker.py';p.write_bytes(b'unknown')
    with pytest.raises(ValueError,match='existing_asset_changed'):m.prepare_assets()
    assert p.read_bytes()==b'unknown'


def test_real_fit_main_fake_job_stops_before_dispatch_preserving_cleanup(tmp_path,monkeypatch):
    from mnc_harness import process_runner,local_gpu_job
    m=parent();m.MANIFEST_SHA='1'*64
    monkeypatch.setattr(m,'ROOT',tmp_path/'run');monkeypatch.setattr(m,'QA',tmp_path/'qa');monkeypatch.setattr(m,'ASSETS',tmp_path/'dfine-windows-assets-v1')
    events=[];captured={};smoke=m.support()
    @contextmanager
    def private_lock():events.append('lock');yield;events.append('unlock')
    monkeypatch.setattr(smoke,'execution_lock',private_lock)
    monkeypatch.setattr(m,'support',lambda:smoke);monkeypatch.setattr(m,'metadata',lambda:m.profile())
    monkeypatch.setattr(m,'preparation_evidence',lambda:{'explicit_fixture':True})
    monkeypatch.setattr(m,'prior_lifecycle_evidence',lambda:{'explicit_fixture':True})
    manifest=json.loads(m.TRAIN.read_bytes());monkeypatch.setattr(m,'prepare_assets',lambda:({},manifest,{'explicit_fixture':True}))
    monkeypatch.setattr(m,'host_resources',lambda p:{'available_ram_bytes':20*1024**3,'disk_free_bytes':40*1024**3,'observed_monotonic':m.time.monotonic()})
    monkeypatch.setattr(smoke,'snapshot',lambda:{'gpu_uuid':runtime.GPU,'total_mib':12282,'free_mib':11000,'process_ids':[],
        'process_inventory_complete':True,'device_memory_complete':True,'per_process_memory_complete':False,'per_process_memory_bytes':None,
        'process_type_known':False,'observed_monotonic':m.time.monotonic()})
    class Job:
        job=object();evidence={}
        def start(self,args,env,cwd,memory):
            captured.update(args=args,env=env,cwd=cwd,memory=memory)
            assert args[0]==str(Path(sys._base_executable).resolve()) and args[1:4]==['-I','-S','-B'] and memory==8192
            assert args[4].endswith('dfine_windows_worker_v2.py') and args[5:] == ['--manifest',str(cwd/'manifest.json')]
            assert env['CUDA_VISIBLE_DEVICES']==runtime.GPU
            raise ValueError('dfine_windows_fixture_dispatch_boundary')
        def cleanup(self):events.append('cleanup');self.job=None;return {'cleanup_verified':True,'remaining_processes':0}
    monkeypatch.setattr(process_runner,'_WindowsJob',Job);monkeypatch.setattr(local_gpu_job,'observe_job_members',lambda c:())
    assert m.main(['--execute'])==1
    saved=json.loads(next(m.QA.glob('*.json')).read_bytes())
    assert saved['execution_attempted'] is False and saved['cleanup_verified'] is True and saved['gpu_cleanup_verified'] is True
    assert saved['training_qualified'] is saved['performance_qualified'] is False and saved['overall_verified'] is False
    assert events==['lock','cleanup','unlock'] and captured['memory']==8192
