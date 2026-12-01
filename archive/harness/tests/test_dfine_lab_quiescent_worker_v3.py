"""Pure explicit fake A5/Pacer/CUDA only. No native/model/threads/network."""
import ast
from copy import deepcopy
from pathlib import Path
from types import SimpleNamespace
from uuid import uuid4
import pytest

from mnc_harness.adapters import dfine_lab_quiescent_worker_v3 as f

ROOT=Path(__file__).resolve().parents[1]


def fixture(code=0):
    events=[];binding={'explicit_fake_binding':True};completion={'marker_published':False,'successful_entrypoint_returncode':None}
    def train():return object()
    def main():events.append('original_main_completed');return code
    worker=SimpleNamespace(train=train,main=main)
    state={'unchanged':lambda:worker.train is train,'original_train_code':train.__code__}
    class Pacer:
        def __init__(self):self.count=2;self.last={'sequence':2,'stage':'cpu_maintenance'};self.corruption=None
        def evidence(self):return {'binding':binding,'training_gate_opened':True,'completed_quiet_windows':self.count,'last_release':self.last}
        def boundary(self,stage,*,force):
            assert stage=='training' and force is True
            assert not completion['marker_published'];events.extend(['own_cuda_synchronize','fresh_training_quiet_release'])
            self.count+=1;self.last={'sequence':3,'stage':'training'}
            if self.corruption=='sequence':self.last['sequence']=2
            elif self.corruption=='stage':self.last['stage']='cpu_maintenance'
            elif self.corruption=='count':self.count=2
            return self.corruption!='not_released'
    rows=[]
    def write(name,value):
        events.append(('publish',name));rows.append((name,deepcopy(value)))
    return SimpleNamespace(worker=worker,pacer=Pacer(),state=state,binding=binding,write=write,rows=rows,events=events,completion=completion)


def run(value):return f.run_training_and_complete(value.worker,value.pacer,state=value.state,binding=value.binding,
    write_once=value.write,completion=value.completion)


@pytest.mark.parametrize('code',[0,75])
def test_successful_original_return_then_exact_new_release_then_five_key_marker(code):
    v=fixture(code);assert run(v)==code
    assert v.events==['original_main_completed','own_cuda_synchronize','fresh_training_quiet_release',
        ('publish','quiescence-compute-finished.json')]
    name,marker=v.rows[0]
    assert set(marker)=={'schema_version','purpose','binding','last_release','no_more_gpu_launches'}
    assert marker=={'schema_version':1,'purpose':'quiescent_gpu_compute_finished_v1','binding':v.binding,
        'last_release':{'sequence':3,'stage':'training'},'no_more_gpu_launches':True}
    assert v.completion['marker_published'] and v.completion['successful_entrypoint_returncode']==code
    assert v.completion['full_training_completion_claimed'] is False


@pytest.mark.parametrize('code',[1,None,False,True,74])
def test_failure_or_unknown_return_not_coerced_to_success_and_has_no_marker(code):
    v=fixture(code);assert run(v) is code
    assert v.events==['original_main_completed'] and not v.rows and not v.completion['marker_published']


@pytest.mark.parametrize('error',[RuntimeError('private error'),MemoryError(),KeyboardInterrupt(),SystemExit(75)])
def test_original_exception_identity_no_completion_or_added_sync(error):
    v=fixture()
    def original():raise error
    v.worker.main=original
    with pytest.raises(type(error)) as got:run(v)
    assert got.value is error and not v.events and not v.rows


@pytest.mark.parametrize('bad',['sequence','stage','count','not_released'])
def test_missing_fresh_matching_training_release_never_writes_marker(bad):
    v=fixture();v.pacer.corruption=bad
    with pytest.raises(ValueError,match='final_training_quiet_release_required'):run(v)
    assert not v.rows and not v.completion['marker_published']


def test_changed_original_math_or_no_training_gate_never_gets_completion_permission():
    v=fixture();v.worker.train=lambda:None
    with pytest.raises(ValueError,match='original_math_changed'):run(v)
    assert not v.rows
    v=fixture();original=v.pacer.evidence
    v.pacer.evidence=lambda:{**original(),'training_gate_opened':False}
    with pytest.raises(ValueError,match='completed_training_gates_required'):run(v)
    assert v.events==['original_main_completed'] and not v.rows


