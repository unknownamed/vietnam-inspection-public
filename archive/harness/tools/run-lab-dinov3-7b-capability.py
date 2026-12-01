"""Fixed DINO-7B CPU upload then protected GPU capability; inert without --execute.

Uses a candidate/device lease independent of the D-FINE run. A new 7B-only
guardian scope permits 24 GiB CPU RAM and finite 4000s upload/3600s GPU phases.
Others-first admission, kernel controls, short lease and cleanup remain fixed.
Two synthetic optimizer steps do not qualify TRAIN, DEV or factory use.
"""
from __future__ import annotations
import argparse,base64,hashlib,json,logging,math,os,re,shlex,signal,stat,sys,time
from contextlib import contextmanager
from dataclasses import asdict
from pathlib import Path
from types import ModuleType
from uuid import uuid4,UUID

SELF=Path(__file__).resolve();PROJECT=SELF.parents[1]
if str(PROJECT) not in sys.path:sys.path.insert(0,str(PROJECT))
G4=PROJECT/'tools/run-lab-quiescent-cuda-smoke-v4.py'
G4_SHA='dec2771d90208af734a41a11243cb62fc93b07c020ba3494838f998fdce82ae8'
GUARD=PROJECT/'profiles/dinov3-7b-capability-v1/mnc_harness/lab_candidate_guard.py'
GUARD_SHA='7dfc56c96815535b797fad7adfc2e803d4e7712ff7acb04a456e06d771c9f35b'
WORKER=PROJECT/'tools/lab-dinov3-7b-capability.py';WORKER_SHA='3369d88318a3a09d64debe620cc4ceef941063266fef9a54a13af37ef4853a2a'
LOADER=PROJECT/'mnc_harness/dinov3_7b_offline_backbone.py';LOADER_SHA='2f5ce23511552718505b9e44c423a9fdd1d507914ff0b4cf3724966e4a1756d2'
CANDIDATE=PROJECT/'mnc_harness/dinov3_detection_candidate.py'
CANDIDATE_SHA='8d7a48e061d75e82e7f438d5bc8f6e259b545cc1e97ed1a132e8e31365d5cf62'
ASSET_PROOF=PROJECT/'qa-output/dinov3-7B-verified-assets-600294c7.json'
ASSET_PROOF_SHA='95ecfc4ac39fedb1bdc6de0185a7dcf21e5dec68c923dd3a9a6e9c281a6a8efa'
QA=PROJECT/'qa-output/dinov3-7B-lab-capability-v1'
RUNTIME_LOCAL=PROJECT/'runtime/dinov3-7B-lab-capability-v1'
ROOT='/tmp/mnc-harness-1015';GPU='GPU-00000000-0000-4000-8000-0e268598bb1e'
SCOPE='dinov3_7B_pretrained_frozen_BF16_FP32_head_positive_normal_capability_v1'
RATE=16*1024**2;CHUNK=256*1024
_SHA=re.compile('[0-9a-f]{64}\\Z')
NO_WORKER_MARKERS=('worker-ready.json','worker-go','tmp','runtime-receipt.json','allocator-receipt.json',
    'quiescence-binding.json','quiescence-compute-finished.json','receiver-ready.json','receiver-done.json',
    'upload-complete.json','synthetic-capability-head.pth','dinov3-7B-capability-result.json')
CPU_ARTIFACTS=('receiver-ready.json','receiver-done.json')+tuple('asset-verified-'+str(i).zfill(6)+'.json' for i in range(1,10))

def require(ok,code):
    if ok is not True:raise ValueError('dinov3_7B_parent_'+code)
def canonical(v):return json.dumps(v,sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False).encode()
def digest(v):return hashlib.sha256(v).hexdigest()
def finite(v):return type(v) in (int,float) and math.isfinite(v)
def local(path,pin=None,limit=2*1024**2):
    path=Path(path);st=path.lstat();require(stat.S_ISREG(st.st_mode) and not path.is_symlink() and st.st_nlink==1
        and not getattr(st,'st_file_attributes',0)&0x400 and 0<st.st_size<=limit,'bounded_local_file_required')
    with path.open('rb') as f:
        opened=os.fstat(f.fileno());raw=f.read(limit+1);after=os.fstat(f.fileno())
    key=lambda s:(s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_nlink)
    require(key(st)==key(opened)==key(after)==key(path.lstat()) and len(raw)==st.st_size
        and (pin is None or digest(raw)==pin),'local_file_or_pin_changed');return raw
def load(path,pin,name):
    require(type(pin) is str and re.fullmatch('[0-9a-f]{64}',pin) is not None,'source_registration_pending')
    raw=local(path,pin,512*1024);m=ModuleType(name);m.__file__=str(path);sys.modules[name]=m;exec(compile(raw,str(path),'exec'),m.__dict__);return m
def save(path,value):
    path=Path(path);temp=path.with_name(path.name+'.'+uuid4().hex+'.tmp')
    with temp.open('xb') as f:f.write(canonical(value));f.flush();os.fsync(f.fileno())
    os.replace(temp,path)

def prepare():
    old=load(G4,G4_SHA,'_dinov3_7B_fixed_G4_parent');t=old.tools();old.GPU=GPU
    guard=load(GUARD,GUARD_SHA,'_dinov3_7B_fixed_guard');loader=load(LOADER,LOADER_SHA,'_dinov3_7B_fixed_offline_loader')
    local(WORKER,WORKER_SHA,256*1024);local(CANDIDATE,CANDIDATE_SHA,256*1024)
    for name in ('GpuProcess','GpuState','GuardPolicy','JobSpec','LinuxRuntimeRegistration','ReviewedCommand',
            'ResourceSnapshot','finalize_cleanup','fingerprint','pressure_reasons','systemd_launch_arguments'):
        setattr(t['base'],name,getattr(guard,name))
    t.update(old=old,guard=guard,cpu_guard=guard,loader=loader);context=old.parent_evidence(t)
    proof=json.loads(local(ASSET_PROOF,ASSET_PROOF_SHA,128*1024));rows=proof['completed_7B_files']
    require(proof.get('actual_full_weight_SHA_previously_verified') is True and proof.get('unchanged_file_identities_verified') is True
        and proof.get('config_shape_verified') is True and len(rows)==9,'actual_7B_download_proof_required')
    assets={r['filename']:r for r in rows}
    require(set(assets)==set(loader.FILES),'complete_7B_asset_inventory_required')
    for name,(size,pin) in loader.FILES.items():
        r=assets[name];p=Path(r['path']);st=p.lstat()
        require(r['candidate']=='7B' and r['revision']==loader.REVISION and r['repository']==loader.MODEL_ID
            and (r['bytes'],r['sha256'])==(size,pin) and stat.S_ISREG(st.st_mode) and not p.is_symlink()
            and st.st_nlink==1 and not getattr(st,'st_file_attributes',0)&0x400
            and [st.st_dev,st.st_ino,st.st_size,st.st_mtime_ns,st.st_nlink]==r['identity'],'actual_7B_asset_identity_changed')
    sources={str(p):digest(local(p,limit=512*1024)) for p in
        (SELF,G4,GUARD,WORKER,LOADER,CANDIDATE,old.BASE_SOURCE,old.PROTOCOL_SOURCE,old.CPU_PARENT_SOURCE,old.CPU_GUARD_SOURCE,old.WORKER_SOURCE)}
    return t,context,assets,sources

