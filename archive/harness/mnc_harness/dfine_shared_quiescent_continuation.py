"""Trusted same-run450 continuation; source-only until actual warmup registered.

The original SM observation deficit stays unknown. New authority is a distinct
reviewed aggregate/drained-window profile, not an invented per-PID sample.
"""
from __future__ import annotations
import ast
import hashlib
import json
from pathlib import Path
import sys
from types import ModuleType

CORE='tools/run-lab-dfine-train-v5.py'
CORE_SHA='1462272b3f213ef49d8da08b855b55b7f66cdc05d66167c274e95395a99f75c5'
OLD='mnc_harness/dfine_safe_yield_continuation.py'
OLD_SHA='b76a397037829e8ff20e806f4174c243d92c444621afb598e38dc7e10338b3d2'
SELF='mnc_harness/dfine_shared_quiescent_continuation.py'
WRAPPER='tools/run-lab-dfine-train-quiescent.py'
GUARD='profiles/dfine-shared-quiescent-v2/mnc_harness/lab_training_guard_v5.py'
GUARD_SHA='b190026bb06ad4d66d6bec86813cc6d50fe7fbcfc142169d13c5c447cbcbdae0'
PROTOCOL='mnc_harness/lab_gpu_quiescence_v2.py'
PROTOCOL_SHA='fffb37fcb4cd3f8ea29104ee9494b5beac9dc16853e5272d83c840b3e1b5995b'
FRONTEND='mnc_harness/adapters/dfine_lab_quiescent_worker_v2.py'
FRONTEND_SHA='e55e071bb0b2e72e714818a4a839c2cc3cc0d8bea962715ae7ff72828562a84b'
CPU_VALIDATOR='tools/run-lab-gpu-quiescence-cpu-probe-v2.py'
CPU_VALIDATOR_SHA='d0de89a4e4df736911bddf44a6371e4376c68c84c9d38da00f72124d65dc7a32'
CPU_REPORT='qa-output/lab-gpu-quiescence-cpu-probe/00000000-0000-4000-8000-18784699ba63.json'
CPU_REPORT_SHA='8c5d12644b723fc597e94b1c1ba285e0fba7932322600146fcb2388e7142b74d'
CPU_FAILED='qa-output/lab-gpu-quiescence-cpu-probe/root-preconnect-failure-c174.json'
CPU_FAILED_SHA='128999f17f8c7f577a365eba7f7f7d40b255c6c125c5e7b603c00b1b731b5ad2'
WARMUP_PARENT='tools/run-lab-quiescent-cuda-smoke-v2.py'
WARMUP_PARENT_SHA='78721efad17a12127a7c8a8a5d43b0c11bfac0503ce473b6697369ae3021c5df'
WARMUP_WORKER='tools/lab-quiescent-cuda-smoke-v1.py'
WARMUP_WORKER_SHA='6328dc0c9a319b5858b5e3367a22c9f2a50a36c73d7025c7ab28e4d4e2d9aceb'
CPU450='qa-output/dfine-observability-generation/00000000-0000-4000-8000-2f522fcf6d72.json'
CPU450_SHA='6b104154778985296e25a136e03be98203ba494893d2a2cb7d0745a67753304c'
HISTORY='qa-output/dfine-shared-quiescent-v1/history-before.json'
HISTORY_SHA='08f700a9f7afdf393c9349373acf2fb88587708f9ec5eb0e24846ac1052dea12'
FAILED_WARMUP='qa-output/lab-quiescent-cuda-smoke-v1/00000000-0000-4000-8000-178b98fe412d.json'
FAILED_WARMUP_SHA='655f2940b50cb14bc41db995d50fceec2056cc676fef7c2e69ea17e01e16cd4d'
FAILED_WARMUP_EXIT='qa-output/lab-quiescent-cuda-smoke-v1/00000000-0000-4000-8000-178b98fe412d-external-exit-audit.json'
FAILED_WARMUP_EXIT_SHA='69fe056529f84515b5157721710e9a6a69630559ce0001180eb158e84d108935'
PURPOSE='verified_quiescent_safety_observation_generation_predecessor_v1'


