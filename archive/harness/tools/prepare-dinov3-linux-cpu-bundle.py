"""Prepare a NEW pinned CPU library tree; no package imports or model run.

Uses existing verified CPU Torch/universal wheel caches. Only missing small
official wheels are downloaded, sequentially. Original bundle/cache is readonly.
"""
from __future__ import annotations
import argparse,hashlib,json,os,re,shutil,stat,time,urllib.parse,urllib.request,zipfile
from pathlib import Path,PurePosixPath
from types import ModuleType
from uuid import uuid4

ROOT=Path(__file__).resolve().parents[1]
LOCK=ROOT/'requirements/dinov3-linux-cpu.lock.json'
LOCK_SHA='635e2002d7f006c98afc43cb06c141f5f7c0cdd381e9aa7e30244a2e18e5dc8a'
BUNDLE=ROOT/'runtime/os-isolation/dinov3-linux-cpu-v1'
WHEELS=ROOT/'runtime/os-isolation/dinov3-linux-cpu-wheelhouse-v1'
CONTROLS=('tools/download-dinov3-assets.py','389881f13110227cbe7a63c8001be75f18b03aaca7c0b19c73fe307d145500c4')
RATE=8*1024**2;RAM_RESERVE=8*1024**3;DISK_RESERVE=16*1024**3;MAX_SECONDS=3600

def require(ok,code):
    if ok is not True:raise ValueError('dinov3_cpu_'+code)
def canonical(v):return json.dumps(v,sort_keys=True,separators=(',',':'),allow_nan=False).encode()
def sha(raw):return hashlib.sha256(raw).hexdigest()
def key(st):return st.st_dev,st.st_ino,st.st_size,st.st_mtime_ns,st.st_nlink
def plain(path):
    path=Path(path)
    for node in (path,*path.parents):
        require(not node.is_symlink(),'path_alias')
        if node.exists():require(not getattr(node.lstat(),'st_file_attributes',0)&0x400,'path_alias')
    return path
def owned(path):
    path=plain(path);require(path.resolve().is_relative_to((ROOT/'runtime/os-isolation').resolve()),'destination_outside_private_root')
    return path

def validate_lock(value):
    require(value.get('schema_version')==1 and value.get('platform')=='linux_x86_64' and value.get('python')=='3.12'
        and value.get('cpu_only') is True and value.get('large_Torch_download_required') is False,'CPU_lock_required')
    packages=value.get('packages');require(type(packages) is list and len(packages)==27,'fixed_dependency_count_required')
    names=set()
    for p in packages:
        name=p.get('name');url=urllib.parse.urlsplit(p['url']);filename=p['filename']
        require(type(name) is str and name not in names and re.fullmatch('[0-9a-f]{64}',p['sha256']) is not None,'unique_pinned_packages_required')
        names.add(name)
        require(url.scheme=='https' and url.hostname in {'download.pytorch.org','download-r2.pytorch.org','files.pythonhosted.org'}
            and not url.username and not url.password and not url.query and not url.fragment
            and urllib.parse.unquote(PurePosixPath(url.path).name)==filename
            and PurePosixPath(filename).name==filename and '\\' not in filename and ':' not in filename
            and filename.endswith('.whl') and ('-none-any.whl' in filename or 'manylinux' in filename and 'x86_64' in filename)
            and 'win_' not in filename and 'aarch64' not in filename,'official_Linux_or_universal_wheel_required')
        if 'cache' in p:
            cache=PurePosixPath(p['cache'])
            require(not cache.is_absolute() and '..' not in cache.parts and cache.name==filename
                and str(cache.parent) in {'runtime/os-isolation/linux-ml-wheelhouse-v1','runtime/dfine-windows-wheelhouse-v1'},'readonly_cache_required')
    versions={p['name']:p['version'] for p in packages}
    require(versions['torch']=='2.9.1+cpu' and versions['torchvision']=='0.24.1+cpu'
        and versions['transformers']=='4.56.0' and versions['huggingface-hub']=='0.36.2','fixed_CPU_versions_required')
    return value

class Budget:
    def __init__(self,check,*,clock=time.monotonic,sleep=time.sleep):
        self.check=check;self.clock=clock;self.sleep=sleep;self.begin=clock();self.next=self.begin;self.bytes=0
    def consume(self,size):
        require(type(size) is int and size>=0,'byte_count_required');self.check();self.bytes+=size
        self.next=max(self.next,self.clock())+size/RATE;delay=self.next-self.clock()
        while delay>0:
            self.sleep(min(delay,.25));self.check();delay=self.next-self.clock()

