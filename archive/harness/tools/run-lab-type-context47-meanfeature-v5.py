"""Finite47 frozen7B GT-ROI512 oracle meanfeature parent; Root review/freeze required.

Default inert. TRAIN20 andDEV27 neutral ROI images only. No type labels, head,
normal calibration, binary judgment or end-to-end type qualification. Root owns
actual SSH execution. Two owned cleanup audits, source postcheck and SSH close
precede local feature assembly. No retries or repeated ROI materialization.
"""
from __future__ import annotations
import argparse,base64,hashlib,json,logging,os,shlex,sys,time
from dataclasses import asdict
from pathlib import Path
from types import ModuleType
from uuid import uuid4

ROOT=Path(__file__).resolve().parents[1]
QA=ROOT/'qa-output/type-context47-execution-v5'
LOCAL=ROOT/'runtime/type-context47-execution-v5'
REMOTE='/tmp/mnc-harness-1015'
CONNECTOR=('tools/run-lab-cuda-smoke.py','b3baaadd7221ea7eb995df3f9b9dcaa4b86c8af055cde8ff7c80b3ce836da3e1')
GUARD='mnc_harness/type_context47_meanfeature_guard_v4.py'
WORKER='tools/lab-type-context47-meanfeature-v4.py'
PLAN='configs/training/type-context47-native512-meanfeature-v4.plan.json'
PLAN_SHA='6934ccf55c5a613ae5414113e8f6e1e92d2ace79e7411d267013ef174c1ce0ec'
BASE=('profiles/dinov3-7b-train-v1/mnc_harness/lab_candidate_guard.py','91e72506b8ff5947b37b75490ee2bac5d9a66568ba0097851d321a7c78b96fec')
LOADER=('mnc_harness/dinov3_7b_offline_backbone.py','2f5ce23511552718505b9e44c423a9fdd1d507914ff0b4cf3724966e4a1756d2')
IDENTITY=('mnc_harness/dinov3_7b_train_assets_v2.py','bdb100503549d282eff8ef82ed8283b7d54e46cbf595191e37a3f3e82a969148')
PROTOCOL=('mnc_harness/lab_gpu_quiescence_v2.py','fffb37fcb4cd3f8ea29104ee9494b5beac9dc16853e5272d83c840b3e1b5995b')
OLD_REPORT=('qa-output/dinov3-7B-screen32-v2/00000000-0000-4000-8000-25c7d7be4cf7.json','27e33a99118c4f12a0aafa54effbb841bc0b242b34d608ce32ac5c3f47bb4f91')
OLD_QUAL=('qa-output/dinov3-7B-screen32-v2/actual-qualified32-result-v3.json','a8777168cd6278523ecd9e6ce3df12e4fcce441cd12a324d992e13db7d0f15ec')
OLD_REG=('runtime/dinov3-7B-screen32-v2/registration.json','b22b89e39c031587e7fe2ae68e3622c1372980d0798c382143419d6639003fce')
INPUTS=('qa-output/type-context47-execution-v4/label-free-inputs-v1.json','cd73510285e9a81a58d2db0412fd20d292ccf390c1329203d5cf0842820646b5')
COHORT=('qa-output/type-context25-2026-10-18/label-free-ROI47-inputs-v1.json','0c7e4bc6002426a54429eecef01587143c3fac2c0b1fb28b3b29362e06725fda')
GPU='GPU-00000000-0000-4000-8000-eab29fb0478d'
SCOPE='thread_oracleROI47_context25_native512_meanfeature_v4'


def require(ok,code):
    if ok is not True:raise ValueError('7B_Surface_patch_head_parent_'+code)
def encoded(v):return (json.dumps(v,sort_keys=True,indent=2,allow_nan=False)+'\n').encode()
def sha(raw):return hashlib.sha256(raw).hexdigest()
def read(name,pin=None,limit=16*1024**2):
    p=Path(name);p=p if p.is_absolute() else ROOT/p;s=p.stat()
    require(p.is_file() and not p.is_symlink() and 0<s.st_size<=limit,'bounded_local_source')
    raw=p.read_bytes();require((s.st_ino,s.st_size,s.st_mtime_ns)==(p.stat().st_ino,p.stat().st_size,p.stat().st_mtime_ns)
        and (pin is None or sha(raw)==pin),'source_pin_changed');return raw
def load(name,pin,alias):
    p=ROOT/name;raw=read(name,pin);m=ModuleType(alias);m.__file__=str(p);sys.modules[alias]=m
    exec(compile(raw,str(p),'exec'),m.__dict__);return m