def policy(g):
    return g.GuardPolicy(shared_authorized_ref='user:2026-10-16-independent-candidate-parallel-protected-sharing',mode='shared_fit_probe',
        max_runtime_seconds=3600,lease_ttl_seconds=5,host_memory_reserve_bytes=32*1024**3,
        reviewed_candidate_scope=SCOPE,memory_max_bytes=24*1024**3,
        gpu_budget_mib=15360,gpu_context_reserve_mib=1024,gpu_free_reserve_mib=16384,gpu_fraction=.313)
def cpu_spec(t,job,manifest):
    b,g=t['base'],t['cpu_guard'];cwd=ROOT+'/'+job
    return g.JobSpec(job_id=job,approved_root=ROOT,cwd=cwd,own_uid=1015,guardian_path=cwd+'/lab_guard.py',
        guardian_sha256=GUARD_SHA,policy=g.GuardPolicy(shared_authorized_ref='user:2026-10-16-independent-candidate-protected-7B-assets',
            mode='cpu',max_runtime_seconds=4000,lease_ttl_seconds=5,host_memory_reserve_bytes=32*1024**3,reviewed_candidate_scope=SCOPE),
        command=g.ReviewedCommand(python_executable=b.PYTHON,python_sha256=b.PYTHON_SHA,
            entrypoint=cwd+'/lab-dinov3-7b-capability.py',entrypoint_sha256=WORKER_SHA,
            arguments=('--receive-assets','--manifest-sha256',digest(canonical(manifest))),
            readonly_file_pins=((cwd+'/asset-manifest.json',digest(canonical(manifest))),),
            review_ref='fixed-official-7B-byte-upload-full-hash-only-no-model-no-GPU'))
def profile(t,cwd,p,upload_sha):
    old=t['old']
    return {'schema_version':1,'purpose':'reviewed_DINO_7B_capability_quiescence_profile_v1','execution_scope':SCOPE,
        'protocol_sha256':old.PROTOCOL_SHA,'candidate_source_sha256':CANDIDATE_SHA,'gpu_uuid':GPU,
        'policy_sha256':digest(canonical(asdict(p))),'cpu_protocol_parent_sha256':old.CPU_PARENT_SHA,
        'cpu_protocol_report':{'path':cwd+'/quiescence-cpu-protocol-report.json','sha256':old.CPU_REPORT_SHA},
        'asset_upload_proof_pin':{'path':cwd+'/asset-upload-proof.json','sha256':upload_sha}}
def gpu_inputs(t,job,upload):
    old=t['old'];cwd=ROOT+'/'+job;p=policy(t['guard']);proof=canonical(upload)
    request={'schema_version':1,'purpose':SCOPE,'candidate_id':'dinov3-7b-lvd-boxhead-v1',
        'asset_dir':upload['spec']['cwd'],'asset_receiver_job_id':upload['job_id'],'asset_upload_proof_sha256':digest(proof),
        'source_7B_download_proof_sha256':ASSET_PROOF_SHA,'candidate_source_sha256':CANDIDATE_SHA,'loader_source_sha256':LOADER_SHA}
    inputs=old.source_inputs(t,cwd,p)
    inputs.pop('lab-quiescent-cuda-smoke-v1.py')
    inputs.update({'lab_guard.py':(GUARD,local(GUARD,GUARD_SHA,512*1024)),
        'lab-dinov3-7b-capability.py':(WORKER,local(WORKER,WORKER_SHA,256*1024)),
        'quiescence-worker-utils.py':(old.WORKER_SOURCE,local(old.WORKER_SOURCE,old.WORKER_SHA,256*1024)),
        'dinov3_detection_candidate.py':(CANDIDATE,local(CANDIDATE,CANDIDATE_SHA,256*1024)),
        'dinov3_7b_offline_backbone.py':(LOADER,local(LOADER,LOADER_SHA,256*1024)),
        'candidate-request.json':(None,canonical(request)),'asset-upload-proof.json':(None,proof),
        'quiescence-profile.json':(None,canonical(profile(t,cwd,p,digest(proof))))})
    return inputs
def gpu_spec(t,job,preflight,context,inputs):
    b,g=t['base'],t['guard'];cwd=ROOT+'/'+job;p=policy(g)
    registration=b.registration_from_preflight(preflight,context['evidence'],context['finalizer'])
    registration=g.LinuxRuntimeRegistration(**asdict(registration));t['old'].choose_gpu(t,preflight,p)
    pins=[(cwd+'/'+name,digest(raw)) for name,(_,raw) in inputs.items()]
    pins.extend(tuple(v) for v in context['evidence']['preparation_pins']);runtime=ROOT+'/environments/cuda-cp310-v1'
    pins.extend([(runtime+'/tree-manifest.json',registration.manifest_sha256),(runtime+'/requirements-audit.json',registration.requirements_audit_sha256),
        (runtime+'/permissions-finalization-receipt.json',context['finalizer']['receipt_sha256'])])
    require(len(pins)==len(dict(pins)),'unique_GPU_metadata_pins_required')
    return g.JobSpec(job_id=job,approved_root=ROOT,cwd=cwd,own_uid=1015,guardian_path=cwd+'/lab_guard.py',guardian_sha256=GUARD_SHA,
        gpu_uuid=GPU,policy=p,command=g.ReviewedCommand(python_executable=b.PYTHON,python_sha256=b.PYTHON_SHA,
            entrypoint=cwd+'/lab-dinov3-7b-capability.py',entrypoint_sha256=WORKER_SHA,arguments=(),readonly_file_pins=tuple(pins),
            runtime_registration=registration,fit_probe_scope=SCOPE,review_ref='fixed-pretrained-7B-synthetic-positive-normal-head-save-reload-capability',
            reviewed_allocator_ref='fixed-15360MiB-memory-admission-does-not-partition-compute',
            quiescence_profile_pin=(cwd+'/quiescence-profile.json',digest(inputs['quiescence-profile.json'][1]))))
def reconstruct(g,value):
    row=dict(value);cmd=dict(row.pop('command'));cmd['arguments']=tuple(cmd['arguments']);cmd['readonly_file_pins']=tuple(tuple(v) for v in cmd['readonly_file_pins'])
    if cmd.get('runtime_registration') is not None:cmd['runtime_registration']=g.LinuxRuntimeRegistration(**cmd['runtime_registration'])
    if cmd.get('quiescence_profile_pin') is not None:cmd['quiescence_profile_pin']=tuple(cmd['quiescence_profile_pin'])
    row['policy']=g.GuardPolicy(**row['policy']);return g.JobSpec(**row,command=g.ReviewedCommand(**cmd))

def artifact_script(base,names):
    require(all(re.fullmatch(r'[A-Za-z0-9_.-]+\.json',n) is not None for n in names),'artifact_names_changed')
    return base.COMMON+"\nimport base64\nfolder=pathlib.Path(c['cwd']);directory(folder)\nrows={}\n"+\
        'for name in '+repr(names)+":\n p=folder/name\n if p.exists():\n  raw=content(p,131072);rows[name]={'sha256':hashlib.sha256(raw).hexdigest(),'bytes':len(raw),'raw_base64':base64.b64encode(raw).decode(),'value':json.loads(raw)}\n"+\
        "print(json.dumps({'artifacts':rows,'source_pins_unchanged':source_pins()}))\n"
