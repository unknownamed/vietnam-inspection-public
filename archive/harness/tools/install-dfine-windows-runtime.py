"""Root-operated offline preparation of a NEW private D-FINE environment.

Default inert. No downloads. Never modifies or hardlinks the PatchCore runtime.
An incomplete previous target is preserved and requires explicit review.
"""
from __future__ import annotations
import argparse
from email.parser import BytesParser
import hashlib
import importlib.metadata
import json
import os
from pathlib import Path,PurePosixPath
import re
import shutil
import stat
import sys
import time
from types import ModuleType
from urllib.parse import urlparse
from urllib.request import Request,urlopen,build_opener,HTTPSHandler,HTTPRedirectHandler
import venv
import zipfile

PROJECT=Path(__file__).resolve().parents[1]
ENV=PROJECT/'runtime/environments/dfine-cuda-cp312-v1'
WHEELS=PROJECT/'runtime/dfine-windows-wheelhouse-v1'
LOCK=PROJECT/'requirements/dfine-windows-cp312.lock.json'
TEXT=PROJECT/'requirements/dfine-windows-cp312.lock.txt'
LOCK_SHA='ba3cb22d81c517edb58d3db7c5f31af02c44b09a9a2bc5f0ec175bd86ad75795'
FROZEN=PROJECT/'runtime/environments/patchcore-cuda-cp312-v1/installed-runtime-manifest.json'
FROZEN_SHA='895faa7e3e340b936847362658f9bd1ab46c80631108d884a3ff385397279f2a'
QA=PROJECT/'qa-output/dfine-windows-runtime-preparation.json'
PLANNER=PROJECT/'tools/lab-runtime-prepare.py'
PLANNER_SHA='dfeb0eb638df85326dd4e6b2cb37ea93ac81f5b63c59418d8554076068931316'
RUNTIME_SOURCE=PROJECT/'mnc_harness/dfine_windows_runtime.py'
RUNTIME_SOURCE_SHA='a920207e2aac10daa17906ed7f5761d9e3ba1b34a18be82fe2ea68a39f1a0c2d'
NATIVE_SOURCE=PROJECT/'mnc_harness/process_runner.py'
NATIVE_SOURCE_SHA='320e9d40174fde5062920100ad7a49206dc35ad654323da05d08a379f8d55fe6'
CACHES=(PROJECT.parent/'하네스 베트남/runtime-models/rtdetr-v2-r18-candidate-2026-10-14/wheelhouse',
    PROJECT/'runtime/lab-gpu-wheels',PROJECT/'runtime/os-isolation/linux-ml-wheelhouse-v1')
CHUNK=256*1024
WRITE_RATE=16*1024**2
READ_RATE=64*1024**2
DISK_RESERVE=16*1024**3
_CHECK=lambda:None
_PROGRESS=lambda phase,**kw:None


def canonical(v):return json.dumps(v,sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False).encode()
def digest(raw):return hashlib.sha256(raw).hexdigest()
def plain(path):
    path=Path(path).absolute()
    for p in (path,*path.parents):
        if p.is_symlink() or p.exists() and getattr(p.lstat(),'st_file_attributes',0)&0x400:raise ValueError('dfine_windows_runtime_alias')
    return path
def file_hash(path):
    path=plain(path);before=path.stat();value=hashlib.sha256()
    if not stat.S_ISREG(before.st_mode) or before.st_nlink!=1:raise ValueError('dfine_windows_runtime_private_regular_file_required')
    key=lambda s:(s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns)
    with path.open('rb') as stream:
        if key(os.fstat(stream.fileno()))!=key(before):raise ValueError('dfine_windows_runtime_open_identity_changed')
        for block in iter(lambda:stream.read(CHUNK),b''):_CHECK();time.sleep(len(block)/READ_RATE);value.update(block)
        if key(os.fstat(stream.fileno()))!=key(before):raise ValueError('dfine_windows_runtime_fd_changed')
    if key(path.stat())!=key(before):raise ValueError('dfine_windows_runtime_path_changed')
    return value.hexdigest()


