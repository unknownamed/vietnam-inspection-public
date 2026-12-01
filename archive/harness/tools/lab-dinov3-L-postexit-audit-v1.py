"""Owned CPU-only postexit byte audit of the fixed, already ended L pilot.

No third-party package, pickle, model, CUDA context or previous worker is run.
The existing3aa guardian provides continuous CPU/RAM/host/lease protection.
"""
from __future__ import annotations
import argparse,hashlib,json,os,stat,sys,time
from pathlib import Path
from types import ModuleType

UID=1015;ROOT=Path('/tmp/mnc-harness-1015');RATE=16*1024**2
PURPOSE='DINO_L_postexit_runtime_head_assets_source_full_CPU_verified_v1'

def require(ok,code):
    if ok is not True:raise ValueError('DINO_L_postexit_'+code)
def canonical(v):return json.dumps(v,sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False).encode()
def key(s):return [s.st_dev,s.st_ino,s.st_uid,s.st_mode,s.st_nlink,s.st_size,s.st_mtime_ns,s.st_ctime_ns]
def private(path):
    p=Path(path)
    require(p.is_absolute() and p.is_relative_to(ROOT),'private_path_escape')
    for node in (p,*p.parents):
        s=node.lstat();require(not stat.S_ISLNK(s.st_mode),'private_path_alias')
        if node==ROOT:break
    s=p.lstat();require(stat.S_ISREG(s.st_mode) and s.st_uid==UID and s.st_nlink==1
        and stat.S_IMODE(s.st_mode) in (0o600,0o700),'private_file_required');return s
def small(path,pin,limit=4*1024**2):
    p=Path(path);before=private(p);require(0<before.st_size<=limit,'bounded_control_required')
    with os.fdopen(os.open(p,os.O_RDONLY|os.O_NOFOLLOW),'rb') as f:
        raw=f.read(limit+1);require(key(os.fstat(f.fileno()))==key(before)==key(p.lstat()),'control_FD_changed')
    require(len(raw)==before.st_size and hashlib.sha256(raw).hexdigest()==pin,'control_SHA_changed');return raw
def load(path,pin,name):
    raw=small(path,pin,512*1024);m=ModuleType(name);m.__file__=str(path);sys.modules[name]=m;exec(compile(raw,str(path),'exec'),m.__dict__);return m
def hash_file(path,expected,monitor):
    p=Path(path);before=private(p);require(before.st_size==expected['bytes'] and key(before)==expected['stat_key'],'fixed_saved_head_identity_changed')
    h=hashlib.sha256();done=0;started=time.monotonic()
    with os.fdopen(os.open(p,os.O_RDONLY|os.O_NOFOLLOW),'rb') as f:
        for block in iter(lambda:f.read(256*1024),b''):
            monitor();h.update(block);done+=len(block);require(key(os.fstat(f.fileno()))==key(before)==key(p.lstat()),'saved_head_FD_changed')
            delay=done/RATE-(time.monotonic()-started)
            if delay>0:time.sleep(delay)
    require(done==expected['bytes'] and h.hexdigest()==expected['sha256'],'saved_head_full_SHA_changed')
    return {'path':str(p),'bytes':done,'sha256':h.hexdigest(),'stat_key':key(before)}

