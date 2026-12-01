"""Root-opt-in exact CPU2/private4GiB Job for finite TRAIN56 metadata audit only."""
from pathlib import Path
from types import ModuleType
import argparse,ctypes,datetime,hashlib,json,os,sys,time
ROOT=Path(__file__).resolve().parents[1];QA=ROOT/'qa-output/surface7b-TRAIN56-metadata-audit-v1';FREEZE=QA/'Root-source-freeze-v1.json';OUTPUT=QA/'audit-result-v1.json'
def require(v,c):
 if v is not True:raise ValueError('owned_TRAIN56_audit_'+c)
def pin(p):
 b=p.read_bytes();return {'path':str(p.resolve()),'sha256':hashlib.sha256(b).hexdigest(),'bytes':len(b)}
def save(name,d):
 with (QA/name).open('x',encoding='utf8') as f:json.dump(d,f,indent=2);f.write('\n');f.flush();os.fsync(f.fileno())
def available():
 class M(ctypes.Structure):_fields_=[('length',ctypes.c_ulong),('load',ctypes.c_ulong)]+[(n,ctypes.c_ulonglong) for n in ('total','available','totalpage','availpage','virtual','availvirtual','extended')]
 m=M();m.length=ctypes.sizeof(m);require(bool(ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m))),'RAM_metadata');return m.available
def main():
 p=argparse.ArgumentParser();p.add_argument('--execute',action='store_true');p.add_argument('--freeze-sha256');a=p.parse_args()
 if not a.execute:return 0
 require(os.name=='nt' and type(a.freeze_sha256)is str and len(a.freeze_sha256)==64,'Root_explicit_Windows_execution');fpin=pin(FREEZE);require(fpin['sha256']==a.freeze_sha256,'exact_Root_freeze');freeze=json.loads(FREEZE.read_text(encoding='utf8'));require(freeze['review_state']=='Root_reviewed_frozen','Root_review')
 def check():
  for ref in freeze['source_pins']:
   raw=(ROOT/ref['path']).read_bytes();require(len(raw)==ref['bytes'] and hashlib.sha256(raw).hexdigest()==ref['sha256'],'immutable_source_or_metadata')
 check();require(not OUTPUT.exists() and not (QA/'once-audit-claim-v1.json').exists() and not (QA/'STOP').exists(),'one_new_audit_no_repeat');ram=available();require(ram>=6*1024**3,'private4GiB_plus2GiB_reserve')
 save('once-audit-claim-v1.json',{'source_freeze':fpin,'created_UTC':datetime.datetime.now(datetime.timezone.utc).isoformat(),'only_metadata_audit':True,'new_model_or_optimizer_or_GPU_or_SSH_operations':0,'natural_wall_limit':None})
 sys.path.insert(0,str(ROOT));from mnc_harness.process_runner import _WindowsJob
 job=_WindowsJob();started=time.monotonic();record={'schema_version':1,'purpose':'owned_original_TRAIN56_metadata_audit_only','source_freeze':fpin,'created_UTC':datetime.datetime.now(datetime.timezone.utc).isoformat(),'state':'failed_owned_metadata_audit_preserved','RAM_available_before_bytes':ram,'new_model_forwards':0,'new_optimizer_updates':0,'feature_payload_reads':0,'checkpoint_deserialization':0,'GPU_or_SSH_operations':0,'normal_wall_limit':None}
 try:
  helperpath=ROOT/'qa-output/wait-surface-patch-head-tail380-and-score-once-v2.py';helper=ModuleType('_audit_existing_CPU_affinity');helper.__file__=str(helperpath);exec(compile(helperpath.read_bytes(),str(helperpath),'exec'),helper.__dict__)
  env=dict(os.environ,CUDA_VISIBLE_DEVICES='',PYTHONDONTWRITEBYTECODE='1',PYTHONIOENCODING='utf-8',OMP_NUM_THREADS='2',MKL_NUM_THREADS='2',OPENBLAS_NUM_THREADS='2');cmd=[sys.executable,'-B',str(ROOT/'tools/audit-surface7b-TRAIN56-selected-patch-metadata-v1.py'),'--freeze-sha256',a.freeze_sha256]
  job.start(cmd,env,ROOT,4096);helper.bind_owned_CPU_two_processors(job);job.evidence.update(private_job_memory_MiB=4096,CUDA_VISIBLE_DEVICES='');record['private_job']=dict(job.evidence);save('owned-audit-start-v1.json',record);job.resume()
  while job.poll() is None:
   require(not (QA/'STOP').exists(),'STOP_ours_only');time.sleep(.1)
  record['exit_code']=job.poll()
 except BaseException as error:record.update(error_type=type(error).__name__,error=str(error)[:600])
 finally:
  record['cleanup']=job.cleanup();record['cleanup_verified']=record['cleanup']=={'cleanup_verified':True,'remaining_processes':0}
  try:check();record['source_post_verified']=True
  except Exception as error:record.update(source_post_verified=False,source_error_type=type(error).__name__)
  if OUTPUT.exists():
   r=json.loads(OUTPUT.read_text(encoding='utf8'));record.update(state=r['state'],closed_result=pin(OUTPUT),child_wall_seconds=r['wall_seconds'],child_CPU_process_seconds=r['CPU_process_seconds'],child_error=r.get('error'),metadata_application_bytes_read=r['metadata_and_static_source_application_bytes_read'])
  record.update(elapsed_seconds=time.monotonic()-started,ended_UTC=datetime.datetime.now(datetime.timezone.utc).isoformat());save('owned-audit-completion-v1.json',record)
 require(record.get('exit_code')==0 and record['cleanup_verified'] and record['source_post_verified'] and record['state']=='complete_original_TRAIN56_selected_patch_metadata_audit','actual_owned_audit_complete');print(json.dumps({'state':record['state'],'completion':pin(QA/'owned-audit-completion-v1.json'),'result':record['closed_result'],'cleanup_verified':True,'elapsed_seconds':record['elapsed_seconds']}));return 0
if __name__=='__main__':raise SystemExit(main())
