"""One fixed CPU-only cached Surface local-head eval864 run; Root freeze required.

Transfers only reviewed sources/configuration and the Root-pinned small local final head.
Only Root-qualified missing original CAL/DEV features are read server-side; no bank/TRAIN feature read.
No7B/backbone/selection/optimizer work; this run performs only the exact missing original head calls, no CAL cut or GT.
"""
from __future__ import annotations
import argparse,hashlib,json,logging,shlex,sys,time
from dataclasses import asdict
from pathlib import Path
from types import ModuleType
from uuid import uuid4

ROOT=Path(__file__).resolve().parents[1]
QA=ROOT/'qa-output/surface7b-residual32-GTweight-missing-tail-v1'
LOCAL=ROOT/'runtime/surface7b-residual32-GTweight-missing-tail-v1'
REMOTE='/tmp/mnc-harness-1015'
SCOPE='surface7B_residual32_GTweight_exact_missing_tail_CPU_v1'
GPU='GPU-00000000-0000-4000-8000-10eaa1d94080'
CONNECTOR=('tools/run-lab-cuda-smoke.py','b3baaadd7221ea7eb995df3f9b9dcaa4b86c8af055cde8ff7c80b3ce836da3e1')
BASE=('profiles/dinov3-7b-train-v1/mnc_harness/lab_candidate_guard.py','91e72506b8ff5947b37b75490ee2bac5d9a66568ba0097851d321a7c78b96fec')
PROTOCOL=('mnc_harness/lab_gpu_quiescence_v2.py','fffb37fcb4cd3f8ea29104ee9494b5beac9dc16853e5272d83c840b3e1b5995b')
OLD_REPORT=('qa-output/dinov3-7B-screen32-v2/00000000-0000-4000-8000-25c7d7be4cf7.json','27e33a99118c4f12a0aafa54effbb841bc0b242b34d608ce32ac5c3f47bb4f91')
OLD_QUAL=('qa-output/dinov3-7B-screen32-v2/actual-qualified32-result-v3.json','a8777168cd6278523ecd9e6ce3df12e4fcce441cd12a324d992e13db7d0f15ec')
OLD_REG=('runtime/dinov3-7B-screen32-v2/registration.json','b22b89e39c031587e7fe2ae68e3622c1372980d0798c382143419d6639003fce')
WORKER='tools/lab-surface7b-residual32-GTweight-missing-tail-v1.py'
GUARD='mnc_harness/surface7b_residual32_GTweight_missing_tail_guard_v1.py'
HELPER='mnc_harness/surface7b_eval864_io_v2.py'
OLD_HELPER=('mnc_harness/surface7b_patch_head_cpu_v1.py','86f6efabf7365e522bcc0e9a68be61b71cd8ff8f855ba544819d9b3817166ed4')
MANIFEST=('qa-output/surface7b-hardnegative-eval864-v1/inputs-v1.json','92de4009aa867ecc19d2c5728094a0dcd9709355b716e4589e5400a537ee1c23')
PLAN='configs/comparison/surface7b-residual32-GTweight-missing-tail-v1.plan.json'
PLAN_SHA='52e3ce4d6d51e276b054825ef778c976a87b50f981b6852439a1683d59d23e48'
RESOURCE_POLICY=('configs/comparison/surface7b-eval864-resource-policy-v1.json','9a689fd034b710d0a2dcebb6f569595ac089bd8b71762d95906df2ed4829ac0d')
TRIAL_HELPER=('mnc_harness/surface7b_residual32_GTweight_binding_v1.py', 'a87749b87676faea32edf298d26e6476fceb9ceeb322d78a10c589b353dbd1ba')
HEAD_DEFINITION=('mnc_harness/surface7b_residual32_cpu_v1.py', '6e81de6ba3b0991cf81fc78d3508411c40824fbb6cf64c56b504fdc37d7a1603')
BASE_QA=QA
BASE_LOCAL=LOCAL
HEAD=None
HEAD_BINDING=None
TAIL_MANIFEST=None
GIB=1024**3
RESOURCE_OBSERVATIONS=[]

def require(v,code):
    if v is not True:raise ValueError('Surface_hardnegative_CPU_parent_'+code)
def sha(raw):return hashlib.sha256(raw).hexdigest()
def encoded(v):return (json.dumps(v,sort_keys=True,indent=2,allow_nan=False)+'\n').encode()
def read(path,pin=None,limit=16*1024**2):
    p=Path(path);p=p if p.is_absolute() else ROOT/p;before=p.stat()
    require(p.is_file() and not p.is_symlink() and 0<before.st_size<=limit,'bounded_source')
    raw=p.read_bytes();after=p.stat();identity=lambda s:(s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns)
    require(identity(before)==identity(after) and (pin is None or sha(raw)==pin),'source_changed');return raw
