"""Prepare one partial-backbone B50 Casting lastnorm SSL package package; Root review/freeze required.

Default is inert. --prepare transfers only the fixed neutral image
cohort and captures a metadata/critical-source runtime identity lease. --execute
starts one finite50-forward / actual50-update owned systemd unit, keeps the SSH lease and performs
two authoritative cleanup observations before fetching closed vectors. No install,
weights transfer/full rehash, REF bank or automatic retry. Exactly four backbone norm tensors are updated.
"""
from __future__ import annotations
import argparse,base64,hashlib,json,logging,os,shlex,sys,time
from dataclasses import asdict
from pathlib import Path
from types import ModuleType
from uuid import uuid4

ROOT=Path(__file__).resolve().parents[1]
QA=ROOT/'qa-output/dino-7B-casting-lastnorm-ssl-B50-v1'
LOCAL=ROOT/'runtime/dino-7B-casting-lastnorm-ssl-B50-v1'
REMOTE='/tmp/mnc-harness-1015'
CONNECTOR=('tools/run-lab-cuda-smoke.py','b3baaadd7221ea7eb995df3f9b9dcaa4b86c8af055cde8ff7c80b3ce836da3e1')
GUARD='mnc_harness/dinov3_7b_lastnorm_ssl_B50_guard_v1.py'
WORKER='tools/lab-dinov3-7b-lastnorm-ssl-B50-v1.py'
PLAN='configs/training/dinov3-7b-lastnorm-ssl-B50-owned-v1.plan.json'
PLAN_SHA='13fee57708af4a295bea797059916d9597fc0519ad5cf00dafe25042997f7a88'
BASE=('profiles/dinov3-7b-train-v1/mnc_harness/lab_candidate_guard.py','91e72506b8ff5947b37b75490ee2bac5d9a66568ba0097851d321a7c78b96fec')
LOADER=('mnc_harness/dinov3_7b_offline_backbone.py','2f5ce23511552718505b9e44c423a9fdd1d507914ff0b4cf3724966e4a1756d2')
IDENTITY=('mnc_harness/dinov3_7b_train_assets_v2.py','bdb100503549d282eff8ef82ed8283b7d54e46cbf595191e37a3f3e82a969148')
PROTOCOL=('mnc_harness/lab_gpu_quiescence_v2.py','fffb37fcb4cd3f8ea29104ee9494b5beac9dc16853e5272d83c840b3e1b5995b')
OLD_REPORT=('qa-output/dinov3-7B-screen32-v2/00000000-0000-4000-8000-25c7d7be4cf7.json','27e33a99118c4f12a0aafa54effbb841bc0b242b34d608ce32ac5c3f47bb4f91')
OLD_QUAL=('qa-output/dinov3-7B-screen32-v2/actual-qualified32-result-v3.json','a8777168cd6278523ecd9e6ce3df12e4fcce441cd12a324d992e13db7d0f15ec')
OLD_REG=('runtime/dinov3-7B-screen32-v2/registration.json','b22b89e39c031587e7fe2ae68e3622c1372980d0798c382143419d6639003fce')
INPUTS=('qa-output/dino7b-lastnorm-ssl-B-v1/label-free-TRAIN32-v1.json','e18a39405928ed236001fe26b9a9e2e1493fc2111fc39d1bd17a7fd13ecd164e')
BINDING='qa-output/dino7b-lastnorm-ssl-B-v1/teacher-binding-v1.json'
HELPER=('mnc_harness/dinov3_7b_lastnorm_ssl_v2.py','770af0bf149ae2814b08e5ee770bf22b01978d0c57d8b5d02dc5e13c2a007651')
COHORT=('qa-output/casting-data-expansion-A512-v1/cohort-v1.json','18eb405615b37b967cb2a4240e516068926efd6cdd49ca11a5c7816eca82af59')
GPU='GPU-00000000-0000-4000-8000-10eaa1d94080'
SCOPE='dinov3_7B_Casting_native512_lastnorm_SSL_B50_v1'