def save(path,value):
    p=Path(path);p.parent.mkdir(parents=True,exist_ok=True);raw=encoded(value)
    with p.open('xb') as f:f.write(raw)
    return {'path':str(p),'sha256':sha(raw),'bytes':len(raw)}
RESOURCE_APPROVAL=None

def environment(freeze_path):
    global RESOURCE_APPROVAL
    require(COHORT[1]!='0000000000000000000000000000000000000000000000000000000000000000' and INPUTS[1]!='0000000000000000000000000000000000000000000000000000000000000000','final_manifest_pins_pending')
    fraw=read(freeze_path);freeze=json.loads(fraw);pins={r['path']:r for r in freeze['source_pins']}
    require(freeze.get('review_state')=='Root_reviewed_frozen','Root_reviewed_freeze_required')
    RESOURCE_APPROVAL={'coexecution_locator':freeze['coexecution_locator'],'approved_stable_foreign_selected_GPU_baseline':freeze['approved_stable_foreign_selected_GPU_baseline']}
    require(RESOURCE_APPROVAL['coexecution_locator']['state'] in ('not_started','running','closed'),'Root_current_coexecution_locator_required')
    if RESOURCE_APPROVAL['coexecution_locator']['state']=='closed':
        require(RESOURCE_APPROVAL['coexecution_locator']['cleanup_verified'] is True,'Root_closed_coexecution_cleanup_proof_required')
    for r in pins.values():require(len(read(r['path'],r['sha256']))==r['bytes'],'frozen_source_size')
    def pin(name):
        r=pins.get(name) or pins.get(str(ROOT/name));require(r is not None,'missing_frozen_source');return r['sha256']
    require(pin(str(Path(__file__).resolve()))==sha(Path(__file__).read_bytes()) if str(Path(__file__).resolve()) in pins
            else pin('tools/'+Path(__file__).name)==sha(Path(__file__).read_bytes()),'parent_not_frozen')
    b=load(*CONNECTOR,'_SurfacePatchHead_connector');w=load(WORKER,pin(WORKER),'_SurfacePatchHead_worker_contract')
    wrapper=load(GUARD,pin(GUARD),'_SurfacePatchHead_guard_wrapper');g=wrapper.load_namespace(ROOT/BASE[0],ROOT/GUARD)
    require(wrapper.WORKER_SHA256==pin(WORKER),'guard_worker_binding')
    prior=json.loads(read(*OLD_REPORT));qualification=json.loads(read(*OLD_QUAL));reg=json.loads(read(*OLD_REG))
    require(prior['cleanup_verified'] is True and prior['ssh_connection_closed'] is True and prior['exit_code']==0
            and qualification['raw_second_report_sha256']==OLD_REPORT[1] and qualification['owner_active'] is False
            and qualification['actual_forwards']==2016 and prior['audits'][-1]['receipt']['worker_cleanup_verified'] is True
            and prior['audits'][-1]['receipt']['remaining_owned_gpu_processes']==0,'prior_closed_qualified_environment')
    runtime=prior['audits'][-1]['runtime_receipt'];require(runtime['tree_verification']=='full_exact_inventory_and_sha256'
            and runtime['registration']==prior['spec']['command']['runtime_registration'],'prior_exact_runtime_receipt')
    require(pin(INPUTS[0])==INPUTS[1] and pin(COHORT[0])==COHORT[1] and pin(PLAN)==PLAN_SHA,'frozen_role_manifest_required')
    inputs=json.loads(read(*INPUTS));read(*COHORT)
    return {'b':b,'w':w,'g':g,'freeze':freeze,'freeze_pin':{'path':str(Path(freeze_path).resolve()),'sha256':sha(fraw)},
            'pin':pin,'prior':prior,'runtime':runtime,'reg':reg,'inputs':inputs,'plan':json.loads(read(PLAN,pin(PLAN)))}