def load(path,pin,name):
    raw=read(path,pin);m=ModuleType(name);m.__file__=str(ROOT/path);sys.modules[name]=m
    exec(compile(raw,m.__file__,'exec'),m.__dict__);return m
def save(path,value):
    p=Path(path);p.parent.mkdir(parents=True,exist_ok=True);raw=encoded(value)
    with p.open('xb') as f:f.write(raw)
    return {'path':str(p.resolve()),'sha256':sha(raw),'bytes':len(raw)}
def configure_tail_manifest(path):
    global TAIL_MANIFEST
    raw=read(path);TAIL_MANIFEST=(str(Path(path).resolve()),sha(raw))

def configure_head_binding(path):
    global HEAD,HEAD_BINDING,QA,LOCAL
    raw=read(path);v=json.loads(raw);helper=load(*TRIAL_HELPER,'_uniform_trial_parent_binding')
    helper.validate_binding(v)
    HEAD=(v['checkpoint']['path'],v['checkpoint']['sha256']);HEAD_BINDING=(str(Path(path).resolve()),sha(raw))
    QA=BASE_QA;LOCAL=BASE_LOCAL
    return v

def environment(freeze_path):
    raw=read(freeze_path);freeze=json.loads(raw);pins={str((ROOT/r['path']).resolve()):r for r in freeze['source_pins']}
    require(freeze['review_state']=='Root_reviewed_frozen' and len(pins)==len(freeze['source_pins']),'Root_unique_frozen_sources')
    for r in freeze['source_pins']:require(len(read(r['path'],r['sha256']))==r['bytes'],'source_size')
    def pin(path):
        r=pins.get(str((ROOT/path).resolve()));require(r is not None,'missing_frozen_source_'+str(path));return r['sha256']
    require(HEAD is not None and HEAD_BINDING is not None,'Root_frozen_head_binding_required')
    require(pin(HEAD_BINDING[0])==HEAD_BINDING[1],'exact_frozen_head_binding')
    head_binding=configure_head_binding(HEAD_BINDING[0])
    for name in ('checkpoint','local_training_result','local_CPU_completion','local_CPU_source_freeze','training_plan','original_inputs','architecture_source','row_weights_manifest'):
        ref=head_binding[name];require(pin(ref['path'])==ref['sha256'] and len(read(ref['path'],ref['sha256']))==ref['bytes'],'frozen_actual_residual_head_proof')
    require(pin(TRIAL_HELPER[0])==TRIAL_HELPER[1] and pin(HEAD_DEFINITION[0])==HEAD_DEFINITION[1] and head_binding['architecture_source']['sha256']==HEAD_DEFINITION[1],'exact_qualifier_and_architecture')
    docs={name:json.loads(read(head_binding[name]['path'],head_binding[name]['sha256'])) for name in ('local_training_result','local_CPU_completion','local_CPU_source_freeze','training_plan','original_inputs')}
    trial=load(*TRIAL_HELPER,'_residual32_actual_local_proof')
    trial.qualify_local(head_binding,docs['local_training_result'],docs['local_CPU_completion'],docs['training_plan'],docs['original_inputs'],docs['local_CPU_source_freeze'])
    require(pin(Path(__file__).resolve())==sha(read(__file__)),'parent_frozen')
    require(pin(MANIFEST[0])==MANIFEST[1] and pin(PLAN)==PLAN_SHA and pin(HEAD[0])==HEAD[1]
        and pin(OLD_HELPER[0])==OLD_HELPER[1] and pin(RESOURCE_POLICY[0])==RESOURCE_POLICY[1],'fixed_manifest_plan_checkpoint_helper')
    manifest=json.loads(read(*MANIFEST))
    for r in [manifest['original_input_manifest']]:require(pin(r['path'])==r['sha256'] and len(read(r['path'],r['sha256']))==r['bytes'],'original_source_evidence')
    b=load(*CONNECTOR,'_HN_CPU_transport');w=load(WORKER,pin(WORKER),'_HN_CPU_worker_contract')
    wrapper=load(GUARD,pin(GUARD),'_HN_CPU_guard_wrapper');g=wrapper.load_namespace(ROOT/BASE[0],ROOT/GUARD)
    require(wrapper.WORKER_SHA256==pin(WORKER) and w.SCOPE==SCOPE,'exact_worker_guard_scope')
    require(TAIL_MANIFEST is not None and pin(TAIL_MANIFEST[0])==TAIL_MANIFEST[1],'Root_frozen_tail_manifest_required')
    tail=json.loads(read(*TAIL_MANIFEST));budget=w.validate_tail_manifest(tail,manifest)
    for field in ('original_failed_report','closed_partial_inventory','original_execution_freeze'):
        ref=tail[field];require(pin(ref['path'])==ref['sha256'] and len(read(ref['path'],ref['sha256']))==ref['bytes'],'Root_pinned_partial_provenance_'+field)
    failure=json.loads(read(tail['original_failed_report']['path'],tail['original_failed_report']['sha256']));inventory=json.loads(read(tail['closed_partial_inventory']['path'],tail['closed_partial_inventory']['sha256']))
    require(failure['job_id']==tail['original_job_id'] and failure['state']=='failed' and len(failure['audits'])==2 and all(failure[k] is True for k in ('cleanup_verified','source_post_verified','ssh_connection_closed')),'original_failed_job_closed_preserved')
    require(failure['head_binding']['sha256']==HEAD_BINDING[1] and failure['head_checkpoint']['sha256']==head_binding['checkpoint']['sha256'] and failure['head_state_SHA']==head_binding['head_state_SHA'] and failure['fixed_statistics_SHA']==head_binding['fixed_statistics_SHA'],'same_head_prior_partial_and_tail')
    require(failure['freeze']['sha256']==tail['original_execution_freeze']['sha256'] and inventory['original_job_id']==tail['original_job_id'] and inventory['completed']==tail['reused_map_records'],'Root_exact_qualified_inventory_and_old_freeze')
    prior=json.loads(read(*OLD_REPORT));qualification=json.loads(read(*OLD_QUAL));reg=json.loads(read(*OLD_REG))
    require(prior['cleanup_verified'] is prior['ssh_connection_closed'] is True and prior['exit_code']==0
        and qualification['raw_second_report_sha256']==OLD_REPORT[1] and qualification['owner_active'] is False
        and prior['audits'][-1]['receipt']['worker_cleanup_verified'] is True
        and prior['audits'][-1]['receipt']['remaining_owned_gpu_processes']==0,'reuse_closed_registered_environment')
    runtime=prior['audits'][-1]['runtime_receipt'];require(runtime['tree_verification']=='full_exact_inventory_and_sha256'
        and runtime['registration']==prior['spec']['command']['runtime_registration'],'prior_runtime_evidence')
    return dict(b=b,w=w,g=g,pin=pin,freeze=freeze,freeze_pin={'path':str(Path(freeze_path).resolve()),'sha256':sha(raw)},
        manifest=manifest,tail=tail,tail_budget=budget,head_binding=head_binding,prior=prior,runtime=runtime,reg=reg,plan=json.loads(read(PLAN,PLAN_SHA)))