def test_publication_failure_is_not_claimed_as_completed_marker():
    v=fixture();error=OSError('not recorded')
    def fail(*args):raise error
    v.write=fail
    with pytest.raises(OSError) as got:run(v)
    assert got.value is error and v.completion['marker_published'] is False


def test_frozen_install_and_original_mathematical_objects_untouched():
    before=ast.parse((ROOT/'mnc_harness/adapters/dfine_lab_quiescent_worker_v2.py').read_bytes())
    after=ast.parse(Path(f.__file__).read_bytes())
    defs=lambda tree:{node.name:ast.dump(node,include_attributes=False) for node in tree.body if isinstance(node,(ast.FunctionDef,ast.ClassDef))}
    a,b=defs(before),defs(after)
    assert a['install']==b['install'] and a['ProgressStream']==b['ProgressStream']
    assert set(b)-set(a)=={'run_training_and_complete'}
    assert f.A5_SHA=='a5f6371291b8fd2758e13ffa64b8a3aa06252fc531915bd6c344c5578bf7ba9e'
    ast.parse(Path(f.__file__).read_bytes(),feature_version=(3,10))


@pytest.mark.parametrize('primary_kind',[None,'original_error','original_error_and_evidence_error','success_but_result_write_error'])
def test_entrypoint_calls_original_once_and_metadata_failure_does_not_replace_primary(monkeypatch,primary_kind):
    job=str(uuid4());cwd='/tmp/mnc-harness-1015/'+job;events=[];writes=[]
    identity=SimpleNamespace(uid=1015,cwd=cwd,pid=501,pgid=501,start_ticks=701)
    binding={'worker':{'pid':501,'uid':1015,'start_ticks':701,'pgid':501},'explicit_fake':True}
    primary=RuntimeError('not serialized');secondary=MemoryError()
    raw=b'def train(): pass\ndef main():\n    main_calls.append(1)\n    if primary_error is not None: raise primary_error\n    return 75\n'
    def install(worker,pacer,**kwargs):
        worker.main_calls=events;worker.primary_error=primary if primary_kind and primary_kind.startswith('original_error') else None
        return {'unchanged':lambda:True,'original_train_code':worker.train.__code__,'capture_records':[]}
    monkeypatch.setattr(f,'install',install);monkeypatch.setattr(f.os,'getpid',lambda:501)
    class Pacer:
        def __init__(self,expected,**kwargs):self.count=2;self.last={'sequence':2,'stage':'cpu_maintenance'};self.sync=kwargs['synchronize']
        def evidence(self):
            if primary_kind=='original_error_and_evidence_error':raise secondary
            return {'binding':binding,'training_gate_opened':True,'completed_quiet_windows':self.count,'last_release':self.last}
        def boundary(self,stage,*,force):self.sync();self.count+=1;self.last={'sequence':3,'stage':'training'};return True
    def publish(spec,name,value,*,producer):
        assert producer=='worker';writes.append((name,deepcopy(value)))
        if name=='quiescence-worker-result.json' and primary_kind is not None:raise secondary
    def sync():
        assert not any(name=='quiescence-compute-finished.json' for name,_ in writes)
        events.append('sync')
    guard=SimpleNamespace(read_identity=lambda pid:identity,_quiescence_read_json=lambda *a:binding,
        _runtime_bytes=lambda *a,**k:raw,_quiescence_write_once=publish)
    spec=SimpleNamespace(cwd=cwd,own_uid=1015,policy=SimpleNamespace(mode='shared_training'),
        command=SimpleNamespace(entrypoint_sha256=f.A5_SHA,entrypoint=cwd+'/worker.py',arguments=('train','--assets')))
    protocol=SimpleNamespace(binding=lambda value:value,WorkerPacer=Pacer,PURPOSE='explicit_fake_protocol')
    call=lambda:f.run_entrypoint(spec,guard=guard,torch=SimpleNamespace(cuda=SimpleNamespace(synchronize=sync)),protocol=protocol)
    if primary_kind and primary_kind.startswith('original_error'):
        with pytest.raises(RuntimeError) as got:call()
        assert got.value is primary and not any(name=='quiescence-compute-finished.json' for name,_ in writes)
    elif primary_kind=='success_but_result_write_error':
        with pytest.raises(MemoryError) as got:call()
        assert got.value is secondary
    else:
        assert call()==75
        assert [name for name,_ in writes]==['quiescence-compute-finished.json','quiescence-worker-result.json']
        assert writes[-1][1]['completion']['successful_entrypoint_returncode']==75
    assert events.count(1)==1
