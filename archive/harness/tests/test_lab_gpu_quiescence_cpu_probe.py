"""Pure CPU-probe recipe/transport fixtures; no SSH or process start."""
import base64
from copy import deepcopy
from dataclasses import asdict,replace
import hashlib
import importlib.util
import json
import io
from pathlib import Path
from types import SimpleNamespace

import pytest

from mnc_harness import lab_gpu_quiescence_v2 as protocol
from mnc_harness import lab_owned_worker_reap_guard as guard

PROJECT=Path(__file__).resolve().parents[1]


def load(path,name):
    spec=importlib.util.spec_from_file_location(name,PROJECT/path);value=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(value);return value


@pytest.fixture
def parent(monkeypatch):
    value=load('tools/run-lab-gpu-quiescence-cpu-probe.py','_cpu_quiescent_probe_fixture')
    monkeypatch.setattr(value,'WORKER_SHA',hashlib.sha256(value.WORKER.read_bytes()).hexdigest())
    return value


def packets(binding):
    state=SimpleNamespace(now=10.,messages={})
    def write(name,value):assert name not in state.messages;state.messages[name]=deepcopy(value)
    gp=protocol.GuardianPacer(binding,write_once=write,read_optional=state.messages.get,initial_selected_utilization=0,clock=lambda:state.now)
    def snapshot():
        return SimpleNamespace(gpu_telemetry_complete=True,boot_id=binding['boot_id'],observed_monotonic=state.now,
            gpus=[SimpleNamespace(uuid=binding['gpu_uuid'],utilization_percent=0)],gpu_processes=[])
    key=(binding['worker']['pid'],binding['worker']['uid'],binding['worker']['start_ticks'])
    def sleep(seconds):state.now=round(state.now+seconds,8);gp.observe(snapshot(),owned_gpu_keys={key})
    wp=protocol.WorkerPacer(binding,write_once=write,read_optional=state.messages.get,synchronize=lambda:None,clock=lambda:state.now,sleep=sleep)
    wp.boundary('initializing');wp.boundary('training');wp.boundary('cpu_maintenance',force=True)
    state.now+=.2;wp.boundary('training')
    return state.messages,wp.evidence(),gp.evidence()


@pytest.fixture
def completed(parent):
    old=load('tests/test_lab_runtime_metadata_probe_v2.py','_cpu_probe_retained_kernel_fixture')
    cuda=SimpleNamespace(ROOT='/tmp/mnc-harness-1015',PYTHON='/usr/bin/python3.10',
        PYTHON_SHA='a2f33a6e006989270f4340528eb61f8f97366e00a5d1b602ac8672ea44fc56ae')
    job='00000000-0000-4000-8000-2304105c0ac8';spec=parent.make_spec(cuda,guard,job)
    original=old.fixture(old.parent(),job=job,spec=spec);audit=original['post_exit_audit'];receipt=audit['receipt']
    supervisor=guard.ProcessIdentity(**receipt['worker']);child=replace(supervisor,pid=503,pgid=503,start_ticks=4002)
    receipt['owned_identity_keys'].append(list(child.key))
    last=receipt['kernel_control_last'];last['members']+=(child.pid,)
    last['cpu_affinities']+=((child.pid,(0,1,2,3)),);last['nice_values']+=((child.pid,19),);last['member_identities']+=(asdict(child),)
    binding={'job_id':job,'cwd':spec.cwd,'boot_id':'explicitCPUfixture','gpu_uuid':'GPU-CPU-FIXTURE-00000001',
        'worker':{k:getattr(child,k) for k in ('pid','uid','start_ticks','pgid')},'guardian_key':list(supervisor.key),
        'policy_sha256':spec.policy.fingerprint,'profile_sha256':hashlib.sha256(b'owned_linux_cpu_protocol_transport_only_v1').hexdigest()}
    messages,wp,gp=packets(binding)
    child_result={'identity':asdict(child),'parent_key':list(supervisor.key),'pacing':wp,'cpu_barrier_calls':4,
        'actual_cpu_maintenance_seconds':.2,'full_180_second_maintenance_timeout_tested':False,'cuda_synchronize_called':False,'cuda_drained_verified':False}
    value={'schema_version':1,'purpose':'actual_owned_linux_cpu_quiescence_transport_v1','job_id':job,'state':'cpu_transport_handshake_verified',
        'supervisor_identity':asdict(supervisor),'child_identity':asdict(child),'child_cleanup_verified':True,'boot_id':binding['boot_id'],
        'protocol_sha256':parent.PROTOCOL_SHA,'source_sha256':parent.WORKER_SHA,'actual_linux_identity_and_monotonic':True,
        'gpu_snapshot_provenance':'explicit_synthetic_CPU_fixture','child_result':child_result,'guardian_pacing':gp,'binding':binding,
        'protocol_messages':messages,**{k:False for k in ('cuda_synchronize_called','cuda_drained_verified','NVML_called','GPU_context_created',
            'model_imported','training_qualified','gpu_resume_authorized')}}
    report={'purpose':'owned_linux_cpu_quiescence_protocol_probe_v1','job_id':job,'spec':asdict(spec),'execution_attempted':True,'exit_code':0,
        'cleanup_verified':True,'ssh_closed':True,'local_sources_unchanged':True,'post_artifact_fresh_audit_verified':True,
        'training_qualified':False,'cuda_drained_verified':False,'post_exit_audit':audit,
        'retained_same_run_ledger_sha256':parent.LEDGER_SHA,'retained_same_run_ledger_post_sha256':parent.LEDGER_SHA,
        'original_ledger_unchanged':True,'source_profile':{
            'parent_sha256':'f'*64,'worker_sha256':parent.WORKER_SHA,'protocol_sha256':parent.PROTOCOL_SHA,'guard_sha256':parent.GUARD_SHA,
            'transport_sha256':parent.CUDA_SHA,'retained_cleanup_utility_sha256':parent.UTILITY_SHA}}
    def refresh():
        raw=parent.canonical(value);report['artifact']={'path':spec.cwd+'/cpu-protocol-result.json','bytes':len(raw),
            'sha256':hashlib.sha256(raw).hexdigest(),'raw_base64':base64.b64encode(raw).decode(),'value':deepcopy(value)}
    refresh();return SimpleNamespace(parent=parent,report=report,value=value,refresh=refresh)


