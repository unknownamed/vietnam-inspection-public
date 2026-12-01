"""Explicit inert inspection protocol/real stdlib IO tests; no Torch or lab."""
import base64
from copy import deepcopy
import hashlib
import importlib.util
import io
import json
import os
from pathlib import Path
from types import SimpleNamespace
from uuid import uuid4
import zipfile
import pytest
from mnc_harness import dfine_checkpoint_inspection as c
from mnc_harness import lab_guard
from test_dfine_training_recovery_v2 import v2
from test_dfine_training_recovery import cpu as legacy_cpu,plan

PROJECT=Path(__file__).resolve().parent.parent

def load(path):
    spec=importlib.util.spec_from_file_location('_inspection_'+uuid4().hex,PROJECT/path)
    m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);return m

@pytest.fixture
def helper(monkeypatch):
    m=load('tools/inspect-dfine-training-checkpoint.py')
    if os.name=='nt':
        # Windows IO fixtures exercise inode/FD/ZIP semantics; Linux NOFOLLOW/UID/modes
        # remain production-only assertions and are NOT claimed proved here.
        monkeypatch.setattr(m.os,'O_NOFOLLOW',0,raising=False);monkeypatch.setattr(m.os,'O_NONBLOCK',0,raising=False)
        monkeypatch.setattr(m,'key',lambda v:(v.st_dev,v.st_ino,v.st_mode,v.st_nlink,v.st_size))
    return m

@pytest.fixture
def parent():return load('tools/run-lab-dfine-checkpoint-inspection.py')

class Clock:
    def __init__(self):self.now=0.;self.delays=[]
    def time(self):return self.now
    def sleep(self,seconds):self.delays.append(seconds);self.now+=seconds

class Observe:
    def __init__(self):self.calls=0
    def sample(self):self.calls+=1


def test_bounded_reader_real_seek_readinto_and_unspecified_tail(helper,tmp_path):
    raw=b'abcdef'*400000;p=tmp_path/'payload';p.write_bytes(raw);clock=Clock();monitor=Observe()
    with p.open('rb',buffering=0) as stream:
        reader=helper.BoundedReader(stream,monitor,rate=1024**2,clock=clock.time,sleep=clock.sleep)
        assert reader.read(1500000)==raw[:1500000]
        reader.seek(-22,2);assert reader.read()==raw[-22:]
        reader.seek(5);out=bytearray(100);assert reader.readinto(out)==100 and out==raw[5:105]
        assert clock.now>=reader.total/1024**2 and monitor.calls>=8


def test_bounded_reader_rejects_unbounded_whole_large_file(helper,tmp_path):
    p=tmp_path/'large';p.write_bytes(b'x'*(16*1024**2+1))
    with p.open('rb',buffering=0) as stream:
        with pytest.raises(ValueError,match='unspecified_read_limit'):helper.BoundedReader(stream,Observe()).read()


def zip_file(tmp_path,*,compression=zipfile.ZIP_STORED,name='archive/data.pkl'):
    path=tmp_path/'checkpoint.zip'
    with zipfile.ZipFile(path,'w',compression=compression) as z:
        z.writestr(name,b'not pickle execution');z.writestr('archive/data/0',b'x'*128)
    return path


def primitives():return SimpleNamespace(checked=lambda path:path.stat())


def test_actual_stdlib_zip_end_record_unspecified_read_is_supported(helper,tmp_path):
    path=zip_file(tmp_path);result=helper.verify_zip(path,path.stat(),primitives(),Observe())
    assert result=={'entries':2,'uncompressed_bytes':148,'crc_verified':True}

@pytest.mark.parametrize('kwargs',[{'compression':zipfile.ZIP_DEFLATED},{'name':'../data.pkl'}])
def test_actual_zip_rejects_compression_and_traversal(helper,tmp_path,kwargs):
    path=zip_file(tmp_path,**kwargs)
    with pytest.raises(ValueError,match='zip_inventory'):helper.verify_zip(path,path.stat(),primitives(),Observe())


def test_actual_zip_crc_corruption_rejected(helper,tmp_path):
    path=zip_file(tmp_path);raw=path.read_bytes().replace(b'not pickle execution',b'bad pickle execution');path.write_bytes(raw)
    with pytest.raises(zipfile.BadZipFile):helper.verify_zip(path,path.stat(),primitives(),Observe())


def test_bounded_load_passes_only_safe_flags_and_fd_proxy(helper,tmp_path):
    path=tmp_path/'payload';path.write_bytes(b'owned bytes');seen={}
    def load(reader,**kwargs):seen.update(kwargs);assert isinstance(reader,helper.BoundedReader);return reader.read(11)
    assert helper.bounded_load(path,path.stat(),primitives(),SimpleNamespace(load=load,serialization=SimpleNamespace(get_safe_globals=lambda:[])),Observe())==b'owned bytes'
    assert seen=={'map_location':'cpu','weights_only':True,'mmap':False}


