"""Fixed failed-9412 checkpoint CPU diagnostic. Default inert; no model/GPU use."""
from __future__ import annotations
import argparse
import hashlib
import json
import os
from pathlib import Path,PurePosixPath
import re
import stat
import sys
import time
from types import ModuleType
from uuid import uuid4
import zipfile

PROJECT=Path(__file__).resolve().parents[1]
FIT_REPORT=PROJECT/'qa-output/dfine-local-fit-v1/00000000-0000-4000-8000-fca0b83e2bb4.json'
FIT_REPORT_SHA='fa374ffc55f4a64e9f28c6b77e9957e9824e37b8f9090dea9ed195c3f554c232'
FIT_PARENT=PROJECT/'tools/run-dfine-local-fit.py'
FIT_PARENT_SHA='78aa248083f1ad228b29c61fedb741dfb747c3fcb477afd9823e53e321ca181e'
RUNTIME=PROJECT/'mnc_harness/dfine_windows_runtime.py'
RUNTIME_SHA='a920207e2aac10daa17906ed7f5761d9e3ba1b34a18be82fe2ea68a39f1a0c2d'
ENV=PROJECT/'runtime/environments/dfine-cuda-cp312-v1'
MANIFEST=ENV/'installed-runtime-manifest.json'
MANIFEST_SHA='4054c1e7a00ad657b4cad27fb3e4a7afcac9f9e0a383fcedf2272a9ba24f18a2'
PAYLOAD=PROJECT/'runtime/dfine-local-fit-v1/00000000-0000-4000-8000-fca0b83e2bb4/fit-probe/probe-roundtrip.pth'
PAYLOAD_SHA='e86ed895fa935a65d95ba68ae918923d9995148cc652f3fce47439d589228b1d'
PAYLOAD_BYTES=751602648
SIDECAR_SHA='97847b554326e8f446579d22f8779de3e6451d4b39e9657209d5a9d369f6c703'
READ_RATE=64*1024**2
CHUNK=1024**2


def canonical(v):return json.dumps(v,sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False).encode()
def digest(raw):return hashlib.sha256(raw).hexdigest()
def require(ok,code):
    if not ok:raise ValueError('dfine_windows_checkpoint_diagnostic_'+code)
def write(path,value):
    temp=path.with_name(path.name+'.'+uuid4().hex+'.tmp')
    with temp.open('xb') as stream:stream.write(canonical(value));stream.flush();os.fsync(stream.fileno())
    temp.replace(path)
def key(st):return (st.st_dev,st.st_ino,st.st_nlink,st.st_size,st.st_mtime_ns)
def file_identity(path):
    for item in (path,*path.parents):
        require(not item.is_symlink() and not(getattr(item.lstat(),'st_file_attributes',0)&0x400),'payload_alias')
    value=path.stat();require(stat.S_ISREG(value.st_mode) and value.st_nlink==1,'payload_regular_private')
    return value


def fixed_module(path,pin,name):
    before=file_identity(path);require(before.st_size<=1024**2,'source_limit')
    raw=path.read_bytes();require(digest(raw)==pin and key(path.stat())==key(before),'source_pin')
    value=ModuleType(name);value.__file__=str(path);sys.modules[name]=value
    exec(compile(raw,str(path),'exec'),value.__dict__);return value


def source_context():
    raw=FIT_REPORT.read_bytes();require(len(raw)<=4*1024**2 and digest(raw)==FIT_REPORT_SHA,'original_report_pin')
    report=json.loads(raw);side=report.get('fit-probe_probe-roundtrip.receipt.json',{});failure=report.get('failure.json',{}).get('value',{})
    require(report.get('cleanup_verified') is True and report.get('gpu_cleanup_verified') is True and report.get('remaining_processes')==0
        and report.get('overall_verified') is False and report.get('parent_source_sha256')==FIT_PARENT_SHA
        and failure.get('phase')=='probe_checkpoint_roundtrip' and failure.get('error_type')=='RuntimeError','known_failed_fit')
    require(side.get('sha256')==SIDECAR_SHA and digest(canonical(side.get('value')))==SIDECAR_SHA
        and side['value'].get('sha256')==PAYLOAD_SHA and side['value'].get('purpose')=='fit_probe_discarded'
        and side['value'].get('updates')==1 and side['value'].get('committed_exposures')==2,'original_sidecar_pin')
    require(digest(PAYLOAD.with_suffix('.receipt.json').read_bytes())==SIDECAR_SHA,'source_sidecar_unchanged')
    parent=fixed_module(FIT_PARENT,FIT_PARENT_SHA,'_fixed_failed_fit_parent');parent.metadata()
    return report,side['value']