LEASE_SCRIPT="\nimport json,pathlib,os,stat,hashlib\nC=json.loads(c);root=pathlib.Path(C['registration']['root']);site=root/'site'\nif os.getuid()!=1015:raise ValueError('lease_UID')\nraw=(root/'tree-manifest.json').read_bytes()\nif hashlib.sha256(raw).hexdigest()!=C['registration']['manifest_sha256']:raise ValueError('lease_manifest_pin')\nm=json.loads(raw);files={};directories={};aliases=set()\ndef key(s):return [s.st_dev,s.st_ino,s.st_uid,stat.S_IMODE(s.st_mode),s.st_nlink,s.st_size,s.st_mtime_ns,s.st_ctime_ns]\nfor folder,dirs,names in os.walk(site,followlinks=False):\n p=pathlib.Path(folder);s=p.lstat();rel=p.relative_to(site).as_posix();rel='' if rel=='.' else rel\n if not stat.S_ISDIR(s.st_mode) or s.st_uid!=1015 or stat.S_IMODE(s.st_mode)!=0o700:raise ValueError('lease_directory')\n directories[rel]=key(s)\n for name in names:\n  q=p/name;rel=q.relative_to(site).as_posix();s=q.lstat();expected=m['files'].get(rel)\n  if expected is None or not stat.S_ISREG(s.st_mode) or s.st_uid!=1015 or s.st_nlink!=1 or s.st_size!=expected['bytes'] or stat.S_IMODE(s.st_mode)!=expected['mode']:raise ValueError('lease_inventory')\n  if (s.st_dev,s.st_ino) in aliases:raise ValueError('lease_alias')\n  aliases.add((s.st_dev,s.st_ino));files[rel]=key(s)\nif set(files)!=set(m['files']):raise ValueError('lease_exact_inventory')\ncritical={}\nfor rel in C['critical']:\n expected=m['files'][rel];p=site/rel;raw=p.read_bytes()\n if len(raw)!=expected['bytes'] or hashlib.sha256(raw).hexdigest()!=expected['sha256']:raise ValueError('lease_critical_SHA')\n critical[rel]={k:expected[k] for k in ('sha256','bytes')}\nprint(json.dumps({'schema_version':1,'purpose':'qualified_runtime_current_identity_lease_v1','registration':C['registration'],\n 'prior_completed_report':C['prior_completed_report'],'prior_runtime_receipt':C['prior_runtime_receipt'],\n 'files':files,'directories':directories,'critical':critical},allow_nan=False))\n"
RESOURCES="\nimport json,os,pathlib,subprocess,time\nC=json.loads(c)\nif os.getuid()!=1015:raise ValueError('resource_UID')\nmem={k:int(v.strip().split()[0])*1024 for k,v in (line.split(':',1) for line in pathlib.Path('/proc/meminfo').read_text().splitlines())}\npsi={a.split()[0]:{k:float(v) for k,v in (x.split('=') for x in a.split()[1:] if x.startswith('avg'))} for a in pathlib.Path('/proc/pressure/memory').read_text().splitlines()}\np=subprocess.run(['nvidia-smi','--query-gpu=uuid,memory.free,utilization.gpu','--format=csv,noheader,nounits'],capture_output=True,text=True,timeout=5,check=True)\ng=[line.split(',') for line in p.stdout.splitlines()];g=next([x.strip() for x in a] for a in g if a[0].strip()==C['gpu'])\np=subprocess.run(['nvidia-smi','--query-compute-apps=pid,gpu_uuid,used_gpu_memory','--format=csv,noheader,nounits'],capture_output=True,text=True,timeout=5,check=True)\nprocesses=[]\nfor line in p.stdout.splitlines():\n a=[x.strip() for x in line.split(',')]\n if len(a)!=3 or a[1]!=C['gpu']:continue\n pid=int(a[0]);q=pathlib.Path('/proc')/str(pid);s=(q/'stat').read_text();f=s[s.rfind(')')+2:].split()\n processes.append({'pid':pid,'uid':q.stat().st_uid,'start_ticks':int(f[19]),'used_MiB':int(a[2])})\nextra={}\nfor kind in ('io','cpu'):\n rows={}\n try:\n  for line in pathlib.Path('/proc/pressure',kind).read_text().splitlines():\n   fields=line.split();rows[fields[0]]=dict(x.split('=',1) for x in fields[1:])\n except OSError:pass\n for mode in ('some','full'):extra[kind+'_psi_'+mode+'_avg10']=float(rows[mode]['avg10']) if mode in rows and 'avg10' in rows[mode] else None\ndisk=[]\nfor line in pathlib.Path('/proc/diskstats').read_text().splitlines():\n f=line.split()\n if len(f)>=14 and len(disk)<64:disk.append({'device':f[2],'reads_completed':int(f[3]),'writes_completed':int(f[7]),'io_ms':int(f[12]),'weighted_io_ms':int(f[13])})\nprint(json.dumps({'observed_UTC':time.strftime('%Y-%m-%dT%H:%M:%SZ',time.gmtime()),'RAM_available':mem['MemAvailable'],\n 'memory_PSI_full_avg10':psi['full']['avg10'],'GPU_free_MiB':int(g[1]),'GPU_utilization_percent':int(g[2]),'processes':processes,\n 'load1':os.getloadavg()[0],'logical_cpus':os.cpu_count(),'io_cpu_PSI_avg10':extra,'diskstats_cumulative_not_latency_benchmark':disk,\n 'disk_available_bytes':os.statvfs('/tmp/mnc-harness-1015').f_bavail*os.statvfs('/tmp/mnc-harness-1015').f_frsize},allow_nan=False))\n"

