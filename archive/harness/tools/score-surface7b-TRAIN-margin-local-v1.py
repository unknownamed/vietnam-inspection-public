"""Finite CPU inference of original uniform final200 on its original selected rows."""
from pathlib import Path
from types import ModuleType
import argparse,ctypes,hashlib,io,json,os,stat,sys,time
ROOT=Path(__file__).resolve().parents[1]
QA=ROOT/'qa-output/surface7b-TRAIN-margin-summary-v1'
OLD=ROOT/'mnc_harness/surface7b_patch_head_cpu_v1.py';FIXED=ROOT/'mnc_harness/surface7b_hardnegative_cpu_v1.py'
def require(v,c):
 if v is not True:raise ValueError('TRAIN_margin_'+c)
def identity(s):return [s.st_dev,s.st_ino,s.st_mode,s.st_nlink,s.st_size,s.st_mtime_ns,getattr(s,'st_file_attributes',0)]
def read(p,sha=None):
 p=Path(p);b=p.read_bytes();require(len(b)<16*1024**2 and (sha is None or hashlib.sha256(b).hexdigest()==sha),'small_static_SHA');return b
def module(p,sha):
 m=ModuleType('_margin_'+p.stem);m.__file__=str(p);exec(compile(read(p,sha),str(p),'exec'),m.__dict__);return m
def save(p,d):
 with p.open('x',encoding='utf-8') as f:json.dump(d,f,ensure_ascii=False,indent=2,allow_nan=False);f.write('\n');f.flush();os.fsync(f.fileno())
def available():
 class M(ctypes.Structure):_fields_=[('length',ctypes.c_ulong),('load',ctypes.c_ulong)]+[(n,ctypes.c_ulonglong) for n in ('total','available','totalpage','availpage','virtual','availvirtual','extended')]
 m=M();m.length=ctypes.sizeof(m);require(bool(ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m))),'RAM_read');return m.available
def summary(values,cut):
 s=sorted(values);n=len(s)
 def quantile(q):
  x=(n-1)*q;i=int(x);return s[i]+(s[min(i+1,n-1)]-s[i])*(x-i)
 return {'count':n,'min':s[0],'max':s[-1],'quantile_linear_order_statistic':{str(q):quantile(q) for q in (0,.01,.05,.25,.5,.75,.95,.99,1)},'strictly_above_original_CAL_cut':sum(v>cut for v in s),'at_or_above_original_CAL_cut':sum(v>=cut for v in s)}