def payload_hash(runtime,owner):
    before=file_identity(PAYLOAD);require(before.st_size==PAYLOAD_BYTES,'payload_size')
    h=hashlib.sha256();count=0;started=time.monotonic()
    with PAYLOAD.open('rb') as stream:
        require(key(os.fstat(stream.fileno()))==key(before),'payload_fd_identity')
        while True:
            runtime.native_environment(owner,cpu_only=True);runtime.check_host(runtime.host_resources(Path.cwd()))
            chunk=stream.read(CHUNK)
            if not chunk:break
            count+=len(chunk);h.update(chunk);wait=count/READ_RATE-(time.monotonic()-started)
            if wait>0:time.sleep(wait)
        require(key(os.fstat(stream.fileno()))==key(before),'payload_fd_changed')
    require(key(PAYLOAD.stat())==key(before) and count==PAYLOAD_BYTES and h.hexdigest()==PAYLOAD_SHA,'payload_sha_or_identity_changed')
    return {'sha256':h.hexdigest(),'bytes':count,'identity':list(key(before)),'read_limit_bytes_per_second':READ_RATE}


def zip_metadata(path):
    """Central directory only; never extract, unpickle or read storage contents."""
    before=file_identity(path);rows=[];seen=set();total=0;counts={}
    with path.open('rb') as stream:
        require(key(os.fstat(stream.fileno()))==key(before),'zip_fd_identity')
        with zipfile.ZipFile(stream) as archive:
            items=archive.infolist();require(0<len(items)<=20000,'zip_member_count')
            for item in items:
                name=item.filename;p=PurePosixPath(name)
                require(item.orig_filename==name and name and not p.is_absolute() and str(p)==name and '..' not in p.parts and '\\' not in name
                    and ':' not in name and not any(ord(c)<32 for c in name) and name.casefold() not in seen
                    and not(item.flag_bits&1) and item.file_size>=0 and item.compress_size>=0
                    and not stat.S_ISLNK((item.external_attr>>16)&0xffff),'zip_member_invalid')
                seen.add(name.casefold());total+=item.file_size;require(total<=2*1024**3,'zip_uncompressed_limit')
                counts[str(item.compress_type)]=counts.get(str(item.compress_type),0)+1
                rows.append({'name':name,'bytes':item.file_size,'compressed_bytes':item.compress_size,'crc32':item.CRC})
        require(key(os.fstat(stream.fileno()))==key(before),'zip_fd_changed')
    require(key(path.stat())==key(before),'zip_path_changed')
    data=[row for row in rows if row['name'].endswith('/data.pkl')]
    require(len(data)==1 and 0<data[0]['bytes']<=32*1024**2,'zip_pickle_metadata')
    return {'member_count':len(rows),'uncompressed_bytes':total,'compression_counts':counts,
        'metadata_inventory_sha256':digest(canonical(rows)),'data_pickle_bytes':data[0]['bytes'],'payload_read_or_extracted':False}


