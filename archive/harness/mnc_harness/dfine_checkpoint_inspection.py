"""Fixed legacy checkpoint CPU inspection attestation; no resume authorization."""
from dataclasses import asdict
import base64
import hashlib
import json
import math
from pathlib import PurePosixPath
import re
from uuid import UUID

ROOT='/tmp/mnc-harness-1015'
JOB='00000000-0000-4000-8000-5b95028fe82a'
RUN='00000000-0000-4000-8000-9b15371571e9'
ORIGINAL_SHA='577cd779e12555557a7d8a598a5a3fd2ab4b1bb7d7aed7423dfe57608224cdf3'
AUDIT_SHA='9d75657509cd37772f10660465b831da301ae8055c06bd1cbb833c0ac8a82c44'
SIDECAR_SHA='d6152005b384d1513f9435c8270fe0ce1f5958bbc4f9c505d6986497c7dc51fe'
CHECKPOINT_SHA='00ccc636b1e0b32191d8b69a0a209d7ab4d99682636c323e76b2026a1c025dcb'
PYTHON_SHA='a2f33a6e006989270f4340528eb61f8f97366e00a5d1b602ac8672ea44fc56ae'
CPU_GUARD_SHA='baae81accdf0b78eb759f2d4a3e509cf2e6fd71c872f3830702e2ddb6392e756'
TRAIN_GUARD_SHA='6554d372abf20c87a1365a904fa1c7cf9600a6d01e5b6dea6124a330c0b42f78'
TRAIN_PARENT_SHA='64944abc05337424102f0ecd095600f9d9f6a066e29ad208a89b3e98892e5abf'
PRIMITIVES_SHA='26febd704ffd52fa1f332d3a52a4b0efea9172387886f762c0f114eb0362a22a'
PURPOSE='stopped_training_durable_checkpoint_runtime_recovery_v1'
RECEIPT_PURPOSE='legacy_training_checkpoint_cpu_content_inspection_v1'
TINY_PARENT_SHA='ee97eba17b9443dd1724467144eb314a58b39fcd754d99730bb6d0362f8c0a35'
RETIREMENT_PROOF_SHA='022947502eb4de4ef3d14beb1e5a9ca36dd1a667a6692fa967d653fcf41be7b6'
FAILED_CPU_SHA='2ade01221c00e50dafadd7bf15c84178c5a8d050ace8768b980b8346612999f9'
FAILED_TINY_SHA='87d794c68047c95ae18bfc534a7631ca4d65037ef63abf0f89f98fdcc15e3b0f'
STATE='checkpoint_cpu_content_inspected_not_resume_authorized'
FIXED_PLAN_SHA='5aebed5ff94e5a22b3a23215b75d796522a2c4bd2b85f72fce508590581da6f6'
PRECISION={'precision_policy':'full_fp32_model_loss_backward_v1','runtime_precision_override':True,
    'settings_amp_declaration':'fp16','settings_amp_controls_runtime':False,'scaler_enabled':False,
    'autocast_enabled':False,'tf32_allowed':False,'effective_grad_scaler_scale':1.0}
SHA=re.compile(r'[0-9a-f]{64}\Z')
GIB=1024**3


def canonical(value):return json.dumps(value,sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False).encode()
def digest(raw):return hashlib.sha256(raw).hexdigest()
def fingerprint(value):return digest(canonical(value))


def parse(raw):
    def pairs(rows):
        value={}
        for key,item in rows:
            if key in value:raise ValueError('training_recovery_duplicate_json_key')
            value[key]=item
        return value
    return json.loads(raw,object_pairs_hook=pairs,parse_constant=lambda _:(_ for _ in ()).throw(ValueError('training_recovery_nonfinite_json')))


