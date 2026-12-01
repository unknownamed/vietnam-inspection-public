"""Prepare/execute only380 missing Surface tiles using original final200 head.
Default inert; Root freeze required. Original failure, artifacts and source remain unchanged.
"""
from __future__ import annotations
import argparse,base64,hashlib,json,logging,os,shlex,sys,time
from dataclasses import asdict
from pathlib import Path
from types import ModuleType
from uuid import uuid4

ROOT=Path(__file__).resolve().parents[1]
QA=ROOT/'qa-output/surface7b-patch-head-tail380-v1'
LOCAL=ROOT/'runtime/surface7b-patch-head-tail380-v1'
REMOTE='/tmp/mnc-harness-1015'
CONNECTOR=('tools/run-lab-cuda-smoke.py','b3baaadd7221ea7eb995df3f9b9dcaa4b86c8af055cde8ff7c80b3ce836da3e1')
GUARD='mnc_harness/dinov3_7b_surface_patch_head_tail380_guard_v1.py'
WORKER='tools/lab-dinov3-7b-surface-patch-head-tail380-v1.py'
PLAN='configs/comparison/surface7b-bbox-patch-head-tail380-v1.plan.json'
PLAN_SHA='dd3e77d9be716f774f3104538b863d40b0ce7076b8c86d87e840ec8f1826597c'
BASE=('profiles/dinov3-7b-train-v1/mnc_harness/lab_candidate_guard.py','91e72506b8ff5947b37b75490ee2bac5d9a66568ba0097851d321a7c78b96fec')
LOADER=('mnc_harness/dinov3_7b_offline_backbone.py','2f5ce23511552718505b9e44c423a9fdd1d507914ff0b4cf3724966e4a1756d2')
IDENTITY=('mnc_harness/dinov3_7b_train_assets_v2.py','bdb100503549d282eff8ef82ed8283b7d54e46cbf595191e37a3f3e82a969148')
PROTOCOL=('mnc_harness/lab_gpu_quiescence_v2.py','fffb37fcb4cd3f8ea29104ee9494b5beac9dc16853e5272d83c840b3e1b5995b')
OLD_REPORT=('qa-output/dinov3-7B-screen32-v2/00000000-0000-4000-8000-25c7d7be4cf7.json','27e33a99118c4f12a0aafa54effbb841bc0b242b34d608ce32ac5c3f47bb4f91')
OLD_QUAL=('qa-output/dinov3-7B-screen32-v2/actual-qualified32-result-v3.json','a8777168cd6278523ecd9e6ce3df12e4fcce441cd12a324d992e13db7d0f15ec')
OLD_REG=('runtime/dinov3-7B-screen32-v2/registration.json','b22b89e39c031587e7fe2ae68e3622c1372980d0798c382143419d6639003fce')
INPUTS=('qa-output/surface7b-patch-head-tail380-v1/label-free-inputs-v1.json','1f6e842b0ed0cf11c94833414ee986a986f48af6dae57e852b766326b5692196')
RECOVERY=('qa-output/surface7b-patch-head-tail380-v1/retained-head-CAL-v1.json','00d4e818cc32c5337d984d5d52b935cdc83d5bf7b9f30ffd6bae5dc1fe1e1b78')
HEAD=('qa-output/surface7b-bbox-patch-head-v1/failed-partial-inspection-v1/patch-head200.pt','ea4007053bf1599eac7ece7c68026056bf57a177d22cb98c343a81a16899500f')
COHORT=('qa-output/surface7b-bbox-patch-head-v1/cohort-v1.json','d5b13bfe36979fa8f832410ef198b90618cd2b63f32c7572705459a927f9483e')
GPU='GPU-00000000-0000-4000-8000-10eaa1d94080'
SCOPE='dinov3_7B_Surface_native1024_bbox_patch_head_tail380_v1'
HELPER='mnc_harness/surface7b_patch_head_cpu_v1.py'
TARGETS=('qa-output/surface7b-bbox-patch-head-v1/train-targets-v1.json','561694ca1b049747303c34ca4c68f92610851e4c16af218afd473808265a78eb')
ALIAS=('qa-output/surface7b-bbox-patch-head-v1/normal-bank-adaptation-v1.json','37974b9c9b7ff09d5b7795e9eb92f1d45959fbee386f587b8d35e5139785c5e2')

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
def environment(freeze_path):
    require(COHORT[1]!='0000000000000000000000000000000000000000000000000000000000000000' and INPUTS[1]!='0000000000000000000000000000000000000000000000000000000000000000','final_manifest_pins_pending')
    fraw=read(freeze_path);freeze=json.loads(fraw);pins={r['path']:r for r in freeze['source_pins']}
    require(freeze.get('review_state')=='Root_reviewed_frozen','Root_reviewed_freeze_required')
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
    require(pin(TARGETS[0])==TARGETS[1] and pin(ALIAS[0])==ALIAS[1],'frozen_TRAIN_targets_normal_alias')
    require(pin(HELPER)==w.HELPER_SHA,'CPU_helper_worker_pin')
    inputs=json.loads(read(*INPUTS));read(*COHORT)
    require(pin(RECOVERY[0])==RECOVERY[1] and pin(HEAD[0])==HEAD[1],'frozen_original_artifact_bindings')
    recovery=json.loads(read(*RECOVERY));origin=json.loads(read(**dict(name=recovery['original_failed_report']['path'],pin=recovery['original_failed_report']['sha256'])))
    require(origin['state']=='failed' and origin['cleanup_verified'] is True and origin['source_post_verified'] is True
        and origin['ssh_connection_closed'] is True and len(origin['audits'])==2,'original_failed_run_closed_not_rewritten')
    for artifact in (recovery['original_failed_report'],recovery['original_source_freeze'],recovery['readonly_observation'],recovery['head_training_receipt'],recovery['head_checkpoint'],recovery['original_input_manifest']):
        require(pin(artifact['path'])==artifact['sha256'] and len(read(artifact['path'],artifact['sha256']))==artifact['bytes'],'frozen_origin_proof')
    original_inputs=json.loads(read(recovery['original_input_manifest']['path'],recovery['original_input_manifest']['sha256']))
    require(inputs['samples']==original_inputs['samples'][539:] and len(inputs['samples'])==380,'exact_missing_suffix_no_recompute')
    return {'b':b,'w':w,'g':g,'freeze':freeze,'freeze_pin':{'path':str(Path(freeze_path).resolve()),'sha256':sha(fraw)},
            'pin':pin,'prior':prior,'runtime':runtime,'reg':reg,'inputs':inputs,'recovery':recovery,'plan':json.loads(read(PLAN,pin(PLAN)))}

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
processes=[]
for line in p.stdout.splitlines():
 a=[x.strip() for x in line.split(',')]
 if len(a)!=3 or a[1]!=C['gpu']:continue
 pid=int(a[0]);q=pathlib.Path('/proc')/str(pid);s=(q/'stat').read_text();f=s[s.rfind(')')+2:].split()
 processes.append({'pid':pid,'uid':q.stat().st_uid,'start_ticks':int(f[19]),'used_MiB':int(a[2])})
