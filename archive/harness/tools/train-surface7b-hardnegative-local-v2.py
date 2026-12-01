"""Fresh CPU head200 from preserved selection+TRAIN cache. No SSH/7B/CALDEV."""
from pathlib import Path
from types import ModuleType
import argparse,ctypes,hashlib,json,os,stat,sys,time
ROOT=Path(__file__).resolve().parents[1]
REQUEST=ROOT/'qa-output/surface7b-hardnegative-local-head-v1/training-request-v2.json'
REQUEST_SHA='b3dc1dda2ddb4771915c30bef7507fb43ab69569b80be2b31878f3b0282c02c8'
HELPER='mnc_harness/surface7b_hardnegative_cpu_v1.py';HELPER_SHA='db0456fbdb0526da50649e84ec5645928cf59253e50c58622aa286640fd39f10'
OLD='mnc_harness/surface7b_patch_head_cpu_v1.py';OLD_SHA='86f6efabf7365e522bcc0e9a68be61b71cd8ff8f855ba544819d9b3817166ed4'
PURPOSE='surface7B_hardnegative_local_fresh200_v1'
def require(v,c):
 if v is not True:raise ValueError('Surface_local_'+c)
def sha(b):return hashlib.sha256(b).hexdigest()
def key(s):return [s.st_dev,s.st_ino,s.st_mode,s.st_nlink,s.st_size,s.st_mtime_ns,getattr(s,'st_birthtime_ns',None),getattr(s,'st_file_attributes',0)]
def write(p,d):
 b=(json.dumps(d,sort_keys=True,ensure_ascii=False,indent=2,allow_nan=False)+'\n').encode()
 with p.open('xb') as f:f.write(b);f.flush();os.fsync(f.fileno())
 return {'path':str(p.resolve()),'sha256':sha(b),'bytes':len(b)}
def small(p,expected=None):
 p=Path(p);s=p.lstat();require(stat.S_ISREG(s.st_mode) and not p.is_symlink() and not getattr(s,'st_file_attributes',0)&0x400 and 0<s.st_size<=16*1024**2,'small_regular');b=p.read_bytes()
 require(key(s)==key(p.lstat()) and (expected is None or sha(b)==expected),'small_identity_SHA');return b
def module(path,digest,name):
 m=ModuleType(name);m.__file__=str(path);exec(compile(small(path,digest),str(path),'exec'),m.__dict__);return m
def memory_available():
 class M(ctypes.Structure):_fields_=[('length',ctypes.c_ulong),('load',ctypes.c_ulong)]+[(n,ctypes.c_ulonglong) for n in ('total','available','totalpage','availpage','virtual','availvirtual','extended')]
 m=M();m.length=ctypes.sizeof(m);require(bool(ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m))),'local_RAM_read');return m.available