def fixed_plan(original_raw,audit_raw):
    if digest(original_raw)!=ORIGINAL_SHA or digest(audit_raw)!=AUDIT_SHA:raise ValueError('training_recovery_original_raw_pin_changed')
    old=parse(original_raw);audit=parse(audit_raw);facts=audit['metadata_audit'];metadata=facts['metadata_recovery']['metadata']
    side=metadata['latest.receipt.json'];receipt=facts['receipt'];spec=old['spec']
    if (old.get('job_id')!=JOB or old.get('training_run_id')!=RUN or old.get('state')!='not_verified'
            or old.get('cleanup_verified') is not None or old.get('durable_checkpoint') is not None
            or audit.get('original_report_sha256')!=ORIGINAL_SHA or audit.get('external_cleanup_verified') is not True
            or audit.get('original_report_modified') is not False or audit.get('ssh_closed') is not True
            or audit.get('checkpoint_bytes_reverified') is not False or receipt.get('state')!='resource_pressure_stop_ours_first'
            or receipt.get('stop_reasons')!=['host_memory_pressure'] or receipt.get('training_runtime_postexit_verified') is not False
            or any(metadata.get(name) is not None for name in ('failure-details.json','numeric-diagnostics.json','training-result.json'))
            or side.get('sha256')!=SIDECAR_SHA or side.get('value',{}).get('sha256')!=CHECKPOINT_SHA):
        raise ValueError('training_recovery_exact_pressure_stop_required')
    pins=dict(spec['command']['readonly_file_pins'])
    pins.update({spec['guardian_path']:spec['guardian_sha256'],spec['command']['entrypoint']:spec['command']['entrypoint_sha256'],
        ROOT+'/'+JOB+'/spec.json':fingerprint(spec)})
    return {'schema_version':1,'purpose':PURPOSE,'original_job_id':JOB,'training_run_id':RUN,'original_report_sha256':ORIGINAL_SHA,
        'metadata_audit_sha256':AUDIT_SHA,'original_state':'not_verified','original_cleanup_verified':None,
        'original_elapsed_wall_seconds':old['elapsed_wall_seconds'],'runtime_registration':spec['command']['runtime_registration'],
        'binding':old['expected_binding'],'source_pins':[[path,sha] for path,sha in pins.items()],
        'source_pins_fingerprint':fingerprint([[path,sha] for path,sha in pins.items()]),
        'prior_stop_snapshot':receipt['last_snapshot'],'prior_receipt':receipt,
        'checkpoint':{'path':ROOT+'/'+JOB+'/training/latest.pth','sha256':CHECKPOINT_SHA,
            'receipt':{'path':side['path'],'sha256':SIDECAR_SHA},'sidecar_value':side['value'],
            'sidecar_bytes':side['bytes'],'updates':50,'committed_exposures':800,'cursor':{'epoch':0,'index':800}}}


def validate_plan(plan):
    cp=plan.get('checkpoint') or {};side=cp.get('sidecar_value') or {};registration=plan.get('runtime_registration') or {}
    pins=plan.get('source_pins')
    if (fingerprint(plan)!=FIXED_PLAN_SHA or type(plan.get('schema_version')) is not int or plan['schema_version']!=1 or plan.get('purpose')!=PURPOSE
            or plan.get('original_job_id')!=JOB or plan.get('training_run_id')!=RUN or plan.get('original_report_sha256')!=ORIGINAL_SHA
            or plan.get('metadata_audit_sha256')!=AUDIT_SHA or plan.get('original_state')!='not_verified' or plan.get('original_cleanup_verified') is not None
            or cp.get('path')!=ROOT+'/'+JOB+'/training/latest.pth' or cp.get('sha256')!=CHECKPOINT_SHA
            or cp.get('receipt')!={'path':ROOT+'/'+JOB+'/training/latest.receipt.json','sha256':SIDECAR_SHA}
            or type(cp.get('sidecar_bytes')) is not int or cp['sidecar_bytes']!=1286 or fingerprint(side)!=SIDECAR_SHA
            or side.get('binding')!=plan.get('binding') or side.get('purpose')!='training' or side.get('gradients_pending') is not False
            or side.get('sha256')!=CHECKPOINT_SHA or side.get('path')!='latest.pth'
            or any(type(side.get(k)) is not type(v) or side[k]!=v for k,v in PRECISION.items())
            or any(type(cp.get(k)) is not type(v) or cp[k]!=v or side.get(k)!=v for k,v in
                {'updates':50,'committed_exposures':800,'cursor':{'epoch':0,'index':800}}.items())
            or type(pins) is not list or len(pins)!=len(dict(pins)) or fingerprint(pins)!=plan.get('source_pins_fingerprint')
            or registration.get('root')!=ROOT+'/environments/cuda-cp310-v1' or registration.get('file_count')!=21218
            or registration.get('site_bytes')!=7294966618):raise ValueError('training_recovery_exact_plan_required')
    for path,sha in pins:
        if not PurePosixPath(path).is_relative_to(ROOT) or '..' in PurePosixPath(path).parts or not SHA.fullmatch(sha):
            raise ValueError('training_recovery_source_path_invalid')
    return plan