def exception_record(error):
    text=str(error).lower();category='unclassified';message=None
    # Static templates only. No raw exception text, filenames, tensor data or paths.
    allowed=(('failed finding central directory','archive_central_directory_missing'),
        ('file not found or cannot be opened','archive_path_unavailable'),('file read failed','archive_read_failed'),
        ('invalid header or archive is corrupted','archive_invalid_header'),('failed locating file','archive_member_not_found'),
        ('failed reading file','archive_member_read_failed'),('not enough memory','cpu_memory_allocation_failed'),
        ("can't allocate memory",'cpu_memory_allocation_failed'),('unsupported global','weights_only_unsupported_global'),
        ('weights only load failed','weights_only_rejected'),('weights_only','weights_only_rejected'),
        ('attempting to deserialize object on a cuda device','unexpected_cuda_storage'))
    for fragment,name in allowed:
        if fragment in text:category=name;message=name;break
    frames=[];tb=error.__traceback__
    while tb:
        path=Path(tb.tb_frame.f_code.co_filename);fn=tb.tb_frame.f_code.co_name
        if path.name in ('serialization.py','_weights_only_unpickler.py') and re.fullmatch(r'[A-Za-z_][A-Za-z0-9_]{0,79}',fn):
            frames.append({'source':path.name,'function':fn,'line':tb.tb_lineno})
        tb=tb.tb_next
    number=getattr(error,'errno',None)
    return {'exception_type':type(error).__name__ if re.fullmatch(r'[A-Za-z_][A-Za-z0-9_]{0,79}',type(error).__name__) else 'OtherException',
        'category':category,'safe_message':message,'errno':number if type(number) is int and 0<=number<=65535 else None,
        'error_code':str(error) if type(error) is ValueError and re.fullmatch(r'dfine_windows_checkpoint_diagnostic_[a-z0-9_]{1,160}',str(error)) else None,
        'message_sha256':digest(str(error).encode('utf-8','replace')),'frames':frames[-12:],'raw_message_saved':False}


def state_summary(state,torch,side):
    require(type(state) is dict and state.get('purpose')=='fit_probe_discarded' and state.get('binding')==side['binding']
        and state.get('cursor')==side['cursor'] and state.get('updates')==1 and state.get('committed_exposures')==2
        and state.get('gradients_pending') is False and type(state.get('model')) is dict,'loaded_state_metadata')
    tensors=list(state['model'].values())
    require(all(type(t) is torch.Tensor and str(t.device)=='cpu' for t in tensors),'cpu_model_state_only')
    return {'purpose':state['purpose'],'binding':state['binding'],'cursor':state['cursor'],'updates':1,'committed_exposures':2,
        'model_tensor_count':len(tensors),'all_model_state_on_cpu':True,'model_constructed':False,'optimizer_constructed':False,
        'rng_restored':False,'tensor_finiteness_newly_verified':False}


def load_attempt(torch,*,method,side):
    require(method in ('path','owned_file_handle') and torch.cuda.is_initialized() is False,'cpu_load_method')
    before=file_identity(PAYLOAD);started=time.monotonic()
    result={'method':method,'weights_only':True,'map_location':'cpu','pickle_allowlist_extended':False,'stage':'torch_load'}
    state=None
    try:
        if method=='path':state=torch.load(PAYLOAD,map_location='cpu',weights_only=True)
        else:
            with PAYLOAD.open('rb') as stream:
                require(key(os.fstat(stream.fileno()))==key(before),'load_fd_identity')
                state=torch.load(stream,map_location='cpu',weights_only=True)
                require(key(os.fstat(stream.fileno()))==key(before),'load_fd_changed')
        result['stage']='loaded_state_metadata'
        result.update(outcome='loaded',state=state_summary(state,torch,side));result['stage']='completed'
    except (Exception,) as error:result.update(outcome='failed',error=exception_record(error))
    finally:
        del state
        require(key(PAYLOAD.stat())==key(before),'load_path_changed')
        require(torch.cuda.is_initialized() is False,'cuda_context_unexpected')
    result['elapsed_seconds']=time.monotonic()-started;return result