LEASE_SCRIPT=r'''
import json,pathlib,os,stat,hashlib
C=json.loads(c);root=pathlib.Path(C['registration']['root']);site=root/'site'
if os.getuid()!=1015:raise ValueError('lease_UID')
raw=(root/'tree-manifest.json').read_bytes()
if hashlib.sha256(raw).hexdigest()!=C['registration']['manifest_sha256']:raise ValueError('lease_manifest_pin')
m=json.loads(raw);files={};directories={};aliases=set()
def key(s):return [s.st_dev,s.st_ino,s.st_uid,stat.S_IMODE(s.st_mode),s.st_nlink,s.st_size,s.st_mtime_ns,s.st_ctime_ns]
for folder,dirs,names in os.walk(site,followlinks=False):
 p=pathlib.Path(folder);s=p.lstat();rel=p.relative_to(site).as_posix();rel='' if rel=='.' else rel
 if not stat.S_ISDIR(s.st_mode) or s.st_uid!=1015 or stat.S_IMODE(s.st_mode)!=0o700:raise ValueError('lease_directory')
 directories[rel]=key(s)
 for name in names:
  q=p/name;rel=q.relative_to(site).as_posix();s=q.lstat();expected=m['files'].get(rel)
  if expected is None or not stat.S_ISREG(s.st_mode) or s.st_uid!=1015 or s.st_nlink!=1 or s.st_size!=expected['bytes'] or stat.S_IMODE(s.st_mode)!=expected['mode']:raise ValueError('lease_inventory')
  if (s.st_dev,s.st_ino) in aliases:raise ValueError('lease_alias')
  aliases.add((s.st_dev,s.st_ino));files[rel]=key(s)
if set(files)!=set(m['files']):raise ValueError('lease_exact_inventory')
critical={}
for rel in C['critical']:
 expected=m['files'][rel];p=site/rel;raw=p.read_bytes()
 if len(raw)!=expected['bytes'] or hashlib.sha256(raw).hexdigest()!=expected['sha256']:raise ValueError('lease_critical_SHA')
 critical[rel]={k:expected[k] for k in ('sha256','bytes')}
print(json.dumps({'schema_version':1,'purpose':'qualified_runtime_current_identity_lease_v1','registration':C['registration'],
 'prior_completed_report':C['prior_completed_report'],'prior_runtime_receipt':C['prior_runtime_receipt'],
 'files':files,'directories':directories,'critical':critical},allow_nan=False))
'''

RESOURCES=r'''
import json,os,pathlib,subprocess,time
C=json.loads(c)
if os.getuid()!=1015:raise ValueError('resource_UID')
mem={k:int(v.strip().split()[0])*1024 for k,v in (line.split(':',1) for line in pathlib.Path('/proc/meminfo').read_text().splitlines())}
psi={a.split()[0]:{k:float(v) for k,v in (x.split('=') for x in a.split()[1:] if x.startswith('avg'))} for a in pathlib.Path('/proc/pressure/memory').read_text().splitlines()}
p=subprocess.run(['nvidia-smi','--query-gpu=uuid,memory.free,utilization.gpu','--format=csv,noheader,nounits'],capture_output=True,text=True,timeout=5,check=True)
g=[line.split(',') for line in p.stdout.splitlines()];g=next([x.strip() for x in a] for a in g if a[0].strip()==C['gpu'])
p=subprocess.run(['nvidia-smi','--query-compute-apps=pid,gpu_uuid,used_gpu_memory','--format=csv,noheader,nounits'],capture_output=True,text=True,timeout=5,check=True)
processes=[];owned_selected_gpu_processes=[]
for line in p.stdout.splitlines():
 a=[x.strip() for x in line.split(',')]
 if len(a)!=3 or a[1]!=C['gpu']:continue
 pid=int(a[0]);q=pathlib.Path('/proc')/str(pid);s=(q/'stat').read_text();f=s[s.rfind(')')+2:].split()
 processes.append({'pid':pid,'uid':q.stat().st_uid,'start_ticks':int(f[19]),'used_MiB':int(a[2])})
 if q.stat().st_uid==1015:
  owncwd=os.readlink(q/'cwd');owncg=next(x.split(':',2)[2] for x in (q/'cgroup').read_text().splitlines() if x.startswith('0::'))
  if pathlib.PurePosixPath(owncwd).parent.as_posix()=='/tmp/mnc-harness-1015' and owncg.endswith('/mnc-harness-'+pathlib.PurePosixPath(owncwd).name+'.service'):owned_selected_gpu_processes.append({'pid':pid,'start_ticks':int(f[19]),'cwd':owncwd,'cgroup':owncg})
locator=C['coexecution_locator'];coexec={'state':locator['state'],'memory_current_bytes':0}
if locator['state']=='running':
 identity=locator['identity'];pid=identity['pid'];p=pathlib.Path('/proc')/str(pid)
 s=(p/'stat').read_text();fields=s[s.rfind(')')+2:].split()
 actual={'pid':pid,'uid':p.stat().st_uid,'start_ticks':int(fields[19]),'pgid':int(fields[2]),'cwd':os.readlink(p/'cwd'),'cgroup':next(x.split(':',2)[2] for x in (p/'cgroup').read_text().splitlines() if x.startswith('0::'))}
 if actual!=identity or actual['uid']!=1015 or actual['pid']!=actual['pgid'] or pathlib.PurePosixPath(actual['cwd']).parent.as_posix()!='/tmp/mnc-harness-1015' or not actual['cgroup'].endswith('/mnc-harness-'+pathlib.PurePosixPath(actual['cwd']).name+'.service'):raise ValueError('coexecution_D_exact_ownership')
 cg=pathlib.Path('/sys/fs/cgroup')/actual['cgroup'].lstrip('/')
 if not cg.resolve().is_relative_to(pathlib.Path('/sys/fs/cgroup')):raise ValueError('D_cgroup_escape')
 current=int((cg/'memory.current').read_text())
 if current<0 or current>24*1024**3:raise ValueError('D_current_memory_bounds')
 coexec.update(identity=actual,memory_current_bytes=current)
print(json.dumps({'owned_selected_gpu_processes':owned_selected_gpu_processes,'observed_UTC':time.strftime('%Y-%m-%dT%H:%M:%SZ',time.gmtime()),'RAM_available':mem['MemAvailable'],'coexecution':coexec,
 'memory_PSI_full_avg10':psi['full']['avg10'],'GPU_free_MiB':int(g[1]),'GPU_utilization_percent':int(g[2]),'processes':processes,
 'load1':os.getloadavg()[0],'logical_cpus':os.cpu_count(),
 'disk_available_bytes':os.statvfs('/tmp/mnc-harness-1015').f_bavail*os.statvfs('/tmp/mnc-harness-1015').f_frsize},allow_nan=False))
'''

