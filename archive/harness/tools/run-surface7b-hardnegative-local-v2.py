"""Task-specific owned Windows Job launcher; no SSH or arbitrary wall cutoff."""
from pathlib import Path
import argparse,ctypes,hashlib,json,os,sys,time
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
TRAINER=ROOT/'tools/train-surface7b-hardnegative-local-v2.py'
REQUEST=ROOT/'qa-output/surface7b-hardnegative-local-head-v1/training-request-v2.json'
REQUEST_SHA='b3dc1dda2ddb4771915c30bef7507fb43ab69569b80be2b31878f3b0282c02c8'
def require(v,c):
 if v is not True:raise ValueError('surface_local_parent_'+c)
def sha(b):return hashlib.sha256(b).hexdigest()
def pin(p):
 b=Path(p).read_bytes();return {'path':str(Path(p).resolve()),'sha256':sha(b),'bytes':len(b)}
def write(p,d):
 b=(json.dumps(d,ensure_ascii=False,sort_keys=True,indent=2,allow_nan=False)+'\n').encode()
 with p.open('xb') as f:f.write(b);f.flush();os.fsync(f.fileno())
 return pin(p)
def RAM():
 class M(ctypes.Structure):_fields_=[('length',ctypes.c_ulong),('load',ctypes.c_ulong)]+[(n,ctypes.c_ulonglong) for n in ('total','available','totalpage','availpage','virtual','availvirtual','extended')]
 m=M();m.length=ctypes.sizeof(m);require(bool(ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m))),'RAM_read');return {'available_bytes':m.available,'total_bytes':m.total,'load_percent':m.load}
def affinity(child):
 k=child.api.kernel;k.GetProcessAffinityMask.argtypes=[ctypes.c_void_p,ctypes.POINTER(ctypes.c_size_t),ctypes.POINTER(ctypes.c_size_t)];k.GetProcessAffinityMask.restype=ctypes.c_int
 k.SetProcessAffinityMask.argtypes=[ctypes.c_void_p,ctypes.c_size_t];k.SetProcessAffinityMask.restype=ctypes.c_int
 current=ctypes.c_size_t();system=ctypes.c_size_t();require(bool(k.GetProcessAffinityMask(child.process,ctypes.byref(current),ctypes.byref(system))),'own_affinity_read')
 bits=[1<<i for i in range(ctypes.sizeof(ctypes.c_size_t)*8) if current.value&(1<<i)];require(len(bits)>=4,'four_allowed_cores');mask=sum(bits[:4])
 require(bool(k.SetProcessAffinityMask(child.process,mask)),'own_affinity_set');require(bool(k.GetProcessAffinityMask(child.process,ctypes.byref(current),ctypes.byref(system))) and current.value==mask,'own_affinity_readback')
 child.evidence.update(CPU_affinity_mask=mask,CPU_logical_processors=4,CPU_threads_maximum=4,private_job_memory_MiB=12288)