print(json.dumps({'observed_UTC':time.strftime('%Y-%m-%dT%H:%M:%SZ',time.gmtime()),'RAM_available':mem['MemAvailable'],
 'memory_PSI_full_avg10':psi['full']['avg10'],'GPU_free_MiB':int(g[1]),'GPU_utilization_percent':int(g[2]),'processes':processes,
 'load1':os.getloadavg()[0],'logical_cpus':os.cpu_count(),
 'disk_available_bytes':os.statvfs('/tmp/mnc-harness-1015').f_bavail*os.statvfs('/tmp/mnc-harness-1015').f_frsize},allow_nan=False))
'''

def protected_snapshot(b,client,baseline=None):
    d=b.remote_json(client,RESOURCES,{'gpu':GPU},timeout=10,limit=32768)
    require(d['RAM_available']>=72*1024**3 and d['memory_PSI_full_avg10']<=.5
            and d['GPU_free_MiB']>=20480+1024+8192 and d['GPU_utilization_percent']<=10
            and d['load1']/d['logical_cpus']<=.5 and d['disk_available_bytes']>=120*1024**3,'current_shared_resources')
    if baseline is not None:
        old={(x['pid'],x['uid'],x['start_ticks']):x['used_MiB'] for x in baseline['processes']}
        require(all((x['pid'],x['uid'],x['start_ticks']) in old and x['used_MiB']-old[(x['pid'],x['uid'],x['start_ticks'])]<64
                    for x in d['processes']),'transfer_foreign_competition')
    return d

REUSE_PHOTOS=r'''
import os,json,pathlib,stat,hashlib
C=json.loads(c);cwd=pathlib.Path(C['cwd']);origin='/tmp/mnc-harness-1015/00000000-0000-4000-8000-ced6ea71d257'
if os.getuid()!=1015 or cwd.parent.as_posix()!='/tmp/mnc-harness-1015' or cwd.is_symlink():raise ValueError('private_reuse_scope')
def key(s):return [s.st_dev,s.st_ino,s.st_uid,stat.S_IMODE(s.st_mode),s.st_nlink,s.st_size,s.st_mtime_ns,s.st_ctime_ns]
files=[];total=0
for row in C['rows']:
 src=pathlib.Path(row['path']);dest=cwd/('image-'+row['image_sha256']+'.png')
 before=src.lstat()
 if src.parent.as_posix()!=origin or src.suffix!='.png' or not stat.S_ISREG(before.st_mode) or before.st_uid!=1015 or before.st_nlink!=1 or stat.S_IMODE(before.st_mode)!=0o600 or before.st_size!=row['bytes']:raise ValueError('qualified_old_photo_scope')
 fd=os.open(src,os.O_RDONLY|os.O_NOFOLLOW);h=hashlib.sha256();sent=0
 try:
  if key(os.fstat(fd))!=key(before):raise ValueError('old_photo_FD_identity')
  with os.fdopen(os.open(dest,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600),'wb') as output:
   while True:
    block=os.read(fd,1024**2)
    if not block:break
    output.write(block);h.update(block);sent+=len(block)
   output.flush();os.fsync(output.fileno())
  if key(os.fstat(fd))!=key(before) or key(src.lstat())!=key(before) or sent!=row['bytes'] or h.hexdigest()!=row['image_sha256']:raise ValueError('old_photo_changed')
 finally:os.close(fd)
 files.append({'sha256':h.hexdigest(),'bytes':sent,'old_path':str(src),'new_path':str(dest),'old_before_after_key':key(before)});total+=sent