class WriteLimiter:
    """No-burst wait BEFORE every payload write, including cache copies."""
    def __init__(self,sleep=time.sleep):self.sleep=sleep;self.bytes=0
    def before_write(self,size):
        if type(size) is not int or not 0<=size<=CHUNK:raise ValueError('dfine_windows_write_chunk_limit')
        _CHECK()
        if shutil.disk_usage(WHEELS.parent).free<DISK_RESERVE+size:raise ValueError('dfine_windows_preparation_disk_reserve_low')
        self.sleep(size/WRITE_RATE);self.bytes+=size


def windows_tag(row):
    parts=row['filename'][:-4].rsplit('-',3)
    if len(parts)!=4:raise ValueError('dfine_windows_wheel_filename_tags_required')
    _,py,abi,platform=parts
    valid=any(tag in ('py3','py312','cp312') and abi in ('none','cp312')
        or bool(re.fullmatch(r'cp3([0-9]+)',tag)) and abi=='abi3' and int(tag[3:])<=12 for tag in py.split('.'))
    if not valid or not (platform=='win_amd64' or platform=='any' and abi=='none'):
        raise ValueError('dfine_windows_cp312_wheel_required')
    return py,abi,platform


def planner():
    if file_hash(PLANNER)!=PLANNER_SHA:raise ValueError('dfine_windows_reviewed_wheel_planner_changed')
    value=ModuleType('_fixed_windows_wheel_plan');value.__file__=str(PLANNER)
    exec(compile(PLANNER.read_bytes(),str(PLANNER),'exec'),value.__dict__)
    value.validate_wheel_filename=windows_tag;value.digest=file_hash
    return value


def safe_url(url):
    p=urlparse(url)
    if p.scheme!='https' or p.hostname not in ('files.pythonhosted.org','download.pytorch.org','download-r2.pytorch.org') or p.username or p.password or p.query:
        raise ValueError('dfine_windows_fixed_publisher_url_required')
    return url


class Redirect(HTTPRedirectHandler):
    max_redirections=3
    def redirect_request(self,req,fp,code,msg,headers,url):
        safe_url(url);return super().redirect_request(req,fp,code,msg,headers,url)


def obtain(row,limiter,job):
    destination=plain(WHEELS/row['filename'])
    if destination.exists():
        if destination.stat().st_size!=row['bytes'] or file_hash(destination)!=row['sha256']:
            raise ValueError('dfine_windows_owned_wheel_collision_preserved')
        return destination,'existing_owned_wheel'
    source=None
    for directory in CACHES:
        p=plain(directory/row['filename'])
        if p.is_file() and p.stat().st_size==row['bytes'] and file_hash(p)==row['sha256']:source=p;break
    temporary=destination.with_name(destination.name+'.'+job+'.part');h=hashlib.sha256();count=0
    reader=source.open('rb') if source is not None else build_opener(HTTPSHandler(),Redirect()).open(Request(safe_url(row['url'])),timeout=10)
    with reader as input_stream,temporary.open('xb') as output:
        while block:=input_stream.read(CHUNK):
            count+=len(block)
            if count>row['bytes']:raise ValueError('dfine_windows_wheel_download_size_limit')
            limiter.before_write(len(block));output.write(block);h.update(block)
        output.flush();os.fsync(output.fileno())
    if count!=row['bytes'] or h.hexdigest()!=row['sha256']:raise ValueError('dfine_windows_wheel_actual_bytes_changed')
    if destination.exists():raise ValueError('dfine_windows_wheel_destination_appeared')
    temporary.rename(destination)
    return destination,'unique_cache_copy' if source is not None else 'official_https_download'


