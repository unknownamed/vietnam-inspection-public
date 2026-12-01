"""CPU-only, explicit binding migration for the inspected legacy checkpoint.

This module imports no ML package and grants no execution authority. The caller
must supply the pinned inspection validator and an actual protected CPU receipt.
The original failed reports, sidecar, payload and run ledger remain unchanged.
"""
import base64
from copy import deepcopy
from dataclasses import asdict
import hashlib
import json
import io
import math
from pathlib import PurePosixPath
import re
import struct
import time
from uuid import UUID

ROOT='/tmp/mnc-harness-1015'
RUN='00000000-0000-4000-8000-9b15371571e9'
ORIGINAL_JOB='00000000-0000-4000-8000-5b95028fe82a'
ORIGINAL_REPORT_SHA='577cd779e12555557a7d8a598a5a3fd2ab4b1bb7d7aed7423dfe57608224cdf3'
CPU_GUARD_SHA='3aa7ee2b750655e01b2cb3e3dfac9448c0e986d91ec876eddbfebc7cec09c7d0'
TINY_PARENT_SHA='edc0eb89e7bbd1c0b6a1a0ffeed1ccff93258c71b05d51cef521e8e6b4074130'
LIVE_PROOF_SHA='046022c3ac61175b54f56f34b589ffdf95c57f20c0aaa5a6898e56da25064c1e'
INSPECTION_CONTRACT_SHA='67fae3febe84b48bf09f18cfc11c4c7fc2cf7a5d489fff81e77b7dd85d94fd47'
INSPECTION_HELPER_SHA='ce24df21eb16904ef9655533837093c88d2d1c9e922fa18d3cc0eac2906f62d7'
INSPECTION_PARENT_SHA='8a8d088fe0d17626fa2437f80bb18ac2579a9f76dc83e97ff473aa9579e24fe0'
INSPECTION_REPORT_SHA='ebd6b0b45f2ef04911f4cf838b74516765c30bf6dedf9bf34eaf79f87dc76bd6'
INSPECTION_RECEIPT_SHA='3a7638b67c5b2ab7ea8f7bee35f66a7735d5da844f08889ebb4369d91efc3ebd'
WORKER_SHA='a5f6371291b8fd2758e13ffa64b8a3aa06252fc531915bd6c344c5578bf7ba9e'
GEOMETRY_SHA='410f24573e136361edd9d264e4addbd09df9cd3a4198918f5454d3a15952eef2'
ASSET_ROOT=ROOT+'/assets/dfine-transaction-v6'
ASSETS_PATH=ASSET_ROOT+'/assets.v6.json'
ASSETS_SHA='3af4aa8729d8d915492fca9bbf30cd3a75f2dd653ca96b1d88c7b62145883d11'
WORKER_PATH=ASSET_ROOT+'/code/mnc_harness/adapters/dfine_worker.py'
GEOMETRY_PATH=ASSET_ROOT+'/code/mnc_harness/dfine_training.py'
PACKAGE_PATH=ASSET_ROOT+'/code/mnc_harness/__init__.py'
PACKAGE_SHA='77372cdb1edaaf7e62ef46d5878ae7679b3c2362545fb6309cb6abc71c9ce520'
ADAPTER_PACKAGE_PATH=ASSET_ROOT+'/code/mnc_harness/adapters/__init__.py'
ADAPTER_PACKAGE_SHA='376e35761aea5a0b755d92ea959abb06afa609341ecafccf0d2e7325a122306c'
TRANSACTION_FILE_PINS=((PACKAGE_PATH,PACKAGE_SHA),(ADAPTER_PACKAGE_PATH,ADAPTER_PACKAGE_SHA),
    (WORKER_PATH,WORKER_SHA),(GEOMETRY_PATH,GEOMETRY_SHA),(ASSETS_PATH,ASSETS_SHA))
PRIMITIVES_SHA='26febd704ffd52fa1f332d3a52a4b0efea9172387886f762c0f114eb0362a22a'
PYTHON_SHA='a2f33a6e006989270f4340528eb61f8f97366e00a5d1b602ac8672ea44fc56ae'
PROTOCOL='immutable_generation_commit_pointer_v1'
FIT_PARENT_SHA='73a72b092a3c8114c800bb9f92646b2c7a4c6259894a2db8e407102a594a4260'
FIT_GUARD_SHA='856ea3cc7ead53a27ede9a3bf310b3e56ed1bb38af754f9d989eea31fcb05747'
FIT_SCOPE='dfine_x_fp32_micro1_one_optimizer_step_peak_only'
PLAN_PURPOSE='inspected_legacy_to_owned_transaction_generation_migration_v1'
ATTESTATION_PURPOSE='prepublication_checkpoint_state_equality_attestation_v1'
RECEIPT_PURPOSE='protected_cpu_checkpoint_binding_migration_v1'
STATE='checkpoint_migrated_and_reloaded_cpu_state_equal'
SHA=re.compile('[0-9a-f]{64}\\Z')
GIB=1024**3
PRECISION={'precision_policy':'full_fp32_model_loss_backward_v1','runtime_precision_override':True,
    'settings_amp_declaration':'fp16','settings_amp_controls_runtime':False,'scaler_enabled':False,
    'autocast_enabled':False,'tf32_allowed':False,'effective_grad_scaler_scale':1.0}
PRESERVED_FIELDS={'schema_version','purpose','settings','model','optimizer','scaler','cursor','updates',
    'committed_exposures','python_rng','torch_rng','cuda_rng','gradients_pending'}|set(PRECISION)


def canonical(value):return json.dumps(value,sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False).encode()
def digest(raw):return hashlib.sha256(raw).hexdigest()
def fingerprint(value):return digest(canonical(value))