def require(ok,code):
    if ok is not True:raise ValueError('dfine_quiescent_'+code)
def canonical(value):return json.dumps(value,ensure_ascii=False,sort_keys=True,separators=(',',':'),allow_nan=False).encode()
def digest(raw):return hashlib.sha256(raw).hexdigest()


def old(root):
    path=Path(root)/OLD;raw=path.read_bytes();require(digest(raw)==OLD_SHA,'frozen_history_validator_changed')
    value=ModuleType('_quiescent_preserved_safe_history');value.__file__=str(path);sys.modules[value.__name__]=value
    exec(compile(raw,str(path),'exec'),value.__dict__);return value


def module(root,path,pin,name):return old(root).module(root,path,pin,name)
def read(root,path,pin,limit=8*1024**2):return old(root).read_pin(Path(root)/path,pin,limit)


def profile_value(root,*,warmup_report=None):
    rows={'core':CORE,'continuation':SELF,'wrapper':WRAPPER,'guardian':GUARD,'protocol':PROTOCOL,'frontend':FRONTEND,
        'prior_continuation':OLD,'cpu_validator':CPU_VALIDATOR,'cpu_protocol_report':CPU_REPORT,'warmup_parent':WARMUP_PARENT,
        'warmup_worker':WARMUP_WORKER,'qualified_cpu450':CPU450,'original_history':HISTORY,'cpu_prelaunch_failure':CPU_FAILED,
        'prior_failed_warmup':FAILED_WARMUP,'prior_warmup_external_exit':FAILED_WARMUP_EXIT}
    return {'schema_version':1,'purpose':'reviewed_same_run_aggregate_quiescent_training_v1',
        **{key:{'path':path,'sha256':digest((Path(root)/path).read_bytes())} for key,path in rows.items()},
        'warmup_report':warmup_report,'same_training_run_id':old(root).RUN,'identity_sha256':old(root).IDENTITY,
        'original_four_attempts_and_costs_preserved':True,'per_process_sm_resolved':False,
        'observation_method':'selected_aggregate_cuda_drained_quiet_windows_v2','model_math_rng_binding_unchanged':True,
        'new_unqualified_stop_retry_connected':False,'normal_deadline_continuation_connected':True,
        'gpu_fraction_is_memory_only':True,'hard_compute_partition':False,'zero_impact_claimed':False}


def validate_profile(root,path,pin):
    value=json.loads(read(root,path,pin,65536));require(canonical(value)==read(root,path,pin,65536),'canonical_profile_required')
    require(value==profile_value(root,warmup_report=value.get('warmup_report')),'source_profile_changed')
    for name,expected in (('core',CORE_SHA),('guardian',GUARD_SHA),('protocol',PROTOCOL_SHA),('frontend',FRONTEND_SHA),
        ('cpu_validator',CPU_VALIDATOR_SHA),('cpu_protocol_report',CPU_REPORT_SHA),('qualified_cpu450',CPU450_SHA),
        ('cpu_prelaunch_failure',CPU_FAILED_SHA),
        ('prior_failed_warmup',FAILED_WARMUP_SHA),('prior_warmup_external_exit',FAILED_WARMUP_EXIT_SHA),
        ('original_history',HISTORY_SHA),('warmup_parent',WARMUP_PARENT_SHA),('warmup_worker',WARMUP_WORKER_SHA)):
        require(type(expected) is str and value[name]['sha256']==expected,'source_or_actual_proof_registration_pending')
    warm=value.get('warmup_report')
    require(type(warm) is dict and set(warm)=={'path','sha256'} and str(warm['path']).startswith('qa-output/lab-quiescent-cuda-smoke-v2/')
        and Path(warm['path']).name.endswith('.json') and '..' not in Path(warm['path']).parts,'actual_warmup_required')
    g=module(root,GUARD,GUARD_SHA,'_quiescent_training_guard');gpu=module(root,WARMUP_PARENT,WARMUP_PARENT_SHA,'_quiescent_training_warmup_validator')
    report=json.loads(read(root,warm['path'],warm['sha256']))
    proof=gpu.validate_success(report,guard=g,expected_parent_sha256=WARMUP_PARENT_SHA)
    require(proof['gpu_uuid']==g.QUIESCENCE_GPU_UUID and proof['training_resume_authorized_by_this_probe'] is False,'warmup_scope_changed')
    recovery(root);validate_history(root,json.loads(read(root,HISTORY,HISTORY_SHA)))
    return value