def quiet_artifact_script(base):
    script=base.COMMON+r'''
import base64,re
folder=pathlib.Path(c['cwd']);directory(folder)
names=['quiescence-profile.json','quiescence-binding.json','quiescence-compute-finished.json','dinov3-7B-capability-result.json']
for pattern in ('quiescence-ack-*.json','quiescence-release-*.json'):
 found=sorted(p.name for p in folder.glob(pattern))
 if len(found)>64:raise ValueError('dinov3_7B_parent_quiet_artifact_limit')
 names.extend(found)
rows={};total=0
for name in names:
 if not re.fullmatch(r'(?:quiescence-(?:profile|binding|compute-finished|(?:ack|release)-[0-9]{6})|dinov3-7B-capability-result)\.json',name):raise ValueError('dinov3_7B_parent_artifact_name')
 p=folder/name
 if not p.exists():continue
 raw=content(p,131072);total+=len(raw)
 if total>2*1024**2:raise ValueError('dinov3_7B_parent_artifact_total')
 rows[name]={'sha256':hashlib.sha256(raw).hexdigest(),'bytes':len(raw),'raw_base64':base64.b64encode(raw).decode(),'value':json.loads(raw)}
print(json.dumps({'artifacts':rows,'source_pins_unchanged':source_pins()}))
'''
    return script
def raw_artifact(proof,name):
    require(type(proof) is dict and proof.get('source_pins_unchanged') is True,'actual_artifact_source_closure_required')
    pin=proof['artifacts'][name];require(set(pin)=={'sha256','bytes','raw_base64','value'},'artifact_raw_fields_changed')
    raw=base64.b64decode(pin['raw_base64'],validate=True)
    require(type(pin['bytes']) is int and 0<len(raw)<=131072 and len(raw)==pin['bytes'] and digest(raw)==pin['sha256']
        and json.loads(raw)==pin['value'],'artifact_actual_bytes_changed');return pin['value']

def no_worker_audit_script(base):
    # Reuse the exact ownership/PID/cgroup/NVML audit. Only append fixed named
    # absence observations; this never signals, waits for, or accepts a PID.
    script=base.POST_AUDIT.replace('print(json.dumps({','audit={',1).rstrip()
    require(script.endswith('}))'),'fixed_post_audit_shape_changed')
    return script[:-2]+"\naudit['no_worker_artifact_absence']={name:not (folder/name).exists() and not (folder/name).is_symlink() for name in "+repr(NO_WORKER_MARKERS)+"}\nprint(json.dumps(audit))\n"

def denied_without_worker(record,audit,r,spec,owner,g):
    admission=r.get('admission') or {};keys=r.get('owned_identity_keys');absence=audit.get('no_worker_artifact_absence')
    require(record.get('execution_attempted') is True and record.get('ssh_connection_closed') is True
        and record.get('lease_close_unverified') is None and record.get('sftp_close_unverified') is None
        and r.get('state')=='admission_denied' and admission.get('admitted') is False
        and type(admission.get('reasons')) is list and 0<len(admission['reasons'])<=64
        and all(type(v) is str and 0<len(v)<=160 for v in admission['reasons'])
        and admission.get('policy_sha256')==spec.policy.fingerprint and admission.get('gpu_uuid')==spec.gpu_uuid
        and admission.get('baseline_sha256')==g.fingerprint(r.get('baseline'))
        and admission.get('cgroup_readback_sha256')==r['kernel_control_initial']['readback_sha256']
        and type(admission.get('current_sha256')) is str and re.fullmatch('[0-9a-f]{64}',admission['current_sha256']) is not None,
        'closed_SSH_exact_no_worker_admission_denial_required')
    require('worker' not in r and 'worker_exit_code' not in r and 'worker_returncode_after_owned_cleanup' not in r
        and type(r.get('remaining_worker_processes')) is int and r['remaining_worker_processes']==0
        and type(r.get('remaining_owned_gpu_processes')) is int and r['remaining_owned_gpu_processes']==0
        and keys==[list(owner.key)] and r.get('main_popen_reap_events')==[] and r.get('terminal_pending_events',[])==[]
        and r.get('retired_pids',[])==[] and audit.get('worker_ready_exists') is False
        and audit.get('snapshot',{}).get('gpu_telemetry_complete') is True
        and audit.get('runtime_receipt') is None and audit.get('allocator_receipt') is None and audit.get('cuda_result') is None
        and type(absence) is dict and set(absence)==set(NO_WORKER_MARKERS) and all(v is True for v in absence.values())
        and finite(r.get('guardian_finished_monotonic')) and r['guardian_finished_monotonic']<=audit['snapshot']['observed_monotonic'],
        'no_started_worker_GPU_or_terminal_work_required')
    proof=record.get('artifacts') or {};rows=proof.get('artifacts')
    require(proof.get('source_pins_unchanged') is True and type(rows) is dict
        and set(rows)==({'quiescence-profile.json'} if spec.gpu_uuid is not None else set()),'no_worker_execution_artifacts_required')
    if spec.gpu_uuid is not None:
        raw_artifact(proof,'quiescence-profile.json')
        require(rows['quiescence-profile.json']['sha256']==spec.command.quiescence_profile_pin[1]
            and r.get('quiescence_monitor_checks')==0 and r.get('quiescence') is None
            and r.get('quiescence_final_poll_freshness_verified') is False,'GPU_denial_has_no_quiescence_execution')

def typed_audits(t,record,g,spec,*,success=False):
    audits=record.get('audits');require(type(audits) is list and len(audits)==2,'two_actual_cleanup_observations_required')
    stamps=[]
    for audit in audits:
        cleanup=t['old'].typed_cleanup(g,audit,spec);r=audit['receipt']
        require(cleanup.get('cleanup_verified') is True and cleanup.get('remaining_owned_gpu_processes')==0
            and r.get('worker_cleanup_verified') is True and r.get('policy_sha256')==spec.policy.fingerprint
            and r.get('guardian_sha256')==spec.guardian_sha256,'typed_owned_cleanup_required')
        if success:require(r.get('state')=='worker_succeeded' and type(r.get('worker_exit_code')) is int and r['worker_exit_code']==0,'actual_successful_worker_required')
        owner=g.ProcessIdentity(**r['guardian']);keys={tuple(v) for v in r.get('owned_identity_keys',[])}
        no_worker='worker' not in r and r.get('state')=='admission_denied' and not success
        if no_worker:
            require(owner.uid==1015 and owner.cwd==spec.cwd and owner.cgroup.endswith('/'+spec.unit)
                and '/user-1015.slice/' in owner.cgroup and owner.key in keys,'actual_denied_guardian_identity_required')
            denied_without_worker(record,audit,r,spec,owner,g)
        else:
            worker=g.ProcessIdentity(**r['worker'])
            require(owner.uid==worker.uid==1015 and owner.cwd==worker.cwd==spec.cwd and owner.cgroup==worker.cgroup
                and owner.cgroup.endswith('/'+spec.unit) and '/user-1015.slice/' in owner.cgroup and worker.pgid==worker.pid
                and owner.key in keys and worker.key in keys,'actual_owned_worker_identity_required')
        controls=('kernel_control_initial','kernel_control_cleanup') if no_worker else ('kernel_control_initial','kernel_control_last','kernel_control_cleanup')
        if no_worker:require('kernel_control_last' not in r,'denied_job_must_have_no_live_worker_poll')
        for name in controls:
            v=dict(r[name]);v['members']=tuple(v['members'])
            if 'cpu_affinities' in v:v['cpu_affinities']=tuple((pid,tuple(cores)) for pid,cores in v['cpu_affinities'])
            if 'nice_values' in v:v['nice_values']=tuple(tuple(x) for x in v['nice_values'])
            if 'member_identities' in v:v['member_identities']=tuple(g.ProcessIdentity(**x) for x in v['member_identities'])
            if 'retired_members' in v:v['retired_members']=tuple(v['retired_members'])
            actual=g.CgroupEvidence(**v);require(not g._control_reasons(actual,spec.policy,now=actual.observed_monotonic,
                expected_unit=spec.unit,expected_main_pid=owner.pid),'actual_kernel_protection_required')
            if no_worker:require(actual.path==owner.cgroup and actual.members==(owner.pid,), 'denied_job_has_only_guardian_member')
        stamps.append((audit['observed_monotonic'],audit['snapshot']['observed_monotonic']))
    require(all(finite(v) for row in stamps for v in row) and stamps[1][0]>stamps[0][0] and stamps[1][1]>stamps[0][1],
        'two_distinct_fresh_cleanup_snapshots_required');return True