def parse(raw):
    def pairs(rows):
        out={}
        for key,value in rows:
            if key in out:raise ValueError('checkpoint_migration_duplicate_json_key')
            out[key]=value
        return out
    return json.loads(raw,object_pairs_hook=pairs,parse_constant=lambda _:(_ for _ in ()).throw(ValueError('checkpoint_migration_nonfinite_json')))


def precision_matches(value):
    return type(value) is dict and all(type(value.get(k)) is type(v) and value[k]==v for k,v in PRECISION.items())


def progress(value):
    cursor=value.get('cursor') or {};epoch=cursor.get('epoch');index=cursor.get('index')
    updates=value.get('updates');exposures=value.get('committed_exposures')
    if (set(cursor)!={'epoch','index'} or any(type(v) is not int for v in (epoch,index,updates,exposures))
            or not 0<=epoch<=40 or not 0<=index<=992 or index%16 or epoch==40 and index!=0
            or updates!=63*epoch+index//16 or exposures!=998*epoch+index or updates<=0
            or value.get('purpose')!='training' or value.get('gradients_pending') is not False
            or type(value.get('schema_version')) is not int or value['schema_version']!=1):
        raise ValueError('checkpoint_migration_committed_progress_required')
    return {'cursor':dict(cursor),'updates':updates,'committed_exposures':exposures}


def validate_binding_transition(old,new):
    pins=[{'path':WORKER_PATH,'sha256':WORKER_SHA},{'path':GEOMETRY_PATH,'sha256':GEOMETRY_SHA}]
    if (type(old) is not dict or type(new) is not dict or set(old)!=set(new)
            or 'runtime_pins_fingerprint' not in old or old['runtime_pins_fingerprint']==new['runtime_pins_fingerprint']
            or new['runtime_pins_fingerprint']!=fingerprint(pins)
            or any(old[k]!=new[k] for k in old if k!='runtime_pins_fingerprint')):
        raise ValueError('checkpoint_migration_only_reviewed_runtime_binding_change_allowed')
    return new


def plan_from_inspection(report,*,inspection_validator,guard,retirement_validator,
                         inspection_report_raw,historical_guard=None,historical_retirement_validator=None):
    if not callable(inspection_validator):raise ValueError('checkpoint_migration_actual_inspection_validator_required')
    if digest(inspection_report_raw)!=INSPECTION_REPORT_SHA or parse(inspection_report_raw)!=report:
        raise ValueError('checkpoint_migration_original_inspection_bytes_required')
    receipt=inspection_validator(report,guard=guard,expected_helper_sha256=INSPECTION_HELPER_SHA,
        expected_contract_sha256=INSPECTION_CONTRACT_SHA,expected_parent_sha256=INSPECTION_PARENT_SHA,
        retirement_validator=retirement_validator,historical_guard=historical_guard,
        historical_retirement_validator=historical_retirement_validator)
    checkpoint=receipt['checkpoint'];internal=checkpoint['internal']
    if (receipt.get('original_job_id')!=ORIGINAL_JOB or receipt.get('training_run_id')!=RUN
            or receipt.get('original_report_sha256')!=ORIGINAL_REPORT_SHA or receipt.get('resume_authorized') is not False
            or receipt.get('migration_performed') is not False or not precision_matches(internal)
            or report['post_exit_audit'].get('checkpoint_inspection_receipt_sha256')!=INSPECTION_RECEIPT_SHA):
        raise ValueError('checkpoint_migration_original_inspected_identity_required')
    p=progress(internal);binding=dict(internal['binding'])
    binding['runtime_pins_fingerprint']=fingerprint([{'path':WORKER_PATH,'sha256':WORKER_SHA},{'path':GEOMETRY_PATH,'sha256':GEOMETRY_SHA}])
    value={'schema_version':1,'purpose':PLAN_PURPOSE,'training_run_id':RUN,'original_job_id':ORIGINAL_JOB,
        'original_report_sha256':ORIGINAL_REPORT_SHA,'inspection_report_sha256':digest(inspection_report_raw),
        'inspection_receipt_sha256':report['post_exit_audit']['checkpoint_inspection_receipt_sha256'],
        'source_checkpoint':{'path':checkpoint['path'],'sha256':checkpoint['sha256'],'bytes':checkpoint['bytes'],
            'identity':checkpoint['checkpoint_identity'],'original_sidecar':checkpoint['receipt']},
        'old_binding':internal['binding'],'new_binding':binding,'runtime_registration':receipt['runtime_registration'],
        'settings_sha256':internal['settings_sha256'],**p,'precision':dict(PRECISION),
        'worker':{'path':WORKER_PATH,'sha256':WORKER_SHA},'assets':{'path':ASSETS_PATH,'sha256':ASSETS_SHA},
        'checkpoint_protocol':PROTOCOL,'original_files_modified':False,'ledger_modified':False}
    return validate_plan(value)