def file_hash(path,budget):
    path=plain(path);before=path.stat()
    require(stat.S_ISREG(before.st_mode) and before.st_nlink==1,'regular_single_file_required')
    h=hashlib.sha256()
    with path.open('rb') as stream:
        require(key(os.fstat(stream.fileno()))==key(before),'opened_file_changed')
        for block in iter(lambda:stream.read(1024**2),b''):budget.consume(len(block));h.update(block)
        require(key(os.fstat(stream.fileno()))==key(before),'read_file_changed')
    require(key(path.stat())==key(before),'file_path_changed');return h.hexdigest()

def wheel_path(package,budget):
    if package.get('cache'):
        source=plain(ROOT/package['cache'])
        # Large Torch is never fetched again. Existing cache is an authority
        # only after its actual complete bytes match this derivative lock.
        if source.exists():
            require(file_hash(source,budget)==package['sha256'],'cached_wheel_changed');return source
        require(package['name']!='torch','existing_CPU_Torch_cache_required')
    target=owned(WHEELS/package['filename'])
    if target.exists():require(file_hash(target,budget)==package['sha256'],'prepared_wheel_changed');return target
    temporary=target.with_name(target.name+'.'+uuid4().hex+'.part');h=hashlib.sha256();done=0
    with urllib.request.urlopen(package['url'],timeout=20) as response,temporary.open('xb') as stream:
        final=urllib.parse.urlsplit(response.url)
        require(final.scheme=='https' and final.hostname in {'download.pytorch.org','download-r2.pytorch.org','files.pythonhosted.org'},'download_redirect_changed')
        for block in iter(lambda:response.read(256*1024),b''):
            done+=len(block);require(done<=128*1024**2,'only_small_missing_wheels_allowed');budget.consume(2*len(block));h.update(block);stream.write(block)
        stream.flush();os.fsync(stream.fileno())
    require(h.hexdigest()==package['sha256'] and ('bytes' not in package or done==package['bytes']),'downloaded_wheel_changed')
    require(not target.exists(),'wheel_publication_exists');temporary.replace(target);return target

def extraction_plan(archive,seen):
    plan=[];ignored=[];total=0
    for item in archive.infolist():
        name=item.filename;path=PurePosixPath(name)
        require(item.orig_filename==name and not path.is_absolute() and '..' not in path.parts
            and '\\' not in name and ':' not in name and '\x00' not in name and not stat.S_ISLNK(item.external_attr>>16),'archive_namespace_changed')
        if item.is_dir():continue
        require(str(path)==name and type(item.file_size) is int and 0<=item.file_size<=2*1024**3,'bounded_archive_member_required')
        parts=path.parts
        if parts[0].endswith('.data'):
            if len(parts)<3 or parts[1] not in {'purelib','platlib'}:ignored.append(name);continue
            parts=parts[2:]
        relative=PurePosixPath(*parts).as_posix();alias=relative.casefold()
        require(alias not in seen,'archive_alias_or_duplicate');seen.add(alias)
        total+=item.file_size;require(total<=3*1024**3 and len(plan)<100_000,'bounded_archive_required')
        plan.append((item,relative))
    return plan,ignored