def main(argv=None):
    a=argparse.ArgumentParser();a.add_argument('--request-sha256',required=True);args=a.parse_args(argv)
    cwd=Path.cwd();s=cwd.lstat()
    require(os.getuid()==UID and sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode
        and cwd.parent==ROOT and s.st_uid==UID and stat.S_IMODE(s.st_mode)==0o700
        and os.environ.get('CUDA_VISIBLE_DEVICES')=='-1','owned_CPU_nosite_job_required')
    require(Path('/proc/self/cgroup').read_text().strip().split(':',2)[-1].endswith('/mnc-harness-'+cwd.name+'.service')
        and len(os.sched_getaffinity(0))==4 and os.getpriority(os.PRIO_PROCESS,0)==19,'actual_owned_CPU_controls_required')
    request=json.loads(small(cwd/'request.json',args.request_sha256));require(request['purpose']==PURPOSE and request['job_id']==cwd.name,'exact_request_required')
    helper=load(cwd/'runtime-verifier.py',request['runtime_verifier_sha256'],'_DINO_L_postexit_fixed_runtime_verifier')
    loader=load(cwd/'fixed-offline-loader.py',request['loader_sha256'],'_DINO_L_postexit_fixed_asset_loader')
    require(not any(n in sys.modules for n in ('torch','torchvision','numpy','PIL','transformers','safetensors')),'package_import_forbidden')
    io=helper._runtime_idle_ioprio();started=time.monotonic();checks=[0]
    def monitor():
        checks[0]+=1;require(time.monotonic()-started<=560,'CPU_audit_deadline')
        require(not any(n in sys.modules for n in ('torch','torchvision','numpy','PIL','transformers','safetensors')),'package_import_forbidden')
    def original_absence():
        keys={tuple(v) for v in request['original_owned_identity_keys']}
        for pid,uid,start in keys:
            try:observed=helper.read_identity(pid)
            except (FileNotFoundError,ProcessLookupError):continue
            require(observed.key!=(pid,uid,start),'original_owned_PID_still_present')
        reader=helper.NvmlReader()
        try:snapshot=helper.read_resources(reader)
        finally:reader.close()
        require(snapshot.gpu_telemetry_complete is True
            and not any((p.pid,p.uid,p.start_ticks) in keys for p in snapshot.gpu_processes),'original_GPU_identity_still_present')
        return {'observed_monotonic':time.monotonic(),'original_owned_keys':sorted([list(v) for v in keys]),
            'registered_PIDs_absent':True,'GPU_telemetry_complete':True,'remaining_original_GPU_processes':0}
    absence_before=original_absence()
    with loader.retain_assets(request['asset_dir'],monitor) as lease:
        require(lease['before']==request['expected_assets'],'original_uploaded_assets_identity_changed')
        registration=helper.LinuxRuntimeRegistration(**request['runtime_registration'])
        runtime=helper.verify_linux_runtime(registration,own_uid=UID,python_sha256=request['python_sha256'],monitor=monitor)
        sources={}
        for path,pin in request['original_small_source_pins'].items():
            monitor();raw=small(path,pin,8*1024**2);sources[path]={'sha256':hashlib.sha256(raw).hexdigest(),'bytes':len(raw)}
        artifacts={}
        for path,row in request['original_artifact_pins'].items():
            monitor();raw=small(path,row['sha256'],131072);require(len(raw)==row['bytes'],'original_artifact_size_changed')
            artifacts[path]={'sha256':hashlib.sha256(raw).hexdigest(),'bytes':len(raw)}
        head=hash_file(request['expected_head']['path'],request['expected_head'],monitor)
        for name,stream in lease['streams'].items():
            require(key(os.fstat(stream.fileno()))==key(lease['stats'][name])==key((lease['root']/name).lstat()),'asset_retained_FD_changed_after_runtime_audit')
        assets=lease['before']
    monitor()
    absence_after=original_absence();require(absence_after['observed_monotonic']>absence_before['observed_monotonic'],'fresh_original_absences_required')
    result={'schema_version':1,'state':PURPOSE,'job_id':cwd.name,'request_sha256':args.request_sha256,
        'original_GPU_report_sha256':request['original_GPU_report_sha256'],'original_GPU_job_id':request['original_GPU_job_id'],
        'runtime':runtime,'head':head,'assets':assets,'assets_retained_identity_unchanged_at_end':True,
        'small_sources':sources,'original_artifacts':artifacts,'io_priority':io,'monitor_checks':checks[0],
        'original_absences':[absence_before,absence_after],
        'elapsed_wall_seconds':time.monotonic()-started,'package_code_imported':False,'model_loaded':False,'GPU_used':False,
        'weights_deserialized':False,'original_files_modified':False,'byte_hash_rate_bytes_per_second':RATE}
    p=cwd/'receiver-done.json';require(not p.exists(),'immutable_result_exists')
    with os.fdopen(os.open(p,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600),'wb') as f:f.write(canonical(result));f.flush();os.fsync(f.fileno())
    return 0
if __name__=='__main__':raise SystemExit(main())