def validate_plan(plan):
    expected={'schema_version','purpose','training_run_id','original_job_id','original_report_sha256',
        'inspection_report_sha256','inspection_receipt_sha256','source_checkpoint','old_binding','new_binding',
        'runtime_registration','settings_sha256','cursor','updates','committed_exposures','precision','worker','assets',
        'checkpoint_protocol','original_files_modified','ledger_modified'}
    cp=plan.get('source_checkpoint') or {}
    if (set(plan)!=expected or type(plan.get('schema_version')) is not int or plan['schema_version']!=1
            or plan.get('purpose')!=PLAN_PURPOSE or plan.get('training_run_id')!=RUN or plan.get('original_job_id')!=ORIGINAL_JOB
            or plan.get('original_report_sha256')!=ORIGINAL_REPORT_SHA or not precision_matches(plan.get('precision'))
            or plan.get('checkpoint_protocol')!=PROTOCOL or plan.get('original_files_modified') is not False
            or plan.get('ledger_modified') is not False or plan.get('worker')!={'path':WORKER_PATH,'sha256':WORKER_SHA}
            or plan.get('assets')!={'path':ASSETS_PATH,'sha256':ASSETS_SHA}
            or set(cp)!={'path','sha256','bytes','identity','original_sidecar'}
            or cp.get('path')!=ROOT+'/'+ORIGINAL_JOB+'/training/latest.pth' or cp.get('bytes')!=751602712
            or not all(type(s) is str and SHA.fullmatch(s) for s in (cp.get('sha256'),plan.get('inspection_report_sha256'),
                plan.get('inspection_receipt_sha256'),plan.get('settings_sha256')))
            or plan['old_binding'].get('settings_sha256')!=plan['settings_sha256']
            or plan['new_binding'].get('settings_sha256')!=plan['settings_sha256']):
        raise ValueError('checkpoint_migration_exact_plan_required')
    validate_binding_transition(plan['old_binding'],plan['new_binding'])
    progress({'schema_version':1,'purpose':'training','gradients_pending':False,**{k:plan[k] for k in ('cursor','updates','committed_exposures')}})
    return plan


def fingerprint_state(state,torch,monitor):
    """Hash exact tensor bytes and typed containers, using at most 1MiB chunks.

    Content inspection separately enforces finiteness and the source-defined +Inf
    anchor cache. This function preserves those bytes, including RNG and signed0.
    No pickle, tensor conversion to float, model construction or CUDA is used.
    """
    digestor=hashlib.sha256();counts={'tensor_count':0,'tensor_bytes':0,'container_count':0,'scalar_count':0}
    def token(raw):digestor.update(str(len(raw)).encode()+b':'+raw)
    def visit(value,depth=0):
        monitor.sample()
        if depth>64:raise ValueError('checkpoint_migration_state_depth_limit')
        if isinstance(value,torch.Tensor):
            if value.device.type!='cpu' or value.layout!=torch.strided or value.is_quantized or value.is_complex():
                raise ValueError('checkpoint_migration_plain_cpu_tensor_required')
            token(b'tensor');token(str(value.dtype).encode());token(canonical(list(value.shape)))
            # The pinned FP32/uint8/bool state mapping supports numpy buffers;
            # memoryview avoids a second whole-tensor byte allocation.
            view=memoryview(value.detach().contiguous().numpy()).cast('B')
            counts['tensor_count']+=1;counts['tensor_bytes']+=len(view)
            token(str(len(view)).encode())
            for start in range(0,len(view),1024**2):monitor.sample();digestor.update(view[start:start+1024**2])
        elif type(value) is dict:
            counts['container_count']+=1;token(b'dict');token(str(len(value)).encode())
            def label(key):
                if type(key) is str:return b's'+key.encode()
                if type(key) is int:return b'i'+str(key).encode()
                raise ValueError('checkpoint_migration_state_key_type_invalid')
            for key in sorted(value,key=label):token(label(key));visit(value[key],depth+1)
        elif type(value) in (tuple,list):
            counts['container_count']+=1;token(b'tuple' if type(value) is tuple else b'list');token(str(len(value)).encode())
            for child in value:visit(child,depth+1)
        elif value is None or type(value) in (str,int,bool,float):
            if type(value) is float:
                if not math.isfinite(value):raise ValueError('checkpoint_migration_nonfinite_scalar')
                raw=struct.pack('>d',value)
            else:raw=canonical(value)
            counts['scalar_count']+=1;token(type(value).__name__.encode());token(raw)
        else:raise ValueError('checkpoint_migration_state_type_invalid')
    if type(state) is not dict:raise ValueError('checkpoint_migration_state_mapping_required')
    visit(state)
    return {'algorithm':'typed_containers_and_exact_cpu_tensor_bytes_sha256_v1','sha256':digestor.hexdigest(),**counts}


def preserved_state(state):
    if (type(state) is not dict or not PRESERVED_FIELDS<=set(state)
            or set(state)-PRESERVED_FIELDS not in ({'binding'},{'binding','checkpoint_protocol'})
            or not precision_matches(state) or state.get('scaler')!={}):
        raise ValueError('checkpoint_migration_exact_checkpoint_state_required')
    progress(state)
    return {key:state[key] for key in PRESERVED_FIELDS}


def rebind_state(state,plan,torch,monitor):
    validate_plan(plan);preserved=preserved_state(state)
    if (set(state)!=PRESERVED_FIELDS|{'binding'} or state['binding']!=plan['old_binding']
            or fingerprint(state['settings'])!=plan['settings_sha256']
            or any(state[k]!=plan[k] for k in ('cursor','updates','committed_exposures'))):
        raise ValueError('checkpoint_migration_source_state_not_inspected_state')
    before=fingerprint_state(preserved,torch,monitor)
    migrated=dict(state);migrated['binding']=deepcopy(plan['new_binding']);migrated['checkpoint_protocol']=PROTOCOL
    after=fingerprint_state(preserved_state(migrated),torch,monitor)
    if before!=after:raise ValueError('checkpoint_migration_prepublication_state_changed')
    return migrated,before


def prepublication_attestation(plan,state_fingerprint):
    validate_plan(plan)
    return {'schema_version':1,'purpose':ATTESTATION_PURPOSE,'plan_sha256':fingerprint(plan),
        'inspection_report_sha256':plan['inspection_report_sha256'],'source_checkpoint':plan['source_checkpoint'],
        'old_binding':plan['old_binding'],'new_binding':plan['new_binding'],'checkpoint_protocol':PROTOCOL,
        'preserved_state':state_fingerprint,'allowed_changes':['binding.runtime_pins_fingerprint','checkpoint_protocol'],
        'serialized_destination_reverified':False,'original_files_modified':False,'gpu_context_created':False}