def admission_required_bytes(coexecution):
    require(coexecution['state'] in ('not_started','running','closed'),'coexecution_state')
    current=coexecution['memory_current_bytes'] if coexecution['state']=='running' else 0
    require(type(current) is int and 0<=current<=24*1024**3,'coexecution_memory')
    return 32*1024**3+20*1024**3+(0 if coexecution['state']=='closed' else max(0,20*1024**3-current))

def protected_snapshot(b,client,baseline=None):
    require(type(RESOURCE_APPROVAL) is dict,'Root_resource_approval_missing')
    d=b.remote_json(client,RESOURCES,{'gpu':GPU,'coexecution_locator':RESOURCE_APPROVAL['coexecution_locator']},timeout=10,limit=32768)
    require(d['owned_selected_gpu_processes']==[],'selected_GPU_owned_job_still_active')
    d['required_RAM_available']=admission_required_bytes(d['coexecution'])
    require(d['RAM_available']>=d['required_RAM_available'] and d['memory_PSI_full_avg10']<=.5
            and d['GPU_free_MiB']>=20480+1024+8192 and d['GPU_utilization_percent']<=10
            and d['load1']/d['logical_cpus']<=.5 and d['disk_available_bytes']>=65*1024**3,'current_shared_resources')
    approved=RESOURCE_APPROVAL['approved_stable_foreign_selected_GPU_baseline']
    require(type(approved) is list,'approved_selected_GPU_baseline_required')
    known={(x['pid'],x['uid'],x['start_ticks']):x['used_MiB'] for x in approved}
    require(len(known)==len(approved) and all((x['pid'],x['uid'],x['start_ticks']) in known
        and x['used_MiB']-known[(x['pid'],x['uid'],x['start_ticks'])]<64 for x in d['processes']),'unknown_or_growing_selected_GPU_compute')
    if baseline is not None:
        old={(x['pid'],x['uid'],x['start_ticks']):x['used_MiB'] for x in baseline['processes']}
        require(all((x['pid'],x['uid'],x['start_ticks']) in old and x['used_MiB']-old[(x['pid'],x['uid'],x['start_ticks'])]<64
                    for x in d['processes']),'transfer_foreign_competition')
    return d


