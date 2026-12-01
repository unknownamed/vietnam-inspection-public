"""Root-launched v2 CPU fresh200; original negative RNG sequence preserved."""
from pathlib import Path
from types import ModuleType
import argparse, ctypes, hashlib, json, os, stat, sys, time

ROOT = Path(__file__).resolve().parents[1]
OLD = ROOT/'mnc_harness/surface7b_patch_head_cpu_v1.py'
FIXED = ROOT/'mnc_harness/surface7b_hardnegative_cpu_v1.py'
HELPER = ROOT/'mnc_harness/surface7b_instance_balanced_cpu_v2.py'
PRIOR = ROOT/'qa-output/surface7b-hardnegative-local-head-v1/training-request-v2.json'
PRIOR_SHA = 'b3dc1dda2ddb4771915c30bef7507fb43ab69569b80be2b31878f3b0282c02c8'
REUSED = ROOT/'qa-output/surface7b-hardnegative-local-head-v1/received-inputs-v4.json'
REUSED_SHA = '47febeea93ccd29bde8d49d64de852106d5aee0c04533b0ac3312c61f26002cf'
OLD_SHA = '86f6efabf7365e522bcc0e9a68be61b71cd8ff8f855ba544819d9b3817166ed4'
FIXED_SHA = 'db0456fbdb0526da50649e84ec5645928cf59253e50c58622aa286640fd39f10'
NORMAL_SHA = '38f58f2bdf252cc1619f14b6c97f7cbe2321705cad7e10be2523c6fa8eecfd1b'

def require(value, code):
    if value is not True: raise ValueError('surface_instance_balanced_'+code)
def sha(raw): return hashlib.sha256(raw).hexdigest()
def identity(s): return (s.st_dev,s.st_ino,s.st_mode,s.st_nlink,s.st_size,s.st_mtime_ns,getattr(s,'st_file_attributes',0))
def read(path, digest=None, limit=16*1024**2, boundary=lambda:None, size=None):
    p=Path(path); before=p.lstat()
    require(stat.S_ISREG(before.st_mode) and not p.is_symlink() and before.st_nlink==1 and not getattr(before,'st_file_attributes',0)&0x400 and 0<before.st_size<=limit,'regular_bounded_input')
    if size is not None: require(before.st_size==size,'exact_input_size')
    blocks=[]; h=hashlib.sha256(); total=0
    with p.open('rb') as f:
        require(identity(before)==identity(os.fstat(f.fileno())),'open_FD_identity')
        while True:
            b=f.read(1024**2)
            if not b: break
            blocks.append(b);h.update(b);total+=len(b)
            require(total<=limit,'bounded_read')
            if total%(16*1024**2)==0: boundary()
        require(identity(before)==identity(os.fstat(f.fileno()))==identity(p.lstat()) and total==before.st_size and (digest is None or h.hexdigest()==digest),'FD_SHA_identity')
    return b''.join(blocks)
def load(path,digest):
    m=ModuleType('_reviewed_'+Path(path).stem);m.__file__=str(path)
    exec(compile(read(path,digest),str(path),'exec'),m.__dict__);return m
def write(path,value):
    raw=(json.dumps(value,sort_keys=True,ensure_ascii=False,indent=2,allow_nan=False)+'\n').encode()
    with Path(path).open('xb') as f: f.write(raw);f.flush();os.fsync(f.fileno())
def available():
    class M(ctypes.Structure):
        _fields_=[('length',ctypes.c_ulong),('load',ctypes.c_ulong)]+[(n,ctypes.c_ulonglong) for n in ('total','available','totalpage','availpage','virtual','availvirtual','extended')]
    m=M();m.length=ctypes.sizeof(m);require(bool(ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m))),'RAM_read');return m.available