def main():
 p=argparse.ArgumentParser();p.add_argument('--received',required=True);p.add_argument('--received-sha256',required=True);p.add_argument('--source-freeze',required=True);p.add_argument('--source-freeze-sha256',required=True);p.add_argument('--torch-site',required=True);p.add_argument('--output',required=True);a=p.parse_args()
 require(os.name=='nt' and os.environ.get('CUDA_VISIBLE_DEVICES')=='','Windows_owned_CPU_hidden')
 freeze=json.loads(small(a.source_freeze,a.source_freeze_sha256));require(freeze['review_state']=='Root_reviewed_frozen','Root_frozen')
 pins={str((ROOT/r['path']).resolve()):r for r in freeze['source_pins']};require(len(pins)==len(freeze['source_pins']),'unique_source_pins')
 for name,digest in ((str(Path(__file__).resolve()),None),(str(REQUEST),REQUEST_SHA),(str(ROOT/HELPER),HELPER_SHA),(str(ROOT/OLD),OLD_SHA)):
  require(name in pins and (digest is None or pins[name]['sha256']==digest),'required_source_pin');small(name,pins[name]['sha256'])
 req=json.loads(small(REQUEST,REQUEST_SHA));received=json.loads(small(a.received,a.received_sha256))
 require(received['schema_version']==1 and received['purpose']=='surface7B_hardnegative_local_received_inputs_v1' and received['request_sha256']==REQUEST_SHA
  and received['SSH_connection_closed'] is True and len(received['files'])==58,'Root_closed_necessary_download_receipt')
 want={x['input_id']:x for x in req['download_entries']};files={x['input_id']:x for x in received['files']};require(set(want)==set(files),'exact58_inputs')
 for name,ref in files.items():
  w=want[name];require(str(Path(ref['path']).resolve())==str(Path(w['local_path']).resolve()) and ref['remote_path']==w['remote_path'] and ref['bytes']==w['bytes']
   and ref['source_fd_identity_verified'] is ref['source_fd_SHA_verified'] is True and (w['expected_sha256'] is None or ref['sha256']==w['expected_sha256']),'owned_download_role_SHA')
 out=Path(a.output).resolve();require(not out.exists() and out.is_relative_to(ROOT/'runtime/surface7b-hardnegative-local-head-v1'),'fresh_local_training_output');out.mkdir(parents=True)
 started=time.monotonic();last=0.;samples=[];torch=None;result={'schema_version':1,'purpose':PURPOSE,'state':'failed_preserved_not_performance_zero','received_inputs':{'path':str(Path(a.received).resolve()),'sha256':a.received_sha256},'request_sha256':REQUEST_SHA,
  'original_lab_job_id':req['original_lab_job_id'],'original_lab_optimizer_updates':'unknown_0_or_before_first_progress_commit_not_claimed_zero','new_local_fresh_run_not_resume':True,'new_7B_loads':0,'new_backbone_forwards':0,'selection_recomputed':False,'CAL_DEV_evaluated':False,'CAL_DEV_score_or_performance':None}
 def boundary():
  nonlocal last
  require(not (out/'STOP').exists() and not (REQUEST.parent/'STOP').exists(),'local_STOP');available=memory_available();require(available>=2*1024**3,'local_RAM_floor2GiB')
  if torch is not None:require(torch.cuda.is_initialized() is False,'no_CUDA_context')
  now=time.monotonic()
  if len(samples)<256 and now-last>=1:last=now;samples.append({'elapsed_seconds':now-started,'RAM_available_bytes':available})
 def payload(ref,limit):
  p=Path(ref['path']).resolve();before=p.lstat();require(p.is_relative_to(ROOT/'runtime/surface7b-hardnegative-local-head-v1/inputs') and p.parent==Path(req['input_root']).resolve() and stat.S_ISREG(before.st_mode) and not p.is_symlink()
   and before.st_nlink==1 and not getattr(before,'st_file_attributes',0)&0x400 and 0<before.st_size==ref['bytes']<=limit,'exact_local_owned_input')
  fd=os.open(p,os.O_RDONLY|os.O_BINARY);blocks=[];h=hashlib.sha256();total=0
  try:
   require(key(before)==key(os.fstat(fd)),'local_input_open_identity')
   while True:
    b=os.read(fd,1024**2)
    if not b:break
    blocks.append(b);h.update(b);total+=len(b);require(total<=limit,'bounded_necessary_input_read')
    if total%(16*1024**2)==0:boundary()
   require(total==ref['bytes'] and h.hexdigest()==ref['sha256'] and key(before)==key(os.fstat(fd))==key(p.lstat()),'necessary_local_read_SHA_FD')
  finally:os.close(fd)
  return b''.join(blocks)
 try:
  site=Path(a.torch_site).resolve();require(site==ROOT/'runtime/environments/dfine-cuda-cp312-v1/Lib/site-packages','fixed_CPU_runtime')
  for rel in ('torch/__init__.py','torch/version.py','numpy/__init__.py'):
   pp=site/rel;require(str(pp) in pins,'runtime_critical_frozen');small(pp,pins[str(pp)]['sha256'])
  sys.path.insert(0,str(site));dll_directory=os.add_dll_directory(str(site/'torch/lib'));import torch as t;torch=t
  require(Path(torch.__file__).resolve()==site/'torch/__init__.py' and torch.cuda.is_initialized() is False,'registered_local_torch_origin_CPU')
  torch.set_num_threads(4);torch.use_deterministic_algorithms(True);torch.backends.cuda.matmul.allow_tf32=False;torch.backends.cudnn.allow_tf32=False
  helper=module(ROOT/HELPER,HELPER_SHA,'_local_fixedstats_helper');old=module(ROOT/OLD,OLD_SHA,'_local_original_head_math')
  selection=json.loads(payload(files['selection.json'],1024**2));require(selection['fixed_statistics_SHA']==req['selection_commit_fixed_statistics_SHA'] and selection['CAL_DEV_used'] is False,'preserved_TRAIN_selection_commit')
  import struct,math
  logits=struct.unpack('<131072f',payload(files['selection-logits.f32'],524288));require(all(math.isfinite(v) for v in logits),'selection_logits_finite')
  for i,(row,w) in enumerate(zip(selection['rows'],req['normal_REF_rows'])):
   ranked,ordered=helper.rank512(list(logits[i*4096:(i+1)*4096]),i*4096)
   require(row['sample_id']==w['sample_id'] and row['ranked_global_rows']==[i*4096+x for x in ranked] and row['row_indices']==[i*4096+x for x in ordered],'completed_top512_no_recompute')
  hp=req['old_local_checkpoint'];oldhead,mean,std=helper.load_old_head(torch,small(hp['path'],hp['sha256']),req['selection_head_state_SHA'],old);stats=helper.statistics_sha(mean,std)
  require(stats==req['selection_commit_fixed_statistics_SHA'],'exact_old_mean_std');oldhead=None
  ns=helper.load_original_helper(ROOT/OLD,fixed_mean=mean,fixed_std=std,reader=lambda ref:payload(ref,268435456))
  normal=[{'source_sample_id':x['sample_id'],'original_GT_index':None,'original_role':'REF','new_role':'HEAD_TRAIN_NORMAL_HARDNEGATIVE_ADAPTATION'} for x in selection['rows'] for _ in range(512)]
  chunks=[{'sample_id':'REF32_HEAD_TRAIN_NORMAL_ADAPTATION','feature':files['selected-normal.f32'],'labels':[False]*16384,'row_sources':normal}]
  for index,row in enumerate(req['TRAIN_crops']):
   positive=dict(zip(row['positive_patch_indices'],row['positive_patch_GT_indices']));ids=row['export_patch_indices']
   chunks.append({'sample_id':row['sample_id'],'feature':files[f'TRAIN-{index:02d}.f32'],'labels':[x in positive for x in ids],
    'row_sources':[{'source_sample_id':row['source_sample_id'],'original_GT_index':positive.get(x),'original_role':'TRAIN','new_role':'TRAIN'} for x in ids]})
  model,newmean,newstd,training=ns.train(torch,chunks=chunks,out=out,cohort_sha256=req['source_cohort_sha256'],targets_sha256=req['TRAIN_target_sha256'],normal_alias_sha256=files['selection.json']['sha256'],boundary=boundary)
  require(training['state_SHA_before']==req['new_head_init_state_SHA'] and helper.statistics_sha(newmean,newstd)==stats and training['optimizer_actual_parameter_steps']=={'weight':200,'bias':200},'fresh_seed_stats_actual200')
  result.update(state='complete_trained_final200_unscored',new_head_optimizer_updates=200,head_training=training,head_checkpoint=training['checkpoint'],head_state_SHA=old.fingerprint(model),fresh_initializer_state_SHA=training['state_SHA_before'],fixed_statistics_SHA=stats,
   original_fixed_statistics_checkpoint_sha256=hp['sha256'],selection_commit_SHA=files['selection.json']['sha256'],selected_normal_SHA=files['selected-normal.f32']['sha256'],selected_normal_SHA_provenance=want['selected-normal.f32']['SHA_provenance'],torch_version=torch.__version__)
 except BaseException as error:result.update(error_type=type(error).__name__,error=str(error)[:500])
 finally:
  result.update(elapsed_seconds=time.monotonic()-started,CUDA_context_initialized=False if torch is None else torch.cuda.is_initialized(),bounded_memory_progress=samples,source_post_verified=all(sha(small(k))==v['sha256'] for k,v in pins.items()))
  result['result_source_freeze_sha256']=a.source_freeze_sha256;write(out/'local-training-result-v1.json',result)
 return 0 if result['state']=='complete_trained_final200_unscored' else 1
if __name__=='__main__':raise SystemExit(main())
