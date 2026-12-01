"""Root-opt-in CPU2/private4GiB audit wait and exactly one read-only planner."""
from pathlib import Path
import argparse
import json
import os
import sys
import time
from types import ModuleType
ROOT=Path(__file__).resolve().parents[1]


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--execute',action='store_true');p.add_argument('--child',action='store_true')
    p.add_argument('--binding');p.add_argument('--binding-sha256');a=p.parse_args()
    if not a.execute:return 0
    if os.name!='nt' or not all((a.binding,a.binding_sha256)):raise ValueError('explicit_owned_Windows_planning_binding')
    sys.path.insert(0,str(ROOT))
    from mnc_harness.surface7b_train56_planning_once_v1 import HERE,checked,pin,save,require,now,source_check,run
    bp=pin(a.binding);require(bp['sha256']==a.binding_sha256,'binding_SHA');binding=checked(bp);source_check(binding)
    if a.child:return run(bp['path'],bp['sha256'])
    require(not (HERE/'owned-planning-start-v1.json').exists() and not (HERE/'STOP').exists(),'one_owned_planning_path')
    from mnc_harness.process_runner import _WindowsJob
    job=_WindowsJob();started=time.monotonic();result={'state':'failed_owned_planning_preserved','binding':bp,'started_UTC':now(),
        'CPU_threads_max':2,'private_memory_MiB':4096,'planner_timeout_seconds':300,'audit_wait_wall_limit':None}
    try:
        env=dict(os.environ,CUDA_VISIBLE_DEVICES='',PYTHONDONTWRITEBYTECODE='1',OMP_NUM_THREADS='2',MKL_NUM_THREADS='2',OPENBLAS_NUM_THREADS='2')
        argv=[sys.executable,'-B',str(Path(__file__).resolve()),'--execute','--child','--binding',bp['path'],'--binding-sha256',bp['sha256']]
        job.start(argv,env,ROOT,4096)
        path=ROOT/'qa-output/wait-surface-patch-head-tail380-and-score-once-v2.py';helper=ModuleType('_planner_existing_affinity');helper.__file__=str(path)
        exec(compile(path.read_bytes(),str(path),'exec'),helper.__dict__);helper.bind_owned_CPU_two_processors(job)
        job.evidence['private_job_memory_MiB']=4096
        result['private_job']=dict(job.evidence);save(HERE/'owned-planning-start-v1.json',result);job.resume();stop_started=None
        while job.poll() is None:
            if (HERE/'STOP').exists():
                if stop_started is None:stop_started=time.monotonic()
                require(time.monotonic()-stop_started<10,'STOP_grace_expired_terminate_only_owned_Job')
            time.sleep(.1)
        result['exit_code']=job.poll()
    except BaseException as error:result.update(error_type=type(error).__name__,error_code=str(error)[:160])
    finally:
        result['cleanup']=job.cleanup();result['cleanup_verified']=result['cleanup']=={'cleanup_verified':True,'remaining_processes':0}
        try:source_check(binding);result['source_post_verified']=True
        except Exception:result['source_post_verified']=False
        path=HERE/'planning-transition-result-v1.json'
        if path.exists():result['transition_result']=pin(path);result['state']=checked(result['transition_result'])['state']
        result.update(ended_UTC=now(),elapsed_seconds=time.monotonic()-started);save(HERE/'owned-planning-completion-v1.json',result)
    print(json.dumps({'state':result['state'],'cleanup_verified':result['cleanup_verified'],'completion':pin(HERE/'owned-planning-completion-v1.json')}))
    return 0 if result.get('exit_code')==0 and result['cleanup_verified'] and result['source_post_verified'] else 1


if __name__=='__main__':raise SystemExit(main())