def prepare(freeze_path):
    e=environment(freeze_path);b,g=e['b'],e['g'];QA.mkdir(parents=True,exist_ok=True);LOCAL.mkdir(parents=True,exist_ok=True)
    require(not (LOCAL/'prepared.json').exists(),'preserve_existing_prepared_session')
    job=str(uuid4());cwd=REMOTE+'/'+job;client=sftp=None;started=time.monotonic();w=e['w']
    report={'schema_version':1,'job_id':job,'state':'preparation_failed','freeze':e['freeze_pin'],'compute_started':False,'transferred_bytes':0}
    try:
        client=b.connect();initial=protected_snapshot(b,client);report['resources_before']=initial
        require(b.remote_json(client,b.SETUP)['own_uid']==1015,'fixed_private_platform')
        lease=b.remote_json(client,LEASE_SCRIPT,{'registration':e['runtime']['registration'],
            'prior_runtime_receipt':e['runtime'],'prior_completed_report':{'path':cwd+'/prior-qualified-report.json','sha256':OLD_REPORT[1]},
            'critical':['torch/__init__.py','torch/version.py','transformers/__init__.py',
                        'transformers/models/dinov3_vit/configuration_dinov3_vit.py',
                        'transformers/models/dinov3_vit/modeling_dinov3_vit.py','numpy/__init__.py','PIL/__init__.py','safetensors/__init__.py']},
            timeout=90,limit=16*1024**2)
        g= e['g'];pol=g.GuardPolicy(shared_authorized_ref='user_approved_selected7B_thread_oracle_ROI47_selected_GPU',mode='shared_training',
            reviewed_candidate_scope=SCOPE,cpu_cores=4,memory_max_bytes=24*1024**3,host_memory_reserve_bytes=32*1024**3,
            gpu_budget_mib=20480,gpu_context_reserve_mib=1024,gpu_free_reserve_mib=8192,gpu_fraction=.42,
            lease_ttl_seconds=5,max_runtime_seconds=3600,poll_seconds=.1)
        rows=[dict(r,image_path=cwd+'/image-'+r['image_sha256']+'.png') for r in e['inputs']['samples']]
        document={'schema_version':1,'cohort_sha256':COHORT[1],'samples':rows}
        profile={'schema_version':1,'purpose':SCOPE,'gpu_uuid':GPU,'policy_sha256':pol.fingerprint,
            'worker_sha256':e['pin'](WORKER),'protocol_sha256':PROTOCOL[1],'maximum_model_forwards':47,
            'total_wall_limit_seconds':None,'patch_feature_shape':[1024,4096],
            'feature_recipe':w.FEATURE_RECIPE,'head_optimizer_updates':0,'backbone_optimizer_updates':0,
            'reference_bank_recomputed':False,'cohort_sha256':COHORT[1],'evaluation_scope':'GT_ROI_oracle_conditional_only',
            'original_inputs_sha256':INPUTS[1],'plan_sha256':e['pin'](PLAN),'labels_loaded':False,
            'current_head_input':'oracle_ROI512_patch_L2_mean_L2_4096vector','CLS_exported':False,
            'private_memory_max_bytes':24*1024**3,'private_memory_high_bytes':24*1024**3,
            'prospective_incremental_working_set_bytes':20*1024**3,
            'global_memory_PSI_full_avg10_stop':.5,'bounded_memory_samples_maximum':128,
            'bounded_memory_sample_gap_seconds':1.,'single_CPU_7B_loader_required':True,'private_disk_reserve_bytes':64*1024**3}
        docs={'lab_guard.py':read(GUARD,e['pin'](GUARD)),'frozen-training-guard.py':read(*BASE),
            'lab-dinov3-7b-train-v1.py':read(WORKER,e['pin'](WORKER)),'fixed-offline-loader.py':read(*LOADER),
            'asset-identity.py':read(*IDENTITY),'quiescence-protocol.py':read(*PROTOCOL),
            'cohort.json':read(*COHORT),'image-feature-plan.json':read(PLAN,e['pin'](PLAN)),'prior-qualified-report.json':read(*OLD_REPORT),
            'runtime-identity-lease.json':encoded(lease),'asset-identity.json':encoded(e['reg']['asset_identity']),
            'label-free-inputs.json':encoded(document),'quiescence-profile.json':encoded(profile)}
        request={'schema_version':1,'purpose':SCOPE,'job_id':job,'profile_sha256':sha(docs['quiescence-profile.json']),
            'cohort_sha256':COHORT[1],'input_source_sha256':INPUTS[1],'inputs_sha256':sha(docs['label-free-inputs.json']),
            'asset_identity_sha256':sha(docs['asset-identity.json'])}
        docs['image-feature-request.json']=encoded(request)
        docs['training-approval.json']=encoded({'schema_version':1,'purpose':SCOPE,'training_run_id':job,'chunk_index':0,
                                               'request_sha256':sha(docs['image-feature-request.json'])})
        pins=[(cwd+'/'+name,sha(raw)) for name,raw in docs.items()]
        pins.extend(sorted(set((r['image_path'],r['image_sha256']) for r in rows)))
        registration=g.LinuxRuntimeRegistration(**e['runtime']['registration'])
        spec=g.JobSpec(job_id=job,approved_root=REMOTE,cwd=cwd,own_uid=1015,guardian_path=cwd+'/lab_guard.py',
            guardian_sha256=e['pin'](GUARD),gpu_uuid=GPU,policy=pol,command=g.ReviewedCommand(
            python_executable=b.PYTHON,python_sha256=b.PYTHON_SHA,entrypoint=cwd+'/lab-dinov3-7b-train-v1.py',
            entrypoint_sha256=e['pin'](WORKER),arguments=(),readonly_file_pins=tuple(pins),runtime_registration=registration,
            training_scope=SCOPE,training_approval_pin=(cwd+'/training-approval.json',sha(docs['training-approval.json'])),
            quiescence_profile_pin=(cwd+'/quiescence-profile.json',sha(docs['quiescence-profile.json'])),
            review_ref='Root_frozen_GT_oracle_ROI512_TRAIN20_DEV27_meanfeatures47_labels_local',reviewed_allocator_ref='selected_GPU_20GiB_allocator_RAMHighMax24GiB_CPU8to11_oracle_ROI47_shared_others_first'))
        sftp=client.open_sftp();sftp.mkdir(cwd,mode=0o700)
        for name,raw in docs.items():
            with sftp.file(cwd+'/'+name,'wx') as f:sftp.chmod(cwd+'/'+name,0o600);f.write(raw)
        # Transfer only47 precreated neutralROI512 PNGs; no original GT/type labels.
        last=time.monotonic();done=set()
        for source,row in zip(e['inputs']['samples'],rows):
            if row['image_sha256'] in done:continue
            require(row['role'] in ('TRAIN','DEV'),'unregistered_oracle_role')
            p=Path(source['image_path']);before=p.stat();h=hashlib.sha256();sent=0
            with p.open('rb') as src,sftp.file(row['image_path'],'wx') as dest:
                sftp.chmod(row['image_path'],0o600)
                for block in iter(lambda:src.read(1024**2),b''):
                    if time.monotonic()-last>=1:protected_snapshot(b,client,initial);last=time.monotonic()
                    dest.write(block);h.update(block);sent+=len(block)
            require(h.hexdigest()==row['image_sha256'] and sent==before.st_size
                and (before.st_ino,before.st_size,before.st_mtime_ns)==(p.stat().st_ino,p.stat().st_size,p.stat().st_mtime_ns),'transferred_source_changed')
            report['transferred_bytes']+=sent;done.add(row['image_sha256'])
        require(len(done)==47,'exact47_neutral_oracle_ROI512_PNGs')
        with sftp.file(cwd+'/spec.json','wx') as f:sftp.chmod(cwd+'/spec.json',0o600);f.write(encoded(asdict(spec)))
        report['resources_after']=protected_snapshot(b,client,initial)
        report.update(state='prepared_no_compute',spec=asdict(spec),profile=profile,inputs=document,
            input_sha256=sha(docs['label-free-inputs.json']),env_lease_sha256=sha(docs['runtime-identity-lease.json']),
            runtime_identity_count=len(lease['files']),new_full_environment_SHA=False,prior_qualified_report_sha256=OLD_REPORT[1])
    except Exception as error:report.update(error_type=type(error).__name__,error=str(error)[:512])
    finally:
        if sftp is not None:sftp.close()
        if client is not None:client.close()
        report['ssh_connection_closed']=True;report['elapsed_seconds']=time.monotonic()-started
    receipt=save(LOCAL/'prepared.json',report);save(QA/(job+'-preparation.json'),report)
    return {'state':report['state'],'receipt':receipt,'transferred_bytes':report['transferred_bytes'],'compute_started':False}