def validate_upload(t,record):
    manifest=record['manifest'];spec=reconstruct(t['cpu_guard'],record['spec'])
    require(asdict(spec)==asdict(cpu_spec(t,record['job_id'],manifest)) and record.get('state')=='protected_7B_asset_upload_verified'
        and record.get('ssh_connection_closed') is True and type(record.get('exit_code')) is int and record['exit_code']==0,
        'exact_successful_CPU_upload_required')
    typed_audits(t,record,t['cpu_guard'],spec,success=True);value=raw_artifact(record['artifacts'],'receiver-done.json')
    require(value.get('state')=='official_7B_assets_full_SHA_verified' and value.get('job_id')==spec.job_id
        and value.get('manifest_sha256')==digest(canonical(manifest)) and value.get('rate_limit_bytes_per_second')==RATE
        and value.get('model_loaded') is False and value.get('GPU_used') is False and value.get('credentials_received') is False,
        'actual_CPU_full_asset_SHA_required')
    require(set(value['files'])==set(t['loader'].FILES),'complete_uploaded_assets_required')
    for name,(size,pin) in t['loader'].FILES.items():
        row=value['files'][name];require(row['path']==spec.cwd+'/'+name and (row['bytes'],row['sha256'])==(size,pin)
            and type(row.get('stat_key')) is list and len(row['stat_key'])==8 and row['stat_key'][2]==1015
            and stat.S_ISREG(row['stat_key'][3]) and stat.S_IMODE(row['stat_key'][3])==0o600 and row['stat_key'][4]==1
            and row['stat_key'][5]==size,'actual_uploaded_asset_identity_required')
    committed=validate_committed_asset_prefix(t,record)
    require(set(committed)==set(value['files']) and all(committed[n]==value['files'][n] for n in committed),'all_committed_file_receipts_required')
    return value

def validate_committed_asset_prefix(t,record):
    """Retain successful whole files from a closed failed upload, never a cache.

    This does not authorize reuse. A caller must separately obtain and validate
    fresh retained FD identities with the helper below before a new attempt.
    """
    manifest=record['manifest'];spec=reconstruct(t['guard'],record['spec'])
    require(asdict(spec)==asdict(cpu_spec(t,record['job_id'],manifest)) and record.get('cleanup_verified') is True
        and record.get('ssh_connection_closed') is True,'closed_original_upload_scope_required')
    typed_audits(t,record,t['guard'],spec);proof=record['artifacts'];names=sorted(n for n in proof['artifacts'] if n.startswith('asset-verified-'))
    require(names==['asset-verified-'+str(i).zfill(6)+'.json' for i in range(1,len(names)+1)] and len(names)<=9,'ordered_committed_prefix_required')
    result={};ordered=sorted(t['loader'].FILES)
    for i,name in enumerate(names):
        receipt=raw_artifact(proof,name);filename=ordered[i];size,pin=t['loader'].FILES[filename];row=receipt.get('file') or {}
        require(receipt.get('schema_version')==1 and receipt.get('purpose')=='committed_official_7B_single_asset_full_SHA_v1'
            and receipt.get('job_id')==spec.job_id and receipt.get('manifest_sha256')==digest(canonical(manifest))
            and receipt.get('filename')==filename and receipt.get('reusable_only_after_typed_job_cleanup_and_fresh_retained_FD_identity') is True
            and row.get('path')==spec.cwd+'/'+filename and (row.get('bytes'),row.get('sha256'))==(size,pin),'committed_official_file_binding_required')
        identity=row.get('stat_key');require(type(identity) is list and len(identity)==8 and all(type(v) is int for v in identity)
            and identity[2]==1015 and stat.S_ISREG(identity[3]) and stat.S_IMODE(identity[3])==0o600 and identity[4]==1
            and identity[5]==size,'committed_owned_single_file_identity_required')
        result[filename]=row
    return result

def committed_asset_identity_script(base):
    """Read-only exact-FD metadata; no weights read, signals or model imports."""
    return base.COMMON+r'''
import re
folder=pathlib.Path(c['cwd']);directory(folder);rows={}
for name,expected in c['committed'].items():
 if not re.fullmatch(r'(?:config|preprocessor_config|model\.safetensors\.index)\.json|model-0000[1-6]-of-00006\.safetensors',name):raise ValueError('7B_committed_name')
 p=folder/name;before=p.lstat()
 if not stat.S_ISREG(before.st_mode) or before.st_uid!=1015 or stat.S_IMODE(before.st_mode)!=0o600 or before.st_nlink!=1:raise ValueError('7B_committed_private_file')
 key=lambda s:[s.st_dev,s.st_ino,s.st_uid,s.st_mode,s.st_nlink,s.st_size,s.st_mtime_ns,s.st_ctime_ns]
 with os.fdopen(os.open(p,os.O_RDONLY|os.O_NOFOLLOW),'rb') as f:
  if key(before)!=key(os.fstat(f.fileno())) or key(before)!=key(p.lstat()) or key(before)!=expected['stat_key']:raise ValueError('7B_committed_FD_identity_changed')
 rows[name]={'path':str(p),'stat_key':key(before),'file_bytes_not_read':True}
print(json.dumps({'job_id':folder.name,'fresh_retained_FD_identities':rows,'source_pins_unchanged':source_pins(),'GPU_used':False,'processes_modified':False}))
'''

def validate_committed_reuse_identities(t,record,observed):
    committed=validate_committed_asset_prefix(t,record);spec=reconstruct(t['guard'],record['spec'])
    require(bool(committed) and observed.get('job_id')==spec.job_id and observed.get('source_pins_unchanged') is True
        and observed.get('GPU_used') is False and observed.get('processes_modified') is False
        and type(observed.get('fresh_retained_FD_identities')) is dict and set(observed['fresh_retained_FD_identities'])==set(committed),
        'fresh_original_committed_FD_observation_required')
    for name,row in committed.items():require(observed['fresh_retained_FD_identities'][name]=={'path':row['path'],'stat_key':row['stat_key'],'file_bytes_not_read':True},'committed_FD_reuse_identity_changed')
    return committed