def require(ok,code):
    if ok is not True:raise ValueError('7B_Casting_lastnorm_SSL_B50_parent_'+code)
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
    b=load(*CONNECTOR,'_CastingLastnormSSLB50_connector');w=load(WORKER,pin(WORKER),'_CastingLastnormSSLB50_worker_contract')
    wrapper=load(GUARD,pin(GUARD),'_CastingLastnormSSLB50_guard_wrapper');g=wrapper.load_namespace(ROOT/BASE[0],ROOT/GUARD)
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
    binding=json.loads(read(BINDING,pin(BINDING)))
    require(binding['state']=='Root_reviewed_closed_clean_teacher32' and binding['Root_reviewed'] is True
        and binding['cohort_sha256']==COHORT[1] and binding['selection_sha256']==INPUTS[1]
        and binding['feature_recipe']==w.FEATURE_RECIPE
        and binding['source_model_bundle_sha256']=='4508c20eb6aa1bafe317f25aed47569d9f1ae30f0b03434931644d9219d33c45'
        and binding['labels_or_head_parameters_included'] is False
        and len(binding['samples'])==len(inputs['samples'])==32,'Root_closed_teacher32_binding_required')
    require(pin(HELPER[0])==HELPER[1],'helper_frozen')
    for row,target in zip(inputs['samples'],binding['samples']):
        require(all(row[k]==target[k] for k in ('sample_id','source_image_sha256','image_sha256','decoded_pixel_sha256')),
            'same_selected_TRAIN_photo_and_clean_target')
        t=target['mean_feature'];r=target['source_closed_report']
        require(t['bytes']==16384 and len(read(t['path'],t['sha256'],16384))==16384
            and pin(t['path'])==t['sha256'] and pin(r['path'])==r['sha256'],'frozen_teacher_and_closed_report')
        closed=json.loads(read(r['path'],r['sha256']))
        require(closed['state']=='complete_unscored' and closed['cleanup_verified'] is True
            and closed['source_post_verified'] is True and closed['ssh_connection_closed'] is True
            and closed['new_optimizer_updates']==0 and closed['feature_recipe']==w.FEATURE_RECIPE,
            'teacher_original_frozen_backbone_closed_feature_source')
    return {'b':b,'w':w,'g':g,'freeze':freeze,'freeze_pin':{'path':str(Path(freeze_path).resolve()),'sha256':sha(fraw)},
            'pin':pin,'prior':prior,'runtime':runtime,'reg':reg,'inputs':inputs,'teacher_binding':binding,'teacher_binding_sha256':pin(BINDING),'plan':json.loads(read(PLAN,pin(PLAN)))}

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
pressure={}
for kind in ('io','cpu'):
 rows={}
 for line in pathlib.Path('/proc/pressure',kind).read_text().splitlines():
  fields=line.split();rows[fields[0]]={k:float(v) for k,v in (x.split('=') for x in fields[1:]) if k.startswith('avg')}
 pressure[kind]=rows
print(json.dumps({'observed_UTC':time.strftime('%Y-%m-%dT%H:%M:%SZ',time.gmtime()),'RAM_available':mem['MemAvailable'],
 'memory_PSI_full_avg10':psi['full']['avg10'],'GPU_free_MiB':int(g[1]),'GPU_utilization_percent':int(g[2]),'processes':processes,
 'load1':os.getloadavg()[0],'logical_cpus':os.cpu_count(),'allowed_CPU_affinity':sorted(os.sched_getaffinity(0)),'CPU_IO_pressure':pressure,
 'disk_available_bytes':os.statvfs('/tmp/mnc-harness-1015').f_bavail*os.statvfs('/tmp/mnc-harness-1015').f_frsize},allow_nan=False))