def auxiliary_costs(root,profile):
    costs=[]
    for kind,row,key in (('owned_cpu_protocol_prelaunch_failure',profile['cpu_prelaunch_failure'],'observed_command_wall_seconds'),
        ('owned_cpu_quiet_protocol',profile['cpu_protocol_report'],'elapsed_wall_seconds'),
        ('owned_gpu_quiet_warmup_failed',profile['prior_failed_warmup'],'elapsed_wall_seconds'),
        ('owned_failed_warmup_external_exit_audit',profile['prior_warmup_external_exit'],'elapsed_wall_seconds'),
        ('owned_gpu_quiet_warmup',profile['warmup_report'],'elapsed_wall_seconds')):
        body=json.loads(read(root,row['path'],row['sha256']));elapsed=body[key]
        require(type(elapsed) in (int,float) and __import__('math').isfinite(elapsed) and elapsed>0,'actual_auxiliary_cost_required')
        costs.append({'kind':kind,'report':row,'elapsed_wall_seconds':elapsed,
            'additional_to_original_four_gpu_attempts':True,'already_in_original_cpu450_cost':False})
    return costs


def validate_history(root,value,profile=None):
    prior=old(root);prior.validate_history(root,value);baseline=json.loads(read(root,HISTORY,HISTORY_SHA))
    for name,previous in baseline.items():
        if name in ('state','active_job_id','active_protected_job_id','reserved_chunk_index'):continue
        current=value.get(name)
        if name in ('attempts','resource_yield_recoveries'):same=type(current) is list and canonical(current[:len(previous)])==canonical(previous)
        elif name=='resource_yield_workflows':same=type(current) is dict and all(canonical(current.get(k))==canonical(v) for k,v in previous.items())
        else:same=canonical(current)==canonical(previous)
        require(same,'original_cost_failure_or_cpu_workflow_changed')
    require(value.get('training_run_id')==prior.RUN and value.get('identity_sha256')==prior.IDENTITY,'same_run_required')
    if profile is not None:
        links=[row for row in value.get('resource_yield_recoveries',[]) if row.get('original_job_id')==prior.ORIGINAL_JOB]
        require(len(links)<=1,'initial450_link_duplicate')
        resumed=bool(links)
        if resumed:
            link=links[0];recovered=pending_recovery(root,link['successor_job_id'],profile);intent=recovered['successor_intent']
            expected={'yield_id':recovered['status']['yield_id'],'original_job_id':prior.ORIGINAL_JOB,'original_report_sha256':prior.ORIGINAL_SHA,
                'cpu_parent_report':intent['cpu_report'],'cpu_receipt':intent['cpu_receipt'],'successor_job_id':intent['job_id'],
                'successor_chunk_index':4,'resume_updates':450,'resume_checkpoint_sha256':recovered['durable_checkpoint']['sha256'],
                'source_registration_sha256':intent['source_registration_sha256']}
            require(canonical(link)==canonical(expected),'initial450_link_or_cost_provenance_changed')
            if len(value['attempts'])>4:require(value['attempts'][4]['job_id']==intent['job_id'] and value['attempts'][4]['chunk_index']==4,'initial450_successor_row_changed')
        require(len(value['attempts'])<=4 or resumed,'initial450_link_missing')
        require(value.get('shared_quiescence_proof_costs')==(auxiliary_costs(root,profile) if resumed else None),'new_auxiliary_cost_history_changed')
    return True