def validate_capability(t,record,upload,context):
    spec=reconstruct(t['guard'],record['spec']);inputs=gpu_inputs(t,spec.job_id,upload)
    require(asdict(spec)==asdict(gpu_spec(t,spec.job_id,record['preflight'],context,inputs))
        and record.get('state')=='pretrained_7B_capability_and_cleanup_verified' and record.get('ssh_connection_closed') is True
        and type(record.get('exit_code')) is int and record['exit_code']==0,'exact_successful_GPU_capability_required')
    typed_audits(t,record,t['guard'],spec,success=True);r=record['audits'][-1]['receipt'];audit=record['audits'][-1]
    require(r.get('fit_probe_scope')==SCOPE and r.get('runtime_registration')==asdict(spec.command.runtime_registration)
        and type(r.get('quiescence_monitor_checks')) is int and r['quiescence_monitor_checks']>=1
        and finite(r.get('quiescence_observed_max_gap_seconds')) and 0<=r['quiescence_observed_max_gap_seconds']<=.5
        and r.get('quiescence_final_poll_freshness_verified') is True,'continuous_quiescence_guard_required')
    t['old'].validate_pending_events(r)
    runtime=audit.get('runtime_receipt') or {};registration=asdict(spec.command.runtime_registration)
    require(runtime.get('state')=='completed_runtime_reverified' and runtime.get('tree_reverified_after_entrypoint') is True
        and runtime.get('registration')==runtime.get('after_registration')==registration
        and runtime.get('file_count')==runtime.get('after_file_count')==21218
        and runtime.get('site_bytes')==runtime.get('after_site_bytes')==7294966618
        and runtime.get('isolated') is True and runtime.get('no_site') is True and runtime.get('dont_write_bytecode') is True,
        'actual_whole_runtime_before_after_required')
    allocator=audit.get('allocator_receipt') or {}
    require(allocator.get('fit_probe_scope')==SCOPE and allocator.get('runtime_registration')==registration
        and allocator.get('gpu_uuid')==GPU and allocator.get('allocator_budget_bytes')==15360*1024**2
        and allocator.get('backend')=='pytorch_caching_allocator' and allocator.get('hard_gpu_isolation') is False,
        'actual_pre_model_allocator_required')
    proof=record['artifacts'];binding=raw_artifact(proof,'quiescence-binding.json');t['protocol'].binding(binding)
    expected_profile=profile(t,spec.cwd,spec.policy,digest(canonical(upload)))
    require(raw_artifact(proof,'quiescence-profile.json')==expected_profile and binding['job_id']==spec.job_id
        and binding['cwd']==spec.cwd and binding['gpu_uuid']==GPU and binding['policy_sha256']==spec.policy.fingerprint
        and binding['profile_sha256']==spec.command.quiescence_profile_pin[1]
        and binding['boot_id']==audit['snapshot']['boot_id']==r['baseline']['boot_id']
        and binding['worker']=={k:r['worker'][k] for k in ('pid','uid','start_ticks','pgid')}
        and binding['guardian_key']==[r['guardian'][k] for k in ('pid','uid','start_ticks')],'actual_quiet_binding_required')
    result=raw_artifact(proof,'dinov3-7B-capability-result.json');n=result['pacing']['completed_quiet_windows']
    require(type(n) is int and 3<=n<=64,'actual_quiet_windows_required');previous=None;history=[]
    for i in range(1,n+1):
        ack=raw_artifact(proof,t['protocol'].ack_name(i));release=raw_artifact(proof,t['protocol'].release_name(i))
        t['protocol'].validate_ack(ack,binding,i,now=ack['drained_monotonic'])
        t['protocol'].validate_release(release,binding,i,ack,now=release['released_monotonic'])
        require(previous is None or previous['released_monotonic']<=ack['synchronize_started_monotonic'],'actual_quiet_order_required');previous=release
        history.append({'sequence':i,'stage':ack['stage'],'drained_monotonic':ack['drained_monotonic'],
            'released_monotonic':release['released_monotonic'],'quiet_sample_count':release['quiet_sample_count']})
    require(set(proof['artifacts'])=={'quiescence-profile.json','quiescence-binding.json','quiescence-compute-finished.json','dinov3-7B-capability-result.json'}
        |{t['protocol'].ack_name(i) for i in range(1,n+1)}|{t['protocol'].release_name(i) for i in range(1,n+1)},'actual_artifact_closure_required')
    pacing=result['pacing'];gp=r.get('quiescence') or {}
    require(pacing.get('binding')==gp.get('binding')==binding and pacing.get('last_release')==gp.get('last_release')==previous
        and gp.get('completed_quiet_windows')==n and gp.get('source_bound_no_more_gpu_launches') is True
        and pacing.get('bounded_window_history')==history and pacing.get('training_gate_opened') is True
        and raw_artifact(proof,'quiescence-compute-finished.json')=={'schema_version':1,'purpose':'quiescent_gpu_compute_finished_v1',
            'binding':binding,'last_release':previous,'no_more_gpu_launches':True},'source_bound_no_more_GPU_required')
    source=validate_upload(t,upload);bulk=result.get('bulk_asset_FD_proof') or {}
    require(bulk.get('purpose')=='retained_DINO_7B_assets_before_after_full_SHA_v1' and bulk.get('same_open_FDs_retained') is True
        and bulk.get('rate_limit_bytes_per_second')==RATE and bulk.get('model_asset_modified') is False
        and bulk.get('before')==bulk.get('after')==source['files'],'same_uploaded_asset_FDs_and_full_SHA_before_after_required')
    require(result.get('state')=='pretrained_DINOv3_7B_synthetic_head_capability_completed' and result.get('job_id')==spec.job_id
        and result.get('gpu_uuid')==GPU and result.get('worker')==binding['worker'] and result.get('model_loaded') is True
        and result.get('GPU_used') is True and result.get('fit_scope')==SCOPE and result.get('input_shape')==[3,1024,1024]
        and result.get('synthetic_optimizer_steps')==2 and result.get('synthetic_positive_steps')==result.get('synthetic_normal_steps')==1
        and result.get('head_before')!=result.get('head_after') and result.get('reload_predictions_close') is True
        and result.get('backbone_gradients_absent') is True and result.get('real_TRAIN_or_DEV_images')==0
        and result.get('candidate_TRAIN_or_accuracy_qualified') is False and result.get('probe_weights_must_not_initialize_full_training') is True
        and result.get('no_more_gpu_launches_after_finished_marker') is True and result.get('allocator_fraction')==allocator['fraction']
        and result.get('hard_compute_partition') is False and result.get('zero_impact_claimed') is False
        and finite(result.get('fit_save_reload_and_posthash_wall_seconds')) and result['fit_save_reload_and_posthash_wall_seconds']>0
        and all(type(result.get(k)) is int and 0<=result[k]<=15360*1024**2 for k in ('peak_allocated_bytes','peak_reserved_bytes')),
        'actual_pretrained_7B_two_step_capability_required')
    backbone=result.get('backbone_load') or {};head=result.get('saved_head') or {};losses=result.get('actual_losses')
    require(backbone.get('purpose')=='official_DINOv3_7B_offline_one_tensor_BF16_load_v1' and backbone.get('model_id')==t['loader'].MODEL_ID
        and backbone.get('revision')==t['loader'].REVISION and backbone.get('source_weight_bundle_sha256')==t['loader'].WEIGHT_BUNDLE_SHA256
        and backbone.get('source_weight_bytes')==t['loader'].WEIGHT_BYTES and backbone.get('source_precision')=='float32'
        and backbone.get('source_weight_identity_algorithm')=='canonical_official_nine_file_inventory_v1'
        and backbone.get('source_weight_files')=={n:{'bytes':t['loader'].FILES[n][0],'sha256':t['loader'].FILES[n][1]} for n in t['loader'].SHARDS}
        and backbone.get('tensor_count')==687 and backbone.get('parameter_count')==6716035072
        and backbone.get('maximum_single_source_tensor_bytes')==128*1024**2
        and backbone.get('loaded_precision')=='bfloat16' and backbone.get('all_source_tensors_finite') is True
        and backbone.get('nonpersistent_rope_buffer_reconstructed') is True and backbone.get('attention_implementation')=='sdpa'
        and backbone.get('network_used') is False and backbone.get('trust_remote_code') is False and backbone.get('training_or_accuracy_qualified') is False,
        'official_finite_offline_7B_backbone_required')
    require(head.get('path')==spec.cwd+'/synthetic-capability-head.pth' and type(head.get('sha256')) is str
        and re.fullmatch('[0-9a-f]{64}',head['sha256']) is not None and head.get('backbone_sha256')==backbone['source_weight_bundle_sha256']
        and head.get('head_fingerprint')==result['head_after'] and head.get('weights_only_CPU_reload_verified') is True
        and head.get('training_resume_authorized') is False and head.get('execution_qualified') is False
        and type(head.get('bytes')) is int and 0<head['bytes']<=256*1024**2,'actual_saved_reloaded_head_required')
    require(type(losses) is list and len(losses)==2 and [row.get('synthetic_positive_target') for row in losses]==[True,False],
        'actual_two_loss_rows_required')
    for row in losses:
        values=row.get('losses');require(type(values) is dict and set(values)=={'classification','bbox_regression','bbox_ctrness'}
            and all(finite(v) and v>=0 for v in values.values()) and sum(values.values())>0
            and finite(row.get('gradient_norm_before_clip')) and row['gradient_norm_before_clip']>0,'actual_finite_losses_required')
        if row['synthetic_positive_target']:require(values['bbox_regression']>0 and values['bbox_ctrness']>0,'actual_positive_box_supervision_required')
    return {'state':'pretrained_7B_capability_and_cleanup_verified','job_id':spec.job_id,'model_loaded':True,'GPU_used':True,
        'cleanup_verified':True,'real_TRAIN_or_DEV_images':0,'candidate_TRAIN_or_accuracy_qualified':False,'result':result}