def execute(freeze_path):
    e=environment(freeze_path);b,g=e['b'],e['g'];prepared=json.loads(read(LOCAL/'prepared.json'))
    require(prepared['state']=='prepared_no_compute' and prepared['freeze']==e['freeze_pin'],'same_prepared_frozen_session')
    v=prepared['spec'];v['policy']=g.GuardPolicy(**v['policy']);c=v['command'];c['readonly_file_pins']=tuple(tuple(x) for x in c['readonly_file_pins'])
    c['runtime_registration']=g.LinuxRuntimeRegistration(**c['runtime_registration']);c['arguments']=tuple(c['arguments'])
    for name in ('training_approval_pin','quiescence_profile_pin'):
        if c.get(name) is not None:c[name]=tuple(c[name])
    v['command']=g.ReviewedCommand(**c);spec=g.JobSpec(**v);job=spec.job_id
    require(not (QA/(job+'.json')).exists(),'one_attempt_no_blind_retry')
    client=channel=None;began=time.monotonic();record={'schema_version':1,'purpose':'thread_oracleROI47_context25_native512_meanfeature_v4','job_id':job,'spec':asdict(spec),
        'cohort_sha256':COHORT[1],'input_manifest_sha256':INPUTS[1],'feature_recipe':e['w'].FEATURE_RECIPE,'CLS_exported':False,
        'new_model_forwards':None,'new_optimizer_updates':0,
        'state':'failed','execution_attempted':False,'cleanup_verified':False,'audits':[],'freeze':e['freeze_pin']}
    try:
        client=b.connect();record['resources_before']=protected_snapshot(b,client)
        channel=client.get_transport().open_session(timeout=10)
        channel.exec_command(shlex.join(['env','XDG_RUNTIME_DIR=/run/user/1015','DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/1015/bus',
                              *g.systemd_launch_arguments(spec,spec.cwd+'/spec.json')]))
        record['execution_attempted']=True;last=0.;discarded=0
        while not channel.exit_status_ready():
            if (QA/'STOP').exists() or (LOCAL/'STOP').exists():raise ValueError('owned_STOP_requested')
            if time.monotonic()-last>=.3:channel.sendall(b'lease\n');last=time.monotonic()
            if channel.recv_ready():discarded+=len(channel.recv(65536))
            if channel.recv_stderr_ready():discarded+=len(channel.recv_stderr(65536))
            require(discarded<=2*1024**2,'bounded_guardian_output')
            time.sleep(.05)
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
            # Existing pure remote audit verifies exact UID/start/cwd/PGID/cgroup and no remaining GPU/descendants.
            for number in range(2):
                deadline=time.monotonic()+180
                while True:
                    audit=b.remote_json(client,b.POST_AUDIT,constants,timeout=20,limit=4*1024**2)
                    if audit.get('unit_inactive') is True or time.monotonic()>=deadline:break
                    time.sleep(.2)
                record['audits'].append(audit)
                snapshot=audit['snapshot'];snapshot=dict(snapshot,gpus=tuple(g.GpuState(**x) for x in snapshot['gpus']),
                    gpu_processes=tuple(g.GpuProcess(**x) for x in snapshot['gpu_processes']))
                cleanup=g.finalize_cleanup(audit['receipt'],unit_inactive=audit['unit_inactive'],cgroup_members=audit['cgroup_members'],
                    gpu_processes=g.ResourceSnapshot(**snapshot).gpu_processes,gpu_telemetry_complete=snapshot['gpu_telemetry_complete'],
                    guardian_identity_absent=audit['guardian_identity_absent'])
                require(cleanup['cleanup_verified'] is True and audit['source_pins_unchanged'] is True
                        and audit['proc_scan_complete'] is True and audit['owned_cwd_processes']==[],'owned_exit_not_verified')
                time.sleep(.1)
            record['cleanup_verified']=True
            # Closed owned feature artifacts are fetched only after both authoritative audits.
            sftp=client.open_sftp();folder=QA/job;folder.mkdir()
            try:
                with sftp.file(spec.cwd+'/image-feature-result.json','rb') as f:raw=f.read(4*1024**2+1)
                require(len(raw)<=4*1024**2,'closed_result_bound')
                result=json.loads(raw)
                require(result['job_id']==job and result['purpose']==SCOPE and result['cohort_sha256']==COHORT[1],'closed_result_binding')
                record['closed_worker_result']=save(folder/'worker-result.json',result)
                expected=prepared['inputs']['samples'];rows=result['images']
                require(len(rows)<=47 and [(r['sample_id'],r['role']) for r in rows]==[(r['sample_id'],r['role']) for r in expected[:len(rows)]],'unique_prefix')
                record['new_model_forwards']=sum(result['role_model_forwards_completed'].values())
                record['closed_ROI_mean_features']=[]
                for index,row in enumerate(rows):
                    require(all(row[k]==expected[index][k] for k in ('sample_id','role','image_sha256','decoded_pixel_sha256','row_ordinal','width','height')),'closed_ROI_binding')
                    pin=row['feature'];limit=16384
                    require(Path(pin['path']).parent.as_posix()==spec.cwd and pin['bytes']==limit,'private_mean_feature_bound')
                    with sftp.file(pin['path'],'rb') as f:value=f.read(limit+1)
                    require(len(value)==limit and sha(value)==pin['sha256'],'received_mean_feature_SHA')
                    target=folder/('mean-ROI-%03d.f32'%row['row_ordinal'])
                    with target.open('xb') as f:f.write(value)
                    record['closed_ROI_mean_features'].append({'row_ordinal':row['row_ordinal'],'sample_id':row['sample_id'],'role':row['role'],
                        'image_sha256':row['image_sha256'],'decoded_pixel_sha256':row['decoded_pixel_sha256'],
                        'feature':{'path':str(target),'sha256':pin['sha256'],'bytes':limit},'remote_feature':pin})
                complete=(record.get('exit_code')==0 and result['state']=='complete' and result['source_pre_post_verified'] is True
                    and result['no_more_GPU_launches'] is True and result['feature_recipe']==e['w'].FEATURE_RECIPE
                    and result['role_attempts']==result['role_model_forwards_completed']==result['role_features_completed']=={'TRAIN':20,'CAL':0,'DEV':27}
                    and result['new_optimizer_updates']==result['backbone_optimizer_updates']==0 and result['labels_loaded'] is False
                    and result['reference_bank_recomputed'] is False and result['CLS_exported'] is False and len(rows)==47
                    and record['audits'][-1]['receipt']['training_runtime_postexit_verified'] is True)
                record['state']='complete_oracle_feature_export_untrained_unscored' if complete else 'failed_cost_retained_not_performance_zero'
            finally:sftp.close()
        except Exception as error:record.update(cleanup_or_readback_error_type=type(error).__name__,cleanup_or_readback_error=str(error)[:512])
        if client is not None:client.close()
        record['ssh_connection_closed']=True;record['elapsed_wall_seconds']=time.monotonic()-began
        try:record['source_post_verified']=all(sha(read(p['path']))==p['sha256'] for p in e['freeze']['source_pins'])
        except Exception as error:
            record['source_post_verified']=False
            record['source_post_error_type']=type(error).__name__
        if record['source_post_verified'] is not True:record['state']='failed_local_source_postcheck'
        receipt=save(QA/(job+'.json'),record)
    if record['state']=='complete_oracle_feature_export_untrained_unscored':
        received=assemble_oracle_features(record,receipt)
    else:received=None
    return {'state':record['state'],'receipt':receipt,'cleanup_verified':record['cleanup_verified'],
            'elapsed_wall_seconds':record['elapsed_wall_seconds'],'received_oracle_features':received,'no_performance_score_fabricated':True}