def verify_reloaded_state(original,migrated,reloaded,plan,torch,monitor):
    if (type(reloaded) is not dict or set(reloaded)!=PRESERVED_FIELDS|{'binding','checkpoint_protocol'}
            or reloaded['binding']!=plan['new_binding'] or reloaded['checkpoint_protocol']!=PROTOCOL):
        raise ValueError('checkpoint_migration_reloaded_binding_protocol_invalid')
    rows=[fingerprint_state(preserved_state(row),torch,monitor) for row in (original,migrated,reloaded)]
    if rows[0]!=rows[1] or rows[0]!=rows[2]:raise ValueError('checkpoint_migration_reloaded_state_not_bitwise_equal')
    return {'source':rows[0],'before_serialization':rows[1],'after_cpu_reload':rows[2],
        'all_preserved_fields_equal':True,'model_optimizer_rng_settings_cursor_equal':True,
        'allowed_changes':['binding.runtime_pins_fingerprint','checkpoint_protocol']}


class BoundedWriter(io.RawIOBase):
    """CPU migration serializer writes share one 64MiB/s budget and pressure watch."""
    def __init__(self,stream,monitor,*,clock=time.monotonic,sleep=time.sleep,rate=64*1024**2):
        self.stream,self.monitor,self.clock,self.sleep,self.rate=stream,monitor,clock,sleep,rate
        self.started=clock();self.total=0
    def writable(self):return True
    def write(self,buffer):
        value=memoryview(buffer).cast('B');done=0
        while done<len(value):
            block=value[done:done+1024**2];self.monitor.sample()
            delay=(self.total+len(block))/self.rate-(self.clock()-self.started)
            if delay>0:self.sleep(delay)
            self.monitor.sample();count=self.stream.write(block)
            if type(count) is not int or count!=len(block):raise ValueError('checkpoint_migration_incomplete_write')
            done+=count;self.total+=count
        return done
    def flush(self):self.stream.flush()
    def tell(self):return self.stream.tell()


def validate_metadata_record(record,*,expected_path=None):
    if type(record) is not dict or set(record)!={'path','sha256','bytes','value','raw_base64','identity'}:
        raise ValueError('checkpoint_migration_raw_metadata_required')
    raw=base64.b64decode(record['raw_base64'],validate=True);identity=record['identity']
    if (not 0<len(raw)<=16384 or record['bytes']!=len(raw) or type(record['bytes']) is not int
            or digest(raw)!=record['sha256'] or parse(raw)!=record['value']
            or expected_path is not None and record['path']!=expected_path
            or type(identity) is not dict or type(identity.get('uid')) is not int or identity['uid']!=1015 or identity.get('mode')!='0600'
            or type(identity.get('nlink')) is not int or identity['nlink']!=1 or identity.get('regular_file') is not True
            or type(identity.get('device')) is not int or identity['device']<0
            or type(identity.get('inode')) is not int or identity['inode']<=0):
        raise ValueError('checkpoint_migration_raw_metadata_identity_or_bytes_changed')
    return record['value']


def validate_destination(destination,plan,job,attestation_sha):
    if str(UUID(job))!=job:raise ValueError('checkpoint_migration_own_uuid_required')
    cwd=ROOT+'/'+job;folder=cwd+'/training';cp=destination.get('checkpoint') or {}
    pointer=validate_metadata_record(destination.get('checkpoint_pointer'),expected_path=folder+'/latest.checkpoint.json')
    generation=pointer.get('generation_id')
    if type(generation) is not str or not re.fullmatch('checkpoint-u[0-9]{8}-[0-9a-f]{32}',generation):
        raise ValueError('checkpoint_migration_generation_invalid')
    stem=folder+'/checkpoints/'+generation
    commit=validate_metadata_record(destination.get('checkpoint_commit'),expected_path=stem+'.commit.json')
    side=validate_metadata_record(destination.get('checkpoint_receipt'),expected_path=stem+'.receipt.json')
    p=progress(side)
    if (pointer.get('checkpoint_protocol')!=PROTOCOL or pointer.get('selection')!='latest'
            or pointer.get('commit')!={'path':'checkpoints/'+generation+'.commit.json',
                'sha256':destination['checkpoint_commit']['sha256'],'bytes':destination['checkpoint_commit']['bytes']}
            or commit.get('generation_id')!=generation or commit.get('checkpoint_protocol')!=PROTOCOL
            or commit.get('previous_commit') is not None or commit.get('publication_source_sha256')!=WORKER_SHA
            or commit.get('binding_sha256')!=fingerprint(plan['new_binding']) or side.get('binding')!=plan['new_binding']
            or side.get('path')!=generation+'.pth' or side.get('generation_id')!=generation
            or side.get('checkpoint_protocol')!=PROTOCOL or side.get('publication_source_sha256')!=WORKER_SHA
            or side.get('migration_attestation_sha256')!=attestation_sha or commit.get('migration_attestation_sha256')!=attestation_sha
            or not precision_matches(side) or not precision_matches(commit)
            or any(side.get(k)!=plan[k] or commit.get(k)!=plan[k] for k in ('cursor','updates','committed_exposures','settings_sha256'))
            or commit.get('gradients_pending') is not False or type(cp.get('bytes')) is not int or not (0<cp['bytes']<=2*GIB)
            or cp.get('path')!=stem+'.pth' or not SHA.fullmatch(cp.get('sha256','')) or cp['sha256']!=side.get('sha256')
            or cp['bytes']!=side.get('bytes') or destination.get('payload_bytes_reverified') is not True
            or commit.get('payload')!={'path':'checkpoints/'+generation+'.pth','sha256':cp['sha256'],'bytes':cp['bytes']}
            or commit.get('receipt')!={'path':'checkpoints/'+generation+'.receipt.json',
                'sha256':destination['checkpoint_receipt']['sha256'],'bytes':destination['checkpoint_receipt']['bytes']}):
        raise ValueError('checkpoint_migration_published_generation_binding_invalid')
    return {'path':cp['path'],'sha256':cp['sha256'],'bytes':cp['bytes'],
        'receipt':{k:destination['checkpoint_receipt'][k] for k in ('path','sha256')},
        'pointer':{k:destination['checkpoint_pointer'][k] for k in ('path','sha256')},
        'commit':{k:destination['checkpoint_commit'][k] for k in ('path','sha256')},
        'checkpoint_protocol':PROTOCOL,'binding':plan['new_binding'],'settings_sha256':plan['settings_sha256'],
        **p,'purpose':'training','gradients_pending':False,**PRECISION}