def main():
 a=argparse.ArgumentParser();a.add_argument('--freeze-sha256',required=True);args=a.parse_args()
 require(os.name=='nt' and os.environ.get('CUDA_VISIBLE_DEVICES')=='','Windows_CPU_hidden')
 fr=QA/'Root-source-freeze-v1.json';f=json.loads(read(fr,args.freeze_sha256));require(f['review_state']=='Root_reviewed_frozen','Root_review')
 pins={str((ROOT/p['path']).resolve()):p for p in f['source_pins']}
 def check():
  for p,q in pins.items():require(len(read(p,q['sha256']))==q['bytes'],'source_size')
 check();ip=QA/'inputs-v1.json';require(str(ip.resolve()) in pins,'manifest_frozen');inp=json.loads(read(ip,pins[str(ip.resolve())]['sha256']))
 require(inp['purpose']=='original_uniform_final200_complete_TRAIN_REF_logit_summary_only' and inp['negative_rows']==30464 and inp['positive_rows']==2795 and len(inp['rows'])==56 and inp['raw_source_bytes_one_pass']==544915456,'finite_original_scope')
 require(inp['head']['sha256']=='ea4007053bf1599eac7ece7c68026056bf57a177d22cb98c343a81a16899500f' and inp['fixed_statistics_SHA']=='9263ae8c83a5e90201d7b9ca79e6a26f965d9d344bb8b065677f09c307ead7b3','original_head_stats')
 out=ROOT/'runtime/surface7b-TRAIN-margin-summary-v1';require(not out.exists(),'fresh_output');out.mkdir()
 started=time.monotonic();cpu=time.process_time();torch=None;result={'state':'failed_preserved','schema_version':1,'purpose':inp['purpose'],'model_inference':True,'training':False,'optimizer_steps':0,'new_7B_loads':0,'backbone_forwards':0,'CAL_DEV_feature_payload_bytes':0,'feature_application_read_bytes':0,'feature_files_completed':0,'rows_scored':0,'normal_wall_limit':None,'source_freeze_sha256':args.freeze_sha256,'inputs_sha256':pins[str(ip.resolve())]['sha256']}
 def boundary():
  require(not (QA/'STOP').exists() and not (out/'STOP').exists(),'STOP');require(available()>=2*1024**3,'RAM_floor2GiB')
  if torch is not None:require(torch.cuda.is_initialized() is False,'no_CUDA_context')
 try:
  boundary();site=ROOT/'runtime/environments/dfine-cuda-cp312-v1/Lib/site-packages';sys.path.insert(0,str(site));dll=os.add_dll_directory(str(site/'torch/lib'));import torch as t;torch=t
  require(Path(torch.__file__).resolve()==site/'torch/__init__.py' and not torch.cuda.is_initialized(),'torch_origin_CPU');torch.set_num_threads(2);torch.use_deterministic_algorithms(True)
  old=module(OLD,pins[str(OLD.resolve())]['sha256']);fixed=module(FIXED,pins[str(FIXED.resolve())]['sha256'])
  model,mean,std=fixed.load_old_head(torch,read(inp['head']['path'],inp['head']['sha256']),inp['head_state_SHA'],old)
  require(fixed.statistics_sha(mean,std)==inp['fixed_statistics_SHA'],'fixed_stats');before=old.fingerprint(model)
  allvalues={False:[],True:[]};byphoto={};ordered=[];proofs=[]
  for file_index,r in enumerate(inp['rows']):
   boundary();ref=r['feature'];p=Path(ref['path']);s=p.lstat();require(identity(s)==r['local_identity'] and stat.S_ISREG(s.st_mode) and not p.is_symlink() and s.st_nlink==1 and not getattr(s,'st_file_attributes',0)&0x400,'input_identity')
   labels=r['labels'];sources=r['source_sample_ids'];require(len(labels)==len(sources)==len(r['original_GT_indices']) and len(labels)*16384==ref['bytes'],'row_geometry')
   h=hashlib.sha256();count=0;offset=0;filevalues=[]
   with p.open('rb') as handle:
    require(identity(os.fstat(handle.fileno()))==r['local_identity'],'FD_before')
    while True:
     blob=handle.read(1024*16384)
     if not blob:break
     boundary();h.update(blob);count+=len(blob);result['feature_application_read_bytes']+=len(blob);require(len(blob)%16384==0 and count<=ref['bytes'],'bounded_chunk')
     values=torch.frombuffer(bytearray(blob),dtype=torch.float32).reshape(-1,4096);require(bool(torch.isfinite(values).all()) and bool((torch.abs(torch.linalg.vector_norm(values,dim=1)-1)<=1e-4).all()),'finite_unit_features')
     with torch.inference_mode():logits=model((values-mean)/std).flatten()
     require(bool(torch.isfinite(logits).all()),'finite_logits');scores=logits.tolist();filevalues.extend(scores)
     for j,score in enumerate(scores,offset):
      label=labels[j];require(type(label)is bool and r['original_role'] in ('REF','TRAIN') and (r['original_role']!='REF' or label is False),'role_label')
      allvalues[label].append(score);key=(r['original_role'],sources[j],label);byphoto.setdefault(key,[]).append(score)
     offset+=len(scores);result['rows_scored']+=len(scores)
    require(count==ref['bytes'] and h.hexdigest()==ref['sha256'] and identity(os.fstat(handle.fileno()))==identity(p.lstat())==r['local_identity'],'necessary_read_SHA_FD_after')
   proofs.append({'file_index':file_index,'sha256':h.hexdigest(),'application_bytes_read':count,'FD_identity_before_after_verified':True});ordered.append({'file_index':file_index,'logits_original_row_order':filevalues});result['feature_files_completed']+=1
  require(result['rows_scored']==33259 and len(allvalues[False])==30464 and len(allvalues[True])==2795 and result['feature_application_read_bytes']==544915456,'complete_finite_coverage')
  require(old.fingerprint(model)==before==inp['head_state_SHA'] and fixed.statistics_sha(mean,std)==inp['fixed_statistics_SHA'],'unchanged_model_stats')
  cut=inp['fixed_CAL_cut'];result.update(state='complete_original_fixed_head_TRAIN_REF_inference',head_state_SHA_before=before,head_state_SHA_after=old.fingerprint(model),fixed_statistics_SHA=inp['fixed_statistics_SHA'],negative=summary(allvalues[False],cut),positive=summary(allvalues[True],cut),by_original_photo_and_label=[dict(original_role=k[0],source_sample_id=k[1],positive=k[2],**summary(v,cut)) for k,v in sorted(byphoto.items())],original_CAL_normal_maxima=inp['original_CAL_normal_maxima'],fixed_CAL_cut=cut,feature_read_proofs=proofs,physical_storage_IO_bytes=None,physical_IO_note='Application read bytes measured. OS/device physical I/O not instrumented; no claim of physical bytes.',CUDA_context_initialized=torch.cuda.is_initialized())
  save(out/'ordered-logits-v1.json',ordered)
 except BaseException as e:result.update(error_type=type(e).__name__,error=str(e)[:500])
 finally:
  result.update(wall_seconds=time.monotonic()-started,CPU_process_seconds=time.process_time()-cpu)
  try:check();result['source_post_verified']=True
  except Exception as e:result.update(source_post_verified=False,source_post_error_type=type(e).__name__)
  save(out/'result-v1.json',result)
 return 0 if result['state']=='complete_original_fixed_head_TRAIN_REF_inference' and result['source_post_verified'] else 1
if __name__=='__main__':raise SystemExit(main())