def main():
 p=argparse.ArgumentParser();p.add_argument('--received',required=True);p.add_argument('--received-sha256',required=True);p.add_argument('--source-freeze',required=True);p.add_argument('--source-freeze-sha256',required=True);p.add_argument('--output',required=True);p.add_argument('--execute',action='store_true');a=p.parse_args()
 require(os.name=='nt' and a.execute,'Root_execute_Windows_only');fr=pin(a.source_freeze);require(fr['sha256']==a.source_freeze_sha256,'freeze_SHA');freeze=json.loads(Path(a.source_freeze).read_bytes());require(freeze['review_state']=='Root_reviewed_frozen','Root_reviewed_freeze')
 pins={str((ROOT/x['path']).resolve()):x for x in freeze['source_pins']};require(len(pins)==len(freeze['source_pins']),'unique_source_freeze')
 for name in (str(Path(__file__).resolve()),str(TRAINER),str(REQUEST),str(ROOT/'mnc_harness/process_runner.py')):require(name in pins,'required_frozen_launcher_sources')
 for name,v in pins.items():require(pin(name)['sha256']==v['sha256'] and pin(name)['bytes']==v['bytes'],'source_current_pin')
 require(pin(REQUEST)['sha256']==REQUEST_SHA and pin(a.received)['sha256']==a.received_sha256,'request_download_SHA')
 site=ROOT/'runtime/environments/dfine-cuda-cp312-v1/Lib/site-packages';runtime=json.loads((site.parents[1]/'installed-runtime-manifest.json').read_bytes());python=Path(runtime['base_python_root'])/'python.exe'
 require(str(python.resolve()) in pins,'frozen_existing_base_python');resources=RAM();require(resources['available_bytes']>=16*1024**3,'local_RAM_admission_16GiB')
 out=Path(a.output).resolve();require(not out.exists() and out.is_relative_to(ROOT/'runtime/surface7b-hardnegative-local-head-v1'),'fresh_owned_session_output');out.mkdir(parents=True)
 from mnc_harness.process_runner import _WindowsJob
 child=None;started=time.monotonic();record={'schema_version':1,'purpose':'surface7B_hardnegative_local_owned_fresh200_v1','state':'failed_preserved_not_performance_zero','source_freeze':fr,'received_inputs':pin(a.received),'resources_before':resources,'cleanup_verified':False,'normal_wall_cutoff_seconds':None,'new_7B_loads':0,'new_backbone_forwards':0,'new_head_optimizer_updates':None}
 try:
  env={k:v for k,v in os.environ.items() if k.upper() in ('SYSTEMROOT','WINDIR','PATH','PATHEXT','COMSPEC')};env.update(CUDA_VISIBLE_DEVICES='',PYTHONDONTWRITEBYTECODE='1',PYTHONUTF8='1',PYTHONNOUSERSITE='1',HF_HUB_OFFLINE='1',TRANSFORMERS_OFFLINE='1',OMP_NUM_THREADS='4',MKL_NUM_THREADS='4',OPENBLAS_NUM_THREADS='4')
  child=_WindowsJob();child.start([str(python),'-I','-B','-S',str(TRAINER),'--received',str(Path(a.received).resolve()),'--received-sha256',a.received_sha256,'--source-freeze',str(Path(a.source_freeze).resolve()),'--source-freeze-sha256',a.source_freeze_sha256,'--torch-site',str(site),'--output',str(out/'head200')],env,ROOT,12288);affinity(child)
  record['owned_child']=dict(child.evidence);write(out/'run-start-v1.json',record);child.resume()
  while child.poll() is None:
   require(not (out/'STOP').exists() and not (REQUEST.parent/'STOP').exists(),'owned_STOP');require(RAM()['available_bytes']>=2*1024**3,'local_RAM_floor2GiB');time.sleep(.25)
  record['exit_code']=child.poll();require(record['exit_code']==0,'local_head_failed_original_outputs_retained');resultpin=pin(out/'head200/local-training-result-v1.json');result=json.loads(Path(resultpin['path']).read_bytes())
  require(result['state']=='complete_trained_final200_unscored' and result['new_head_optimizer_updates']==200 and result['CUDA_context_initialized'] is False and result['source_post_verified'] is True,'actual_local_fresh200_qualified')
  record.update(state='complete_trained_final200_unscored',new_head_optimizer_updates=200,closed_training_result=resultpin,head_checkpoint=result['head_checkpoint'],head_state_SHA=result['head_state_SHA'],fixed_statistics_SHA=result['fixed_statistics_SHA'])
 except BaseException as error:record.update(error_type=type(error).__name__,error=str(error)[:500])
 finally:
  if child is not None:
   try:record['cleanup']=child.cleanup();record['cleanup_verified']=record['cleanup']['cleanup_verified']
   except BaseException as error:record.update(cleanup_error_type=type(error).__name__,cleanup_verified=False)
  record.update(resources_after=RAM(),source_post_verified=all(pin(name)['sha256']==v['sha256'] for name,v in pins.items()),elapsed_seconds=time.monotonic()-started)
  write(out/'completion-v1.json',record)
 return 0 if record['state']=='complete_trained_final200_unscored' and record['cleanup_verified'] else 1
if __name__=='__main__':raise SystemExit(main())
