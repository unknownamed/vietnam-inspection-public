"""One cooperative project owner/private Job for a reviewed D10 continuation.
This lock binds participating new ports only; existing frozen runners retain
their own claims, guards, ownership evidence and cleanup. No retry/daemon.
"""
import argparse,ctypes,hashlib,json,msvcrt,os,sys,time
from pathlib import Path
from types import ModuleType
ROOT=Path(__file__).resolve().parents[2];QA=Path(__file__).resolve().parent

def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--execute',action='store_true');p.add_argument('--child',action='store_true');p.add_argument('--freeze',required=True);p.add_argument('--freeze-sha256',required=True);a=p.parse_args()
 if not a.execute:return 0
 if os.name!='nt' or Path(sys.executable).resolve()!=ROOT/'.venv/Scripts/python.exe':raise ValueError('existing_venv_Windows_owned_entry_required')
 raw=Path(a.freeze).read_bytes()
 if hashlib.sha256(raw).hexdigest()!=a.freeze_sha256:raise ValueError('Root_freeze_SHA')
 freeze=json.loads(raw);refs={str(Path(r['path']).resolve()):r for r in freeze['source_pins']}
 for fixed in (Path(__file__),QA/'project-port-v1.py'):
  b=fixed.read_bytes();r=refs[str(fixed.resolve())]
  if hashlib.sha256(b).hexdigest()!=r['sha256']or len(b)!=r['bytes']:raise ValueError('frozen_owned_caller_before_import')
 helper=ModuleType('_reviewed_project_D10_port');helper.__file__=str(QA/'project-port-v1.py');sys.modules[helper.__name__]=helper;exec(compile(Path(helper.__file__).read_bytes(),helper.__file__,'exec'),helper.__dict__)
 helper.source_check(freeze);helper.need(freeze.get('next_reviewed_task')is not None,'actual_reviewed_D10_required')
 if a.child:return helper.run(a.freeze,a.freeze_sha256)
 helper.need(not(QA/'owned-continuation-start-v1.json').exists()and not(QA/'STOP').exists(),'one_new_session_only')
 common=helper.COMMON;common.mkdir(parents=True,exist_ok=True)
 lock=(common/'project-owner.lock').open('a+b');locked=False;job=None;started=time.monotonic();result={'state':'failed_owned_project_continuation_preserved','Root_freeze':helper.pin(a.freeze),'normal_wall_seconds':None,'automatic_retry':False,'full_independent_cycle_claimed':False}
 try:
  # OS releases this active-owner lock on exit; permanent work claims remain.
  # No stale PID is used to steal a lock or credit another process's memory.
  lock.seek(0,2)
  if lock.tell()==0:lock.write(b'0');lock.flush();os.fsync(lock.fileno())
  lock.seek(0);msvcrt.locking(lock.fileno(),msvcrt.LK_NBLCK,1);locked=True
  helper.event('cooperative_project_single_owner_acquired',parent_PID=os.getpid(),claim_root=str(common),scope='participating_new_adapters_only')
  sys.path.insert(0,str(ROOT));from mnc_harness.process_runner import _WindowsJob
  job=_WindowsJob();argv=[sys.executable,'-B','-X','utf8',str(Path(__file__).resolve()),'--execute','--child','--freeze',a.freeze,'--freeze-sha256',a.freeze_sha256]
  env=dict(os.environ,CUDA_VISIBLE_DEVICES='',PYTHONDONTWRITEBYTECODE='1',PYTHONIOENCODING='utf-8',OMP_NUM_THREADS='2',MKL_NUM_THREADS='2',OPENBLAS_NUM_THREADS='2')
  job.start(argv,env,ROOT,8192);k=job.api.kernel
  k.GetProcessAffinityMask.argtypes=[ctypes.c_void_p,ctypes.POINTER(ctypes.c_size_t),ctypes.POINTER(ctypes.c_size_t)];k.GetProcessAffinityMask.restype=ctypes.c_int;k.SetProcessAffinityMask.argtypes=[ctypes.c_void_p,ctypes.c_size_t];k.SetProcessAffinityMask.restype=ctypes.c_int
  current=ctypes.c_size_t();system=ctypes.c_size_t();helper.need(bool(k.GetProcessAffinityMask(job.process,ctypes.byref(current),ctypes.byref(system))),'CPU_affinity_observable')
  allowed=[1<<i for i in range(64)if current.value&(1<<i)];helper.need(len(allowed)>=2,'CPU2_available');mask=sum(allowed[:2]);helper.need(bool(k.SetProcessAffinityMask(job.process,mask))and bool(k.GetProcessAffinityMask(job.process,ctypes.byref(current),ctypes.byref(system)))and current.value==mask,'CPU2_exact_readback')
  job.evidence.update(CPU_affinity_mask=mask,CPU_logical_processors=2,private_job_memory_MiB=8192,cap_is_not_measured_usage=True,CUDA_VISIBLE_DEVICES='')
  result['private_job']=dict(job.evidence);helper.save('owned-continuation-start-v1.json',result);job.resume();stopped=None
  while job.poll()is None:
   if(QA/'STOP').exists():
    # The child sees this session STOP and forwards only to its ACTIVE runner.
    stopped=stopped or time.monotonic()
    if time.monotonic()-stopped>600:raise ValueError('owned_cleanup_grace_exceeded_remote_cleanup_unverified')
   time.sleep(.1)
  result['exit_code']=job.poll()
 except BaseException as error:
  if job is not None:
   try:
    with(QA/'STOP').open('x',encoding='utf8')as f:f.write('owned project parent failure; stop only active bound runner\n')
   except FileExistsError:pass
  result.update(error_type=type(error).__name__,error_code=str(error)[:180])
 finally:
  result['cleanup']=job.cleanup()if job is not None else{'cleanup_verified':True,'remaining_processes':0};result['cleanup_verified']=result['cleanup']=={'cleanup_verified':True,'remaining_processes':0}
  try:helper.source_check(freeze);result['source_post_verified']=True
  except Exception as error:result.update(source_post_verified=False,source_error_type=type(error).__name__)
  if(QA/'continuation-result-v1.json').exists():result['continuation_result']=helper.pin(QA/'continuation-result-v1.json');result['state']=helper.checked(result['continuation_result'])['state']
  result['elapsed_seconds']=time.monotonic()-started
  # Failed lock acquisition has no process/remote side effects; still preserve it.
  helper.save('owned-continuation-completion-v1.json'if locked else'owner-lock-failure-%d.json'%time.monotonic_ns(),result)
  if locked:lock.seek(0);msvcrt.locking(lock.fileno(),msvcrt.LK_UNLCK,1)
  lock.close()
 print(json.dumps({'state':result['state'],'cleanup_verified':result['cleanup_verified'],'completion':helper.pin(QA/'owned-continuation-completion-v1.json')if locked else None}))
 return 0 if result.get('exit_code')==0 and result['cleanup_verified']and result['source_post_verified']else 1
if __name__=='__main__':raise SystemExit(main())