def validate_parent_approval(value,plan,job):
    """Explicit trusted parent authority, never model/HTTP supplied metadata."""
    required={'schema_version','purpose','approved_by','job_id','training_run_id','plan_sha256','binding',
        'runtime_registration','fit_parent_sha256','fit_guard_sha256','fit_parent_report_sha256','fit_job_id',
        'fit_receipt_sha256','fit_numeric_sha256','fit_sidecar_sha256','fit_validators_run','training_resume_authorized'}
    if (FIT_PARENT_SHA is None or FIT_GUARD_SHA is None or set(value)!=required
            or type(value.get('schema_version')) is not int or value['schema_version']!=1
            or value.get('purpose')!='trusted_parent_after_actual_new_worker_fit_and_cpu_inspection_v1'
            or value.get('approved_by')!='reviewed_fixed_migration_parent'
            or value.get('job_id')!=job or str(UUID(job))!=job or value.get('training_run_id')!=RUN
            or value.get('plan_sha256')!=fingerprint(plan) or value.get('binding')!=plan['new_binding']
            or value.get('runtime_registration')!=plan['runtime_registration']
            or value.get('fit_parent_sha256')!=FIT_PARENT_SHA or value.get('fit_guard_sha256')!=FIT_GUARD_SHA
            or value.get('fit_validators_run')!=['fit_result_verified','numeric_result_verified']
            or value.get('training_resume_authorized') is not False
            or any(type(value.get(k)) is not str or not SHA.fullmatch(value[k]) for k in
                ('fit_parent_report_sha256','fit_receipt_sha256','fit_numeric_sha256','fit_sidecar_sha256'))
            or str(UUID(value.get('fit_job_id','')))!=value['fit_job_id']):
        raise ValueError('checkpoint_migration_actual_new_fit_parent_approval_required')
    return value


def validate_fit_approval_bytes(raw,approval,plan,*,fit_guard):
    """Bind the retained actual fit body and typed OS cleanup to parent authority.

    The pinned parent independently calls BOTH reviewed fit validators before
    issuing this authority. This server-side check retains their actual raw
    receipt/numeric/sidecar hashes and cleanup; it does not load probe weights.
    """
    value=parse(raw);spec_value=dict(value['spec']);command=dict(spec_value.pop('command'))
    registration=fit_guard.LinuxRuntimeRegistration(**command['runtime_registration'])
    command['runtime_registration']=registration;command['arguments']=tuple(command['arguments'])
    command['readonly_file_pins']=tuple(tuple(row) for row in command['readonly_file_pins'])
    spec=fit_guard.JobSpec(**{**spec_value,'policy':fit_guard.GuardPolicy(**spec_value['policy'])},command=fit_guard.ReviewedCommand(**command))
    audit=value.get('post_exit_audit') or {};receipt=audit.get('receipt') or {};binding=plan['new_binding']
    expected={'fit_receipt':'fit_receipt_sha256','numeric_diagnostics':'fit_numeric_sha256','checkpoint_receipt':'fit_sidecar_sha256'}
    for key,pin in expected.items():
        row=audit.get(key) or {}
        if (type(row.get('bytes')) is not int or not 0<row['bytes']<=256*1024
                or row.get('sha256')!=approval[pin] or fingerprint(row.get('value'))!=row['sha256']):
            raise ValueError('checkpoint_migration_actual_fit_raw_artifacts_required')
    fit=audit['fit_receipt']['value'];numeric=audit['numeric_diagnostics']['value'];side=audit['checkpoint_receipt']['value']
    snapshot_value=audit['snapshot']
    snapshot=fit_guard.ResourceSnapshot(**{**snapshot_value,'gpus':tuple(fit_guard.GpuState(**row) for row in snapshot_value.get('gpus',())),
        'gpu_processes':tuple(fit_guard.GpuProcess(**row) for row in snapshot_value.get('gpu_processes',()))})
    if (audit.get('unit_inactive') is not True or audit.get('guardian_identity_absent') is not True
            or audit.get('cgroup_members')!=[]):
        raise ValueError('checkpoint_migration_actual_fit_cleanup_facts_required')
    cleanup=fit_guard.finalize_cleanup(receipt,unit_inactive=audit.get('unit_inactive'),cgroup_members=audit.get('cgroup_members'),
        gpu_processes=snapshot.gpu_processes,guardian_identity_absent=audit.get('guardian_identity_absent'),gpu_telemetry_complete=snapshot.gpu_telemetry_complete)
    now=audit.get('observed_monotonic');pins=dict(command['readonly_file_pins'])
    if (digest(raw)!=approval['fit_parent_report_sha256'] or value.get('job_id')!=approval['fit_job_id']
            or value.get('state')!='fit_probe_and_cleanup_verified' or type(value.get('exit_code')) is not int or value['exit_code']!=0
            or value.get('cleanup_verified') is not True or value.get('fit_probe_verified') is not True
            or value.get('model_loaded') is not True or value.get('gpu_used') is not True
            or value.get('ssh_connection_closed',value.get('ssh_closed')) is not True
            or value.get('expected_binding')!=binding or spec.job_id!=value['job_id']
            or spec.command.entrypoint!=WORKER_PATH or spec.command.entrypoint_sha256!=WORKER_SHA
            or spec.command.fit_probe_scope!=FIT_SCOPE or registration.__dict__!=plan['runtime_registration']
            or spec.guardian_sha256!=FIT_GUARD_SHA or pins.get(ASSETS_PATH)!=ASSETS_SHA
            or command['arguments'][0]!='fit-probe' or '--resume' in command['arguments']
            or receipt.get('state')!='worker_succeeded' or cleanup['cleanup_verified'] is not True
            or audit.get('unit_inactive') is not True or audit.get('guardian_identity_absent') is not True
            or audit.get('cgroup_members')!=[]
            or snapshot.gpu_telemetry_complete is not True or audit.get('proc_scan_complete') is not True
            or audit.get('source_pins_unchanged') is not True or audit.get('owned_cwd_processes')!=[]
            or type(now) not in (int,float) or not math.isfinite(now) or not -.1<=now-snapshot.observed_monotonic<=2
            or not precision_matches(fit) or not precision_matches(numeric) or not precision_matches(side)
            or fit.get('binding')!=binding or side.get('binding')!=binding or numeric.get('binding')!=binding
            or fit.get('fit_passed') is not True or fit.get('checkpoint_roundtrip') is not True
            or fit.get('probe_weights_must_not_initialize_full_training') is not True
            or side.get('purpose')!='fit_probe_discarded' or side.get('updates')!=1 or side.get('committed_exposures')!=2
            or numeric.get('phase')!='probe_completed' or numeric.get('successful_optimizer_steps')!=1
            or numeric.get('fit_probe_exposures')!=2 or numeric.get('automatic_overflow_retries')!=0
            or numeric.get('nonfinite_loss_replacement_used') is not False
            or audit.get('failure_details') is not None):
        raise ValueError('checkpoint_migration_actual_new_fit_body_or_cleanup_changed')
    return value