def execute():
    require(os.name=='nt','explicit_Windows_CPU_preparation_required')
    lock_raw=plain(LOCK).read_bytes();require(len(lock_raw)<=512*1024 and sha(lock_raw)==LOCK_SHA,'lock_changed');lock=validate_lock(json.loads(lock_raw))
    for role in ('base_lock','base_bundle','universal_source_lock'):
        p=lock[role];require(sha(plain(ROOT/p['path']).read_bytes())==p['sha256'],'retained_metadata_changed')
    owned(WHEELS).mkdir(parents=True,exist_ok=True);owned(BUNDLE)
    require(not BUNDLE.exists(),'existing_bundle_or_failed_partial_preserved')
    raw=plain(ROOT/CONTROLS[0]).read_bytes();require(sha(raw)==CONTROLS[1],'owned_CPU_controls_source_changed')
    controls=ModuleType('_fixed_DINO_assets_CPU_controls');controls.__file__=str(ROOT/CONTROLS[0]);exec(compile(raw,controls.__file__,'exec'),controls.__dict__)
    import msvcrt
    mutex=(WHEELS/'preparation.lock').open('a+b')
    if mutex.tell()==0:mutex.write(b'0');mutex.flush()
    mutex.seek(0)
    try:msvcrt.locking(mutex.fileno(),msvcrt.LK_NBLCK,1)
    except BaseException:mutex.close();raise
    job=str(uuid4());report_path=ROOT/'qa-output'/('dinov3-linux-cpu-build-'+job+'.json');started=time.monotonic();last=[0.];interruption=None
    report={'schema_version':1,'job_id':job,'pid':os.getpid(),'state':'created','source_sha256':sha(Path(__file__).read_bytes()),
        'lock_sha256':LOCK_SHA,'logical_byte_rate_max':RATE,'model_GPU_or_fixture_executed':False,'package_code_imported':False,
        'old_bundle_write_attempted':False,'old_manifest_pin_before':lock['base_bundle']['sha256'],'completed_packages':[]}
    def save():
        report['elapsed_wall_seconds']=time.monotonic()-started;temporary=report_path.with_suffix('.'+job+'.tmp');temporary.write_bytes(canonical(report));temporary.replace(report_path);last[0]=time.monotonic()
    def guard():
        require(time.monotonic()-started<MAX_SECONDS,'deadline');require(controls.memory_available()>=RAM_RESERVE,'host_memory_pressure')
        require(shutil.disk_usage(WHEELS).free>=DISK_RESERVE,'disk_reserve')
        if time.monotonic()-last[0]>5:save()
    budget=Budget(guard);libraries=BUNDLE/'site-packages';seen=set();ignored=[]
    try:
        report['controls']=controls.own_controls();guard();libraries.mkdir(parents=True)
        for package in lock['packages']:
            report.update(state='verifying_or_fetching_wheel',current_package=package['name']);save();wheel=wheel_path(package,budget)
            with zipfile.ZipFile(wheel) as archive:
                plan,skipped=extraction_plan(archive,seen);ignored.extend({'wheel':wheel.name,'member':n} for n in skipped)
                require(shutil.disk_usage(WHEELS).free>=DISK_RESERVE+sum(item.file_size for item,_ in plan),'unpack_disk_reserve')
                report['state']='extracting'
                for item,name in plan:
                    destination=owned(libraries/name);destination.parent.mkdir(parents=True,exist_ok=True)
                    with archive.open(item) as source,destination.open('xb') as output:
                        for block in iter(lambda:source.read(1024**2),b''):budget.consume(2*len(block));output.write(block)
            report['completed_packages'].append(package['name']);save()
        report['state']='hashing_actual_new_tree';files={}
        for path in sorted(libraries.rglob('*')):
            if path.is_file():files[path.relative_to(libraries).as_posix()]={'sha256':file_hash(path,budget),'bytes':path.stat().st_size}
        manifest={'schema_version':1,'kind':'pinned_linux_cpu_ml_wheel_tree','python':'3.12','platform':'linux_x86_64','cpu_only':True,
            'requirements_lock_sha256':LOCK_SHA,'packages':lock['packages'],'files':files,'tree_sha256':sha(canonical(files)),
            'pth_processing':'disabled_by_isolated_no_site_python_explicit_sys_path_only','inert_pth_files':[n for n in files if n.endswith('.pth')],
            'ignored_wheel_data':ignored,'package_code_imported_by_preparation':False,'derived_from':lock['base_bundle']}
        (BUNDLE/'bundle.json').write_bytes(canonical(manifest)+b'\n')
        require(sha(plain(ROOT/lock['base_bundle']['path']).read_bytes())==lock['base_bundle']['sha256'],'old_manifest_changed')
        report.update(state='new_CPU_dependency_tree_prepared',manifest_sha256=sha((BUNDLE/'bundle.json').read_bytes()),tree_sha256=manifest['tree_sha256'],
            file_count=len(files),total_file_bytes=sum(p['bytes'] for p in files.values()),bundle=str(BUNDLE),old_manifest_pin_after=lock['base_bundle']['sha256'])
    except BaseException as error:
        code=str(error) if type(error) is ValueError and re.fullmatch('dinov3_cpu_[A-Za-z0-9_]{1,160}',str(error)) else None
        report.update(state='preparation_failed_partial_preserved',error_type=type(error).__name__,error_code=code)
        if isinstance(error,(KeyboardInterrupt,SystemExit)):interruption=error
    finally:
        report.update(logical_IO_bytes=budget.bytes,no_children_or_services_started=True)
        try:save()
        finally:
            try:mutex.seek(0);msvcrt.locking(mutex.fileno(),msvcrt.LK_UNLCK,1)
            finally:mutex.close()
    print(json.dumps({'report':str(report_path),'sha256':sha(report_path.read_bytes()),'state':report['state'],'pid':os.getpid()}),flush=True)
    if interruption is not None:raise interruption
    return 0 if report['state']=='new_CPU_dependency_tree_prepared' else 1

def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--execute',action='store_true');args=p.parse_args(argv)
    if not args.execute:print(json.dumps({'state':'not_executed','model_GPU_or_fixture_executed':False}));return 0
    return execute()
if __name__=='__main__':raise SystemExit(main())