def recovery(root):
    prior=old(root);raw=read(root,CPU450,CPU450_SHA);report=json.loads(raw)
    registration=report['observability_generation_plan']['source_registration']
    contract=module(root,prior.CONTRACT,prior.CONTRACT_SHA,'_quiescent_cpu450_contract')
    cpu=module(root,prior.CPU_GUARD,prior.CPU_GUARD_SHA,'_quiescent_cpu450_guard')
    receipt=contract.validate_cpu_report(report,guard=cpu,source_registration=registration,
        expected_helper_sha256=prior.CPU_HELPER_SHA,expected_contract_sha256=prior.CONTRACT_SHA,expected_parent_sha256=prior.CPU_PARENT_SHA)
    original_raw=read(root,prior.ORIGINAL,prior.ORIGINAL_SHA);original=json.loads(original_raw)
    durable=receipt['durable_checkpoint']
    require(receipt['original_report_sha256']==prior.ORIGINAL_SHA and receipt['original_job_id']==prior.ORIGINAL_JOB
        and durable['updates']==450 and durable['committed_exposures']==7130 and durable['cursor']=={'epoch':7,'index':144},'exact_qualified450_required')
    return {'report':report,'report_raw':raw,'report_path':Path(root)/CPU450,'receipt':receipt,'durable_checkpoint':durable,
        'original_report':original,'original_raw':original_raw,'registration':registration,'registration_raw':canonical(registration)}


def pending_recovery(root,job,profile):
    value=recovery(root);prior=old(root);report=value['report'];registration_raw=value['registration_raw']
    identifier=digest(canonical({'method':'reviewed_quiescent_same_run_successor_v1','cpu450_sha256':CPU450_SHA,
        'warmup_sha256':profile['warmup_report']['sha256'],'run':prior.RUN}))
    value.update(status={'yield_id':identifier,'active_protected_job_id':None,
        'reused_completed_cpu_proof':True,'old_workflow_state_unchanged':True},successor_intent={'job_id':job,
        'cpu_report':{'path':str(Path(root)/CPU450),'sha256':CPU450_SHA},'cpu_receipt':{'path':'/tmp/mnc-harness-1015/'+report['job_id']+'/observability-generation-receipt.json',
            'sha256':report['post_exit_audit']['observability_generation_receipt_sha256']},
        'source_registration_sha256':digest(registration_raw),'durable_checkpoint':value['durable_checkpoint']})
    return value


def profile_documents(root,value,job,policy):
    cwd='/tmp/mnc-harness-1015/'+job;prior=old(root)
    names={'quiescence-protocol.py':('protocol',PROTOCOL),'quiescence-frontend.py':('frontend',FRONTEND),
        'quiescence-cpu-validator.py':('cpu_validator',CPU_VALIDATOR),'quiescence-cpu-protocol-report.json':('cpu_protocol_report',CPU_REPORT),
        'quiescence-gpu-validator.py':('warmup_parent',WARMUP_PARENT),'quiescence-gpu-warmup-report.json':('warmup_report',value['warmup_report']['path'])}
    docs={name:read(root,path,value[role]['sha256']) for name,(role,path) in names.items()}
    docs['quiescence-cpu-guard.py']=read(root,prior.CPU_GUARD,prior.CPU_GUARD_SHA)
    docs.update(prior.historical(root).runtime_documents(root))
    profile={'schema_version':1,'purpose':'reviewed_lab_selected_gpu_quiescence_profile_v2','execution_scope':'same_run_training',
        'protocol_sha256':PROTOCOL_SHA,'frontend_sha256':FRONTEND_SHA,'base_a5_sha256':'a5f6371291b8fd2758e13ffa64b8a3aa06252fc531915bd6c344c5578bf7ba9e',
        'gpu_uuid':'GPU-00000000-0000-4000-8000-10eaa1d94080','policy_sha256':policy.fingerprint,
        'cpu_protocol_parent_sha256':CPU_VALIDATOR_SHA,'cpu_protocol_report':{'path':cwd+'/quiescence-cpu-protocol-report.json','sha256':CPU_REPORT_SHA},
        'gpu_warmup_parent_sha256':WARMUP_PARENT_SHA,'gpu_warmup_report':{'path':cwd+'/quiescence-gpu-warmup-report.json','sha256':value['warmup_report']['sha256']}}
    docs['quiescence-profile.json']=canonical(profile);return docs


