"""Root-opt-in finite bridge; default inert, watches but never restarts ML."""
from pathlib import Path
import argparse
import hashlib
import json
import os
import sys
import time
from types import ModuleType

ROOT=Path(__file__).resolve().parents[1]
HERE=ROOT/'qa-output/surface7b-continued400-transition-v1'


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--execute',action='store_true');parser.add_argument('--child',action='store_true')
    parser.add_argument('--binding');parser.add_argument('--binding-sha256');a=parser.parse_args()
    if not a.execute:return 0
    if os.name!='nt' or not a.binding or not a.binding_sha256:raise ValueError('explicit_Windows_Root_binding_required')
    sys.path.insert(0,str(ROOT))
    from mnc_harness.surface7b_continued400_transition_v1 import checked,pin,require,save,source_check,now,run
    ref=pin(a.binding);require(ref['sha256']==a.binding_sha256,'binding_SHA');binding=checked(ref);source_check(binding)
    if a.child:return run(a.binding,a.binding_sha256)
    require(not (HERE/'owned-transition-start-v1.json').exists() and not (HERE/'STOP').exists(),'one_owned_transition_only')
    from mnc_harness.process_runner import _WindowsJob
    job=_WindowsJob();started=time.monotonic();result={'binding':ref,'started_UTC':now(),'state':'failed_owned_transition','normal_wall_limit':None}
    try:
        env=dict(os.environ,CUDA_VISIBLE_DEVICES='',PYTHONDONTWRITEBYTECODE='1',OMP_NUM_THREADS='2',MKL_NUM_THREADS='2',OPENBLAS_NUM_THREADS='2')
        argv=[sys.executable,'-B',str(Path(__file__).resolve()),'--execute','--child','--binding',ref['path'],'--binding-sha256',ref['sha256']]
        job.start(argv,env,ROOT,12288)
        helper_path=ROOT/'qa-output/wait-surface-patch-head-tail380-and-score-once-v2.py'
        helper=ModuleType('_transition_existing_affinity');helper.__file__=str(helper_path)
        exec(compile(helper_path.read_bytes(),str(helper_path),'exec'),helper.__dict__)
        helper.bind_owned_CPU_two_processors(job)
        result['private_job']=dict(job.evidence);save(HERE/'owned-transition-start-v1.json',result);job.resume()
        while job.poll() is None:
            require(not (HERE/'STOP').exists(),'STOP_own_Job_only');time.sleep(.1)
        result['exit_code']=job.poll()
    except BaseException as error:result.update(error_type=type(error).__name__,error=str(error)[:300])
    finally:
        result['cleanup']=job.cleanup();result['cleanup_verified']=result['cleanup']=={'cleanup_verified':True,'remaining_processes':0}
        try:source_check(binding);result['source_post_verified']=True
        except Exception:result['source_post_verified']=False
        if (HERE/'transition-result-v1.json').exists():
            result['transition_result']=pin(HERE/'transition-result-v1.json');result['state']=checked(result['transition_result'])['state']
        result.update(ended_UTC=now(),elapsed_seconds=time.monotonic()-started)
        save(HERE/'owned-transition-completion-v1.json',result)
    print(json.dumps({'state':result['state'],'cleanup_verified':result['cleanup_verified'],'completion':pin(HERE/'owned-transition-completion-v1.json')}))
    return 0 if result.get('exit_code')==0 and result['cleanup_verified'] and result['source_post_verified'] else 1


if __name__=='__main__':raise SystemExit(main())
