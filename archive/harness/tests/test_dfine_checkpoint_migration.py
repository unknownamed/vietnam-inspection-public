"""Explicit CPU-state/real small transaction fixtures; no ML import or lab."""
from array import array
import base64
from copy import deepcopy
from pathlib import Path
from types import SimpleNamespace
from uuid import uuid4

import pytest

from mnc_harness import dfine_checkpoint_migration as c
from mnc_harness.adapters import dfine_worker_v5 as worker
from test_dfine_checkpoint_transaction import store


class Tensor:
    """Only typed bytes and structural attributes; no ML implementation."""
    def __init__(self,values,code='f'):
        self.values=array(code,values);self.device=SimpleNamespace(type='cpu');self.layout='strided'
        self.dtype={'f':'torch.float32','B':'torch.uint8'}[code];self.shape=(len(values),);self.is_quantized=False
    def is_complex(self):return False
    def detach(self):return self
    def contiguous(self):return self
    def numpy(self):return self.values


TORCH=SimpleNamespace(Tensor=Tensor,strided='strided')


class Monitor:
    def __init__(self):self.calls=0
    def sample(self):self.calls+=1


@pytest.fixture
def plan():
    old={'source_commit':'fixture-original-commit','settings_sha256':worker.TrainSettings().fingerprint,
        'runtime_pins_fingerprint':'a'*64,'train_member_fingerprint':'b'*64}
    new={**old,'runtime_pins_fingerprint':c.fingerprint([{'path':c.WORKER_PATH,'sha256':c.WORKER_SHA},
        {'path':c.GEOMETRY_PATH,'sha256':c.GEOMETRY_SHA}])}
    return {'schema_version':1,'purpose':c.PLAN_PURPOSE,'training_run_id':c.RUN,'original_job_id':c.ORIGINAL_JOB,
        'original_report_sha256':c.ORIGINAL_REPORT_SHA,'inspection_report_sha256':'c'*64,'inspection_receipt_sha256':'d'*64,
        'source_checkpoint':{'path':c.ROOT+'/'+c.ORIGINAL_JOB+'/training/latest.pth','sha256':'e'*64,'bytes':751602712,
            'identity':{'inode':3},'original_sidecar':{'path':'legacy-preserved','sha256':'f'*64}},
        'old_binding':old,'new_binding':new,'runtime_registration':{'explicit_fixture':True},
        'settings_sha256':old['settings_sha256'],'cursor':{'epoch':1,'index':0},'updates':63,'committed_exposures':998,
        'precision':dict(c.PRECISION),'worker':{'path':c.WORKER_PATH,'sha256':c.WORKER_SHA},
        'assets':{'path':c.ASSETS_PATH,'sha256':c.ASSETS_SHA},'checkpoint_protocol':c.PROTOCOL,
        'original_files_modified':False,'ledger_modified':False}


@pytest.fixture
def state(plan):
    from dataclasses import asdict
    return {'schema_version':1,'purpose':'training','binding':dict(plan['old_binding']),
        'settings':asdict(worker.TrainSettings()),'model':{'weight':Tensor([.25,-0.0]),'anchors':Tensor([float('inf')])},
        'optimizer':{'state':{0:{'exp_avg':Tensor([1.,2.]),'step':Tensor([63.])}},'param_groups':[{'lr':.0001,'params':[0]}]},
        'scaler':{},'cursor':{'epoch':1,'index':0},'updates':63,'committed_exposures':998,
        'python_rng':(3,(1,2,3),None),'torch_rng':Tensor([1,2,3],'B'),'cuda_rng':[Tensor([4,5],'B')],
        'gradients_pending':False,**c.PRECISION}


def test_pure_rebind_changes_only_explicit_metadata_and_keeps_original_state(plan,state):
    original=deepcopy(state);monitor=Monitor()
    migrated,before=c.rebind_state(state,plan,TORCH,monitor)
    assert migrated['binding']==plan['new_binding'] and state['binding']==original['binding']
    assert 'checkpoint_protocol' not in state and migrated['checkpoint_protocol']==c.PROTOCOL
    proof=c.verify_reloaded_state(state,migrated,deepcopy(migrated),plan,TORCH,monitor)
    assert proof['source']==proof['after_cpu_reload']==before
    assert before['tensor_count']==6 and before['tensor_bytes']>0 and monitor.calls>20
    attestation=c.prepublication_attestation(plan,before)
    assert attestation['serialized_destination_reverified'] is False
    assert attestation['plan_sha256']==c.fingerprint(plan)
    assert 'destination' not in attestation  # No cyclic reference to its later sidecar.