def test_cpu_transport_completion_is_pure_and_cannot_authorize_gpu(completed,monkeypatch):
    f=completed
    monkeypatch.setattr(f.parent,'dependencies',lambda:(_ for _ in ()).throw(AssertionError('pure validator must not load local paths')))
    proof=f.parent.validate_success(f.report,guard=guard,expected_parent_sha256='f'*64)
    assert proof['completed_windows']==4 and proof['cleanup_verified'] is True
    assert proof['cuda_drained_verified'] is False and proof['gpu_sharing_qualified'] is False and proof['training_qualified'] is False


@pytest.mark.parametrize('change',['cuda_claim','wrong_child','unknown_cleanup','partial_messages','wrong_ack_hash','short_quiet','wrong_parent_pin','artifact_sha','kernel_memory','SM_claim','ledger_changed','ledger_unknown'])
def test_unknown_or_relabelled_transport_proof_is_rejected(completed,change):
    f=completed
    if change=='cuda_claim':f.value['cuda_drained_verified']=True
    elif change=='wrong_child':f.value['child_identity']['start_ticks']+=1
    elif change=='unknown_cleanup':f.report['cleanup_verified']=None
    elif change=='partial_messages':f.value['protocol_messages'].pop('quiescence-release-000004.json')
    elif change=='wrong_ack_hash':f.value['protocol_messages']['quiescence-release-000001.json']['ack_sha256']='e'*64
    elif change=='short_quiet':f.value['protocol_messages']['quiescence-release-000001.json']['quiet_last_monotonic']-=1.
    elif change=='wrong_parent_pin':f.report['source_profile']['parent_sha256']='e'*64
    elif change=='kernel_memory':f.report['post_exit_audit']['receipt']['kernel_control_last']['memory_max_bytes']=16*1024**3
    elif change=='SM_claim':f.value['gpu_snapshot_provenance']='actualGPU'
    elif change=='ledger_changed':f.report['retained_same_run_ledger_post_sha256']='e'*64
    elif change=='ledger_unknown':f.report.pop('original_ledger_unchanged')
    f.refresh()
    if change=='artifact_sha':f.report['artifact']['sha256']='e'*64
    with pytest.raises(ValueError):f.parent.validate_success(f.report,guard=guard,expected_parent_sha256='f'*64)


def test_default_parent_is_inert_before_dependency_or_output(parent,monkeypatch):
    monkeypatch.setattr(parent,'dependencies',lambda:(_ for _ in ()).throw(AssertionError('no dispatch')))
    assert parent.main([])==0


def test_recursive_active_uuid_cannot_pass_same_run_cpu_admission(parent):
    assert parent.has_active({'nested':{'active_stage_job_id':'reserved-only'}})
    assert parent.has_active({'workflow':[{'active_protected_job_id':'cpu-running'}]})
    assert not parent.has_active({'active_job_id':None,'attempts':[{'cost':553.0}]})