def validate_result(value,plan,job):
    validate_plan(plan);cwd=ROOT+'/'+job;proof=value.get('state_equality') or {};att=value.get('prepublication_attestation') or {}
    approval=value.get('approval') or {};validate_parent_approval(approval,plan,job)
    raw=base64.b64decode(att.get('raw_base64',''),validate=True)
    before=proof.get('source')
    if (type(value.get('schema_version')) is not int or value['schema_version']!=1 or value.get('purpose')!=RECEIPT_PURPOSE
            or value.get('state')!=STATE or value.get('job_id')!=job or value.get('training_run_id')!=RUN
            or value.get('original_job_id')!=ORIGINAL_JOB or value.get('plan')!=plan or value.get('plan_sha256')!=fingerprint(plan)
            or value.get('approval_sha256')!=fingerprint(approval)
            or value.get('source_checkpoint')!=plan['source_checkpoint'] or value.get('old_binding')!=plan['old_binding']
            or value.get('new_binding')!=plan['new_binding'] or value.get('inspection_report_sha256')!=plan['inspection_report_sha256']
            or value.get('inspection_receipt_sha256')!=plan['inspection_receipt_sha256']
            or not 0<len(raw)<=16384 or att.get('path')!=cwd+'/migration-state-attestation.json'
            or att.get('bytes')!=len(raw) or digest(raw)!=att.get('sha256') or parse(raw)!=att.get('value')
            or att['value']!=prepublication_attestation(plan,before)
            or type(before) is not dict or before.get('algorithm')!='typed_containers_and_exact_cpu_tensor_bytes_sha256_v1'
            or not SHA.fullmatch(before.get('sha256','')) or any(type(before.get(k)) is not int or before[k]<=0
                for k in ('tensor_count','tensor_bytes','container_count','scalar_count'))
            or proof.get('before_serialization')!=before or proof.get('after_cpu_reload')!=before
            or proof.get('all_preserved_fields_equal') is not True or proof.get('model_optimizer_rng_settings_cursor_equal') is not True
            or proof.get('allowed_changes')!=['binding.runtime_pins_fingerprint','checkpoint_protocol']
            or value.get('migration_completed') is not True or value.get('torch_cpu_imported') is not True
            or value.get('worker_io_hash_adapter')!='migration_bounded_owned_fd_sha256_v1'
            or value.get('transaction_file_pins_verified')!=[list(row) for row in TRANSACTION_FILE_PINS]
            or value.get('source_payload_sha256_before')!=plan['source_checkpoint']['sha256']
            or value.get('source_payload_sha256_after')!=plan['source_checkpoint']['sha256']
            or any(value.get(k) is not False for k in ('original_files_modified','original_report_modified','run_ledger_modified',
                'model_architecture_imported','model_constructed','optimizer_constructed','rng_restored','gpu_context_created','training_resume_authorized'))):
        raise ValueError('checkpoint_migration_complete_bitwise_state_receipt_required')
    durable=validate_destination(value.get('destination') or {},plan,job,att['sha256'])
    if value.get('durable_checkpoint')!=durable:raise ValueError('checkpoint_migration_durable_generation_changed')
    for name in ('runtime_before','runtime_after'):
        runtime=value.get(name) or {};registration=plan['runtime_registration']
        if (runtime.get('state')!='full_exact_inventory_and_sha256_verified' or runtime.get('registration')!=registration
                or runtime.get('file_count')!=registration['file_count'] or runtime.get('site_bytes')!=registration['site_bytes']
                or runtime.get('tree_sha256')!=registration['tree_sha256']
                or type(runtime.get('directory_count')) is not int or runtime['directory_count']<=0):
            raise ValueError('checkpoint_migration_whole_runtime_before_after_required')
    io_policy=value.get('hash_io_policy') or {};gap=io_policy.get('observed_max_pressure_gap_seconds')
    if (io_policy.get('bytes_per_second')!=64*1024**2 or io_policy.get('host_memory_reserve_bytes')!=32*GIB
            or io_policy.get('max_memory_psi_full_avg10')!=.5 or io_policy.get('io_priority_idle_verified') is not True
            or type(io_policy.get('pressure_checks')) is not int or io_policy['pressure_checks']<=0
            or type(gap) not in (int,float) or not math.isfinite(gap) or not 0<=gap<=2):
        raise ValueError('checkpoint_migration_actual_io_pressure_controls_required')
    return value