@pytest.mark.parametrize('location',['model','optimizer','python_rng','torch_rng','cuda_rng','settings','cursor','scaler','precision'])
def test_reloaded_any_preserved_state_mutation_rejects(plan,state,location):
    migrated,_=c.rebind_state(state,plan,TORCH,Monitor());reloaded=deepcopy(migrated)
    if location=='model':reloaded['model']['weight'].values[0]+=.125
    elif location=='optimizer':reloaded['optimizer']['state'][0]['exp_avg'].values[0]+=.125
    elif location=='python_rng':reloaded['python_rng']=(3,(1,2,4),None)
    elif location=='torch_rng':reloaded['torch_rng'].values[0]=9
    elif location=='cuda_rng':reloaded['cuda_rng'][0].values[0]=9
    elif location=='settings':reloaded['settings']['seed']=43
    elif location=='cursor':reloaded['cursor']={'epoch':1,'index':16}
    elif location=='scaler':reloaded['scaler']={'scale':1.}
    else:reloaded['tf32_allowed']=True
    with pytest.raises(ValueError):c.verify_reloaded_state(state,migrated,reloaded,plan,TORCH,Monitor())


@pytest.mark.parametrize('field,value',[('updates',True),('committed_exposures',999),('cursor',{'epoch':1,'index':1}),
    ('original_files_modified',True),('checkpoint_protocol','legacy'),('inspection_report_sha256',None)])
def test_migration_plan_rejects_unknown_or_noncommitted_inputs(plan,field,value):
    plan[field]=value
    with pytest.raises(ValueError):c.validate_plan(plan)


def test_only_runtime_pin_binding_change_allowed(plan,state):
    plan['new_binding']['settings_sha256']='0'*64
    with pytest.raises(ValueError,match='exact_plan|runtime_binding'):c.rebind_state(state,plan,TORCH,Monitor())


def test_state_fingerprint_preserves_container_types_int_keys_and_float_bit_pattern(state):
    monitor=Monitor();original=c.fingerprint_state(c.preserved_state(state),TORCH,monitor)
    changed=deepcopy(state);changed['python_rng']=list(changed['python_rng'])
    assert c.fingerprint_state(c.preserved_state(changed),TORCH,monitor)!=original
    changed=deepcopy(state);changed['optimizer']['state']['0']=changed['optimizer']['state'].pop(0)
    assert c.fingerprint_state(c.preserved_state(changed),TORCH,monitor)!=original
    changed=deepcopy(state);changed['model']['weight'].values[1]=0.0
    assert c.fingerprint_state(c.preserved_state(changed),TORCH,monitor)!=original


def test_non_cpu_or_unknown_tensor_type_and_nonfinite_python_scalar_reject(state):
    state['model']['weight'].device.type='cuda'
    with pytest.raises(ValueError,match='plain_cpu'):c.fingerprint_state(state,TORCH,Monitor())
    state['model'].pop('weight');state['optimizer']['param_groups'][0]['lr']=float('nan')
    with pytest.raises(ValueError,match='nonfinite_scalar'):c.fingerprint_state(state,TORCH,Monitor())


def test_actual_inspection_validator_called_with_all_frozen_sources(plan,monkeypatch):
    called=[];receipt={'original_job_id':c.ORIGINAL_JOB,'training_run_id':c.RUN,'original_report_sha256':c.ORIGINAL_REPORT_SHA,
        'resume_authorized':False,'migration_performed':False,'runtime_registration':plan['runtime_registration'],
        'checkpoint':{'path':plan['source_checkpoint']['path'],'sha256':'e'*64,'bytes':751602712,
            'checkpoint_identity':plan['source_checkpoint']['identity'],'receipt':plan['source_checkpoint']['original_sidecar'],
            'internal':{'schema_version':1,'purpose':'training','gradients_pending':False,'binding':plan['old_binding'],
                'settings_sha256':plan['settings_sha256'],'cursor':plan['cursor'],'updates':63,'committed_exposures':998,**c.PRECISION}}}
    def validate(report,**kwargs):called.append(kwargs);return receipt
    report={'explicit_fixture':True,'post_exit_audit':{'checkpoint_inspection_receipt_sha256':'d'*64}}
    raw=c.canonical(report);monkeypatch.setattr(c,'INSPECTION_REPORT_SHA',c.digest(raw));monkeypatch.setattr(c,'INSPECTION_RECEIPT_SHA','d'*64)
    result=c.plan_from_inspection(report,inspection_validator=validate,guard='fixture_guard',retirement_validator='fixture_tiny',inspection_report_raw=raw)
    assert result['updates']==63 and result['inspection_report_sha256']==c.fingerprint(report)
    assert called==[{'guard':'fixture_guard','retirement_validator':'fixture_tiny','expected_helper_sha256':c.INSPECTION_HELPER_SHA,
        'expected_contract_sha256':c.INSPECTION_CONTRACT_SHA,'expected_parent_sha256':c.INSPECTION_PARENT_SHA,
        'historical_guard':None,'historical_retirement_validator':None}]
    with pytest.raises(ValueError):c.plan_from_inspection(report,inspection_validator=None,guard=None,retirement_validator=None,inspection_report_raw=raw)