print(json.dumps({'files':files,'bytes':total,'old_photo_mutations':0,'source_FDs':'O_RDONLY_NOFOLLOW','hardlinks':0}))
'''
CACHE_IDENTITIES=r'''
import os,json,pathlib
C=json.loads(c)
def key(s):return [s.st_dev,s.st_ino,s.st_uid,s.st_mode,s.st_nlink,s.st_size,s.st_mtime_ns,s.st_ctime_ns]
for row in C['files']:
 pin=row['feature'];p=pathlib.Path(pin['path'])
 if p.parent.as_posix()!=C['cwd'] or p.is_symlink() or key(p.lstat())!=pin['stat_key'] or pin['bytes']!=67108864:raise ValueError('private_feature_cache_changed')
print(json.dumps({'all_exact':True,'files':len(C['files']),'bytes':sum(r['feature']['bytes'] for r in C['files']),'fresh_full_SHA_scan':False}))
'''

BANK_IDENTITY=r'''
import os,json,pathlib
C=json.loads(c);p=pathlib.Path(C['path'])
def key(s):return [s.st_dev,s.st_ino,s.st_uid,s.st_mode,s.st_nlink,s.st_size,s.st_mtime_ns,s.st_ctime_ns]
if os.getuid()!=1015 or str(p)!='/tmp/mnc-harness-1015/00000000-0000-4000-8000-ced6ea71d257/bank.f32' or C['bytes']!=2147483648 or C['shape']!=[131072,4096]:raise ValueError('exact_old_bank_scope')
before=p.lstat();fd=os.open(p,os.O_RDONLY|os.O_NOFOLLOW)
try:
 if key(before)!=C['stat_key'] or key(os.fstat(fd))!=C['stat_key'] or key(p.lstat())!=C['stat_key']:raise ValueError('old_bank_identity_changed')