def predecessor(root,recovery,job,evidence,value):
    prior=old(root);cwd='/tmp/mnc-harness-1015/'+job;original=recovery['original_report'];guard=original['post_exit_audit']['receipt']
    docs={'resource-yield-cpu-report.json':recovery['report_raw'],'resource-yield-original-report.json':recovery['original_raw'],
        'yield-source-registration.json':recovery['registration_raw'],'safe-yield-generation-contract.py':read(root,prior.CONTRACT,prior.CONTRACT_SHA),
        'safe-yield-cpu-guard.py':read(root,prior.CPU_GUARD,prior.CPU_GUARD_SHA)}
    pin=lambda n:{'path':cwd+'/'+n,'sha256':digest(docs[n])}
    return {'schema_version':1,'purpose':PURPOSE,'training_run_id':original['training_run_id'],'chunk_index':original['chunk_index'],
        'original_job_id':original['job_id'],'expected_binding':evidence['binding'],'runtime_registration':evidence['registration'],
        'durable_checkpoint':recovery['durable_checkpoint'],'cpu_parent_report':pin('resource-yield-cpu-report.json'),
        'original_report':pin('resource-yield-original-report.json'),'source_registration':pin('yield-source-registration.json'),
        'cpu_recovery_receipt':recovery['successor_intent']['cpu_receipt'],
        'gpu_warmup_report':{'path':cwd+'/quiescence-gpu-warmup-report.json','sha256':value['warmup_report']['sha256']},
        # Frozen claim records retain this historical field name. It points
        # to the SAME independently validated warmup, not a per-PID sample or
        # a claim that current admission can be reused from the old report.
        'gpu_admission_report':{'path':cwd+'/quiescence-gpu-warmup-report.json','sha256':value['warmup_report']['sha256']},
        'legacy_gpu_admission_field_contains':'quiescent_warmup_proof_not_per_pid_resolution',
        'original_claim':{k:guard['training_claim'][k] for k in ('path','sha256')},
        'original_approval':{'path':original['spec']['cwd']+'/training-approval.json','sha256':original['training_approval_sha256']},
        'cause_kind':'utilization_observation_unavailable','positive_resource_cause_observed':False,
        'positive_safety_observation_stop_observed':True,'per_process_sm_observation_resolved':False,
        'gpu_sharing_observation_method':'selected_aggregate_cuda_drained_quiet_windows_v2'},docs


def patch_run_chunk(raw):
    prior=old(Path(__file__).resolve().parents[1]);value=prior.patch_run_chunk(raw)
    # Its original predecessor purpose is replaced only in this new profile.
    value=value.replace(prior.PURPOSE,PURPOSE)
    old_line="training_scope=TRAINING_SCOPE,training_approval_pin=(cwd+'/training-approval.json',approval_sha),"
    new_line=old_line+"\n                    quiescence_profile_pin=(cwd+'/quiescence-profile.json',hashlib.sha256(runtime_uploads['quiescence-profile.json']).hexdigest()),"
    require(value.count(old_line)==1,'reviewed_command_patch_shape_changed')
    return value.replace(old_line,new_line,1)