def validate_success(report,*,expected_parent_sha256):
    t,context,assets,sources=prepare()
    require(type(expected_parent_sha256) is str and digest(local(SELF,limit=512*1024))==expected_parent_sha256
        and report.get('source_pins')==sources and report.get('source_pins',{}).get(str(SELF))==expected_parent_sha256,
        'actual_complete_frozen_parent_source_closure_required')
    run=report.get('run_id');require(type(run) is str and str(UUID(run))==run
        and report.get('state')=='pretrained_7B_capability_and_cleanup_verified' and report.get('purpose')==SCOPE
        and report.get('cleanup_verified') is True and report.get('local_sources_unchanged') is True
        and report.get('real_TRAIN_or_DEV_images')==0 and report.get('candidate_TRAIN_or_accuracy_qualified') is False
        and finite(report.get('elapsed_wall_seconds')) and report['elapsed_wall_seconds']>0
        and not any(k.endswith('_error_type') or k=='error_type' for k in report),'actual_qualified_run_required')
    upload=report['CPU_upload'];capability=report['GPU_capability']
    for r in (upload,capability):
        require(r.get('qualification_completed') is True and r==json.loads(local(QA/(r['job_id']+'.json'),limit=8*1024**2)),
            'same_original_phase_report_required')
    result=validate_capability(t,capability,upload,context)
    require(report.get('qualified')==result,'actual_qualification_summary_changed')
    return {k:v for k,v in result.items() if k!='result'}

@contextmanager
def own_candidate_and_device_lock():
    import msvcrt
    RUNTIME_LOCAL.mkdir(parents=True,exist_ok=True);devices=PROJECT/'runtime/candidate-device-leases';devices.mkdir(parents=True,exist_ok=True)
    handles=[]
    try:
        for path in (RUNTIME_LOCAL/'controller.lock',devices/(GPU+'.lock')):
            if not path.exists():
                try:
                    with path.open('xb') as f:f.write(b'1')
                except FileExistsError:pass
            f=path.open('r+b');handles.append(f);f.seek(0)
            try:msvcrt.locking(f.fileno(),msvcrt.LK_NBLCK,1)
            except OSError:raise ValueError('dinov3_7B_parent_candidate_or_device_active') from None
        owner=RUNTIME_LOCAL/'active-owner.json'
        require(not owner.exists() or json.loads(local(owner,limit=65536)).get('active') is False,'prior_owner_cleanup_unknown')
        yield owner
    finally:
        for f in reversed(handles):
            try:f.seek(0);msvcrt.locking(f.fileno(),msvcrt.LK_UNLCK,1)
            except OSError:pass
            f.close()

def transfer_stream(sftp,local_path,remote_path,expected_size,expected_sha,check,*,clock=time.monotonic,sleep=time.sleep):
    before=Path(local_path).lstat();same=lambda s:(s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_nlink)
    require(stat.S_ISREG(before.st_mode) and not Path(local_path).is_symlink() and before.st_nlink==1 and before.st_size==expected_size,'source_asset_identity_required')
    h=hashlib.sha256();sent=0;started=clock()
    with Path(local_path).open('rb') as source,sftp.file(remote_path,'r+b') as dest:
        dest.settimeout(.5);dest.set_pipelined(False)
        st=dest.stat();require(st.st_uid==1015 and stat.S_ISREG(st.st_mode) and stat.S_IMODE(st.st_mode)==0o600 and st.st_size==0,'remote_private_empty_asset_required')
        require(same(os.fstat(source.fileno()))==same(before),'source_open_FD_changed')
        for block in iter(lambda:source.read(CHUNK),b''):
            check();delay=(sent+len(block))/RATE-(clock()-started)
            if delay>0:sleep(delay)
            check();require(sent+len(block)<=expected_size,'source_asset_grew');dest.write(block);h.update(block);sent+=len(block)
        dest.flush();st=dest.stat()
        require(st.st_uid==1015 and stat.S_ISREG(st.st_mode) and stat.S_IMODE(st.st_mode)==0o600 and st.st_size==expected_size
            and same(os.fstat(source.fileno()))==same(before)==same(Path(local_path).lstat()),'stream_asset_identity_changed')
    require(sent==expected_size and h.hexdigest()==expected_sha,'full_local_stream_SHA_required');check();return sent