def test_owned_load_detects_actual_path_replacement(helper,tmp_path):
    path=tmp_path/'payload';path.write_bytes(b'old');before=path.stat()
    def changed(reader,**kwargs):
        if os.name=='nt':
            with path.open('ab') as stream:stream.write(b'changed')
        else:
            replacement=tmp_path/'replacement';replacement.write_bytes(b'new');os.replace(replacement,path)
        return {}
    with pytest.raises(ValueError,match='load_identity_changed'):
        helper.bounded_load(path,before,primitives(),SimpleNamespace(load=changed,serialization=SimpleNamespace(get_safe_globals=lambda:[])),Observe())


def test_actual_fixed_inputs_are_pinned_and_no_resume_is_granted(parent):
    p=c.validate_inspection_inputs(parent.PROBE.read_bytes(),parent.FAILED_CPU2.read_bytes())
    assert p==c.inspection_plan() and p['resume_authorized'] is False
    assert c.fingerprint(p)=='a4b893fe99f1b4373b61579f2058b6c28b6a5f9c3ce12bafaf9408d6f2278afb'
    assert parent.INSPECTION_PLAN.read_bytes()==c.canonical(p)
    with pytest.raises(ValueError):c.validate_inspection_inputs(parent.PROBE.read_bytes()+b' ',parent.FAILED_CPU2.read_bytes())


@pytest.fixture
def inspection(v2,helper,parent,monkeypatch):
    t=v2;value=t.result;report=t.report;cwd=report['spec']['cwd'];spec=report['spec'];command=spec['command']
    monkeypatch.setattr(c,'CPU_GUARD_SHA',spec['guardian_sha256']);monkeypatch.setattr(c,'TINY_PARENT_SHA','a'*64)
    retirement=value['recovery_history']['retirement_validation'];monkeypatch.setattr(c,'RETIREMENT_PROOF_SHA',retirement['report_sha256'])
    helper_sha=hashlib.sha256(Path(helper.__file__).read_bytes()).hexdigest();contract_sha=hashlib.sha256(Path(c.__file__).read_bytes()).hexdigest()
    parent_sha=hashlib.sha256(Path(parent.__file__).read_bytes()).hexdigest()
    command.update(entrypoint=cwd+'/inspect-dfine-training-checkpoint.py',entrypoint_sha256=helper_sha,
        arguments=('--execute','--plan',cwd+'/recovery-plan.json','--plan-sha256',c.FIXED_PLAN_SHA,'--source-sha256',helper_sha,
            '--contract-sha256',contract_sha,'--inspection-plan',cwd+'/inspection-plan.json','--inspection-plan-sha256',c.fingerprint(c.inspection_plan())))
    old=dict(command['readonly_file_pins']);old.pop(cwd+'/training-recovery-contract-v2.py');old[cwd+'/checkpoint-inspection-contract.py']=contract_sha
    old.update({cwd+'/inspection-plan.json':c.fingerprint(c.inspection_plan()),cwd+'/checkpoint-journal-probe.json':c.PROBE_SHA,cwd+'/failed-cpu-v2.json':c.FAILED_CPU2_SHA})
    command['readonly_file_pins']=list(old.items());report['source_pins']={str(Path(parent.__file__)):parent_sha}
    report.update(state='protected_cpu_checkpoint_inspection_and_cleanup_verified',resume_authorized=False,inspection_plan=c.inspection_plan())
    value.update(purpose=c.RECEIPT_PURPOSE,state=c.STATE,inspection_plan=c.inspection_plan(),source_sha256=helper_sha,contract_sha256=contract_sha,
        checkpoint_deserialized=True,model_constructed=False,optimizer_constructed=False,rng_restored=False,resume_authorized=False,migration_performed=False)
    cp=value['checkpoint'];cp.update(sha256='7'*64,payload_sha256_before='7'*64,payload_sha256_after='7'*64,bytes=751602712,stale_sidecar_matches_payload=False)
    cp['checkpoint_identity'].update(device=2050,inode=58223267,mtime_ns=1792093738246292360,ctime_ns=1792093738792291211)
    cp['internal']={'schema_version':1,'purpose':'training','binding':value['binding'],'settings_sha256':value['binding']['settings_sha256'],
        'cursor':{'epoch':1,'index':0},'updates':63,'committed_exposures':998,'gradients_pending':False,**c.PRECISION}
    cp['content_inspection']={'state':'strict_cpu_weights_only_structure_and_finiteness_verified','torch_version':'2.9.1+cu128','torch_cuda_build':'12.8',
        'safe_globals':[],'default_safe_globals_cleared':True,'cuda_initialized_before':False,'cuda_initialized_after':False,
        'load_policy':{'weights_only':True,'map_location':'cpu','mmap':False,'bounded_fd_bytes_per_second':64*1024**2},
        'anchor_cache':{'shape':[1,21504,4],'valid_rows':20744,'invalid_rows':760,'positive_inf_entries':3040,'exact_source_recomputation':True},
        'model_floating_state_finite_except_exact_anchor_cache':True,'optimizer_structure_and_finite_moments_verified':True,
        'rng_structure_verified':True,'optimizer_parameter_name_alignment_claimed':False,'model_tensor_count':5,'model_schema_sha256':'8'*64}
    phase=t.audit.pop('recovery_helper_phase');phase['value']['sequence']=22;phase['value']['source_sha256']=helper_sha
    phase.update(bytes=len(c.canonical(phase['value'])),sha256=c.fingerprint(phase['value']))
    for key in list(t.audit):
        if key.startswith('recovery_runtime') or key.startswith('recovery_metadata') or key=='recovery_helper_failure':t.audit.pop(key)
    t.audit.update(inspection_helper_phase=phase,inspection_helper_failure=None,inspection_metadata_errors={})
    t.helper=helper;t.parent=parent;t.helper_sha=helper_sha;t.contract_sha=contract_sha;t.parent_sha=parent_sha
    return t