def test_atomic_probe_writer_exposes_no_final_placeholder_and_cleans_error_temp(tmp_path,monkeypatch):
    helper=load('tools/lab-gpu-quiescence-cpu-probe.py','_cpu_probe_private_writer_fixture')
    monkeypatch.setattr(helper.os,'O_NOFOLLOW',getattr(helper.os,'O_NOFOLLOW',0),raising=False)
    path=tmp_path/'cpu-binding.json';seen=[];original=Path.replace
    def replace(source,target):
        assert not path.exists();seen.append(source.read_bytes());return original(source,target)
    monkeypatch.setattr(Path,'replace',replace)
    helper.write_once(tmp_path,path.name,{'sequence':1})
    assert json.loads(path.read_bytes())=={'sequence':1} and seen==[helper.canonical({'sequence':1})]
    assert list(tmp_path.glob('*.tmp'))==[]
    with pytest.raises(ValueError,match='immutable_output_exists'):helper.write_once(tmp_path,path.name,{'sequence':2})
    error=OSError('explicit fixture replace failure')
    monkeypatch.setattr(Path,'replace',lambda *a:(_ for _ in ()).throw(error))
    with pytest.raises(OSError) as raised:helper.write_once(tmp_path,'cpu-child-result.json',{})
    assert raised.value is error and not (tmp_path/'cpu-child-result.json').exists() and list(tmp_path.glob('*.tmp'))==[]


def test_failed_cpu_host_or_artifact_readback_preserves_basic_cleanup(parent,tmp_path,monkeypatch):
    # Source-level finally regression: the unchanged reviewed cleanup routine
    # is retained before independent artifact and second-audit reads.
    import ast
    tree=ast.parse(Path(parent.__file__).read_bytes());function=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='execute')
    text=ast.unparse(function)
    assert text.index("report['basic_post_exit_audit']")<text.index("report['artifact']")<text.index("report['post_exit_audit']")
    assert 'report.update(base.cleanup(cuda, first, spec))' in text


@pytest.mark.parametrize('artifact_error',[False,True])
def test_real_main_upload_boundary_has_all_actual_bytes_and_retains_cleanup(parent,completed,tmp_path,monkeypatch,artifact_error):
    base,cuda,checked_guard=parent.dependencies();assert checked_guard.__name__
    monkeypatch.setattr(parent,'QA',tmp_path/'qa');uploaded={};modes={};closed=[]
    job=completed.report['job_id'];monkeypatch.setattr(parent,'uuid4',lambda:job)
    class Stream(io.BytesIO):
        def __init__(self,path):super().__init__();self.path=path
        def __enter__(self):return self
        def __exit__(self,*args):uploaded[self.path]=self.getvalue();self.close()
    class Sftp:
        def mkdir(self,path,mode):assert path.endswith('/'+job) and mode==0o700
        def file(self,path,mode):assert mode=='wx';return Stream(path)
        def chmod(self,path,mode):modes[path]=mode
        def close(self):closed.append('sftp')
    class Client:
        def open_sftp(self):return Sftp()
        def get_transport(self):return self
        def open_session(self,**kwargs):raise ValueError('explicit_fixture_stop_before_dispatch')
        def close(self):closed.append('ssh')
    def remote(client,source,*args,**kwargs):
        if source==cuda.SETUP:return {'own_uid':1015,'root':cuda.ROOT,'python_sha256':cuda.PYTHON_SHA,
            'python_version':[3,10,12],'isolated':True,'no_site':True}
        if source==cuda.POST_AUDIT:return deepcopy(completed.report['post_exit_audit'])
        assert source==parent.artifact_source(cuda)
        if artifact_error:raise ValueError('explicit_fixture_artifact_read_failed')
        return deepcopy(completed.report['artifact'])
    monkeypatch.setattr(cuda,'connect',lambda:Client());monkeypatch.setattr(cuda,'remote_json',remote)
    result=parent.execute(base,cuda,checked_guard,parent.LEDGER_SHA)
    report=json.loads(Path(result['path']).read_bytes());spec=parent.reconstruct(report['spec'],checked_guard)
    assert set(uploaded)=={spec.cwd+'/'+name for name in ('lab_owned_worker_reap_guard.py','lab_gpu_quiescence.py','lab-gpu-quiescence-cpu-probe.py','spec.json')}
    assert uploaded[spec.command.entrypoint]==parent.WORKER.read_bytes()
    assert hashlib.sha256(uploaded[spec.guardian_path]).hexdigest()==spec.guardian_sha256
    for path,pin in spec.command.readonly_file_pins:assert hashlib.sha256(uploaded[path]).hexdigest()==pin
    assert json.loads(uploaded[spec.cwd+'/spec.json'])==report['spec'] and set(modes.values())=={0o600}
    assert report['cleanup_verified'] is True and report['ssh_closed'] is True and closed==['sftp','ssh']
    assert report['original_ledger_unchanged'] is True and report['retained_same_run_ledger_post_sha256']==parent.LEDGER_SHA
    assert report['state']=='cpu_protocol_not_verified' and report.get('exit_code') is None
    assert 'verification' not in report and 'basic_post_exit_audit' in report
    if artifact_error:assert report['artifact_error_type']=='ValueError'