finally:os.close(fd)
print(json.dumps({'exact_retained_FD_identity':True,'stat_key':C['stat_key'],'sha256_from_prior_qualified_bank':C['sha256'],'bytes':C['bytes'],'fresh_full_SHA_scan':False,'mutations':0}))
'''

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
        g= e['g'];pol=g.GuardPolicy(shared_authorized_ref='user_approved_selected7B_Surface_bbox_patch_head_GPU3',mode='shared_training',
            reviewed_candidate_scope=SCOPE,cpu_cores=4,memory_max_bytes=40*1024**3,host_memory_reserve_bytes=32*1024**3,
            gpu_budget_mib=20480,gpu_context_reserve_mib=1024,gpu_free_reserve_mib=8192,gpu_fraction=.42,
            lease_ttl_seconds=5,max_runtime_seconds=3600,poll_seconds=.1)
        rows=[dict(r,image_path=cwd+'/image-'+r['image_sha256']+'.png') for r in e['inputs']['samples']]
        document={'schema_version':1,'cohort_sha256':COHORT[1],'samples':rows}
        profile={'schema_version':1,'purpose':SCOPE,'gpu_uuid':GPU,'policy_sha256':pol.fingerprint,
            'worker_sha256':e['pin'](WORKER),'protocol_sha256':PROTOCOL[1],'maximum_model_forwards':380,
            'total_wall_limit_seconds':None,'patch_feature_shape':[4096,4096],
            'feature_recipe':w.FEATURE_RECIPE,'head_optimizer_updates':0,'original_head_optimizer_updates':200,'retained_artifacts_sha256':RECOVERY[1],'head_checkpoint_sha256':HEAD[1],
            'active_loop_max_scheduling_gap_seconds':2.0,'active_resource_capture_max_seconds':.5,'backbone_optimizer_updates':0,
            'CPU_helper_sha256':e['pin'](HELPER),'targets_sha256':TARGETS[1],'normal_alias_sha256':ALIAS[1],'reference_bank_recomputed':False,'cohort_sha256':COHORT[1],
            'original_inputs_sha256':INPUTS[1],'plan_sha256':e['pin'](PLAN),'labels_loaded':True,
            'current_head_input':'native4096_L2_patch_features','CLS_exported':False,
            'private_memory_max_bytes':40*1024**3,'private_memory_high_bytes':40*1024**3,
            'resource_change_hypothesis':'old24GiB_softcap_reclaim_possible_not_proven',
            'global_memory_PSI_full_avg10_stop':.5,'bounded_memory_samples_maximum':128,
            'bounded_memory_sample_gap_seconds':1.,'single_CPU_7B_loader_required':True,'private_disk_reserve_bytes':64*1024**3}
        docs={'lab_guard.py':read(GUARD,e['pin'](GUARD)),'frozen-training-guard.py':read(*BASE),
            'lab-dinov3-7b-train-v1.py':read(WORKER,e['pin'](WORKER)),'fixed-offline-loader.py':read(*LOADER),
            'asset-identity.py':read(*IDENTITY),'quiescence-protocol.py':read(*PROTOCOL),
            'patch-head-cpu.py':read(HELPER,e['pin'](HELPER)),'train-targets.json':read(*TARGETS),
            'normal-bank-adaptation.json':read(*ALIAS),'retained-head-CAL.json':read(*RECOVERY),
            'frozen-head200.pt':read(*HEAD),'image-feature-plan.json':read(PLAN,e['pin'](PLAN)),'prior-qualified-report.json':read(*OLD_REPORT),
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
            review_ref='Root_frozen_native1024_Surface_bbox_patch_head200_same_original_CAL_DEV',reviewed_allocator_ref='GPU3_20GiB_allocator_RAMHighMax40GiB_exact_job_REF_alias_readonly_shared_others_first'))
        sftp=client.open_sftp();sftp.mkdir(cwd,mode=0o700)
        for name,raw in docs.items():
            with sftp.file(cwd+'/'+name,'wx') as f:sftp.chmod(cwd+'/'+name,0o600);f.write(raw)
        # Copy only the96 already-qualified CAL/DEV PNGs through exact O_RDONLY
        # descriptors into this new private cwd. No oldfile mutation/hardlink.
        cohort=json.loads(read(*COHORT));all_reuse={r['image_sha256']:r for r in cohort['remote_photo_reuse']}
        needed={r['image_sha256'] for r in rows};reuse={h:all_reuse[h] for h in sorted(needed)}
        require(len(reuse)==43,'exact_missing_suffix_43_unique_photos')
        reused=b.remote_json(client,REUSE_PHOTOS,{'cwd':cwd,'rows':list(reuse.values())},timeout=120,limit=128*1024)
        require(len(reused['files'])==43 and reused['bytes']==sum(v['bytes'] for v in reuse.values()),'remote_exact_photo_copy')
        report['remote_reused_photos']=reused
        report['new_photo_upload_bytes']=0;report['TRAIN_forwards']=0;report['new_optimizer_updates']=0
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
    client=channel=None;began=time.monotonic();record={'schema_version':1,'purpose':'surface7b_bbox_supervised_patch_head_tail380_v1','job_id':job,'spec':asdict(spec),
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
            # Fetch bounded owned memory evidence even if no model result survived a stop.
            sftp=client.open_sftp();folder=QA/job;folder.mkdir()
            try:
                try:
                    with sftp.file(spec.cwd+'/memory-progress-v1.json','rb') as handle:memory_raw=handle.read(512*1024+1)
                    require(len(memory_raw)<=512*1024,'owned_memory_progress_bound')
                    memory_doc=json.loads(memory_raw)
                    require(memory_doc['job_id']==job and memory_doc['cohort_sha256']==COHORT[1]
                            and memory_doc['worker']['uid']==1015 and memory_doc['worker']['cwd']==spec.cwd
                            and memory_doc['worker']['cgroup'].endswith('/'+spec.unit)
                            and len(memory_doc['samples'])<=128,'owned_memory_progress_scope')
                    record['bounded_memory_progress']=save(folder/'memory-progress-v1.json',memory_doc)
                except FileNotFoundError:record['bounded_memory_progress']=None
                with sftp.file(spec.cwd+'/image-feature-result.json','rb') as f:raw=f.read(8*1024**2+1)
                require(len(raw)<=8*1024**2,'closed_result_bounded')
                result=json.loads(raw);require(result['job_id']==job and result['purpose']==SCOPE,'closed_result_job_scope')
                result_pin=save(folder/'worker-result.json',result);record['closed_worker_result']=result_pin
                require(result['feature_recipe']==e['w'].FEATURE_RECIPE
                    and result['reference_bank_recomputed'] is False and result['backbone_optimizer_updates']==0,'frozen7B_no_REF_recompute')
                expected=prepared['inputs']['samples'];rows=result['images']
                require(len(rows)<=380 and [(r['sample_id'],r['role']) for r in rows]==
                    [(r['sample_id'],r['role']) for r in expected[:len(rows)]],'completed_unique_prefix')
                record['new_model_forwards']=sum(result['role_model_forwards_completed'].values())
                record['new_optimizer_updates']=result['new_optimizer_updates']
                def fetch(pin,name,limit):
                    require(Path(pin['path']).parent.as_posix()==spec.cwd and 0<pin['bytes']<=limit,'private_closed_artifact_bound')
                    with sftp.file(pin['path'],'rb') as handle:value=handle.read(limit+1)
                    require(len(value)==pin['bytes'] and sha(value)==pin['sha256'],'closed_artifact_SHA')
                    path=folder/name
                    with path.open('xb') as handle:handle.write(value)
                    return {'path':str(path),'sha256':pin['sha256'],'bytes':len(value),'remote_path':pin['path']}
                record['closed_maps']=[];record['closed_retained_maps']=[]
                # Preserve partial outputs but never score an incomplete experiment.
                for index,row in enumerate(rows):
                    require(all(row[k]==expected[index][k] for k in ('sample_id','role','source_sample_id','image_sha256','decoded_pixel_sha256','crop_xyxy','tile_index')),'closed_input_binding')
                    if row['role']!='TRAIN':
                        record['closed_maps'].append(fetch(row['patch_map'],Path(row['patch_map']['path']).name,256*1024))
                def fetch_retained(pin):
                    original=e['recovery']['origin_cwd']
                    require(Path(pin['path']).parent.as_posix()==original and 0<pin['bytes']<=256*1024,'fixed_original_map_scope')
                    with sftp.file(pin['path'],'rb') as handle:value=handle.read(256*1024+1)
                    require(len(value)==pin['bytes'] and sha(value)==pin['sha256'],'original_retained_map_SHA')
                    path=folder/Path(pin['path']).name
                    with path.open('xb') as handle:handle.write(value)
                    return {'path':str(path),'sha256':pin['sha256'],'bytes':len(value),'remote_path':pin['path'],'origin_job_id':e['recovery']['origin_job_id']}
                retained=result.get('retained_CAL_images',[])
                require(retained==[v['evidence'] for v in e['recovery']['retained_rows']],'retained_CAL484_metadata_unchanged')
                for row in retained:record['closed_retained_maps'].append(fetch_retained(row['patch_map']))
                record['reused_head_checkpoint']={'path':HEAD[0],'sha256':HEAD[1],'bytes':len(read(*HEAD))}
                record['original_head_training']=e['recovery']['head_training_receipt']
                record['confirmed_original_saved_tile_coverage']=539
                record['original_actual_model_forwards_exact']=None;record['unsaved_or_inflight_original_forward_count']='unknown'
                if result.get('head_training_progress'):
                    record['closed_training_progress']=fetch(result['head_training_progress'],'partial-or-complete-training-progress.json',512*1024)
                if result.get('head_training'):
                    training=result['head_training'];record['closed_head_training']=fetch(training['training_receipt'],'head-training-receipt.json',2*1024**2)
                    record['closed_head_checkpoint']=fetch(training['checkpoint'],'patch-head200.pt',4*1024**2)
                    record['closed_intermediate_checkpoints']=[fetch(p,Path(p['path']).name,4*1024**2) for p in training['intermediate_checkpoints_not_selected_by_DEV']]
                if result.get('feature_cache_manifest'):
                    manifest=result['feature_cache_manifest'];record['private_feature_cache_manifest']=fetch(manifest,'private-feature-cache-manifest.json',2*1024**2)
                    # Metadata-only identities, not54GiB reread/download. Future reuse
                    # must retain these exact descriptors; this is not a new SHA scan.
                    cache=json.loads(read(record['private_feature_cache_manifest']['path']))
                    require(cache['bytes']==57982058496 and len(cache['files'])==864,'private_feature_cache_geometry')
                    record['private_feature_cache_identity_after']=b.remote_json(client,CACHE_IDENTITIES,
                        {'cwd':spec.cwd,'files':[v for v in cache['files'] if Path(v['feature']['path']).parent.as_posix()==spec.cwd]},timeout=30,limit=32768)
                runtime=record['audits'][-1]['receipt']
                complete=(record.get('exit_code')==0 and result['state']=='complete' and result['source_pre_post_verified'] is True
                    and result['role_model_forwards_completed']=={'CAL':92,'DEV':288}
                    and result['role_features_completed']=={'CAL':92,'DEV':288} and len(rows)==380
                    and result['new_optimizer_updates']==0 and result['head_training_reused'] is True
                    and result['head_state_verified_after'] is True and result['head_checkpoint_sha256']==HEAD[1]
                    and len(record['closed_maps'])==380 and len(record['closed_retained_maps'])==484
                    and record['private_feature_cache_identity_after']['all_exact'] is True
                    and runtime['training_runtime_postexit_verified'] is True)
                record['unique_saved_tile_coverage']=919 if complete else None
                record['state']='complete_unscored' if complete else 'failed_cost_retained_not_performance_zero'
            finally:sftp.close()
        except Exception as error:record.update(cleanup_or_readback_error_type=type(error).__name__,cleanup_or_readback_error=str(error)[:512])
        if client is not None:client.close()
        record['ssh_connection_closed']=True;record['elapsed_wall_seconds']=time.monotonic()-began
        record['source_post_verified']=all(sha(read(p['path']))==p['sha256'] for p in e['freeze']['source_pins'])
        receipt=save(QA/(job+'.json'),record)
    return {'state':record['state'],'receipt':receipt,'cleanup_verified':record['cleanup_verified'],
            'elapsed_wall_seconds':record['elapsed_wall_seconds'],'no_performance_score_fabricated':True}

if __name__=='__main__':
    logging.disable(logging.CRITICAL)
    p=argparse.ArgumentParser();p.add_argument('--freeze',required=True);mode=p.add_mutually_exclusive_group()
    mode.add_argument('--prepare',action='store_true');mode.add_argument('--execute',action='store_true');a=p.parse_args()
    result=prepare(a.freeze) if a.prepare else execute(a.freeze) if a.execute else {'state':'source_only_no_execution'}
    print(json.dumps(result,ensure_ascii=True))