def stage_job(t,context,spec,documents,*,upload_assets=None):
    b=t['base'];client=sftp=channel=None;record={'schema_version':1,'job_id':spec.job_id,'spec':asdict(spec),'started_at':time.time(),
        'state':'created_not_connected','execution_attempted':False,'cleanup_verified':None,'audits':[]};path=QA/(spec.job_id+'.json')
    if upload_assets is not None:record['manifest']=json.loads(documents['asset-manifest.json'])
    save(path,record);last=[0.];started=[0.]
    def tick(*,allow_finished=False):
        require(channel is not None,'remote_guard_missing')
        if channel.exit_status_ready():
            if allow_finished:return False
            require(False,'remote_guard_stopped')
        now=time.monotonic();require(now-started[0]<=spec.policy.max_runtime_seconds+30,'remote_parent_deadline')
        if now-last[0]>=.3:channel.sendall(b'lease\n');last[0]=now
        if channel.recv_ready():record['discarded_output_bytes']=record.get('discarded_output_bytes',0)+len(channel.recv(65536))
        if channel.recv_stderr_ready():record['discarded_output_bytes']=record.get('discarded_output_bytes',0)+len(channel.recv_stderr(65536))
        require(record.get('discarded_output_bytes',0)<=2*1024**2,'guardian_output_limit')
        return True
    try:
        client=b.connect();record['connected']=True
        require(b.remote_json(client,b.SETUP)=={'own_uid':1015,'root':ROOT,'python_sha256':b.PYTHON_SHA,'python_version':[3,10,12],
            'isolated':True,'no_site':True},'exact_remote_platform_required')
        sftp=client.open_sftp();sftp.mkdir(spec.cwd,mode=0o700)
        for name,raw in {**documents,'spec.json':canonical(asdict(spec))}.items():
            require(re.fullmatch(r'[A-Za-z0-9_.-]+',name) is not None,'staged_filename_changed')
            with sftp.file(spec.cwd+'/'+name,'wx') as f:sftp.chmod(spec.cwd+'/'+name,0o600);f.write(raw)
        if spec.gpu_uuid is not None:
            constants={'guard_path':spec.guardian_path,'guard_sha256':GUARD_SHA,'runtime':ROOT+'/environments/cuda-cp310-v1',
                'evidence':context['evidence'],'finalizer':context['finalizer'],'lock_sha256':b.LOCK_SHA,'input_sha256':b.INPUT_SHA,
                'installer_sha256':b.INSTALLER_SHA,'python_sha256':b.PYTHON_SHA,
                'pins':[[spec.cwd+'/'+n,digest(raw)] for n,raw in documents.items()]+[[b.PYTHON,b.PYTHON_SHA]]+context['evidence']['preparation_pins']}
            pre=b.remote_json(client,b.PREFLIGHT,constants);fresh=gpu_spec(t,spec.job_id,pre,context,{n:(None,v) for n,v in documents.items()})
            require(asdict(fresh)==asdict(spec),'fresh_GPU_admission_or_runtime_changed');record['preflight']=pre
        g=t['guard'] if spec.gpu_uuid is not None else t['cpu_guard'];channel=client.get_transport().open_session(timeout=10)
        record.update(execution_attempted=True,state='launch_requested');save(path,record)
        channel.exec_command(shlex.join(['env','XDG_RUNTIME_DIR=/run/user/1015','DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/1015/bus',
            *g.systemd_launch_arguments(spec,spec.cwd+'/spec.json')]))
        started[0]=time.monotonic();channel.sendall(b'lease\n');last[0]=time.monotonic()
        if upload_assets is not None:
            ready=False;deadline=time.monotonic()+25;script=artifact_script(b,['receiver-ready.json'])
            while time.monotonic()<deadline:
                tick();proof=b.remote_json(client,script,b.audit_constants(spec),timeout=2)
                if 'receiver-ready.json' in proof['artifacts']:
                    value=raw_artifact(proof,'receiver-ready.json');require(value=={'job_id':spec.job_id,'manifest_sha256':digest(documents['asset-manifest.json']),'ready':True,'GPU_used':False},'receiver_ready_binding_changed');ready=True;break
                time.sleep(.1)
            require(ready,'guarded_receiver_not_ready')
            for name,r in sorted(upload_assets.items()):
                tick();remote=spec.cwd+'/'+name+'.incoming'
                with sftp.file(remote,'wx') as f:sftp.chmod(remote,0o600)
                transfer_stream(sftp,r['path'],remote,r['bytes'],r['sha256'],tick)
            with sftp.file(spec.cwd+'/upload-complete.json','wx') as f:
                sftp.chmod(spec.cwd+'/upload-complete.json',0o600);f.write(canonical({'job_id':spec.job_id,'manifest_sha256':digest(documents['asset-manifest.json'])}))
        while not channel.exit_status_ready():
            if not tick(allow_finished=True):break
            time.sleep(.05)
        record['exit_code']=channel.recv_exit_status()
    except BaseException as error:
        record.update(error_type=type(error).__name__)
        if isinstance(error,b.FixedHelperFailure):record['fixed_helper_failure']=error.diagnostic
        if type(error) is ValueError and re.fullmatch(r'dinov3_7B_parent_[a-zA-Z0-9_]+',str(error)):record['error_code']=str(error)
    finally:
        if channel is not None:
            try:channel.shutdown_write();channel.close()
            except Exception:record['lease_close_unverified']=True
        if sftp is not None:
            try:sftp.close()
            except Exception:record['sftp_close_unverified']=True
        try:
            if client is not None and (client.get_transport() is None or not client.get_transport().is_active()):client.close();client=b.connect()
            if client is not None and record['execution_attempted']:
                constants=b.audit_constants(spec);deadline=time.monotonic()+25
                while True:
                    first=b.remote_json(client,b.POST_AUDIT,constants,timeout=20)
                    if first.get('unit_inactive') is True or time.monotonic()>=deadline:break
                    time.sleep(.2)
                no_worker=(first.get('receipt') or {}).get('state')=='admission_denied' and 'worker' not in (first.get('receipt') or {})
                if no_worker:
                    record['initial_post_exit_audit']=first
                    first=b.remote_json(client,no_worker_audit_script(b),constants,timeout=20)
                record['audits']=[first]
                script=quiet_artifact_script(b) if spec.gpu_uuid is not None else artifact_script(b,CPU_ARTIFACTS)
                record['artifacts']=b.remote_json(client,script,constants,timeout=20,limit=4*1024**2)
                second=b.remote_json(client,no_worker_audit_script(b) if no_worker else b.POST_AUDIT,constants,timeout=20);record['audits'].append(second)
                if no_worker:record['denial_cleanup_pending_SSH_close']=True
                else:typed_audits(t,record,g,spec);record['cleanup_verified']=True
            elif client is not None:
                constants=b.no_launch_constants(spec.job_id,context['finalizer_report'])
                record['no_launch_audit']=b.remote_json(client,b.NO_LAUNCH_AUDIT,constants,timeout=20)
                record.update(b.evaluate_no_launch(record['no_launch_audit'],spec.job_id,execution_attempted=False))
        except BaseException as error:
            record['cleanup_verified']=None;record['audit_error_type']=type(error).__name__
            if isinstance(error,b.FixedHelperFailure):record['audit_fixed_helper_failure']=error.diagnostic
        closed=True
        if client is not None:
            try:client.close()
            except Exception:closed=False
        record.update(ssh_connection_closed=closed,elapsed_wall_seconds=time.time()-record['started_at'])
        if record.get('denial_cleanup_pending_SSH_close') is True:
            try:typed_audits(t,record,g,spec);record['cleanup_verified']=True;record.pop('denial_cleanup_pending_SSH_close')
            except Exception as error:record.update(cleanup_verified=None,audit_error_type=type(error).__name__)
        save(path,record)
    return record