def validate_result(value,plan):
    validate_plan(plan);cp=value.get('checkpoint') or {};expected=plan['checkpoint'];registration=plan['runtime_registration']
    if (type(value.get('schema_version')) is not int or value['schema_version']!=1 or value.get('purpose')!=RECEIPT_PURPOSE or value.get('state')!=STATE
            or value.get('original_job_id')!=JOB or value.get('training_run_id')!=RUN
            or value.get('original_report_sha256')!=ORIGINAL_SHA or value.get('metadata_audit_sha256')!=AUDIT_SHA
            or value.get('plan_sha256')!=fingerprint(plan) or value.get('inspection_plan')!=inspection_plan()
            or value.get('binding')!=plan['binding'] or value.get('runtime_registration')!=registration
            or value.get('original_state_preserved') is not True or value.get('checkpoint_deserialized') is not True
            or any(value.get(k) is not False for k in ('model_imported','model_constructed','optimizer_constructed','rng_restored','gpu_context_created',
                'original_report_modified','run_ledger_modified','resume_authorized','migration_performed'))
            or value.get('source_pins_verified')!=plan['source_pins'] or value.get('source_pins_fingerprint')!=plan['source_pins_fingerprint']
            or cp.get('path')!=expected['path'] or cp.get('receipt')!=expected['receipt'] or cp.get('sidecar_value')!=expected['sidecar_value']
            or type(cp.get('sha256')) is not str or not SHA.fullmatch(cp['sha256']) or cp.get('bytes')!=751602712
            or cp.get('payload_sha256_before')!=cp['sha256'] or cp.get('payload_sha256_after')!=cp['sha256']
            or cp.get('stale_sidecar_matches_payload') is not (cp['sha256']==CHECKPOINT_SHA)):
        raise ValueError('checkpoint_inspection_result_binding_invalid')
    raw=base64.b64decode(cp.get('sidecar_raw_base64',''),validate=True)
    if len(raw)!=1286 or digest(raw)!=SIDECAR_SHA or parse(raw)!=cp['sidecar_value']:raise ValueError('checkpoint_inspection_original_sidecar_bytes_required')
    internal=cp.get('internal') or {};validate_progress(internal)
    if internal.get('binding')!=plan['binding'] or internal.get('settings_sha256')!=plan['binding']['settings_sha256']:
        raise ValueError('checkpoint_inspection_internal_binding_changed')
    for k,v in PRECISION.items():
        if type(internal.get(k)) is not type(v) or internal[k]!=v:raise ValueError('checkpoint_inspection_full_fp32_required')
    for name in ('runtime_before','runtime_after'):
        row=value.get(name) or {}
        if (row.get('state')!='full_exact_inventory_and_sha256_verified' or row.get('registration')!=registration
                or row.get('file_count')!=21218 or row.get('site_bytes')!=7294966618 or row.get('tree_sha256')!=registration['tree_sha256']
                or type(row.get('directory_count')) is not int or row['directory_count']<=0):raise ValueError('checkpoint_inspection_whole_runtime_required')
    for name in ('checkpoint_identity','sidecar_identity'):
        identity=cp.get(name) or {}
        if (type(identity.get('inode')) is not int or identity['inode']<=0 or identity.get('uid')!=1015
                or identity.get('mode')!='0600' or identity.get('nlink')!=1 or identity.get('regular_file') is not True):
            raise ValueError('checkpoint_inspection_actual_file_identity_required')
    ident=cp['checkpoint_identity']
    if (ident.get('device'),ident.get('inode'),ident.get('mtime_ns'),ident.get('ctime_ns'))!=(2050,58223267,1792093738246292360,1792093738792291211):
        raise ValueError('checkpoint_inspection_probe_identity_changed')
    policy=value.get('hash_io_policy') or {};gap=policy.get('observed_max_pressure_gap_seconds')
    if (policy.get('bytes_per_second')!=64*1024**2 or policy.get('host_memory_reserve_bytes')!=32*GIB
            or policy.get('max_memory_psi_full_avg10')!=.5 or policy.get('io_priority_idle_verified') is not True
            or type(policy.get('pressure_checks')) is not int or policy['pressure_checks']<=0
            or type(gap) not in (int,float) or not math.isfinite(gap) or not 0<=gap<=2):raise ValueError('checkpoint_inspection_protected_io_policy_required')
    scan=cp.get('content_inspection') or {}
    if (scan.get('state')!='strict_cpu_weights_only_structure_and_finiteness_verified'
            or scan.get('torch_version')!='2.9.1+cu128' or scan.get('torch_cuda_build')!='12.8'
            or scan.get('default_safe_globals_cleared') is not True or scan.get('safe_globals')!=[] or scan.get('cuda_initialized_before') is not False or scan.get('cuda_initialized_after') is not False
            or scan.get('load_policy')!={'weights_only':True,'map_location':'cpu','mmap':False,'bounded_fd_bytes_per_second':64*1024**2}
            or scan.get('anchor_cache')!={'shape':[1,21504,4],'valid_rows':20744,'invalid_rows':760,'positive_inf_entries':3040,'exact_source_recomputation':True}
            or scan.get('model_floating_state_finite_except_exact_anchor_cache') is not True
            or scan.get('optimizer_structure_and_finite_moments_verified') is not True
            or scan.get('rng_structure_verified') is not True or scan.get('optimizer_parameter_name_alignment_claimed') is not False
            or type(scan.get('model_tensor_count')) is not int or scan['model_tensor_count']<=0
            or type(scan.get('model_schema_sha256')) is not str or not SHA.fullmatch(scan['model_schema_sha256'])):
        raise ValueError('checkpoint_inspection_exact_content_checks_required')
    history=value.get('recovery_history') or {}
    if (history.get('failed_cpu_attempt')!={'job_id':'00000000-0000-4000-8000-b7f35452c18b','report_sha256':FAILED_CPU_SHA,
                'elapsed_wall_seconds':216.33454728126526,'cleanup_verified':True,'original_report_modified':False}
            or history.get('original_tiny_failure')!={'job_id':'00000000-0000-4000-8000-a4e4909d12b9','report_sha256':FAILED_TINY_SHA,
                'elapsed_wall_seconds':3.758082389831543,'cleanup_verified':True,'prior_cpu_causality_proven':False}):
        raise ValueError('training_recovery_v2_failure_history_required')
    retirement=history.get('retirement_validation') or {}
    raw=base64.b64decode(retirement.get('raw_report_base64',''),validate=True)
    if (RETIREMENT_PROOF_SHA is None or CPU_GUARD_SHA is None or TINY_PARENT_SHA is None
            or not raw or len(raw)>1024**2 or digest(raw)!=RETIREMENT_PROOF_SHA
            or retirement.get('report_sha256')!=RETIREMENT_PROOF_SHA or retirement.get('validator_sha256')!=TINY_PARENT_SHA):
        raise ValueError('training_recovery_v2_actual_retirement_proof_required')
    return value