'''

def protected_snapshot(b,client,baseline=None):
    d=b.remote_json(client,RESOURCES,{'gpu':GPU},timeout=10,limit=32768)
    require(d['RAM_available']>=72*1024**3 and d['memory_PSI_full_avg10']<=.5
            and d['GPU_free_MiB']>=20480+1024+8192 and d['GPU_utilization_percent']<=10
            and d['load1']/d['logical_cpus']<=.5 and d['disk_available_bytes']>=1024**3
            and set([4,5,6,7]).issubset(d['allowed_CPU_affinity']),'current_shared_resources')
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
        g= e['g'];pol=g.GuardPolicy(shared_authorized_ref='user_approved_selected7B_unlabeled_partial_backbone_B50_GPU3',mode='shared_training',
            reviewed_candidate_scope=SCOPE,cpu_cores=4,memory_max_bytes=40*1024**3,host_memory_reserve_bytes=32*1024**3,
            gpu_budget_mib=20480,gpu_context_reserve_mib=1024,gpu_free_reserve_mib=8192,gpu_fraction=.42,
            lease_ttl_seconds=5,max_runtime_seconds=3600,poll_seconds=.1)
        rows=[dict(r,image_path=cwd+'/image-'+r['sample_id']+'.png',
            teacher_path=cwd+'/teacher-'+r['sample_id']+'.f32',teacher_sha256=t['mean_feature']['sha256'],teacher_bytes=16384)
            for r,t in zip(e['inputs']['samples'],e['teacher_binding']['samples'])]
        document={'schema_version':1,'cohort_sha256':COHORT[1],'samples':rows}
        profile={'schema_version':1,'purpose':SCOPE,'gpu_uuid':GPU,'policy_sha256':pol.fingerprint,
            'worker_sha256':e['pin'](WORKER),'protocol_sha256':PROTOCOL[1],'maximum_model_forwards':50,
            'total_wall_limit_seconds':None,'feature_shape_per_photo':[1,4096],
            'feature_recipe':w.FEATURE_RECIPE,'new_optimizer_updates':50,'reference_bank_recomputed':False,'cohort_sha256':COHORT[1],
            'original_inputs_sha256':INPUTS[1],'teacher_binding_sha256':e['teacher_binding_sha256'],'plan_sha256':e['pin'](PLAN),'labels_loaded':False,
            'CPU_affinity_expected':[4,5,6,7],'vector_order':['mean'],'current_head_input':'mean_only_no_CLS_or_concatenation','CLS_exported':False,
            'private_memory_max_bytes':40*1024**3,'private_memory_high_bytes':40*1024**3,
            'resource_profile_basis':'reuse_measured_40GiB_highmax_GPU2_feature_export_profile_no_new_softcap_trial',
            'global_memory_PSI_full_avg10_stop':.5,'bounded_memory_samples_maximum':128,
            'bounded_memory_sample_gap_seconds':1.,'loader_admission':'Root verifies aggregate resources including A; no overlapping 7B loaders; B actual VRAM measured first update in50'}
        docs={'lab_guard.py':read(GUARD,e['pin'](GUARD)),'frozen-training-guard.py':read(*BASE),
            'lab-dinov3-7b-train-v1.py':read(WORKER,e['pin'](WORKER)),'fixed-offline-loader.py':read(*LOADER),
            'asset-identity.py':read(*IDENTITY),'quiescence-protocol.py':read(*PROTOCOL),
            'image-feature-plan.json':read(PLAN,e['pin'](PLAN)),'lastnorm-ssl.py':read(*HELPER),'teacher-binding.json':read(BINDING,e['teacher_binding_sha256']),'prior-qualified-report.json':read(*OLD_REPORT),
            'runtime-identity-lease.json':encoded(lease),'asset-identity.json':encoded(e['reg']['asset_identity']),
            'label-free-inputs.json':encoded(document),'quiescence-profile.json':encoded(profile)}
        request={'schema_version':1,'purpose':SCOPE,'job_id':job,'profile_sha256':sha(docs['quiescence-profile.json']),
            'cohort_sha256':COHORT[1],'input_source_sha256':INPUTS[1],'inputs_sha256':sha(docs['label-free-inputs.json']),
            'asset_identity_sha256':sha(docs['asset-identity.json']),'teacher_binding_sha256':e['teacher_binding_sha256']}
        docs['image-feature-request.json']=encoded(request)
        docs['training-approval.json']=encoded({'schema_version':1,'purpose':SCOPE,'training_run_id':job,'chunk_index':0,
                                               'request_sha256':sha(docs['image-feature-request.json'])})
        pins=[(cwd+'/'+name,sha(raw)) for name,raw in docs.items()]
        pins.extend((r['image_path'],r['image_sha256']) for r in rows)
        pins.extend((r['teacher_path'],r['teacher_sha256']) for r in rows)
        registration=g.LinuxRuntimeRegistration(**e['runtime']['registration'])
        spec=g.JobSpec(job_id=job,approved_root=REMOTE,cwd=cwd,own_uid=1015,guardian_path=cwd+'/lab_guard.py',
            guardian_sha256=e['pin'](GUARD),gpu_uuid=GPU,policy=pol,command=g.ReviewedCommand(
            python_executable=b.PYTHON,python_sha256=b.PYTHON_SHA,entrypoint=cwd+'/lab-dinov3-7b-train-v1.py',
            entrypoint_sha256=e['pin'](WORKER),arguments=(),readonly_file_pins=tuple(pins),runtime_registration=registration,
            training_scope=SCOPE,training_approval_pin=(cwd+'/training-approval.json',sha(docs['training-approval.json'])),
            quiescence_profile_pin=(cwd+'/quiescence-profile.json',sha(docs['quiescence-profile.json'])),
            review_ref='Root_frozen_native512_Casting_unlabeled_lastblock_norm4_actual50',reviewed_allocator_ref='GPU2_20GiB_allocator_RAMHighMax40GiB_hypothesis_no_bank_exact_job_only_shared_others_first'))
        sftp=client.open_sftp();sftp.mkdir(cwd,mode=0o700)
        for name,raw in docs.items():
            with sftp.file(cwd+'/'+name,'wx') as f:sftp.chmod(cwd+'/'+name,0o600);f.write(raw)
        # Transfer exact manifest-registered neutral bytes once. No decoding, re-encoding or copies in source projects.
        last=time.monotonic();transfer_start=last
        for source,row in zip(e['inputs']['samples'],rows):
            p=Path(source['image_path']);before=p.stat();h=hashlib.sha256();sent=0
            with p.open('rb') as src,sftp.file(row['image_path'],'wx') as dest:
                sftp.chmod(row['image_path'],0o600)
                for block in iter(lambda:src.read(1024**2),b''):
                    if time.monotonic()-last>=1:protected_snapshot(b,client,initial);last=time.monotonic()
                    dest.write(block);h.update(block);sent+=len(block)
                    elapsed=time.monotonic()-transfer_start;delay=(report['transferred_bytes']+sent)/(32*1024**2)-elapsed
                    if delay>0:time.sleep(min(delay,.1))
            require(h.hexdigest()==row['image_sha256'] and sent==before.st_size
                    and (before.st_ino,before.st_size,before.st_mtime_ns)==(p.stat().st_ino,p.stat().st_size,p.stat().st_mtime_ns),'transferred_source_changed')
            report['transferred_bytes']+=sent
        for target,row in zip(e['teacher_binding']['samples'],rows):
            pin=target['mean_feature'];raw=read(pin['path'],pin['sha256'],16384)
            require(len(raw)==row['teacher_bytes']==16384,'exact_clean_target_transfer')
            with sftp.file(row['teacher_path'],'wx') as f:sftp.chmod(row['teacher_path'],0o600);f.write(raw)
            report['transferred_bytes']+=len(raw)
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
    client=channel=None;began=time.monotonic();record={'schema_version':1,'purpose':'dino7b_casting_actual_lastnorm_B50_adaptation_v1','job_id':job,'spec':asdict(spec),
        'cohort_sha256':COHORT[1],'input_manifest_sha256':INPUTS[1],'feature_recipe':e['w'].FEATURE_RECIPE,'CLS_exported':False,
        'new_model_forwards':None,'new_optimizer_updates':None,'head_optimizer_updates':0,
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
                partial_only=False
                try:
                    with sftp.file(spec.cwd+'/backbone-adaptation-result.json','rb') as f:raw=f.read(2*1024**2+1)
                except FileNotFoundError:
                    # A protective stop may preclude the worker's final file.
                    # Fetch only the source-bound owned progress after two
                    # cleanup audits; never synthesize a successful result.
                    partial_only=True
                    with sftp.file(spec.cwd+'/adaptation-progress-v1.json','rb') as f:raw=f.read(2*1024**2+1)
                require(len(raw)<=2*1024**2,'closed_result_or_progress_bound')
                result=json.loads(raw);require(result['job_id']==job and result['purpose']==SCOPE,'closed_B_job_scope')
                if partial_only:
                    expected=dict(spec.command.readonly_file_pins)
                    require(result['cohort_sha256']==COHORT[1] and result['input_source_sha256']==INPUTS[1]
                        and result['profile_sha256']==spec.command.quiescence_profile_pin[1]
                        and result['request_sha256']==expected[spec.cwd+'/image-feature-request.json']
                        and result['teacher_binding_sha256']==e['teacher_binding_sha256']
                        and result['worker']['uid']==1015 and result['worker']['cwd']==spec.cwd
                        and result['worker']['cgroup'].endswith('/'+spec.unit),'closed_owned_partial_progress_binding')
                record['worker_final_result_present']=not partial_only
                record['closed_worker_result']=None if partial_only else save(folder/'worker-result.json',result)
                record['closed_adaptation_progress']=(save(folder/'adaptation-progress-v1.json',result) if partial_only else None)
                require(result['feature_recipe']==e['w'].FEATURE_RECIPE and result['labels_loaded'] is False
                    and result['head_optimizer_updates']==0 and result['teacher_forwards']==0
                    and result['actual_downstream_evaluation_performed'] is False,'B_actual_backbone_only')
                def fetch(pin,basename,limit):
                    require(pin['path']==spec.cwd+'/'+basename and 0<pin['bytes']<=limit,'owned_output_pin_path_bound')
                    with sftp.file(pin['path'],'rb') as handle:value=handle.read(limit+1)
                    require(len(value)==pin['bytes'] and sha(value)==pin['sha256'],'closed_output_SHA')
                    p=folder/basename
                    with p.open('xb') as handle:handle.write(value)
                    return {'path':str(p),'sha256':pin['sha256'],'bytes':len(value)}
                record['closed_updates']=[]
                for index,pin in enumerate(result['updates'],1):
                    require(index==pin['update']<=50,'closed_optimizer_ledger_order')
                    record['closed_updates'].append(fetch(pin,f'update-{index:03d}.json',32768))
                record['closed_checkpoints']=[]
                for pin in result['checkpoints']:
                    step=pin['actual_optimizer_updates'];require(step in (1,25,50),'immutable_checkpoint_step')
                    record['closed_checkpoints'].append(fetch(pin,f'backbone-state-{step:03d}.pt',4*1024**2)|{'actual_optimizer_updates':step})
                latest=result['partial_or_final_checkpoint'] or (result.get('latest_checkpoint') if partial_only else None)
                record['closed_partial_or_final_checkpoint']=(fetch(latest,'backbone-adaptation-state-v1.pt',4*1024**2)
                    if latest is not None else None)
                record['new_model_forwards']=None if partial_only else result['actual_backbone_forwards_completed']
                record['new_optimizer_updates']=None if partial_only else result['actual_backbone_optimizer_updates']
                record['saved_forward_completion_lower_bound']=result['actual_backbone_forwards_completed']
                record['saved_optimizer_update_lower_bound']=result['actual_backbone_optimizer_updates']
                record['actual_counts_are_saved_lower_bounds']=partial_only
                record['actual_forward_attempts_saved_lower_bound']=result['actual_backbone_forward_attempts_saved_lower_bound']
                record['inflight_or_unsaved_exact_count']=result['attempt_inflight_or_unsaved_exact_count']
                runtime=record['audits'][-1]['receipt']
                complete=(not partial_only and record.get('exit_code')==0 and result['state']=='complete_trained_final50_unscored'
                    and result['source_pre_post_verified'] is True and result['actual_backbone_forwards_completed']==50
                    and result['actual_backbone_optimizer_updates']==50 and len(result['updates'])==50
                    and result['parameter_count']==16384 and result['distinct_adaptation_photos']==32
                    and result['all_other_backbone_parameter_versions_unchanged'] is True
                    and any(result['before_selected_SHA256'][n]!=result['after_selected_SHA256'][n] for n in result['parameter_names'])
                    and runtime['training_runtime_postexit_verified'] is True)
                record['state']='complete_trained_final50_unscored' if complete else 'failed_cost_retained_not_performance_zero'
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