def execute():
    t,context,assets,sources=prepare();QA.mkdir(parents=True,exist_ok=True)
    recipe={'purpose':SCOPE,'source_pins':sources,'actual_7B_download_proof_sha256':ASSET_PROOF_SHA,
        'fixed_GPU':GPU,'policy':asdict(policy(t['guard']))};signature=digest(canonical(recipe))
    with own_candidate_and_device_lock() as owner:
        claims=QA/'claims';claims.mkdir(exist_ok=True);claim=claims/(signature+'.json');run_id=str(uuid4())
        try:
            with claim.open('xb') as f:f.write(canonical({'run_id':run_id,'recipe':recipe,'recipe_sha256':signature,'created_at':time.time()}));f.flush();os.fsync(f.fileno())
        except FileExistsError:raise ValueError('dinov3_7B_parent_same_recipe_already_claimed') from None
        report={'schema_version':1,'purpose':SCOPE,'run_id':run_id,'state':'created','source_pins':sources,'recipe_sha256':signature,
            'started_at':time.time(),'cleanup_verified':None,'jobs':[],'real_TRAIN_or_DEV_images':0,'candidate_TRAIN_or_accuracy_qualified':False}
        path=QA/(run_id+'-run.json');save(owner,{'active':True,'run_id':run_id,'report_path':str(path),'candidate_id':'dinov3-7b-lvd-boxhead-v1'});save(path,report)
        try:
            cpu_job=str(uuid4());manifest={'schema_version':1,'purpose':'official_DINOv3_7B_guarded_asset_receiver_v1','job_id':cpu_job,
                'file_count':9,'source_7B_download_proof_sha256':ASSET_PROOF_SHA,'files':{name:{'bytes':r['bytes'],'sha256':r['sha256']} for name,r in assets.items()}}
            spec=cpu_spec(t,cpu_job,manifest);documents={'lab_guard.py':local(GUARD,GUARD_SHA,512*1024),
                'lab-dinov3-7b-capability.py':local(WORKER,WORKER_SHA,256*1024),'asset-manifest.json':canonical(manifest)}
            report['jobs'].append({'job_id':cpu_job,'role':'protected_CPU_upload'});save(path,report)
            upload=stage_job(t,context,spec,documents,upload_assets=assets);upload['state']='protected_7B_asset_upload_verified'
            validate_upload(t,upload);upload['qualification_completed']=True;save(QA/(cpu_job+'.json'),upload);report['CPU_upload']=upload;save(path,report)
            gpu_job=str(uuid4());inputs=gpu_inputs(t,gpu_job,upload)
            # Build the exact spec from a fresh metadata preflight in this own
            # prospective cwd; stage_job repeats admission immediately at launch.
            b=t['base'];client=None
            try:
                client=b.connect();constants={'guard_path':upload['spec']['guardian_path'],'guard_sha256':GUARD_SHA,
                    'runtime':ROOT+'/environments/cuda-cp310-v1','evidence':context['evidence'],'finalizer':context['finalizer'],
                    'lock_sha256':b.LOCK_SHA,'input_sha256':b.INPUT_SHA,'installer_sha256':b.INSTALLER_SHA,'python_sha256':b.PYTHON_SHA,
                    'pins':[[upload['spec']['guardian_path'],GUARD_SHA],[b.PYTHON,b.PYTHON_SHA]]+context['evidence']['preparation_pins']}
                pre=b.remote_json(client,b.PREFLIGHT,constants);spec=gpu_spec(t,gpu_job,pre,context,inputs)
            finally:
                if client is not None:client.close()
            require(all(digest(local(p,limit=512*1024))==pin for p,pin in sources.items()),'local_source_changed_before_GPU')
            report['jobs'].append({'job_id':gpu_job,'role':'protected_GPU_capability'});save(path,report)
            capability=stage_job(t,context,spec,{n:raw for n,(_,raw) in inputs.items()});capability['state']='pretrained_7B_capability_and_cleanup_verified'
            proof=validate_capability(t,capability,upload,context);capability['qualification_completed']=True;save(QA/(gpu_job+'.json'),capability)
            report.update(state='pretrained_7B_capability_and_cleanup_verified',GPU_capability=capability,qualified=proof,cleanup_verified=True)
        except BaseException as error:
            report.update(state='not_qualified',error_type=type(error).__name__)
            if type(error) is ValueError and re.fullmatch(r'dinov3_7B_parent_[a-zA-Z0-9_]+',str(error)):report['error_code']=str(error)
            reports=[]
            for planned in report['jobs']:
                try:reports.append(json.loads(local(QA/(planned['job_id']+'.json'),limit=8*1024**2)))
                except Exception:reports.append({'job_id':planned['job_id'],'cleanup_verified':None,'state':'phase_report_unavailable'})
            for r in reports:
                if r.get('qualification_completed') is not True and r.get('state')!='phase_report_unavailable':
                    r['state']='not_qualified';save(QA/(r['job_id']+'.json'),r)
            report['partial_jobs']=reports;report['cleanup_verified']=all(r.get('cleanup_verified') is True and r.get('ssh_connection_closed') is True for r in reports) if reports else True
        finally:
            report['elapsed_wall_seconds']=time.time()-report['started_at'];report['local_sources_unchanged']=all(digest(local(p,limit=512*1024))==pin for p,pin in sources.items())
            if report.get('state')=='pretrained_7B_capability_and_cleanup_verified':
                try:validate_success(report,expected_parent_sha256=sources[str(SELF)])
                except Exception as error:report.update(state='not_qualified',qualification_error_type=type(error).__name__)
            save(path,report)
            if report.get('cleanup_verified') is True:save(owner,{'active':False,'run_id':run_id,'report_path':str(path),'cleanup_verified':True})
        return report

def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__);actions=p.add_mutually_exclusive_group()
    actions.add_argument('--execute',action='store_true');actions.add_argument('--prepare-only',action='store_true');args=p.parse_args(argv)
    if args.prepare_only:
        t,context,assets,sources=prepare();asset_bytes=sum(v[0] for v in t['loader'].FILES.values())
        two_hash_seconds=2*asset_bytes/RATE
        print(json.dumps({'state':'source_and_existing_asset_metadata_prepared_only','GPU_uuid':GPU,
            'official_asset_files':len(assets),'source_pin_count':len(sources),
            'runtime_file_count':context['finalizer']['registration']['file_count'],
            'CPU_upload_deadline_seconds':4000,'GPU_policy':asdict(policy(t['guard'])),
            'two_full_asset_hash_passes_minimum_seconds':two_hash_seconds,
            'remaining_GPU_deadline_for_runtime_import_load_model_and_audits_seconds':3600-two_hash_seconds,
            'BF16_parameter_bytes':6716035072*2,'backbone_identity_algorithm':'canonical_official_nine_file_inventory_v1',
            'backbone_bundle_sha256':t['loader'].WEIGHT_BUNDLE_SHA256,
            'LAB_CPUworker_model_GPU_or_owner_used':False,'7B_memory_speed_TRAIN_or_accuracy_qualified':False}));return 0
    if not args.execute:print(json.dumps({'state':'not_executed','model_loaded':False,'GPU_used':False}));return 0
    logging.disable(logging.CRITICAL)
    try:r=execute()
    except BaseException as error:
        print(json.dumps({'state':'not_started','error_type':type(error).__name__,
            'error_code':str(error) if type(error) is ValueError and re.fullmatch(r'dinov3_7B_parent_[a-zA-Z0-9_]+',str(error)) else None}));return 2
    print(json.dumps({k:r.get(k) for k in ('state','run_id','cleanup_verified','elapsed_wall_seconds','error_type','error_code')}))
    return 0 if r['state']=='pretrained_7B_capability_and_cleanup_verified' else 2
if __name__=='__main__':raise SystemExit(main())
