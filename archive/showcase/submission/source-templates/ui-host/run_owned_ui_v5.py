# ARCHIVAL TEMPLATE: host values redacted in package copy; not an executable installation. Original pinned source remains unchanged.
"""Own only the local UI work-copy CPU process; never a model or existing API."""
from pathlib import Path
from types import ModuleType
import ctypes, datetime, hashlib, json, os, subprocess, sys, time

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
OUT=ROOT/'qa-output/local-operator-redesign-v1'
OUT.mkdir(parents=True,exist_ok=True)
PY=Path('<HOST_PRIVATE_PATH>')
FIXED=(('mnc_harness/process_runner.py','320e9d40174fde5062920100ad7a49206dc35ad654323da05d08a379f8d55fe6'),
       ('profiles/reviewed-product-session-v7/ownership_v1.py','e2acbd825d7b3db60903f8d8c71b9272755365bda07f74b3a8a01ddf9d0ae8e7'))

def pin(p):
    p=Path(p);b=p.read_bytes();return {'path':str(p.resolve()),'sha256':hashlib.sha256(b).hexdigest(),'bytes':len(b)}

def save(name,value):
    with (OUT/name).open('x',encoding='utf-8') as f:json.dump(value,f,ensure_ascii=False,indent=2)

def main():
    assert os.name=='nt' and sys.flags.isolated
    modules=[]
    refs=[pin(HERE/'serve_ui_v5.py'),pin(__file__)]
    for name,digest in FIXED:
        ref=pin(ROOT/name);assert ref['sha256']==digest;refs.append(ref)
        m=ModuleType('_owned_UI_'+Path(name).stem);m.__file__=ref['path']
        exec(compile(Path(ref['path']).read_bytes(),ref['path'],'exec'),m.__dict__);modules.append(m)
    assert pin(PY)['sha256']=='abc1aa0b5a63f745804e88789b2dfe6857582ec19ed36b3b5f9dc6b340212344'
    runner,owner=modules;job=runner._WindowsJob()
    env={k:v for k,v in os.environ.items() if k.upper() in {'SYSTEMROOT','WINDIR','USERPROFILE','APPDATA','LOCALAPPDATA'}}
    env.update(PATH='',CUDA_VISIBLE_DEVICES='',PYTHONUTF8='1',PYTHONDONTWRITEBYTECODE='1',OMP_NUM_THREADS='2',MKL_NUM_THREADS='2',TEMP=str(OUT),TMP=str(OUT))
    command=[str(PY),'-I','-B','-S','-X','utf8',str(HERE/'serve_ui_v5.py')]
    result={'state':'FAILED_UI_ONLY','model_API_signals':0,'automatic_model_loads':0,'sources':refs}
    try:
        job.start(command,env,ROOT,2048);owner.bind_owned_CPU_two_processors(job)
        mask=ctypes.c_size_t();system=ctypes.c_size_t();k=job.api.kernel
        assert k.GetProcessAffinityMask(job.process,ctypes.byref(mask),ctypes.byref(system))
        assert system.value&48==48 and k.SetProcessAffinityMask(job.process,48)
        job.evidence['CPU_affinity_mask']=48
        job.evidence['private_job_memory_MiB']=2048
        save('owned-start-v5.json',{'state':'local_UI_private_CPU_Job_assigned','private_job':dict(job.evidence),'command':command,'sources':refs,
            'original_backends_unchanged':[8908,8901,8801,8909],'frontends':[8912,8913,8914],
            'UTC':datetime.datetime.now(datetime.timezone.utc).isoformat()})
        job.resume()
        while job.poll() is None:time.sleep(1)
        result.update(state='UI_PROCESS_EXITED_ORIGINAL_BACKENDS_UNTOUCHED',exit_code=job.poll())
    finally:
        result['cleanup']=job.cleanup();result['source_post_verified']=all(pin(r['path'])==r for r in refs)
        save('completion-v5.json',result)

if __name__=='__main__':main()