def validate_cpu_report(report,*,guard,expected_helper_sha256,expected_contract_sha256,expected_parent_sha256,retirement_validator=None):
    for sha in (expected_helper_sha256,expected_contract_sha256,expected_parent_sha256):
        if type(sha) is not str or not SHA.fullmatch(sha):raise ValueError('training_recovery_reviewed_sources_required')
    job=report.get('job_id');UUID(job);spec_value=dict(report['spec']);command=dict(spec_value.pop('command'))
    command['arguments']=tuple(command['arguments']);command['readonly_file_pins']=tuple(tuple(row) for row in command['readonly_file_pins'])
    spec=guard.JobSpec(**{**spec_value,'policy':guard.GuardPolicy(**spec_value['policy'])},command=guard.ReviewedCommand(**command))
    expected_policy=guard.GuardPolicy(shared_authorized_ref=spec.policy.shared_authorized_ref,mode='cpu',
        max_runtime_seconds=900,lease_ttl_seconds=15,host_memory_reserve_bytes=32*GIB)
    audit=report.get('post_exit_audit') or {};result=audit.get('checkpoint_inspection_result');raw=audit.get('checkpoint_inspection_receipt_raw_base64')
    receipt=audit.get('checkpoint_inspection_receipt');plan=report.get('recovery_plan')
    raw=base64.b64decode(raw or '',validate=True)
    pins=dict(spec.command.readonly_file_pins);cwd=ROOT+'/'+job
    if (report.get('state')!='protected_cpu_checkpoint_inspection_and_cleanup_verified' or report.get('cleanup_verified') is not True
            or report.get('execution_attempted') is not True or report.get('original_training_report_sha256')!=ORIGINAL_SHA
            or report.get('resume_authorized') is not False or report.get('inspection_plan')!=inspection_plan()
            or report.get('ssh_connection_closed') is not True or type(report.get('exit_code')) is not int or report['exit_code']!=0
            or spec.cwd!=cwd or spec.own_uid!=1015 or spec.approved_root!=ROOT or spec.gpu_uuid is not None
            or spec.guardian_path!=cwd+'/lab_retired_child_guard.py' or spec.guardian_sha256!=CPU_GUARD_SHA
            or spec.command.runtime_registration is not None or spec.command.python_sha256!=PYTHON_SHA
            or spec.command.python_executable!='/usr/bin/python3.10' or spec.command.entrypoint!=cwd+'/inspect-dfine-training-checkpoint.py'
            or spec.command.entrypoint_sha256!=expected_helper_sha256 or spec.policy.mode!='cpu' or spec.policy.max_runtime_seconds!=900
            or spec.policy!=expected_policy
            or spec.policy.lease_ttl_seconds!=15 or spec.policy.host_memory_reserve_bytes!=32*GIB
            or spec.command.arguments!=('--execute','--plan',cwd+'/recovery-plan.json','--plan-sha256',fingerprint(plan),
                '--source-sha256',expected_helper_sha256,'--contract-sha256',expected_contract_sha256,'--inspection-plan',cwd+'/inspection-plan.json','--inspection-plan-sha256',fingerprint(inspection_plan()))
            or pins.get(cwd+'/checkpoint-inspection-contract.py')!=expected_contract_sha256 or pins.get(cwd+'/recovery-plan.json')!=fingerprint(plan)
            or pins.get(cwd+'/finalize-lab-runtime-permissions.py')!=PRIMITIVES_SHA
            or pins.get(cwd+'/original-report.json')!=ORIGINAL_SHA or pins.get(cwd+'/metadata-audit.json')!=AUDIT_SHA
            or pins.get(cwd+'/failed-cpu-original.json')!=FAILED_CPU_SHA or pins.get(cwd+'/tiny-original.json')!=FAILED_TINY_SHA
            or pins.get(cwd+'/retirement-proof.json')!=RETIREMENT_PROOF_SHA
            or pins.get(cwd+'/tiny-retirement-validator.py')!=TINY_PARENT_SHA
            or pins.get(cwd+'/inspection-plan.json')!=fingerprint(inspection_plan()) or pins.get(cwd+'/checkpoint-journal-probe.json')!=PROBE_SHA
            or pins.get(cwd+'/failed-cpu-v2.json')!=FAILED_CPU2_SHA
            or parse(raw)!=receipt or receipt!=result or digest(raw)!=audit.get('checkpoint_inspection_receipt_sha256')
            or receipt.get('source_sha256')!=expected_helper_sha256 or receipt.get('contract_sha256')!=expected_contract_sha256
            or receipt.get('guard_job_id')!=job or receipt.get('integrity_helper_sha256')!=PRIMITIVES_SHA
            or receipt.get('python_sha256')!=PYTHON_SHA or report.get('recovery_history')!=receipt.get('recovery_history')
            or audit.get('post_metadata_fresh_audit_verified') is not True
            or audit.get('inspection_metadata_errors')!={} or audit.get('inspection_metadata_readback_error_type') is not None
            or sum(sha==expected_parent_sha256 and str(path).replace('\\','/').endswith('/tools/run-lab-dfine-checkpoint-inspection.py')
                for path,sha in (report.get('source_pins') or {}).items())!=1):raise ValueError('training_recovery_actual_cpu_report_required')
    g=audit.get('receipt') or {};snapshot=audit.get('snapshot') or {};identities=[guard.ProcessIdentity(**g[n]) for n in ('guardian','worker')]
    if (g.get('job_id')!=job or g.get('state')!='worker_succeeded' or g.get('guardian_sha256')!=CPU_GUARD_SHA
            or type(g.get('worker_exit_code')) is not int or g['worker_exit_code']!=0
            or g.get('policy_sha256')!=spec.policy.fingerprint or audit.get('unit_inactive') is not True
            or audit.get('guardian_identity_absent') is not True or audit.get('cgroup_members')!=[]
            or audit.get('owned_cwd_processes')!=[] or audit.get('proc_scan_complete') is not True or audit.get('source_pins_unchanged') is not True
            or snapshot.get('gpu_telemetry_complete') is not True or any(i.uid!=1015 or i.cwd!=cwd
                or any(type(v) is not int or v<=0 for v in (i.pid,i.start_ticks,i.pgid))
                or not i.cgroup.endswith('/'+spec.unit) or list(i.key) not in g.get('owned_identity_keys',[]) for i in identities)
            or identities[1].pgid!=identities[1].pid):raise ValueError('training_recovery_actual_cpu_identity_required')
    processes=tuple(guard.GpuProcess(**row) for row in snapshot['gpu_processes']);states=tuple(guard.GpuState(**row) for row in snapshot['gpus'])
    observed=guard.ResourceSnapshot(**{**snapshot,'gpu_processes':processes,'gpus':states});now=audit.get('observed_monotonic')
    if (type(now) not in (int,float) or not math.isfinite(now) or not -.1<=now-observed.observed_monotonic<=2
            or guard.finalize_cleanup(g,unit_inactive=True,cgroup_members=[],gpu_processes=processes,guardian_identity_absent=True,
                gpu_telemetry_complete=True)['cleanup_verified'] is not True):raise ValueError('training_recovery_actual_cpu_cleanup_required')
    clearance=validate_resource_clearance(report['preflight'],audit,plan,guard)
    if report.get('resource_clearance')!=clearance:raise ValueError('training_recovery_recorded_clearance_changed')
    validate_result(receipt,plan)
    if not callable(retirement_validator):raise ValueError('training_recovery_v2_actual_retirement_validator_required')
    retirement=receipt['recovery_history']['retirement_validation']
    proof=retirement_validator(parse(base64.b64decode(retirement['raw_report_base64'],validate=True)),
        guard=guard,expected_parent_sha256=TINY_PARENT_SHA)
    if type(proof) is not dict or not proof or retirement.get('proof')!=proof:raise ValueError('training_recovery_v2_retirement_validation_changed')
    phase=audit.get('inspection_helper_phase');failure=audit.get('inspection_helper_failure')
    if (not isinstance(phase,dict) or phase.get('value',{}).get('phase')!='completed' or failure is not None
            or phase.get('value',{}).get('job_id')!=job or phase['value'].get('source_sha256')!=expected_helper_sha256
            or type(phase['value'].get('schema_version')) is not int or phase['value']['schema_version']!=1
            or type(phase['value'].get('sequence')) is not int or phase['value']['sequence']!=22
            or type(phase['value'].get('elapsed_wall_seconds')) not in (int,float)
            or not math.isfinite(phase['value']['elapsed_wall_seconds']) or phase['value']['elapsed_wall_seconds']<0
            or phase.get('bytes')!=len(canonical(phase['value'])) or phase['bytes']>4096
            or fingerprint(phase['value'])!=phase.get('sha256')):
        raise ValueError('training_recovery_v2_completed_helper_phase_required')
    observed_digest=audit.get('checkpoint_digest') or {};expected_digest={'schema_version':1,'purpose':'actual_legacy_checkpoint_digest_not_qualification',
        'path':receipt['checkpoint']['path'],'bytes':receipt['checkpoint']['bytes'],'sha256':receipt['checkpoint']['sha256'],
        'original_sidecar_declared_sha256':CHECKPOINT_SHA,'sidecar_matches_payload':receipt['checkpoint']['stale_sidecar_matches_payload'],
        'resume_authorized':False,'guard_job_id':job}
    if (observed_digest.get('value')!=expected_digest or observed_digest.get('bytes')!=len(canonical(expected_digest))
            or observed_digest.get('sha256')!=fingerprint(expected_digest)):
        raise ValueError('checkpoint_inspection_actual_digest_artifact_required')
    return receipt