def verify(t):
    cp=t.result['checkpoint'];value={'schema_version':1,'purpose':'actual_legacy_checkpoint_digest_not_qualification','path':cp['path'],'bytes':cp['bytes'],
        'sha256':cp['sha256'],'original_sidecar_declared_sha256':c.CHECKPOINT_SHA,'sidecar_matches_payload':cp['stale_sidecar_matches_payload'],
        'resume_authorized':False,'guard_job_id':t.report['job_id']}
    t.audit.setdefault('checkpoint_digest',{'value':value,'sha256':c.fingerprint(value),'bytes':len(c.canonical(value))})
    raw=c.canonical(t.result);t.audit.update(checkpoint_inspection_receipt=deepcopy(t.result),checkpoint_inspection_result=deepcopy(t.result),
        checkpoint_inspection_receipt_raw_base64=base64.b64encode(raw).decode(),checkpoint_inspection_receipt_sha256=c.digest(raw))
    return c.validate_cpu_report(t.report,guard=lab_guard,expected_helper_sha256=t.helper_sha,expected_contract_sha256=t.contract_sha,
        expected_parent_sha256=t.parent_sha,retirement_validator=t.validator)


def test_actual_protocol_report_requires_full_typed_cpu_chain(inspection):
    assert verify(inspection)['checkpoint']['internal']['updates']==63

@pytest.mark.parametrize('change',[
    lambda t:t.result.update(resume_authorized=True),lambda t:t.result.update(checkpoint_deserialized=False),
    lambda t:t.result.pop('runtime_after'),lambda t:t.result['checkpoint'].update(payload_sha256_after='9'*64),
    lambda t:t.result['checkpoint']['internal'].update(updates=64),
    lambda t:t.result['checkpoint']['content_inspection'].update(cuda_initialized_after=True),
    lambda t:t.result['checkpoint']['content_inspection']['load_policy'].update(weights_only=False),
    lambda t:t.audit.update(inspection_metadata_errors={'inspection_helper_failure':'ValueError'}),
    lambda t:t.audit.update(inspection_helper_failure={'value':{'exception_type':'ValueError'}}),
    lambda t:t.audit.update(checkpoint_digest=None),lambda t:t.report.update(cleanup_verified=None),lambda t:t.report.update(ssh_connection_closed=False),
    lambda t:t.report['spec']['policy'].update(max_memory_psi_full_avg10=.6),
])
def test_independent_cpu_proof_mutations_fail_closed(inspection,change):
    change(inspection)
    with pytest.raises((ValueError,TypeError,KeyError)):verify(inspection)


def test_default_inert_before_tools_or_any_torch_import(helper,parent,monkeypatch,capsys):
    for module in (helper,parent):
        monkeypatch.setattr(module,'execute' if module is helper else 'tools',lambda *a:pytest.fail('executed'))
        assert module.main([])==0
        assert json.loads(capsys.readouterr().out)['state']=='not_executed'


def test_source_contains_only_safe_deserialization_recipe(helper):
    import ast
    tree=ast.parse(Path(helper.__file__).read_text(encoding='utf-8'))
    calls=[node for node in ast.walk(tree) if isinstance(node,ast.Call) and isinstance(node.func,ast.Attribute)
        and isinstance(node.func.value,ast.Name) and node.func.value.id=='torch' and node.func.attr=='load']
    assert len(calls)==1
    flags={item.arg:ast.literal_eval(item.value) for item in calls[0].keywords}
    assert flags=={'map_location':'cpu','weights_only':True,'mmap':False}
    forbidden={'set_rng_state','set_rng_state_all','get_rng_state_all','is_available','device_count','load_state_dict','add_safe_globals'}
    assert not [node for node in ast.walk(tree) if isinstance(node,ast.Attribute) and node.attr in forbidden]