def assemble_oracle_features(record,extraction_report):
    import math,struct
    require(record['state']=='complete_oracle_feature_export_untrained_unscored' and record['cleanup_verified'] is True
        and record['source_post_verified'] is True and record['ssh_connection_closed'] is True,'closed_export_before_features')
    rows=record['closed_ROI_mean_features'];require(len(rows)==47,'all47_vectors')
    folder=QA/record['job_id'];payload=bytearray();samples=[]
    for index,row in enumerate(rows):
        require(row['row_ordinal']==index,'exact_vector_order')
        pin=row['feature'];raw=read(pin['path'],pin['sha256'],limit=16384)
        values=[v[0] for v in struct.iter_unpack('<f',raw)]
        require(len(values)==4096 and all(math.isfinite(v) for v in values)
            and abs(sum(v*v for v in values)-1.)<1e-4,'finite_unit_mean_vector')
        payload.extend(raw);samples.append({**row,'row_start':index})
    require(len(payload)==770048 and [r['role'] for r in samples]==['TRAIN']*20+['DEV']*27,'exact47_20TRAIN27DEV')
    path=folder/'oracle-ROI47-meanfeatures.f32'
    with path.open('xb') as f:f.write(payload)
    return save(folder/'received-oracle-ROI47-features.json',{'schema_version':1,'purpose':SCOPE,
        'evaluation_scope':'GT_ROI_oracle_conditional_only','cohort_sha256':COHORT[1],'input_manifest_sha256':INPUTS[1],
        'extraction_report':extraction_report,'extraction_report_sha256':extraction_report['sha256'],
        'closed_worker_result_sha256':record['closed_worker_result']['sha256'],'feature_recipe':'FP32_L2_each_final1024_patch_then_mean_then_L2_4096',
        'rows':47,'columns':4096,'dtype':'float32','byte_order':'little','samples':samples,
        'new_optimizer_updates':0,'type_labels_loaded_by_worker':False,
        'feature':{'path':str(path),'sha256':sha(payload),'bytes':len(payload)}})

if __name__=='__main__':
    logging.disable(logging.CRITICAL)
    p=argparse.ArgumentParser();p.add_argument('--freeze',required=True);mode=p.add_mutually_exclusive_group()
    mode.add_argument('--prepare',action='store_true');mode.add_argument('--execute',action='store_true');a=p.parse_args()
    result=prepare(a.freeze) if a.prepare else execute(a.freeze) if a.execute else {'state':'source_only_no_execution'}
    print(json.dumps(result,ensure_ascii=True))