def validate_kernel_controls(receipt,spec,guard):
    """Validate recorded kernel readbacks, never a declared admission boolean."""
    guardian=guard.ProcessIdentity(**receipt['guardian'])
    for name in ('kernel_control_initial','kernel_control_last','kernel_control_cleanup'):
        row=dict(receipt.get(name) or {})
        row['members']=tuple(row.get('members',()))
        row['cpu_affinities']=tuple((pid,tuple(cores)) for pid,cores in row.get('cpu_affinities',()))
        row['nice_values']=tuple(tuple(pair) for pair in row.get('nice_values',()))
        row['member_identities']=tuple(guard.ProcessIdentity(**value) for value in row.get('member_identities',()))
        row['retired_members']=tuple(row.get('retired_members',()))
        control=guard.CgroupEvidence(**row)
        if (guard._control_reasons(control,spec.policy,now=control.observed_monotonic,
                expected_unit=spec.unit,expected_main_pid=guardian.pid)
                or control.path!=guardian.cgroup or set(control.members)!={i.pid for i in control.member_identities}
                or any(i.uid!=spec.own_uid or i.cwd!=spec.cwd or i.cgroup!=guardian.cgroup
                    or list(i.key) not in receipt.get('owned_identity_keys',[]) for i in control.member_identities)
                or name!='kernel_control_last' and control.members!=(guardian.pid,)):
            raise ValueError('checkpoint_migration_actual_kernel_limits_required')