def history_from_raw(failed_raw,tiny_raw,retirement_raw,*,guard,retirement_validator):
    if digest(failed_raw)!=FAILED_CPU_SHA or digest(tiny_raw)!=FAILED_TINY_SHA:
        raise ValueError('training_recovery_v2_original_failed_attempt_changed')
    failed=parse(failed_raw);tiny=parse(tiny_raw)
    if (failed.get('state')!='protected_cpu_recovery_failed_or_unverified' or failed.get('cleanup_verified') is not True
            or failed.get('ssh_connection_closed') is not True or failed.get('elapsed_wall_seconds')!=216.33454728126526
            or tiny.get('cleanup_verified') is not True or tiny.get('ssh_closed') is not True
            or tiny.get('elapsed_wall_seconds')!=3.758082389831543 or tiny.get('protocol_cause_proven_for_prior_attempt') is not False):
        raise ValueError('training_recovery_v2_failure_history_invalid')
    if (not callable(retirement_validator) or any(type(s) is not str or not SHA.fullmatch(s)
            for s in (CPU_GUARD_SHA,TINY_PARENT_SHA,RETIREMENT_PROOF_SHA)) or digest(retirement_raw)!=RETIREMENT_PROOF_SHA):
        raise ValueError('training_recovery_v2_retirement_not_registered')
    proof=retirement_validator(parse(retirement_raw),guard=guard,expected_parent_sha256=TINY_PARENT_SHA)
    return {'failed_cpu_attempt':{'job_id':failed['job_id'],'report_sha256':FAILED_CPU_SHA,'elapsed_wall_seconds':failed['elapsed_wall_seconds'],
                'cleanup_verified':True,'original_report_modified':False},
        'original_tiny_failure':{'job_id':tiny['job_id'],'report_sha256':FAILED_TINY_SHA,'elapsed_wall_seconds':tiny['elapsed_wall_seconds'],
                'cleanup_verified':True,'prior_cpu_causality_proven':False},
        'retirement_validation':{'raw_report_base64':base64.b64encode(retirement_raw).decode('ascii'),
                'report_sha256':RETIREMENT_PROOF_SHA,'validator_sha256':TINY_PARENT_SHA,'proof':proof}}