def metadata(path,remote):
    raw=Path(path).read_bytes()
    return {'path':remote,'sha256':c.digest(raw),'bytes':len(raw),'value':c.parse(raw),'raw_base64':base64.b64encode(raw).decode(),
        'identity':{'device':0,'inode':Path(path).stat().st_ino,'uid':1015,'mode':'0600','nlink':1,'regular_file':True}}


@pytest.fixture
def destination(store,plan):
    job=str(uuid4());remote=c.ROOT+'/'+job+'/training'
    store.binding=plan['new_binding']
    selected=worker.publish_training_checkpoint(store.folder,lambda stream:stream.write(b'explicit fixture'),binding=store.binding,
        settings_sha256=store.settings.fingerprint,cursor=plan['cursor'],updates=63,exposures=998,migration_attestation_sha256='a'*64)
    record={'checkpoint':{k:selected[k] for k in ('path','sha256','bytes')},'payload_bytes_reverified':True}
    record['checkpoint']['path']=remote+'/checkpoints/'+Path(selected['path']).name
    for key,local in [('checkpoint_receipt',selected['receipt_path']),('checkpoint_commit',store.folder/selected['pointer']['commit']['path']),
            ('checkpoint_pointer',selected['pointer_path'])]:
        suffix='/latest.checkpoint.json' if key=='checkpoint_pointer' else '/checkpoints/'+Path(local).name
        record[key]=metadata(local,remote+suffix)
    return job,record


def test_real_small_published_generation_binds_raw_pointer_commit_sidecar_and_new_state(destination,plan):
    job,record=destination;durable=c.validate_destination(record,plan,job,'a'*64)
    assert durable['updates']==63 and durable['checkpoint_protocol']==c.PROTOCOL
    assert durable['pointer']=={k:record['checkpoint_pointer'][k] for k in ('path','sha256')}
    assert durable['commit']=={k:record['checkpoint_commit'][k] for k in ('path','sha256')}


@pytest.mark.parametrize('key',['checkpoint_pointer','checkpoint_commit','checkpoint_receipt'])
def test_each_actual_raw_metadata_pin_required(destination,plan,key):
    job,record=destination;record[key]['raw_base64']=base64.b64encode(b'{}').decode()
    with pytest.raises(ValueError,match='metadata'):c.validate_destination(record,plan,job,'a'*64)


def test_false_byte_reverification_or_foreign_private_metadata_never_admitted(destination,plan):
    job,record=destination;record['payload_bytes_reverified']=False
    with pytest.raises(ValueError):c.validate_destination(record,plan,job,'a'*64)
    record['payload_bytes_reverified']=True;record['checkpoint_commit']['identity']['uid']=0
    with pytest.raises(ValueError):c.validate_destination(record,plan,job,'a'*64)


def test_module_and_frozen_worker_import_are_inert_and_preserve_worker_pin():
    import ast
    import sys
    assert c.digest(Path(worker.__file__).read_bytes())==c.WORKER_SHA
    assert 'torch' not in sys.modules
    ast.parse(Path(c.__file__).read_text(encoding='utf-8'),feature_version=(3,10))


def test_bounded_serialization_writes_real_small_bytes_in_capped_chunks_and_checks_pressure(tmp_path):
    class Clock:
        now=0.
        def time(self):return self.now
        def sleep(self,value):self.now+=value
    monitor=Monitor();clock=Clock();raw=b'x'*(3*1024**2+5);path=tmp_path/'owned-payload'
    with path.open('wb') as stream:
        writer=c.BoundedWriter(stream,monitor,clock=clock.time,sleep=clock.sleep,rate=1024**2)
        assert writer.write(raw)==len(raw);writer.flush()
        assert writer.total==len(raw) and writer.tell()==len(raw) and clock.now>=len(raw)/1024**2
    assert path.read_bytes()==raw and monitor.calls==8


def test_short_serializer_write_does_not_publish_success():
    stream=SimpleNamespace(write=lambda raw:len(raw)-1,flush=lambda:None)
    writer=c.BoundedWriter(stream,Monitor(),clock=lambda:0,sleep=lambda _:None)
    with pytest.raises(ValueError,match='incomplete_write'):writer.write(b'fixture')
