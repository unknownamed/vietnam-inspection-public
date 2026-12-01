"""Fixed official L/7B assets, existing user login, bounded local byte work.

One HTTP stream; no model imports, GPU, LAB access or credentials in receipts.
The official Hub client handles redirects and its resumable local cache.
"""
from __future__ import annotations
import argparse,ctypes,datetime,hashlib,json,logging,os,shutil,stat,sys,time
from pathlib import Path
from uuid import uuid4
PROJECT=Path(__file__).resolve().parents[1]
METADATA=PROJECT/'qa-output/dinov3-L-7B-current-anonymous-access-and-auth-presence.json'
METADATA_SHA='8e2cbcbf01e5942fd5c682bd1974bdd8d50f0b9130391a755d5cf29635662e38'
ROOT=PROJECT/'runtime/dinov3-assets-v1'
RATE=16*1024**2
HASH_RATE=64*1024**2
RESERVE=16*1024**3
RAM_RESERVE=8*1024**3
MAX_SECONDS=7200
REPOS={'L':'facebook/dinov3-vitl16-pretrain-lvd1689m','7B':'facebook/dinov3-vit7b16-pretrain-lvd1689m'}

def require(ok,code):
    if ok is not True:raise ValueError('dinov3_assets_'+code)
def canonical(v):return json.dumps(v,sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False).encode()
def save(path,value):
    tmp=path.with_name(path.name+'.'+uuid4().hex+'.tmp');tmp.write_bytes(canonical(value));os.replace(tmp,path)
def memory_available():
    class Memory(ctypes.Structure):
        _fields_=[('length',ctypes.c_ulong),('load',ctypes.c_ulong)]+[(n,ctypes.c_ulonglong) for n in ('total','available','page_total','page_available','virtual_total','virtual_available','extended')]
    v=Memory();v.length=ctypes.sizeof(v)
    require(bool(ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(v))),'memory_query_failed')
    return v.available
def own_controls():
    from ctypes import wintypes
    k=ctypes.WinDLL('kernel32',use_last_error=True)
    k.GetCurrentProcess.restype=wintypes.HANDLE
    k.GetProcessAffinityMask.argtypes=[wintypes.HANDLE,ctypes.POINTER(ctypes.c_size_t),ctypes.POINTER(ctypes.c_size_t)]
    k.SetProcessAffinityMask.argtypes=[wintypes.HANDLE,ctypes.c_size_t]
    k.SetPriorityClass.argtypes=[wintypes.HANDLE,wintypes.DWORD]
    h=k.GetCurrentProcess();allowed,system=ctypes.c_size_t(),ctypes.c_size_t()
    require(bool(k.GetProcessAffinityMask(h,ctypes.byref(allowed),ctypes.byref(system))),'own_CPU_query_failed')
    cores=[i for i in range(ctypes.sizeof(ctypes.c_size_t)*8) if allowed.value&(1<<i)][:4]
    mask=sum(1<<i for i in cores)
    require(bool(cores) and bool(k.SetProcessAffinityMask(h,mask)) and bool(k.SetPriorityClass(h,0x4000)),'own_CPU_control_failed')
    return {'pid':os.getpid(),'cpu_count':len(cores),'cpu_affinity_mask':mask,'priority_class':'BELOW_NORMAL','only_current_process_changed':True}