def run():
    require(os.name=='nt' and sys.flags.isolated and sys.flags.no_site and sys.flags.dont_write_bytecode,'no_site_windows_startup')
    report,side=source_context();runtime=fixed_module(RUNTIME,RUNTIME_SHA,'_fixed_cpu_diagnostic_runtime')
    owner=json.loads((Path.cwd()/'owner-context.json').read_bytes());native_before=runtime.native_environment(owner,cpu_only=True)
    phase=lambda value:write(Path.cwd()/'diagnostic-phase.json',{'phase':value,'model_constructed':False,'gpu_context_requested':False})
    phase('runtime_before');before=runtime.verify_runtime(MANIFEST,MANIFEST_SHA,ENV)
    phase('payload_before');payload_before=payload_hash(runtime,owner);archive=zip_metadata(PAYLOAD)
    phase('torch_cpu_import');sys.path.insert(0,str(ENV/'Lib/site-packages'))
    import torch
    require(torch.__version__=='2.9.1+cu128' and Path(torch.__file__).resolve().is_relative_to(ENV/'Lib/site-packages')
        and torch.cuda.is_initialized() is False,'exact_cpu_torch_import')
    torch.set_num_threads(4)
    # Tighten the user-added weights-only allowlist; never add a class/function.
    default_count=len(torch.serialization.get_safe_globals());torch.serialization.clear_safe_globals()
    require(torch.serialization.get_safe_globals()==[],'weights_only_allowlist_not_empty')
    attempts=[]
    for method in ('path','owned_file_handle'):
        runtime.native_environment(owner,cpu_only=True);runtime.check_host(runtime.host_resources(Path.cwd()))
        phase('load_'+method);attempts.append(load_attempt(torch,method=method,side=side))
        import gc
        gc.collect()
        require(torch.serialization.get_safe_globals()==[],'weights_only_allowlist_changed')
    phase('payload_after');payload_after=payload_hash(runtime,owner);require(payload_after==payload_before,'payload_prepost_changed')
    phase('runtime_after');after=runtime.verify_runtime(MANIFEST,MANIFEST_SHA,ENV);require(after==before,'runtime_prepost_changed')
    native_after=runtime.native_environment(owner,cpu_only=True);require(native_before==native_after,'native_prepost_changed')
    source_context();require(torch.cuda.is_initialized() is False,'cuda_context_unexpected')
    write(Path.cwd()/'diagnostic-result.json',{'schema_version':1,'state':'cpu_checkpoint_diagnostic_completed_not_fit_qualified',
        'original_fit_report_sha256':FIT_REPORT_SHA,'original_fit_qualified':False,'fit_failure_cost_seconds':report['elapsed_wall_seconds'],
        'source_payload_sha256':PAYLOAD_SHA,'payload_before':payload_before,'payload_after':payload_after,'zip_metadata':archive,
        'runtime_prepost':{'before':before,'after':after},'native_controls_before':native_before,'native_controls_after':native_after,
        'load_attempts':attempts,'safe_globals_removed':default_count,'safe_globals_added':0,'torch_version':torch.__version__,
        'cuda_initialized_before':False,'cuda_initialized_after':False,'gpu_queried':False,'gpu_used':False,'model_constructed':False,
        'optimizer_constructed':False,'rng_restored':False,'fit_qualified':False,'training_qualified':False,'performance_qualified':False,
        'original_payload_or_sidecar_modified':False,'network_used':False})
    phase('completed')


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--execute',action='store_true');parser.add_argument('--source-sha256');args=parser.parse_args(argv)
    if not args.execute:print(json.dumps({'state':'not_executed','torch_imported':False,'gpu_used':False}));return 0
    try:
        require(re.fullmatch('[0-9a-f]{64}',args.source_sha256 or '') and digest(Path(__file__).read_bytes())==args.source_sha256,'own_source_pin')
        run();return 0
    except BaseException as error:
        code=str(error) if type(error) is ValueError and re.fullmatch(r'dfine_windows_checkpoint_diagnostic_[a-z0-9_]+',str(error)) else None
        write(Path.cwd()/'diagnostic-failure.json',{'state':'cpu_checkpoint_diagnostic_failed','error_code':code,'error':exception_record(error),
            'fit_qualified':False,'training_qualified':False,'performance_qualified':False});return 1


if __name__=='__main__':raise SystemExit(main())