def validate_cpu_report(report,*,guard,fit_guard,inspection_validator,retirement_validator,
                        historical_guard,historical_retirement_validator,expected_helper_sha256,
                        expected_contract_sha256,expected_parent_sha256):
    """Recompute the actual CPU recipe/raw state proof/typed external cleanup."""
    if any(type(s) is not str or not SHA.fullmatch(s) for s in
            (expected_helper_sha256,expected_contract_sha256,expected_parent_sha256)):
        raise ValueError('checkpoint_migration_reviewed_sources_required')
    job=report.get('job_id')
    if type(job) is not str or str(UUID(job))!=job:raise ValueError('checkpoint_migration_actual_cpu_uuid_required')
    cwd=ROOT+'/'+job;plan=report.get('migration_plan') or {};validate_plan(plan)
    inspection_raw=base64.b64decode(report.get('inspection_parent_report_raw_base64',''),validate=True)
    if not 0<len(inspection_raw)<=4*1024**2 or digest(inspection_raw)!=plan['inspection_report_sha256']:
        raise ValueError('checkpoint_migration_actual_inspection_raw_required')
    derived=plan_from_inspection(parse(inspection_raw),inspection_validator=inspection_validator,guard=guard,
        retirement_validator=retirement_validator,historical_guard=historical_guard,
        historical_retirement_validator=historical_retirement_validator,inspection_report_raw=inspection_raw)
    if derived!=plan:raise ValueError('checkpoint_migration_plan_not_actual_cpu_inspection')
    approval=report.get('migration_approval') or {};validate_parent_approval(approval,plan,job)
    fit_raw=base64.b64decode(report.get('fresh_fit_parent_report_raw_base64',''),validate=True)
    validate_fit_approval_bytes(fit_raw,approval,plan,fit_guard=fit_guard)
    spec_value=dict(report['spec']);command=dict(spec_value.pop('command'))
    command['arguments']=tuple(command['arguments']);command['readonly_file_pins']=tuple(tuple(row) for row in command['readonly_file_pins'])
    spec=guard.JobSpec(**{**spec_value,'policy':guard.GuardPolicy(**spec_value['policy'])},command=guard.ReviewedCommand(**command))
    expected_policy=guard.GuardPolicy(shared_authorized_ref=spec.policy.shared_authorized_ref,mode='cpu',
        max_runtime_seconds=900,lease_ttl_seconds=15,host_memory_reserve_bytes=32*GIB)
    expected_pins={cwd+'/checkpoint-migration-contract.py':expected_contract_sha256,
        cwd+'/inspection-helper.py':INSPECTION_HELPER_SHA,cwd+'/checkpoint-inspection-contract.py':INSPECTION_CONTRACT_SHA,
        cwd+'/finalize-lab-runtime-permissions.py':PRIMITIVES_SHA,cwd+'/live-guard-validator.py':TINY_PARENT_SHA,
        cwd+'/historical-retirement-guard.py':'baae81accdf0b78eb759f2d4a3e509cf2e6fd71c872f3830702e2ddb6392e756',
        cwd+'/historical-retirement-validator.py':'ee97eba17b9443dd1724467144eb314a58b39fcd754d99730bb6d0362f8c0a35',
        cwd+'/migration-plan.json':fingerprint(plan),cwd+'/migration-approval.json':fingerprint(approval),
        cwd+'/inspection-parent-report.json':plan['inspection_report_sha256'],
        cwd+'/fresh-fit-parent-report.json':approval['fit_parent_report_sha256'],
        cwd+'/original-training-report.json':ORIGINAL_REPORT_SHA,cwd+'/fresh-fit-guard.py':FIT_GUARD_SHA,
        **dict(TRANSACTION_FILE_PINS)}
    audit=report.get('post_exit_audit') or {};value=audit.get('checkpoint_migration_receipt')
    raw=base64.b64decode(audit.get('checkpoint_migration_receipt_raw_base64',''),validate=True)
    if (report.get('state')!='protected_cpu_checkpoint_migration_and_cleanup_verified' or report.get('cleanup_verified') is not True
            or report.get('execution_attempted') is not True or report.get('ssh_connection_closed') is not True
            or type(report.get('exit_code')) is not int or report['exit_code']!=0 or report.get('training_run_id')!=RUN
            or report.get('original_training_report_sha256')!=ORIGINAL_REPORT_SHA
            or report.get('original_files_modified') is not False or report.get('run_ledger_modified') is not False
            or spec.job_id!=job or spec.own_uid!=1015 or spec.cwd!=cwd or spec.approved_root!=ROOT or spec.gpu_uuid is not None
            or spec.guardian_path!=cwd+'/lab_owned_worker_reap_guard.py' or spec.guardian_sha256!=CPU_GUARD_SHA
            or spec.policy!=expected_policy or spec.command.runtime_registration is not None
            or spec.command.python_executable!='/usr/bin/python3.10' or spec.command.python_sha256!=PYTHON_SHA
            or spec.command.entrypoint!=cwd+'/migrate-dfine-training-checkpoint.py' or spec.command.entrypoint_sha256!=expected_helper_sha256
            or dict(spec.command.readonly_file_pins)!=expected_pins or len(spec.command.readonly_file_pins)!=len(expected_pins)
            or spec.command.arguments!=('--execute','--plan',cwd+'/migration-plan.json','--plan-sha256',fingerprint(plan),
                '--approval-sha256',fingerprint(approval),'--source-sha256',expected_helper_sha256,'--contract-sha256',expected_contract_sha256)
            or not 0<len(raw)<=1024**2 or digest(raw)!=audit.get('checkpoint_migration_receipt_sha256')
            or type(value) is not dict or parse(raw)!=value or value!=audit.get('checkpoint_migration_result') or value.get('source_sha256')!=expected_helper_sha256
            or value.get('contract_sha256')!=expected_contract_sha256 or audit.get('post_metadata_fresh_audit_verified') is not True
            or audit.get('migration_metadata_errors')!={} or audit.get('migration_metadata_readback_error_type') is not None
            or audit.get('migration_helper_failure') is not None
            or sum(sha==expected_parent_sha256 and str(path).replace('\\','/').endswith('/tools/run-lab-dfine-checkpoint-migration.py')
                for path,sha in (report.get('source_pins') or {}).items())!=1):
        raise ValueError('checkpoint_migration_actual_protected_cpu_report_required')
    validate_result(value,plan,job)
    g=audit.get('receipt') or {};snapshot_value=audit['snapshot']
    identities=[guard.ProcessIdentity(**g[name]) for name in ('guardian','worker')]
    snapshot=guard.ResourceSnapshot(**{**snapshot_value,'gpus':tuple(guard.GpuState(**row) for row in snapshot_value.get('gpus',())),
        'gpu_processes':tuple(guard.GpuProcess(**row) for row in snapshot_value.get('gpu_processes',()))})
    now=audit.get('observed_monotonic')
    if (g.get('job_id')!=job or g.get('state')!='worker_succeeded' or g.get('guardian_sha256')!=CPU_GUARD_SHA
            or type(g.get('worker_exit_code')) is not int or g['worker_exit_code']!=0 or g.get('policy_sha256')!=spec.policy.fingerprint
            or audit.get('unit_inactive') is not True or audit.get('guardian_identity_absent') is not True or audit.get('cgroup_members')!=[]
            or audit.get('owned_cwd_processes')!=[] or audit.get('proc_scan_complete') is not True or audit.get('source_pins_unchanged') is not True
            or snapshot.gpu_telemetry_complete is not True or type(now) not in (int,float) or not math.isfinite(now)
            or not -.1<=now-snapshot.observed_monotonic<=2
            or any(i.uid!=1015 or i.cwd!=cwd or list(i.key) not in g.get('owned_identity_keys',[]) or not i.cgroup.endswith('/'+spec.unit)
                or any(type(v) is not int or v<=0 for v in (i.pid,i.start_ticks,i.pgid)) for i in identities)
            or identities[1].pgid!=identities[1].pid
            or guard.finalize_cleanup(g,unit_inactive=True,cgroup_members=[],gpu_processes=snapshot.gpu_processes,
                guardian_identity_absent=True,gpu_telemetry_complete=True)['cleanup_verified'] is not True):
        raise ValueError('checkpoint_migration_actual_typed_cleanup_required')
    validate_kernel_controls(g,spec,guard)
    phase=audit.get('migration_helper_phase') or {};body=phase.get('value') or {}
    if (body.get('phase')!='completed' or body.get('sequence')!=24 or body.get('job_id')!=job
            or body.get('source_sha256')!=expected_helper_sha256 or phase.get('sha256')!=fingerprint(body)
            or phase.get('bytes')!=len(canonical(body)) or type(body.get('elapsed_wall_seconds')) not in (int,float)
            or not math.isfinite(body['elapsed_wall_seconds']) or body['elapsed_wall_seconds']<0):
        raise ValueError('checkpoint_migration_complete_helper_phase_required')
    return value
