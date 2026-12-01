"""Root-launched native-grid positive context fresh200; exact original negative rows/draws."""
from pathlib import Path
from types import ModuleType
import argparse, ctypes, hashlib, json, os, stat, sys, time

ROOT = Path(__file__).resolve().parents[1]
OLD = ROOT/'mnc_harness/surface7b_patch_head_cpu_v1.py'
FIXED = ROOT/'mnc_harness/surface7b_hardnegative_cpu_v1.py'
HELPER = ROOT/'mnc_harness/surface7b_native_grid_cpu_v1.py'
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
    require(req['purpose']=='surface7B_native_grid_positive_context_fresh200_v1' and req['steps']==200 and req['seed']==20261017 and req['extra_optimizer_budget']==0,'fixed_new_run')
    cohort=json.loads(read(req['cohort']['path'],req['cohort']['sha256']))
    require(req['cohort']['sha256']=='c262981de45ca1b39ce28c3180cbd4195b03c75a793fd49b57ce17467fa8dab3','fixed_grid_TRAIN_cohort')
    require(received['cohort_sha256']==req['cohort']['sha256'] and received['remote_parent_complete'] is received['two_cleanup_audits_verified'] is received['source_post_verified'] is received['SSH_connection_closed'] is True,'closed_feature_extraction')
    positive=received['positive_pool'];require(positive['rows']==1838 and positive['columns']==4096 and positive['dtype']=='float32' and positive['byte_order']=='little' and positive['feature']['bytes']==30113792,'fixed_positive_pool_shape')
    tiles=positive['tiles'];require(len(tiles)==47,'fixed47_grid_tiles')
    nextrow=0;positive_sources=[]
    for i,(tile,want) in enumerate(zip(tiles,cohort['selected_TRAIN_tiles'])):
        require(tile['tile_ordinal']==i and tile['source_sample_id']==want['source_sample_id'] and tile['tile_index']==want['tile_index'] and tile['crop_xyxy']==want['crop_xyxy'] and tile['positive_patch_indices']==want['positive_patch_indices'] and tile['positive_patch_GT_indices']==want['positive_patch_GT_indices'] and tile['row_start']==nextrow and tile['row_count']==len(want['positive_patch_indices']),'unchanged_grid_GT_row_order')
        nextrow+=tile['row_count']
        positive_sources.extend({'source_sample_id':tile['source_sample_id'],'original_GT_index':g,'original_role':'TRAIN','new_role':'TRAIN_NATIVE_GRID_POSITIVE'} for g in tile['positive_patch_GT_indices'])
    require(nextrow==1838,'complete_positive_rows')
    normal=req['uniform_normal'];require(normal['sha256']==NORMAL_SHA and normal['bytes']==268435456 and Path(normal['path']).resolve()==ROOT/'runtime/surface7b-instance-balanced-v1/inputs/uniform-normal.f32','original_uniform_normal')
    files={r['input_id']:r for r in reuse['files']};want={r['input_id']:r for r in prior['download_entries']}
    require(reuse['request_sha256']==PRIOR_SHA and reuse['SSH_connection_closed'] is True and len(prior['TRAIN_crops'])==55,'reused_original_TRAIN')
    for i,row in enumerate(prior['TRAIN_crops']):
        k=f'TRAIN-{i:02d}.f32';ref=files[k];w=want[k]
        require(ref['sha256']==w['expected_sha256']==row['feature']['sha256'] and ref['bytes']==w['bytes']==row['feature']['bytes'] and Path(ref['path']).resolve()==Path(w['local_path']).resolve() and ref['source_fd_identity_verified'] is ref['source_fd_SHA_verified'] is True,'original_TRAIN_pin')
    out=Path(a.output).resolve();require(not out.exists() and out.is_relative_to(ROOT/'runtime/surface7b-native-grid-v1'),'fresh_output');out.mkdir(parents=True)
    started=time.monotonic();torch=None;result={'schema_version':1,'purpose':req['purpose'],'state':'failed_preserved_not_performance_zero','request_sha256':a.request_sha256,'received_sha256':a.received_sha256,'source_freeze_sha256':a.source_freeze_sha256,'new_local_fresh_run_not_resume':True,'new_7B_loads':0,'new_backbone_forwards':0,'CAL_DEV_evaluated':False,'single_change':'original_TRAIN_positive_crop_context'}
    def boundary():
        require(not (out/'STOP').exists() and not (Path(a.request).resolve().parent/'STOP').exists(),'STOP');require(available()>=2*1024**3,'RAM_floor2GiB')
        if torch is not None:require(torch.cuda.is_initialized() is False,'no_CUDA_context')
    allowed={str(Path(files[f'TRAIN-{i:02d}.f32']['path']).resolve()):files[f'TRAIN-{i:02d}.f32'] for i in range(55)}
    allowed[str(Path(normal['path']).resolve())]=normal;allowed[str(Path(positive['feature']['path']).resolve())]=positive['feature']
    def payload(ref):
        k=str(Path(ref['path']).resolve());require(k in allowed and ref['sha256']==allowed[k]['sha256'] and ref['bytes']==allowed[k]['bytes'],'TRAIN_only_allowlist')
        raw=read(k,ref['sha256'],268435456,boundary,ref['bytes'])
        if 'selected_export_rows' in ref:
            ids=ref['selected_export_rows'];require(ids==sorted(set(ids)) and all(type(j)is int and 0<=j<ref['bytes']//16384 for j in ids),'negative_original_order')
            raw=b''.join(raw[j*16384:(j+1)*16384] for j in ids)
        return raw
    try:
        site=Path(a.torch_site).resolve();require(site==ROOT/'runtime/environments/dfine-cuda-cp312-v1/Lib/site-packages','fixed_runtime')
        for rel in ('torch/__init__.py','torch/version.py','numpy/__init__.py'):
            k=str(site/rel);require(k in pins,'runtime_pin');read(k,pins[k]['sha256'])
        sys.path.insert(0,str(site));dll_directory=os.add_dll_directory(str(site/'torch/lib'));import torch as t;torch=t
        require(Path(torch.__file__).resolve()==site/'torch/__init__.py' and torch.cuda.is_initialized() is False,'CPU_torch_origin')
        torch.set_num_threads(4);torch.use_deterministic_algorithms(True);torch.backends.cuda.matmul.allow_tf32=False;torch.backends.cudnn.allow_tf32=False
        old=load(OLD,OLD_SHA);fixed=load(FIXED,FIXED_SHA);helper=load(HELPER,pins[str(HELPER)]['sha256'])
        hp=prior['old_local_checkpoint'];oldhead,mean,std=fixed.load_old_head(torch,read(hp['path'],hp['sha256']),prior['selection_head_state_SHA'],old);oldhead=None
        stats=fixed.statistics_sha(mean,std);require(stats==req['fixed_statistics_SHA']==prior['selection_commit_fixed_statistics_SHA'],'original_TRAIN_stats')
        normal_sources=[{'source_sample_id':r['sample_id'],'original_GT_index':None,'original_role':'REF','new_role':'HEAD_TRAIN_NORMAL_ADAPTATION'} for r in prior['normal_REF_rows'] for _ in range(512)]
        chunks=[{'sample_id':'ORIGINAL_REF32_NORMAL','feature':normal,'labels':[False]*16384,'row_sources':normal_sources}];negative_ids=list(range(16384));offset=16384
        for i,row in enumerate(prior['TRAIN_crops']):
            pos=set(row['positive_patch_indices']);ids=row['export_patch_indices'];keep=[j for j,p in enumerate(ids) if p not in pos]
            negative_ids.extend(offset+j for j in keep);offset+=len(ids)
            ref=dict(files[f'TRAIN-{i:02d}.f32'],selected_export_rows=keep)
            chunks.append({'sample_id':row['sample_id'],'feature':ref,'labels':[False]*len(keep),'row_sources':[{'source_sample_id':row['source_sample_id'],'original_GT_index':None,'original_role':'TRAIN','new_role':'TRAIN_ORIGINAL_NEGATIVE'} for _ in keep]})
        require(len(negative_ids)==30464 and offset==33259,'original_negative_coverage')
        chunks.append({'sample_id':'NATIVE_GRID_ORIGINAL_TRAIN43','feature':positive['feature'],'labels':[True]*1838,'row_sources':positive_sources})
        ns=helper.load_trainer(OLD,fixed_mean=mean,fixed_std=std,reader=payload,original_negative_ids=negative_ids)
        result['in_memory_training_source_sha256']=ns._transformed_source_sha256
        model,newmean,newstd,training=ns.train(torch,chunks=chunks,out=out,cohort_sha256=req['cohort']['sha256'],targets_sha256=req['cohort']['sha256'],normal_alias_sha256=prior['original_normal_alias_sha256'],boundary=boundary)
        require(training['state_SHA_before']==prior['new_head_init_state_SHA'] and fixed.statistics_sha(newmean,newstd)==stats and training['optimizer_actual_parameter_steps']=={'weight':200,'bias':200},'same_init_stats_actual200')
        require(training['original_negative_global_row_sequence_sha256']==helper.NEGATIVE_SEQUENCE_SHA,'exact_negative_sequence')
        result.update(state='complete_trained_final200_unscored',new_head_optimizer_updates=200,head_training=training,head_checkpoint=training['checkpoint'],head_state_SHA=old.fingerprint(model),fixed_statistics_SHA=stats,torch_version=torch.__version__,positive_grid_rows=1838,negative_rows=30464,original_negative_sequence_sha256=helper.NEGATIVE_SEQUENCE_SHA)
    except BaseException as error:result.update(error_type=type(error).__name__,error=str(error)[:500])
    finally:
        result.update(elapsed_seconds=time.monotonic()-started,CUDA_context_initialized=False if torch is None else torch.cuda.is_initialized(),source_post_verified=all(sha(read(k))==v['sha256'] for k,v in pins.items()));write(out/'local-training-result-v1.json',result)
    return 0 if result['state']=='complete_trained_final200_unscored' else 1

if __name__=='__main__':raise SystemExit(main())