def validate_resource_clearance(preflight,post,plan,guard):
    stop=plan['prior_stop_snapshot'];keys={tuple(row) for row in plan['prior_receipt']['owned_identity_keys']}
    for name,raw in [('baseline',preflight['baseline']),('current',preflight['current']),('after',post['snapshot'])]:
        processes=tuple(guard.GpuProcess(**r) for r in raw['gpu_processes']);states=tuple(guard.GpuState(**r) for r in raw['gpus'])
        observation=guard.ResourceSnapshot(**{**raw,'gpu_processes':processes,'gpus':states})
        now=post['observed_monotonic'] if name=='after' else preflight['observed_monotonic']
        selected=[gpu for gpu in states if gpu.uuid==plan['prior_receipt']['gpu_uuid']]
        if (type(now) not in (int,float) or not math.isfinite(now) or not -.1<=now-observation.observed_monotonic<=2
                or observation.gpu_telemetry_complete is not True or observation.boot_id!=stop['boot_id']
                or observation.observed_monotonic<stop['observed_monotonic']+60 or observation.memory_available_bytes<32*GIB
                or not 0<=observation.memory_psi_full_avg10<=.5 or len(selected)!=1 or selected[0].free_mib<29408
                or selected[0].utilization_percent>10 or any((p.pid,p.uid,p.start_ticks) in keys for p in processes)):
            raise ValueError('training_recovery_fresh_host_gpu_clearance_required')
    return {'cooldown_seconds_at_least':60,'same_boot_id':stop['boot_id'],'baseline':preflight['baseline'],
        'current':preflight['current'],'after':post['snapshot'],'prior_stop_observed_monotonic':stop['observed_monotonic']}