def execute(choice):
    require(os.name=='nt','Windows_owned_local_process_required')
    require(hashlib.sha256(METADATA.read_bytes()).hexdigest()==METADATA_SHA,'official_metadata_changed')
    candidates=json.loads(METADATA.read_bytes())['candidates']
    selected=[('L',candidates[0]),('7B',candidates[1])]
    selected=[(name,row) for name,row in selected if choice in ('both',name)]
    ROOT.mkdir(parents=True,exist_ok=True)
    for node in (ROOT,ROOT.parent):require(not node.is_symlink() and not getattr(node.lstat(),'st_file_attributes',0)&0x400,'directory_alias')
    import msvcrt
    lock=(ROOT/'download.lock').open('a+b')
    try:
        if lock.tell()==0:lock.write(b'0');lock.flush()
        lock.seek(0);msvcrt.locking(lock.fileno(),msvcrt.LK_NBLCK,1)
    except BaseException:lock.close();raise
    job=str(uuid4());report_path=PROJECT/'qa-output'/('dinov3-assets-'+job+'.json');started=time.monotonic()
    report={'schema_version':1,'job_id':job,'purpose':'fixed_official_DINO_assets_download','state':'started',
        'source_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),'metadata_sha256':METADATA_SHA,
        'controls':None,'network_bytes_per_second_cap':RATE,'hash_read_bytes_per_second_cap':HASH_RATE,
        'model_or_GPU_used':False,'LAB_accessed':False,'credentials_recorded':False,'completed_files':[]}
    last_saved=[0.];token=None;exit_code=1
    def guard(remaining=0,force=False):
        require(time.monotonic()-started<MAX_SECONDS,'deadline')
        require(memory_available()>=RAM_RESERVE,'local_memory_pressure')
        require(shutil.disk_usage(ROOT).free>=RESERVE+remaining,'local_disk_reserve')
        if force or time.monotonic()-last_saved[0]>5:
            report['elapsed_wall_seconds']=time.monotonic()-started;save(report_path,report);last_saved[0]=time.monotonic()
    try:
        report['controls']=own_controls()
        remaining=sum(f['bytes'] for _,r in selected for f in r['declared_weight_files'])
        guard(remaining,True)
        os.environ['HF_HUB_DISABLE_XET']='1';os.environ['HF_HUB_ENABLE_HF_TRANSFER']='0'
        os.environ['HF_HUB_DISABLE_PROGRESS_BARS']='1';os.environ['HF_HUB_DISABLE_TELEMETRY']='1'
        sys.path.insert(0,str(PROJECT/'runtime/environments/dfine-cuda-cp312-v1/Lib/site-packages'))
        logging.disable(logging.CRITICAL)
        import requests
        from huggingface_hub import configure_http_backend,hf_hub_download,get_token
        from huggingface_hub.utils import disable_progress_bars
        disable_progress_bars();token=get_token();require(type(token) is str and bool(token),'existing_user_login_required')
        class CappedSession(requests.Session):
            def send(self,*args,**kwargs):
                guard();response=super().send(*args,**kwargs);original=response.iter_content
                def content(*a,**kw):
                    count=0;begin=time.monotonic()
                    for block in original(*a,**kw):
                        count+=len(block);report['current_stream_bytes']=count;guard()
                        delay=count/RATE-(time.monotonic()-begin)
                        if delay>0:time.sleep(delay)
                        yield block
                response.iter_content=content;return response
        configure_http_backend(backend_factory=CappedSession)
        for name,row in selected:
            require(row['revision'] in ('ea8dc2863c51be0a264bab82070e3e8836b02d51','b80367753773648a6793235ab9c65cdbb029506f'),'fixed_revision_required')
            folder=ROOT/(name+'-'+row['revision']);folder.mkdir(exist_ok=True)
            require(folder.is_dir() and not folder.is_symlink() and not getattr(folder.lstat(),'st_file_attributes',0)&0x400,'candidate_directory_alias')
            weights=row['declared_weight_files']
            auxiliary=['config.json','preprocessor_config.json']+(['model.safetensors.index.json'] if name=='7B' else [])
            for filename,expected in [(n,None) for n in auxiliary]+[(f['filename'],f) for f in weights]:
                report.update(state='downloading',candidate=name,current_filename=filename);guard(force=True)
                path=Path(hf_hub_download(REPOS[name],filename,revision=row['revision'],local_dir=folder,token=token,etag_timeout=15))
                info=path.lstat();require(path.parent==folder and stat.S_ISREG(info.st_mode) and info.st_nlink==1 and not path.is_symlink(),'plain_asset_required')
                require(not getattr(info,'st_file_attributes',0)&0x400,'asset_reparse_point')
                if expected is not None:require(info.st_size==expected['bytes'],'asset_size_mismatch')
                else:require(0<info.st_size<=2*1024**2,'bounded_auxiliary_required')
                report['state']='hashing';guard(force=True);h=hashlib.sha256();done=0;begin=time.monotonic()
                with path.open('rb') as stream:
                    while True:
                        block=stream.read(1024**2)
                        if not block:break
                        h.update(block);done+=len(block);guard()
                        delay=done/HASH_RATE-(time.monotonic()-begin)
                        if delay>0:time.sleep(delay)
                final=path.lstat();require((info.st_dev,info.st_ino,info.st_size,info.st_mtime_ns)==(final.st_dev,final.st_ino,final.st_size,final.st_mtime_ns),'asset_changed_during_hash')
                if expected is not None:require(h.hexdigest()==expected['declared_LFS_sha256'],'asset_full_SHA_mismatch')
                report['completed_files'].append({'candidate':name,'repository':REPOS[name],'revision':row['revision'],'filename':filename,
                    'path':str(path),'bytes':done,'sha256':h.hexdigest(),'official_LFS_SHA_verified':expected is not None,
                    'pinned_revision_auxiliary':expected is None,'identity':[final.st_dev,final.st_ino,final.st_size,final.st_mtime_ns,final.st_nlink]})
                guard(force=True)
                print(json.dumps({'event':'asset_verified','candidate':name,'filename':filename,'bytes':done}),flush=True)
            print(json.dumps({'event':'candidate_assets_complete','candidate':name}),flush=True)
        require(not any(n in sys.modules for n in ('torch','torchvision','transformers')),'unexpected_model_import')
        report.update(state='all_selected_official_assets_verified',all_selected_complete=True);exit_code=0
    except BaseException as error:
        code=str(error) if type(error) is ValueError and str(error).startswith('dinov3_assets_') else None
        report.update(state='asset_preparation_stopped',error_type=type(error).__name__,error_code=code,partial_cache_preserved=True)
        if isinstance(error,(KeyboardInterrupt,SystemExit)):report['interrupted']=True
    finally:
        token=None;report.update(elapsed_wall_seconds=time.monotonic()-started,no_child_GPU_service_created=True)
        save(report_path,report);lock.seek(0);msvcrt.locking(lock.fileno(),msvcrt.LK_UNLCK,1);lock.close()
    print(json.dumps({'report':str(report_path),'sha256':hashlib.sha256(report_path.read_bytes()).hexdigest(),'state':report['state']}),flush=True)
    return exit_code

def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--execute',action='store_true');p.add_argument('--candidate',choices=('L','7B','both'),default='both');a=p.parse_args(argv)
    if not a.execute:print(json.dumps({'state':'not_executed','model_or_GPU_used':False}));return 0
    return execute(a.candidate)
if __name__=='__main__':raise SystemExit(main())