def wheel_metadata(path,row):
    """Whole wheel SHA + installed dependency metadata, without extraction/import."""
    if path.stat().st_size!=row['bytes'] or file_hash(path)!=row['sha256']:raise ValueError('dfine_windows_offline_wheel_changed')
    with zipfile.ZipFile(path) as z:
        names=set();metadata=[]
        for member in z.infolist():
            p=PurePosixPath(member.filename.rstrip('/'))
            if (not p.parts or p.is_absolute() or '..' in p.parts or '\\' in member.filename or ':' in member.filename
                    or str(p)!=member.filename.rstrip('/') or member.filename.casefold() in names
                    or stat.S_ISLNK(member.external_attr>>16)):
                raise ValueError('dfine_windows_wheel_unsafe_member')
            names.add(member.filename.casefold())
            if member.filename.endswith('.dist-info/METADATA'):metadata.append(member)
        if len(metadata)!=1 or metadata[0].file_size>4*1024**2:raise ValueError('dfine_windows_wheel_metadata_required')
        raw=z.read(metadata[0]);m=BytesParser().parsebytes(raw)
        norm=lambda s:s.lower().replace('_','-').replace('.','-')
        if norm(m['Name'])!=row['name'] or m['Version']!=row['version']:
            raise ValueError('dfine_windows_wheel_identity_changed')
        if sorted(m.get_all('Requires-Dist',[]))!=sorted(row['requires_dist']):
            raise ValueError('dfine_windows_wheel_dependency_metadata_changed')
    return {'filename':path.name,'sha256':row['sha256'],'metadata_sha256':digest(raw)}


def inventory(root,*,base=False):
    root=plain(root);rows=[];inodes=set()
    paths=(list(set((root/'Lib').rglob('*'))|set((root/'DLLs').rglob('*'))|set(root.glob('python*'))|set(root.glob('*.dll'))) if base else list(root.rglob('*')))
    for path in sorted(paths):
        relative=path.relative_to(root).as_posix()
        if base and ('site-packages' in path.parts or '__pycache__' in path.parts):continue
        if not base and relative=='installed-runtime-manifest.json':continue
        plain(path)
        if path.is_dir():continue
        info=path.stat();key=(info.st_dev,info.st_ino)
        if key in inodes:raise ValueError('dfine_windows_runtime_inode_alias')
        inodes.add(key);rows.append({'path':relative,'bytes':info.st_size,'sha256':file_hash(path)})
    if not rows or len(rows)>100000:raise ValueError('dfine_windows_runtime_inventory_limit')
    return rows


def extract(wheel,plan,limiter,owners):
    site=ENV/'Lib/site-packages'
    with zipfile.ZipFile(wheel) as z:
        for row in plan['entries']:
            target=plain(site/Path(row['path']));key=row['path'].casefold()
            if key in owners:
                if (row['bytes']==0 and row['record_sha256']==digest(b'') and owners[key]==row['record_sha256']
                        and target.is_file() and file_hash(target)==row['record_sha256']):continue
                raise ValueError('dfine_windows_package_path_collision')
            if target.exists():raise ValueError('dfine_windows_unknown_installed_file_preserved')
            target.parent.mkdir(parents=True,exist_ok=True);h=hashlib.sha256();count=0
            with z.open(row['member']) as source,target.open('xb') as output:
                while block:=source.read(CHUNK):
                    limiter.before_write(len(block));output.write(block);h.update(block);count+=len(block)
                output.flush();os.fsync(output.fileno())
            if count!=row['bytes'] or h.hexdigest()!=row['record_sha256']:raise ValueError('dfine_windows_extracted_record_changed')
            owners[key]=row['record_sha256']