PROBE_SHA='185eecc3b3e1308d66de29e7988564482ec03f341f88ac2398b6da4c5c766918'
FAILED_CPU2_SHA='39972d4652fab1339e5d64302f64842548dcf40dc7bc3f8fb8fbd197d1f53c19'
COCO_SHA='9a82252f2d0426b2c24e99905c36c33a4ea850f247c247bda76fb5f76daea123'
WORKER_SHA='1f2f785b928d8a734cdf3f0a544bc3a1ff40c6478fe30df55f944aa63e4eca5e'


def inspection_plan():
    return {'schema_version':1,'purpose':'fixed_legacy_checkpoint_content_inspection_not_qualification_v1',
        'original_plan_sha256':FIXED_PLAN_SHA,'probe_sha256':PROBE_SHA,'failed_cpu_v2_sha256':FAILED_CPU2_SHA,
        'original_report_sha256':ORIGINAL_SHA,'metadata_audit_sha256':AUDIT_SHA,'sidecar_sha256':SIDECAR_SHA,
        'payload_path':ROOT+'/'+JOB+'/training/latest.pth','payload_bytes':751602712,
        'payload_identity':{'device':2050,'inode':58223267,'mtime_ns':1792093738246292360,'ctime_ns':1792093738792291211},
        'journal_last_committed':{'updates':63,'committed_exposures':998,'cursor':{'epoch':1,'index':0}},
        'worker_sha256':WORKER_SHA,'resume_authorized':False,'migration_performed':False,'original_files_modified':False}