def protected_snapshot(b,client,baseline=None):
    d=b.remote_json(client,RESOURCES,{'gpu':GPU},timeout=10,limit=32768)
    RESOURCE_OBSERVATIONS.append({k:d[k] for k in ('observed_UTC','RAM_available','memory_PSI_full_avg10','io_cpu_PSI_avg10','load1','logical_cpus','disk_available_bytes')})
    require(d['RAM_available']>=44*GIB and d['memory_PSI_full_avg10']<=.5
        and d['load1']/d['logical_cpus']<=.5 and d['disk_available_bytes']>=65*GIB
        and type(d['GPU_free_MiB']) is int and d['GPU_free_MiB']>=0
        and type(d['GPU_utilization_percent']) is int and 0<=d['GPU_utilization_percent']<=100,'current_CPU_shared_resources')
    limits=json.loads(read(*RESOURCE_POLICY))['io_cpu_PSI_avg10_stop']
    require(all(type(d['io_cpu_PSI_avg10'].get(k)) in (int,float) and 0<=d['io_cpu_PSI_avg10'][k]<=v for k,v in limits.items()),'current_IO_CPU_pressure_risk')
    # CPU-only: foreign GPU presence/growth/utilization is telemetry, never a reservation.
    return d

def prepare(freeze_path):
    e=environment(freeze_path);b,g=e['b'],e['g'];QA.mkdir(parents=True,exist_ok=True);LOCAL.mkdir(parents=True,exist_ok=True)
    require(not (LOCAL/'prepared.json').exists(),'preserve_prepared_session')
    job=str(uuid4());cwd=REMOTE+'/'+job;client=sftp=None;started=time.monotonic()
    report={'schema_version':1,'job_id':job,'state':'preparation_failed','freeze':e['freeze_pin'],'compute_started':False,
        'transferred_bytes':0,'feature_bank_image_or_7B_weights_transferred_bytes':0,'final_head_configuration_bytes':e['head_binding']['checkpoint']['bytes']}
    try:
        client=b.connect();initial=protected_snapshot(b,client);report['resources_before']=initial
        require(b.remote_json(client,b.SETUP)['own_uid']==1015,'private_UID_platform')
        lease=b.remote_json(client,LEASE_SCRIPT,{'registration':e['runtime']['registration'],'prior_runtime_receipt':e['runtime'],
            'prior_completed_report':{'path':cwd+'/prior-qualified-report.json','sha256':OLD_REPORT[1]},
            'critical':['torch/__init__.py','torch/version.py','numpy/__init__.py','PIL/__init__.py']},timeout=90,limit=16*1024**2)
        pol=g.GuardPolicy(shared_authorized_ref='user_approved_Surface_local_final200_cached_eval864_CPU_only',mode='shared_training',reviewed_candidate_scope=SCOPE,
            cpu_cores=4,memory_max_bytes=12*GIB,host_memory_reserve_bytes=32*GIB,gpu_budget_mib=1024,gpu_context_reserve_mib=1024,
            gpu_free_reserve_mib=8192,gpu_fraction=.025,lease_ttl_seconds=5,max_runtime_seconds=3600,poll_seconds=.1)
        profile={'schema_version':1,'purpose':SCOPE,'gpu_uuid':GPU,'policy_sha256':pol.fingerprint,'worker_sha256':e['pin'](WORKER),
            'protocol_sha256':PROTOCOL[1],'maximum_backbone_forwards':0,'total_wall_limit_seconds':None,'input_manifest_sha256':MANIFEST[1],
            'CPU_helper_sha256':e['pin'](HELPER),'original_CPU_helper_sha256':OLD_HELPER[1],'head_binding_sha256':HEAD_BINDING[1],
            'new_head_optimizer_updates':0,'selection_head_chunks':0,'evaluation_tiles':e['tail_budget']['head_tiles'],'feature_cache_loads':e['tail_budget']['feature_loads'],'tail_manifest_sha256':TAIL_MANIFEST[1],'CPU_threads':3,'reserved_CPU_cores':4,'assigned_CPU_affinity':[8,9,10,11],'profile_diagnostic_head_calls':1,'actual_head_call_budget':770,
            'private_memory_high_bytes':12*GIB,'private_memory_max_bytes':12*GIB,'official7B_model_loads':0,'official7B_new_feature_forwards':0,
            'feature_cache_transferred_bytes':0,'resource_PSI_policy_sha256':RESOURCE_POLICY[1],
            'io_cpu_PSI_limits_avg10':json.loads(read(*RESOURCE_POLICY))['io_cpu_PSI_avg10_stop'],'execution_device':'cpu','GPU_usage':'external_telemetry_and_quiet_protocol_only_no_CUDA_context',
            'active_loop_max_scheduling_gap_seconds':2.,'active_resource_capture_max_seconds':.5,'plan_sha256':PLAN_SHA,
            'private_disk_reserve_bytes':64*GIB,'predicted_CPU_memory_peak_GiB':[6,8],'prediction_is_measurement':False}
        docs={'lab_guard.py':read(GUARD,e['pin'](GUARD)),'frozen-training-guard.py':read(*BASE),
            'lab-dinov3-7b-train-v1.py':read(WORKER,e['pin'](WORKER)),'quiescence-protocol.py':read(*PROTOCOL),
            'eval864-io.py':read(HELPER,e['pin'](HELPER)),'original-patch-head-cpu.py':read(*OLD_HELPER),
            'trial-binding.py':read(*TRIAL_HELPER),'residual-head.py':read(*HEAD_DEFINITION),
            'tail-manifest.json':read(*TAIL_MANIFEST),'eval864-inputs.json':read(*MANIFEST),'final-head200.pt':read(*HEAD),'head-binding.json':read(*HEAD_BINDING),'image-feature-plan.json':read(PLAN,PLAN_SHA),
            'prior-qualified-report.json':read(*OLD_REPORT),'resource-PSI-policy.json':read(*RESOURCE_POLICY),'runtime-identity-lease.json':encoded(lease),'quiescence-profile.json':encoded(profile)}
        request={'schema_version':1,'purpose':SCOPE,'job_id':job,'profile_sha256':sha(docs['quiescence-profile.json']),
            'inputs_sha256':MANIFEST[1],'IO_helper_sha256':e['pin'](HELPER),'head_binding_sha256':HEAD_BINDING[1],'tail_manifest_sha256':TAIL_MANIFEST[1]}
        docs['image-feature-request.json']=encoded(request)
        docs['training-approval.json']=encoded({'schema_version':1,'purpose':SCOPE,'training_run_id':job,'chunk_index':0,'request_sha256':sha(docs['image-feature-request.json'])})
        pins=tuple((cwd+'/'+name,sha(value)) for name,value in docs.items())
        spec=g.JobSpec(job_id=job,approved_root=REMOTE,cwd=cwd,own_uid=1015,guardian_path=cwd+'/lab_guard.py',guardian_sha256=e['pin'](GUARD),
            gpu_uuid=GPU,policy=pol,command=g.ReviewedCommand(python_executable=b.PYTHON,python_sha256=b.PYTHON_SHA,
                entrypoint=cwd+'/lab-dinov3-7b-train-v1.py',entrypoint_sha256=e['pin'](WORKER),arguments=(),readonly_file_pins=pins,
                runtime_registration=g.LinuxRuntimeRegistration(**e['runtime']['registration']),training_scope=SCOPE,
                training_approval_pin=(cwd+'/training-approval.json',sha(docs['training-approval.json'])),
                quiescence_profile_pin=(cwd+'/quiescence-profile.json',sha(docs['quiescence-profile.json'])),
                review_ref='Root_fixed_local_final200_head_old_stats_original_CAL64_DEV32_cached_eval864_only',
                reviewed_allocator_ref='CPU4_highmax12GiB_hostreserve32_GPUtelemetry_only_CUDA_hidden_no_model_load'))
        sftp=client.open_sftp();sftp.mkdir(cwd,mode=0o700)
        for name,value in docs.items():
            with sftp.file(cwd+'/'+name,'wx') as f:sftp.chmod(cwd+'/'+name,0o600);f.write(value)
            report['transferred_bytes']+=len(value)
        with sftp.file(cwd+'/spec.json','wx') as f:sftp.chmod(cwd+'/spec.json',0o600);f.write(encoded(asdict(spec)))
        report.update(state='prepared_no_compute',spec=asdict(spec),profile=profile,request=request,input_sha256=MANIFEST[1],
            env_lease_sha256=sha(docs['runtime-identity-lease.json']),runtime_identity_count=len(lease['files']),new_full_environment_SHA=False,
            resources_after=protected_snapshot(b,client,initial),prior_qualified_report_sha256=OLD_REPORT[1])
    except Exception as error:report.update(error_type=type(error).__name__,error=str(error)[:512])
    finally:
        if sftp is not None:sftp.close()
        if client is not None:client.close()
        report['resource_observations']=list(RESOURCE_OBSERVATIONS)
        report['ssh_connection_closed']=True;report['elapsed_seconds']=time.monotonic()-started
    receipt=save(LOCAL/('prepared.json' if report['state']=='prepared_no_compute' else job+'-preparation-failed.json'),report);save(QA/(job+'-preparation.json'),report)
    return {'state':report['state'],'receipt':receipt,'compute_started':False,'feature_bank_image_or_7B_weights_transferred_bytes':0}