def install(expected_source,owner_path):
    global _CHECK,_PROGRESS
    if os.name!='nt' or sys.version_info[:2]!=(3,12):raise ValueError('dfine_windows_cp312_required')
    if (not sys.flags.isolated or not sys.flags.no_site or not sys.flags.dont_write_bytecode
            or owner_path!=Path.cwd()/'owner-context.json'):raise ValueError('dfine_windows_owned_cpu_no_site_startup_required')
    if RUNTIME_SOURCE_SHA is None:raise ValueError('dfine_windows_runtime_controls_unregistered')
    raw=plain(RUNTIME_SOURCE).read_bytes()
    if digest(raw)!=RUNTIME_SOURCE_SHA:raise ValueError('dfine_windows_runtime_controls_changed')
    controls=ModuleType('_fixed_cpu_preparation_controls');controls.__file__=str(RUNTIME_SOURCE)
    exec(compile(raw,str(RUNTIME_SOURCE),'exec'),controls.__dict__)
    native_raw=plain(NATIVE_SOURCE).read_bytes()
    if digest(native_raw)!=NATIVE_SOURCE_SHA:raise ValueError('dfine_windows_native_job_source_changed')
    native_module=ModuleType('_fixed_preparation_native_job');native_module.__file__=str(NATIVE_SOURCE)
    exec(compile(native_raw,str(NATIVE_SOURCE),'exec'),native_module.__dict__);api=native_module._WindowsApi()
    owner=json.loads(owner_path.read_bytes());native=controls.native_environment(owner,cpu_only=True,api=api)
    base_python=controls.verify_base_python()
    def check():
        # Fixed actual native RAM read. This worker never inspects GPU APIs.
        from ctypes import wintypes
        import ctypes
        class Status(ctypes.Structure):
            _fields_=[('length',wintypes.DWORD),('load',wintypes.DWORD)]+[(n,ctypes.c_ulonglong) for n in
                ('total_phys','avail_phys','total_page','avail_page','total_virtual','avail_virtual','avail_extended')]
        value=Status();value.length=ctypes.sizeof(value);fn=ctypes.WinDLL('kernel32',use_last_error=True).GlobalMemoryStatusEx
        fn.argtypes=[ctypes.POINTER(Status)];fn.restype=wintypes.BOOL
        if not fn(ctypes.byref(value)) or value.avail_phys<4*1024**3:raise ValueError('dfine_windows_preparation_host_reserve_low')
        if shutil.disk_usage(WHEELS.parent).free<DISK_RESERVE:raise ValueError('dfine_windows_preparation_disk_reserve_low')
    _CHECK=check;progress_path=Path.cwd()/'preparation-progress.json'
    def progress(phase,**facts):
        data=canonical({'phase':phase,'payload_bytes_written':limiter.bytes,'model_imported':False,'gpu_used':False,**facts})
        temp=progress_path.with_suffix('.tmp')
        with temp.open('wb') as stream:stream.write(data);stream.flush();os.fsync(stream.fileno())
        temp.replace(progress_path)
    limiter=WriteLimiter();_PROGRESS=progress;_CHECK()
    if file_hash(Path(__file__))!=expected_source:raise ValueError('dfine_windows_installer_source_changed')
    if file_hash(FROZEN)!=FROZEN_SHA or file_hash(LOCK)!=LOCK_SHA:raise ValueError('dfine_windows_existing_runtime_or_lock_changed')
    lock=json.loads(LOCK.read_bytes())
    if lock['target_directory']!='runtime/environments/dfine-cuda-cp312-v1':raise ValueError('dfine_windows_target_changed')
    if ENV.exists():raise ValueError('dfine_windows_existing_target_preserved_no_replay')
    if shutil.disk_usage(ENV.parent).free<DISK_RESERVE+sum(row['bytes'] for row in lock['packages']):
        raise ValueError('dfine_windows_preparation_disk_reserve_low')
    WHEELS.mkdir(parents=True,exist_ok=True);source=planner();proofs=[];plans=[]
    for index,row in enumerate(lock['packages']):
        progress('wheel_copy_or_download',package=row['name'],completed=index,total=len(lock['packages']))
        wheel,origin=obtain(row,limiter,owner['job_id']);progress('wheel_metadata_record_plan',package=row['name'])
        plan=source.wheel_plan(wheel,row);plans.append((row,wheel,plan))
        proofs.append({'filename':row['filename'],'sha256':row['sha256'],'plan_sha256':digest(canonical(plan)),
            'origin':origin,'ignored_members':plan['ignored']})
    progress('fresh_environment_without_pip');_CHECK()
    venv.EnvBuilder(with_pip=False,symlinks=False).create(ENV)
    owners={}
    for index,(row,wheel,plan) in enumerate(plans):
        progress('wheel_library_extraction',package=row['name'],completed=index,total=len(plans));extract(wheel,plan,limiter,owners)
    progress('whole_installed_tree_hash')
    actual={d.metadata['Name'].lower().replace('_','-'):d.version for d in importlib.metadata.distributions(path=[str(ENV/'Lib/site-packages')])}
    if actual!={r['name']:r['version'] for r in lock['packages']}:raise ValueError('dfine_windows_installed_distribution_set_changed')
    rows=inventory(ENV);base=inventory(Path(sys.base_prefix),base=True)
    value={'schema_version':1,'purpose':'dfine_windows_private_runtime_inventory_v1','environment':str(ENV),
        'packages':actual,'files':rows,'files_sha256':digest(canonical(rows)),'base_python_root':sys.base_prefix,
        'base_python_files':base,'base_python_files_sha256':digest(canonical(base)),'wheel_proofs':proofs,
        'lock_sha256':LOCK_SHA,'installer_source_sha256':expected_source,'python_version':sys.version,'hardlinks_allowed':False,
        'python_pth_execution_allowed':False,'model_imported':False,'gpu_used':False,'fresh_environment_not_clone':True,
        'installation_method':'stdlib_RECORD_verified_purelib_platlib_no_scripts_no_pip_no_package_execution'}
    payload=canonical(value);target=ENV/'installed-runtime-manifest.json'
    with target.open('xb') as stream:
        for offset in range(0,len(payload),CHUNK):block=payload[offset:offset+CHUNK];limiter.before_write(len(block));stream.write(block)
        stream.flush();os.fsync(stream.fileno())
    if file_hash(FROZEN)!=FROZEN_SHA:raise ValueError('dfine_windows_frozen_environment_changed_after_preparation')
    native_after=controls.native_environment(owner,cpu_only=True,api=api)
    if native!=native_after:raise ValueError('dfine_windows_preparation_native_controls_changed')
    progress('completed',file_count=len(rows),base_python_file_count=len(base))
    receipt={'state':'private_runtime_prepared_not_model_probed','manifest_path':str(target),
        'manifest_sha256':digest(payload),'file_count':len(rows),'base_python_file_count':len(base),'package_count':len(actual),
        'python_sha256':file_hash(sys.executable),'environment_launcher_sha256':file_hash(ENV/'Scripts/python.exe'),
        'source_environment_modified':False,'model_imported':False,'gpu_used':False,
        'native_controls_before':native,'native_controls_after':native_after,'base_python':base_python,'payload_write_limit_bytes_per_second':WRITE_RATE,
        'payload_bytes_written':limiter.bytes,'sequential_read_limit_bytes_per_second':READ_RATE,'frozen_source_manifest_sha256':FROZEN_SHA}
    with (Path.cwd()/'preparation-result.json').open('xb') as stream:stream.write(canonical(receipt))
    return receipt


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--execute',action='store_true');p.add_argument('--source-sha256');p.add_argument('--owner-context',type=Path);a=p.parse_args(argv)
    if not a.execute:print(json.dumps({'state':'not_executed','packages_installed':False,'model_imported':False}));return 0
    try:print(json.dumps(install(a.source_sha256,a.owner_context)));return 0
    except BaseException as error:
        value={'state':'runtime_preparation_failed','error_type':type(error).__name__,
            'error_code':str(error) if type(error) is ValueError and re.fullmatch(r'dfine_windows_[a-z0-9_]+',str(error)) else None,
            'model_imported':False,'gpu_used':False,'incomplete_files_preserved':True}
        with (Path.cwd()/'preparation-failure.json').open('xb') as stream:stream.write(canonical(value))
        return 1


if __name__=='__main__':raise SystemExit(main())