def validate_inspection_inputs(probe_raw,failure_raw):
    if digest(probe_raw)!=PROBE_SHA or digest(failure_raw)!=FAILED_CPU2_SHA:raise ValueError('checkpoint_inspection_actual_evidence_pin_changed')
    probe=parse(probe_raw);failure=parse(failure_raw)
    if (probe.get('cleanup_verified') is not True or probe.get('ssh_connection_closed') is not True
            or probe.get('qualification_allowed') is not False or probe.get('original_files_modified') is not False
            or failure.get('cleanup_verified') is not True or failure.get('ssh_connection_closed') is not True
            or failure.get('elapsed_wall_seconds')!=217.81754326820374
            or (failure.get('post_exit_audit',{}).get('recovery_helper_failure') or {}).get('value',{}).get('error_code')!='training_recovery_checkpoint_payload_sha256_changed'):
        raise ValueError('checkpoint_inspection_failed_attempt_and_probe_required')
    return inspection_plan()


def validate_progress(value,last_updates=63):
    c=value.get('cursor') or {};e=c.get('epoch');i=c.get('index');u=value.get('updates');x=value.get('committed_exposures')
    if (set(c)!={'epoch','index'} or any(type(v) is not int for v in (e,i,u,x)) or not 0<=e<=40 or not 0<=i<=992 or i%16
            or e==40 and i!=0 or u!=63*e+i//16 or x!=998*e+i or not 0<u<=last_updates
            or not (u%50==0 or i==0 and e>0) or value.get('purpose')!='training' or value.get('gradients_pending') is not False
            or type(value.get('schema_version')) is not int or value['schema_version']!=1):
        raise ValueError('checkpoint_inspection_saved_progress_inconsistent')
    return {'updates':u,'committed_exposures':x,'cursor':dict(c)}