def main():
    parser=argparse.ArgumentParser()
    for name in ('request','request-sha256','received','received-sha256','source-freeze','source-freeze-sha256','torch-site','output'): parser.add_argument('--'+name,required=True)
    a=parser.parse_args();require(os.name=='nt' and os.environ.get('CUDA_VISIBLE_DEVICES')=='','Windows_CPU_hidden')
    freeze=json.loads(read(a.source_freeze,a.source_freeze_sha256));require(freeze['review_state']=='Root_reviewed_frozen','Root_reviewed')
    pins={str((ROOT/r['path']).resolve()):r for r in freeze['source_pins']}
    require(len(pins)==len(freeze['source_pins']),'unique_pins')
    for path,digest in ((Path(__file__),None),(HELPER,None),(OLD,OLD_SHA),(FIXED,FIXED_SHA),(PRIOR,PRIOR_SHA),(REUSED,REUSED_SHA),(Path(a.request),a.request_sha256)):
        k=str(path.resolve());require(k in pins and (digest is None or pins[k]['sha256']==digest),'required_source_pin');read(path,pins[k]['sha256'])
    req=json.loads(read(a.request,a.request_sha256));prior=json.loads(read(PRIOR,PRIOR_SHA));reuse=json.loads(read(REUSED,REUSED_SHA));received=json.loads(read(a.received,a.received_sha256))
    require(req['schema_version']==1 and req['purpose']=='surface7B_instance_balanced_fresh200_v1' and req['prior_request_sha256']==PRIOR_SHA and req['reused_inputs_sha256']==REUSED_SHA,'exact_request')
    require(req['single_change']=='uniform_original_GT_then_uniform_positive_row' and req['steps']==200 and req['seed']==20261017 and req['fixed_statistics_SHA']==prior['selection_commit_fixed_statistics_SHA'] and req['extra_optimizer_budget']==0,'fixed_single_factor_recipe')
    require(received['request_sha256']==a.request_sha256 and received['SSH_connection_closed'] is True,'Root_received_closed')
    normal=received['uniform_normal'];require(normal['sha256']==NORMAL_SHA and normal['bytes']==268435456 and normal['source_fd_identity_verified'] is normal['source_fd_SHA_verified'] is True and Path(normal['path']).resolve()==ROOT/'runtime/surface7b-instance-balanced-v1/inputs/uniform-normal.f32','original_uniform_normal_pin')
    require(req['uniform_normal']['sha256']==NORMAL_SHA and req['uniform_normal']['bytes']==normal['bytes'] and Path(req['uniform_normal']['path']).resolve()==Path(normal['path']).resolve(),'request_normal_pin')
    files={r['input_id']:r for r in reuse['files']};want={r['input_id']:r for r in prior['download_entries']}
    require(reuse['request_sha256']==PRIOR_SHA and reuse['SSH_connection_closed'] is True and len(prior['TRAIN_crops'])==55,'reused_original_inputs')
    for i,row in enumerate(prior['TRAIN_crops']):
        k=f'TRAIN-{i:02d}.f32';ref=files[k];w=want[k]
        require(ref['sha256']==w['expected_sha256']==row['feature']['sha256'] and ref['bytes']==w['bytes']==row['feature']['bytes'] and Path(ref['path']).resolve()==Path(w['local_path']).resolve() and ref['remote_path']==w['remote_path'] and ref['source_fd_identity_verified'] is ref['source_fd_SHA_verified'] is True,'unchanged_TRAIN_pin')
    out=Path(a.output).resolve();require(not out.exists() and out.is_relative_to(ROOT/'runtime/surface7b-instance-balanced-v1') and out.parent!=ROOT/'runtime/surface7b-instance-balanced-v1/inputs','fresh_output');out.mkdir(parents=True)
    started=time.monotonic();torch=None;result={'schema_version':1,'purpose':req['purpose'],'state':'failed_preserved_not_performance_zero','request_sha256':a.request_sha256,'received_sha256':a.received_sha256,'source_freeze_sha256':a.source_freeze_sha256,'new_local_fresh_run_not_resume':True,'new_7B_loads':0,'new_backbone_forwards':0,'CAL_DEV_evaluated':False,'single_change':req['single_change']}
    def boundary():
        require(not (out/'STOP').exists() and not (Path(a.request).resolve().parent/'STOP').exists(),'STOP')
        require(available()>=2*1024**3,'RAM_floor2GiB')
        if torch is not None: require(torch.cuda.is_initialized() is False,'no_CUDA_context')
    allowed={str(Path(files[f'TRAIN-{i:02d}.f32']['path']).resolve()):files[f'TRAIN-{i:02d}.f32'] for i in range(55)}
    allowed[str(Path(normal['path']).resolve())]=normal
    def payload(ref):
        k=str(Path(ref['path']).resolve());require(k in allowed and ref['sha256']==allowed[k]['sha256'] and ref['bytes']==allowed[k]['bytes'],'TRAIN_only_exact_allowlist')
        return read(k,ref['sha256'],268435456,boundary,ref['bytes'])
    try:
        site=Path(a.torch_site).resolve();require(site==ROOT/'runtime/environments/dfine-cuda-cp312-v1/Lib/site-packages','fixed_existing_runtime')
        for rel in ('torch/__init__.py','torch/version.py','numpy/__init__.py'):
            k=str(site/rel);require(k in pins,'runtime_pin');read(k,pins[k]['sha256'])
        sys.path.insert(0,str(site));dll_directory=os.add_dll_directory(str(site/'torch/lib'));import torch as t;torch=t
        require(Path(torch.__file__).resolve()==site/'torch/__init__.py' and torch.cuda.is_initialized() is False,'torch_origin_CPU')
        torch.set_num_threads(4);torch.use_deterministic_algorithms(True);torch.backends.cuda.matmul.allow_tf32=False;torch.backends.cudnn.allow_tf32=False
        old=load(OLD,OLD_SHA);fixed=load(FIXED,FIXED_SHA);helper=load(HELPER,pins[str(HELPER)]['sha256'])
        hp=prior['old_local_checkpoint'];oldhead,mean,std=fixed.load_old_head(torch,read(hp['path'],hp['sha256']),prior['selection_head_state_SHA'],old);oldhead=None
        stats=fixed.statistics_sha(mean,std);require(stats==req['fixed_statistics_SHA'],'same_original_TRAIN_statistics')
        ns=helper.load_trainer(OLD,fixed_mean=mean,fixed_std=std,reader=payload)
        result['in_memory_training_source_sha256']=ns._transformed_source_sha256
        result['negative_sequence_same_as_original']=True
        normal_sources=[{'source_sample_id':r['sample_id'],'original_GT_index':None,'original_role':'REF','new_role':'HEAD_TRAIN_NORMAL_ADAPTATION'} for r in prior['normal_REF_rows'] for _ in range(512)]
        chunks=[{'sample_id':'REF32_HEAD_TRAIN_NORMAL_ADAPTATION','feature':normal,'labels':[False]*16384,'row_sources':normal_sources}]
        for i,row in enumerate(prior['TRAIN_crops']):
            positives=dict(zip(row['positive_patch_indices'],row['positive_patch_GT_indices']));ids=row['export_patch_indices']
            chunks.append({'sample_id':row['sample_id'],'feature':files[f'TRAIN-{i:02d}.f32'],'labels':[x in positives for x in ids],'row_sources':[{'source_sample_id':row['source_sample_id'],'original_GT_index':positives.get(x),'original_role':'TRAIN','new_role':'TRAIN'} for x in ids]})
        model,newmean,newstd,training=ns.train(torch,chunks=chunks,out=out,cohort_sha256=prior['source_cohort_sha256'],targets_sha256=prior['TRAIN_target_sha256'],normal_alias_sha256=prior['original_normal_alias_sha256'],boundary=boundary)
        require(training['state_SHA_before']==prior['new_head_init_state_SHA'] and fixed.statistics_sha(newmean,newstd)==stats and training['optimizer_actual_parameter_steps']=={'weight':200,'bias':200},'same_initialization_stats_actual200')
        result.update(state='complete_trained_final200_unscored',new_head_optimizer_updates=200,head_training=training,head_checkpoint=training['checkpoint'],head_state_SHA=old.fingerprint(model),fresh_initializer_state_SHA=training['state_SHA_before'],fixed_statistics_SHA=stats,original_fixed_statistics_checkpoint_sha256=hp['sha256'],uniform_normal_sha256=NORMAL_SHA,torch_version=torch.__version__)
    except BaseException as error: result.update(error_type=type(error).__name__,error=str(error)[:500])
    finally:
        result.update(elapsed_seconds=time.monotonic()-started,CUDA_context_initialized=False if torch is None else torch.cuda.is_initialized(),source_post_verified=all(sha(read(k))==v['sha256'] for k,v in pins.items()))
        write(out/'local-training-result-v1.json',result)
    return 0 if result['state']=='complete_trained_final200_unscored' else 1

if __name__=='__main__': raise SystemExit(main())