def execute(freeze_path):
    e=environment(freeze_path);b,g=e['b'],e['g'];prepared=json.loads(read(LOCAL/'prepared.json'))
    require(prepared['state']=='prepared_no_compute' and prepared['freeze']==e['freeze_pin'],'same_prepared_frozen_session')
    v=prepared['spec'];v['policy']=g.GuardPolicy(**v['policy']);c=v['command'];c['readonly_file_pins']=tuple(tuple(x) for x in c['readonly_file_pins'])
    c['runtime_registration']=g.LinuxRuntimeRegistration(**c['runtime_registration']);c['arguments']=tuple(c['arguments'])
    for name in ('training_approval_pin','quiescence_profile_pin'):c[name]=tuple(c[name])
    v['command']=g.ReviewedCommand(**c);spec=g.JobSpec(**v);job=spec.job_id
    require(not (QA/(job+'.json')).exists(),'single_execution_no_retry')
    client=channel=None;started=time.monotonic();record={'schema_version':1,'purpose':'surface7B_residual32_GTweight_exact_missing_tail_v1',
        'job_id':job,'spec':asdict(spec),'state':'failed','execution_attempted':False,'cleanup_verified':False,'audits':[],'freeze':e['freeze_pin'],
        'input_manifest_sha256':MANIFEST[1],'new_backbone_model_loads':0,'new_backbone_forwards':0,'new_head_optimizer_updates':0,
        'selection_head_photos':0,'cached_head_evaluation_tiles':e['tail_budget']['head_tiles'],'exact_missing_budget':e['tail_budget'],'tail_manifest':{'path':TAIL_MANIFEST[0],'sha256':TAIL_MANIFEST[1]},'original_failed_report':e['tail']['original_failed_report'],'head_binding':{'path':HEAD_BINDING[0],'sha256':HEAD_BINDING[1]},
        'trial':e['head_binding']['trial'],'local_training_result':e['head_binding']['local_training_result'],'head_checkpoint':e['head_binding']['checkpoint'],
        'head_state_SHA':e['head_binding']['head_state_SHA'],'fixed_statistics_SHA':e['head_binding']['fixed_statistics_SHA']}
    try:
        client=b.connect();record['resources_before']=protected_snapshot(b,client);channel=client.get_transport().open_session(timeout=10)
        launch=g.systemd_launch_arguments(spec,spec.cwd+'/spec.json');require(launch[0]=='/usr/bin/systemd-run' and '--unit='+spec.unit in launch,'own_exact_unit_affinity');launch.insert(1,'--property=CPUAffinity=8 9 10 11');channel.exec_command(shlex.join(['env','XDG_RUNTIME_DIR=/run/user/1015','DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/1015/bus',*launch]))
        record['execution_attempted']=True;last=0.;discarded=0
        while not channel.exit_status_ready():
            if (QA/'STOP').exists() or (LOCAL/'STOP').exists():raise ValueError('owned_STOP_requested')
            if time.monotonic()-last>=.3:channel.sendall(b'lease\n');last=time.monotonic()
            if channel.recv_ready():discarded+=len(channel.recv(65536))
            if channel.recv_stderr_ready():discarded+=len(channel.recv_stderr(65536))
            require(discarded<=2*1024**2,'bounded_guardian_output');time.sleep(.05)
        record['exit_code']=channel.recv_exit_status();record['discarded_output_bytes']=discarded
    except BaseException as error:record.update(error_type=type(error).__name__,error=str(error)[:512])
    finally:
        if channel is not None:
            try:channel.shutdown_write();channel.close()
            except Exception:record['lease_close_unverified']=True
        try:
            if client is None or client.get_transport() is None or not client.get_transport().is_active():
                if client is not None:client.close()
                client=b.connect()
            constants=b.audit_constants(spec)
            for number in range(2):
                deadline=time.monotonic()+180
                while True:
                    audit=b.remote_json(client,b.POST_AUDIT,constants,timeout=20,limit=4*1024**2)
                    if audit.get('unit_inactive') is True or time.monotonic()>=deadline:break
                    time.sleep(.2)
                record['audits'].append(audit);snap=audit['snapshot'];snap=dict(snap,gpus=tuple(g.GpuState(**x) for x in snap['gpus']),gpu_processes=tuple(g.GpuProcess(**x) for x in snap['gpu_processes']))
                cleanup=g.finalize_cleanup(audit['receipt'],unit_inactive=audit['unit_inactive'],cgroup_members=audit['cgroup_members'],
                    gpu_processes=g.ResourceSnapshot(**snap).gpu_processes,gpu_telemetry_complete=snap['gpu_telemetry_complete'],guardian_identity_absent=audit['guardian_identity_absent'])
                require(cleanup['cleanup_verified'] is True and audit['source_pins_unchanged'] is True and audit['proc_scan_complete'] is True
                    and audit['owned_cwd_processes']==[],'owned_exit_not_verified');time.sleep(.1)
            record['cleanup_verified']=True;sftp=client.open_sftp();folder=QA/job;folder.mkdir()
            try:
                with sftp.file(spec.cwd+'/image-feature-result.json','rb') as f:raw=f.read(12*1024**2+1)
                require(len(raw)<=12*1024**2,'closed_result_bounded');result=json.loads(raw)
                require(result['job_id']==job and result['purpose']==SCOPE,'closed_result_job_scope')
                record['closed_worker_result']=save(folder/'worker-result.json',result)
                def fetch(pin,name,limit):
                    require(Path(pin['path']).parent.as_posix()==spec.cwd and 0<pin['bytes']<=limit,'owned_artifact_scope')
                    with sftp.file(pin['path'],'rb') as f:value=f.read(limit+1)
                    require(len(value)==pin['bytes'] and sha(value)==pin['sha256'],'closed_artifact_SHA')
                    path=folder/name
                    with path.open('xb') as f:f.write(value)
                    return {'path':str(path.resolve()),'sha256':pin['sha256'],'bytes':len(value),'remote_path':pin['path']}
                record['closed_maps']=[fetch(row['patch_map'],Path(row['patch_map']['path']).name,256*1024) for row in result.get('images',[])]
                record['closed_metadata']=[fetch(ref,Path(ref['path']).name,256*1024) for ref in result.get('metadata_files',[])]
                budget=e['tail_budget']
                if result.get('thread_profile_proof'):
                    record['closed_thread_profile_proof']=fetch(result['thread_profile_proof'],'thread-profile-first-missing.json',256*1024)
                    proof=json.loads(read(record['closed_thread_profile_proof']['path']))
                    require(proof['job_id']==job and proof['original_index']==95 and proof['passed'] is True and proof['both_finite'] is True
                        and proof['shape']==[4096] and 0<=proof['max_absolute_difference']<=proof['predeclared_max_absolute_difference']==1e-5
                        and proof['reference_Torch_threads']==4 and proof['official_Torch_threads']==3 and proof['assigned_CPU_affinity']==[8,9,10,11]
                        and proof['reference_excluded_from_official_maps_and_CALcut'] is True and proof['checkpoint_sha256']==HEAD[1],
                        'closed_exact_thread_profile_diagnostic')
                if result.get('bounded_memory_progress'):record['closed_memory_progress']=fetch(result['bounded_memory_progress'],'memory-progress.json',512*1024)
                complete=(record.get('exit_code')==0 and result['state']=='complete' and result['source_pre_post_verified'] is True
                    and result['no_more_GPU_launches'] is True and result['official7B_model_loads']==0 and result['official7B_new_feature_forwards']==0
                    and result['new_head_optimizer_updates']==0 and result['selection_head_chunks']==0
                    and result['head_state_SHA']==record['head_state_SHA']==result['head_state_SHA_before']
                    and result['head_checkpoint_sha256']==record['head_checkpoint']['sha256'] and result['head_binding_sha256']==HEAD_BINDING[1]
                    and result['feature_cache_loads']==budget['feature_loads'] and result['feature_payload_read_bytes']==budget['feature_bytes'] and result['head_definition_sha256']==HEAD_DEFINITION[1] and result['head_evaluation_tiles']==budget['head_tiles'] and result['role_head_evaluation_tiles']==budget['role_head_tiles'] and len(record['closed_maps'])==len(record['closed_metadata'])==budget['head_tiles'] and result['tail_manifest_sha256']==TAIL_MANIFEST[1] and result['original_partial_job']==e['tail']['original_job_id']
                    and result['CPU_only_no_CUDA_context'] is True and result['official_Torch_threads']==3 and result['assigned_CPU_affinity']==[8,9,10,11] and result['mixed_thread_profile_explicit'] is True and result['profile_reference_head_calls']==1 and result['actual_head_calls']==770 and 'closed_thread_profile_proof' in record and record['audits'][-1]['receipt']['training_runtime_postexit_verified'] is True)
                record['state']='complete_missing_tail_unscored' if complete else 'failed_tail_cost_retained_not_performance_zero'
            finally:sftp.close()
        except Exception as error:record.update(cleanup_or_readback_error_type=type(error).__name__,cleanup_or_readback_error=str(error)[:512])
        if client is not None:client.close()
        record['resource_observations']=list(RESOURCE_OBSERVATIONS)
        record['ssh_connection_closed']=True;record['elapsed_wall_seconds']=time.monotonic()-started
        record['source_post_verified']=all(sha(read(p['path']))==p['sha256'] for p in e['freeze']['source_pins'])
        receipt=save(QA/(job+'.json'),record)
    return {'state':record['state'],'receipt':receipt,'cleanup_verified':record['cleanup_verified'],'elapsed_wall_seconds':record['elapsed_wall_seconds']}

if __name__=='__main__':
    logging.disable(logging.CRITICAL);p=argparse.ArgumentParser();p.add_argument('--freeze',required=True);p.add_argument('--head-binding',required=True);p.add_argument('--tail-manifest',required=True);mode=p.add_mutually_exclusive_group()
    mode.add_argument('--prepare',action='store_true');mode.add_argument('--execute',action='store_true');a=p.parse_args();configure_head_binding(a.head_binding);configure_tail_manifest(a.tail_manifest)
    print(json.dumps(prepare(a.freeze) if a.prepare else execute(a.freeze) if a.execute else {'state':'source_only_no_execution'},allow_nan=False))
