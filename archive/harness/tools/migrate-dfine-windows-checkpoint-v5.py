"""Owned CPU-only Windows state migration worker, default inert.

No model construction, CUDA initialization, RNG reset, training or transfer.
The independent owner must register the actual fit and protected transfer.
Windows file FlushFileBuffers/fsync + MoveFileExW WRITE_THROUGH are explicit;
Linux directory-fsync durability is not claimed for this new storage adapter.
"""
from __future__ import annotations
import argparse
import ctypes
from ctypes import wintypes
import hashlib
import io
import json
import os
from pathlib import Path, PurePosixPath
import re
import stat
import sys
import time
from types import ModuleType
from uuid import uuid4

_PHASE='not_started'
_FILES=None


def phase(name):
    global _PHASE
    _PHASE=name
    path=Path.cwd()/'migration-progress.json';temporary=path.with_name(path.name+'.tmp')
    with temporary.open('w',encoding='utf8') as stream:
        json.dump({'phase':name,'training_resume_authorized':False,'gpu_used':False},stream)
        stream.flush();os.fsync(stream.fileno())
    temporary.replace(path)


def diagnostic(error):
    allowed={'migrate-dfine-windows-checkpoint-v5.py','dfine_windows_checkpoint_migration_v5.py','dfine_checkpoint_migration.py',
        'dfine_windows_parent_guard.py'}
    frames=[];tb=error.__traceback__
    while tb is not None:
        code=tb.tb_frame.f_code;function=code.co_name
        if Path(code.co_filename).name in allowed and re.fullmatch(r'[A-Za-z_<>][A-Za-z0-9_<>.]{0,79}',function):
            frames.append({'source':Path(code.co_filename).name,'function':function,'line':tb.tb_lineno})
        tb=tb.tb_next
    return {'phase':_PHASE,'frames':frames[-12:],'exception_type':type(error).__name__,
        'last_io':None if _FILES is None else _FILES.io_evidence()}


def key(s): return s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_nlink


def owner_sid(path):
    """Actual file owner SID, not a declared permission/0600 emulation."""
    if os.name!='nt': raise ValueError('dfine_windows_migration_windows_required')
    adv=ctypes.WinDLL('advapi32',use_last_error=True); kernel=ctypes.WinDLL('kernel32',use_last_error=True)
    get=adv.GetNamedSecurityInfoW; get.argtypes=[wintypes.LPWSTR,wintypes.DWORD,wintypes.DWORD,
        ctypes.POINTER(ctypes.c_void_p),ctypes.c_void_p,ctypes.c_void_p,ctypes.c_void_p,ctypes.POINTER(ctypes.c_void_p)]
    get.restype=wintypes.DWORD; sid=ctypes.c_void_p(); descriptor=ctypes.c_void_p()
    convert=adv.ConvertSidToStringSidW; convert.argtypes=[ctypes.c_void_p,ctypes.POINTER(wintypes.LPWSTR)];convert.restype=wintypes.BOOL
    kernel.LocalFree.argtypes=[ctypes.c_void_p];kernel.LocalFree.restype=ctypes.c_void_p
    code=get(str(path),1,1,ctypes.byref(sid),None,None,None,ctypes.byref(descriptor)); text=wintypes.LPWSTR()
    if code: raise ValueError('dfine_windows_migration_file_owner_unknown')
    try:
        if not convert(sid,ctypes.byref(text)): raise ValueError('dfine_windows_migration_file_sid_unknown')
        try:return text.value
        finally:kernel.LocalFree(ctypes.cast(text,ctypes.c_void_p))
    finally:kernel.LocalFree(descriptor)


def replace_write_through(source,destination):
    if os.name!='nt': raise ValueError('dfine_windows_migration_windows_required')
    kernel=ctypes.WinDLL('kernel32',use_last_error=True);fn=kernel.MoveFileExW
    fn.argtypes=[wintypes.LPCWSTR,wintypes.LPCWSTR,wintypes.DWORD];fn.restype=wintypes.BOOL
    # Only one own-volume fixed destination, under the parent's common OS lock.
    if not fn(str(source),str(destination),1|8): raise OSError(ctypes.get_last_error(),'own_atomic_pointer_publish_failed')


def sequential_stream(path):
    """Read handle denies concurrent write/delete and requests cache read-ahead.

    This is a Windows sequential-cache hint, not Linux DONTNEED or an assertion
    that all system cache pages were evicted. Fresh host pressure checks remain.
    """
    import msvcrt
    kernel=ctypes.WinDLL('kernel32',use_last_error=True);create=kernel.CreateFileW
    create.argtypes=[wintypes.LPCWSTR,wintypes.DWORD,wintypes.DWORD,ctypes.c_void_p,wintypes.DWORD,wintypes.DWORD,wintypes.HANDLE]
    create.restype=wintypes.HANDLE;kernel.CloseHandle.argtypes=[wintypes.HANDLE];kernel.CloseHandle.restype=wintypes.BOOL
    handle=create(str(path),0x80000000,1,None,3,0x08000000|0x00200000,None)
    if handle in (None,ctypes.c_void_p(-1).value):raise OSError(ctypes.get_last_error(),'owned_sequential_read_open_failed')
    try:descriptor=msvcrt.open_osfhandle(int(handle),os.O_RDONLY|os.O_BINARY)
    except BaseException:kernel.CloseHandle(handle);raise
    return os.fdopen(descriptor,'rb',buffering=0)


class Monitor:
    def __init__(self,runtime,owner,cwd,*,contract,parent_guard,header):
        self.runtime,self.owner,self.cwd=runtime,owner,cwd;self.started=time.monotonic();self.checks=0
        self.last=self.started;self.max_gap=0.;self.first=None
        self.c,self.guard,self.header=contract,parent_guard,header;self.sequence=0;self.last_heartbeat=None;self.heartbeat_bytes=0
        parent_guard.validate_header(header)
        contract.require(header['child']=={k:owner[k] for k in ('pid','owner_sid','process_created_filetime')}
            and header['job_id']==owner['job_id'] and header['cwd']==str(cwd),'parent_guard_header_changed')
    def sample(self):
        now=time.monotonic()
        if now-self.started>900:raise ValueError('dfine_windows_migration_timeout')
        native=self.runtime.native_environment(self.owner,cpu_only=True)
        if self.first is None:self.first=native
        if native!=self.first:raise ValueError('dfine_windows_migration_native_control_changed')
        self.runtime.check_host(self.runtime.host_resources(self.cwd))
        path=self.cwd/'parent-control-heartbeat.json'
        raw=self.guard.read_heartbeat_snapshot(path,self.header);self.heartbeat_bytes+=len(raw)
        value=self.c.parse(raw);checked=time.monotonic()
        self.sequence=self.guard.validate_heartbeat(value,self.header,now=checked,previous_sequence=self.sequence)
        self.last_heartbeat=value;self.max_gap=max(self.max_gap,checked-now)
        if checked-now>5:raise ValueError('dfine_windows_migration_control_read_stall')
        self.last=checked;self.checks+=1
    def evidence(self):
        return {'header':self.header,'observed_sequence':self.sequence,'last_heartbeat':self.last_heartbeat,
            'direct_native_checks':self.checks,'maximum_direct_check_duration_seconds':self.max_gap,
            'inter_io_elapsed_is_resource_gap':False}


class Files:
    """Stable FD reads, own SID for input/output, one aggregate 64MiB/s budget."""
    def __init__(self,contract,monitor,owner,roots,*,clock=time.monotonic,sleep=time.sleep,sid_reader=owner_sid,replace=replace_write_through,opener=sequential_stream):
        self.c,self.monitor,self.owner,self.roots=contract,monitor,owner,tuple(Path(p).absolute() for p in roots)
        self.clock,self.sleep,self.sid_reader,self.replace,self.opener=clock,sleep,sid_reader,replace,opener
        self.started=clock();self.total=0;self.runtime_files=None;self.runtime_labels={};self.last_io=None;self.max_read_seconds=0.
        self.accounted_heartbeat_bytes=getattr(monitor,'heartbeat_bytes',0)
    def io_evidence(self):
        return {'last_operation':self.last_io,'maximum_read_call_seconds':self.max_read_seconds,'cause_determined':False}
    def read_block(self,path,before,stream,size,buffer=None):
        self.monitor.sample()
        label=self.runtime_labels.get(Path(path).absolute(),{'domain':'checkpoint','index':None,'relative':Path(path).name})
        start=self.clock();offset=stream.tell()
        self.last_io={**label,'operation':'read','expected_file_bytes':before.st_size,'offset':offset,'requested_bytes':size,
            'started_monotonic':start,'finished_monotonic':None,'duration_seconds':None,'returned_bytes':None}
        try:
            result=stream.read(size) if buffer is None else stream.readinto(buffer)
            self.last_io['returned_bytes']=len(result) if buffer is None else result
            return result
        finally:
            end=self.clock();duration=end-start;self.max_read_seconds=max(self.max_read_seconds,duration)
            self.last_io.update(finished_monotonic=end,duration_seconds=duration)
    def tick(self,size):
        self.monitor.sample();seen=getattr(self.monitor,'heartbeat_bytes',0)
        self.total+=size+seen-self.accounted_heartbeat_bytes;self.accounted_heartbeat_bytes=seen
        delay=self.total/self.c.RATE-(self.clock()-self.started)
        while delay>0:
            self.sleep(min(delay,.1));self.monitor.sample();seen=getattr(self.monitor,'heartbeat_bytes',0)
            self.total+=seen-self.accounted_heartbeat_bytes;self.accounted_heartbeat_bytes=seen
            delay=self.total/self.c.RATE-(self.clock()-self.started)
    def checked(self,path,*,directory=False):
        path=Path(path).absolute()
        for p in (path,*path.parents):
            s=p.lstat()
            if stat.S_ISLNK(s.st_mode) or getattr(s,'st_file_attributes',0)&0x400:raise ValueError('dfine_windows_migration_path_alias')
        s=path.stat()
        if not(stat.S_ISDIR(s.st_mode) if directory else stat.S_ISREG(s.st_mode) and s.st_nlink==1):
            raise ValueError('dfine_windows_migration_plain_identity_required')
        if any(path==root or path.is_relative_to(root) for root in self.roots):
            if self.sid_reader(path)!=self.owner:raise ValueError('dfine_windows_migration_file_owner_changed')
        return s
    def reader(self,path):
        path=Path(path);before=self.checked(path)
        if not 0<before.st_size<=self.c.LIMIT:raise ValueError('dfine_windows_migration_payload_limit')
        return Reader(path,self,before)
    def hash(self,path):
        h=hashlib.sha256()
        with self.reader(path) as stream:
            for block in iter(lambda:stream.read(1024**2),b''):h.update(block)
        return h.hexdigest()
    def bind_runtime(self,manifest_path,environment):
        """Allow empty hashing only for paths in the exact pinned inventory.

        The frozen runtime verifier still checks all inventory membership,
        hashes and identities. This adds no empty-checkpoint read permission.
        """
        environment=Path(environment).absolute();manifest_path=Path(manifest_path).absolute()
        if manifest_path!=environment/'installed-runtime-manifest.json':
            raise ValueError('dfine_windows_migration_runtime_manifest_path_changed')
        value=self.c.parse(self.raw(manifest_path,self.c.RUNTIME_SHA,8*1024**2))
        if (value.get('purpose')!='dfine_windows_private_runtime_inventory_v1' or value.get('schema_version')!=1
                or Path(value.get('environment','')).absolute()!=environment
                or Path(value.get('base_python_root','')).resolve()!=Path(sys.base_prefix).resolve()):
            raise ValueError('dfine_windows_migration_registered_runtime_required')
        paths={}
        labels={}
        for domain,root,rows in (('environment',environment,value.get('files')),('base_python',Path(value['base_python_root']).absolute(),value.get('base_python_files'))):
            if type(rows) is not list or not 0<len(rows)<=100000:
                raise ValueError('dfine_windows_migration_runtime_inventory_changed')
            for index,row in enumerate(rows):
                if type(row) is not dict or set(row)!={'path','bytes','sha256'} or type(row['path']) is not str:
                    raise ValueError('dfine_windows_migration_runtime_inventory_changed')
                relative=PurePosixPath(row['path']);path=root/Path(relative)
                if (relative.is_absolute() or str(relative)!=row['path'] or not relative.parts or '..' in relative.parts
                        or '\\' in row['path'] or ':' in row['path'] or path in paths
                        or type(row['bytes']) is not int or not 0<=row['bytes']<=self.c.LIMIT):
                    raise ValueError('dfine_windows_migration_runtime_inventory_changed')
                paths[path]=row['bytes']
                labels[path]={'domain':domain,'index':index,'relative':row['path']}
        self.runtime_files=paths;self.runtime_labels=labels
    def runtime_hash(self,path):
        """FD-hash registered runtime files, including actual zero-byte EOF."""
        path=Path(path).absolute()
        if self.runtime_files is None or path not in self.runtime_files:
            raise ValueError('dfine_windows_migration_runtime_path_not_registered')
        before=self.checked(path)
        if before.st_size!=self.runtime_files[path]:
            raise ValueError('dfine_windows_migration_runtime_size_changed')
        if before.st_size:return self.hash(path)
        self.tick(0);h=hashlib.sha256()
        # Do not derive the empty digest from lstat or the declared SHA alone:
        # open the same protected Reader, actually read EOF, recheck FD/path.
        with Reader(path,self,before) as stream:
            if stream.read(1)!=b'':raise ValueError('dfine_windows_migration_runtime_empty_file_changed')
        return h.hexdigest()
    def raw(self,path,expected=None,limit=16384):
        self.monitor.sample();raw=self.c.bounded_raw(path,expected,limit);self.checked(path);self.tick(len(raw));return raw
    def write(self,path,raw):
        path=Path(path);self.checked(path.parent,directory=True)
        with path.open('xb') as stream:
            self.tick(len(raw));stream.write(raw);stream.flush();os.fsync(stream.fileno())
        self.checked(path);return path
    def atomic(self,path,raw):
        path=Path(path)
        if path.exists() or path.is_symlink():raise ValueError('dfine_windows_migration_existing_pointer_preserved')
        temporary=path.with_name(path.name+'.'+uuid4().hex+'.tmp');self.write(temporary,raw)
        self.replace(temporary,path);self.checked(path)
        if self.raw(path)!=raw:raise ValueError('dfine_windows_migration_pointer_readback_changed')


class Reader(io.RawIOBase):
    def __init__(self,path,files,before):
        super().__init__();self.path,self.files,self.before=path,files,before;self.stream=files.opener(path)
        if key(os.fstat(self.stream.fileno()))!=key(before):self.stream.close();raise ValueError('dfine_windows_migration_open_identity_changed')
    def readable(self):return True
    def seekable(self):return True
    def tell(self):return self.stream.tell()
    def seek(self,offset,whence=0):return self.stream.seek(offset,whence)
    def read(self,size=-1):
        if size<0:size=self.before.st_size-self.tell()
        out=bytearray()
        while size:
            block=self.files.read_block(self.path,self.before,self.stream,min(size,1024**2))
            if not block:break
            self.files.tick(len(block));out.extend(block);size-=len(block)
        return bytes(out)
    def readinto(self,buffer):
        view=memoryview(buffer).cast('B');done=0
        while done<len(view):
            part=view[done:done+1024**2];n=self.files.read_block(self.path,self.before,self.stream,len(part),part)
            if not n:break
            self.files.tick(n);done+=n
        return done
    def close(self):
        if self.closed:return
        try:
            if key(os.fstat(self.stream.fileno()))!=key(self.before) or key(self.files.checked(self.path))!=key(self.before):
                raise ValueError('dfine_windows_migration_reader_changed')
        finally:self.stream.close();super().close()


class Writer(io.RawIOBase):
    def __init__(self,stream,files):self.stream,self.files=stream,files
    def writable(self):return True
    def tell(self):return self.stream.tell()
    def flush(self):
        if not self.stream.closed:self.stream.flush()
    def write(self,buffer):
        value=memoryview(buffer).cast('B');done=0
        if self.stream.tell()+len(value)>self.files.c.LIMIT:raise ValueError('dfine_windows_migration_serialized_payload_limit')
        while done<len(value):
            block=value[done:done+1024**2];self.files.tick(len(block));n=self.stream.write(block)
            if n!=len(block):raise ValueError('dfine_windows_migration_incomplete_payload_write')
            done+=n
        return done


def publish_generation(original,plan,torch,files,reference,folder,*,project,stage=lambda _:None):
    """Reload/equality first; immutable A5-shaped metadata; pointer last."""
    c=files.c; c.validate_plan(plan,project=project)
    folder=Path(folder)
    if folder.exists():raise ValueError('dfine_windows_migration_destination_must_be_absent')
    folder.mkdir();files.checked(folder,directory=True);store=folder/'checkpoints';store.mkdir();files.checked(store,directory=True)
    migrated,before=c.rebind_state(original,plan,torch,files.monitor,reference=reference,project=project);stage('state_rebound')
    generation='checkpoint-u00000450-'+uuid4().hex;payload=store/(generation+'.pth')
    with payload.open('xb') as stream:
        writer=Writer(stream,files);torch.save(migrated,writer);writer.flush();os.fsync(stream.fileno())
    files.checked(payload);stage('payload_flushed');pin=files.hash(payload);size=payload.stat().st_size
    with files.reader(payload) as stream:reloaded=torch.load(stream,map_location='cpu',weights_only=True)
    equality=c.verify_reload(original,migrated,reloaded,plan,torch,files.monitor,reference=reference,project=project)
    if files.hash(payload)!=pin:raise ValueError('dfine_windows_migration_serialized_payload_changed_after_reload')
    if torch.cuda.is_initialized() or torch.serialization.get_safe_globals()!=[]:raise ValueError('dfine_windows_migration_cuda_or_safe_globals_changed')
    stage('cpu_reload_equal')
    attestation={'schema_version':1,'purpose':c.PURPOSE,'plan_sha256':c.fingerprint(plan),'source_payload_sha256':c.SOURCE_SHA,
        'old_binding':plan['old_binding'],'new_binding':plan['new_binding'],'state_equality':equality,
        'mathematical_worker_sha256':c.A5_SHA,'publication_source_sha256':plan['migration_worker_sha256'],
        'rng_restored':False,'training_resume_authorized':False,'backend_training_bitwise_identity_claimed':False}
    attestation_raw=c.canonical(attestation);files.write(folder/'binding-migration-attestation.json',attestation_raw);stage('attestation_flushed')
    shared={'schema_version':1,'checkpoint_protocol':c.PROTOCOL,'generation_id':generation,'settings_sha256':c.SETTINGS_SHA,
        **c.PROGRESS,'gradients_pending':False,'publication_source_sha256':plan['migration_worker_sha256'],
        'migration_attestation_sha256':c.digest(attestation_raw),**c.PRECISION}
    side={**shared,'path':payload.name,'sha256':pin,'bytes':size,'binding':plan['new_binding'],'purpose':'training'}
    side_raw=c.canonical(side);side_path=store/(generation+'.receipt.json');files.write(side_path,side_raw);stage('receipt_flushed')
    def rel(suffix,raw):return {'path':'checkpoints/'+generation+suffix,'sha256':c.digest(raw),'bytes':len(raw)}
    commit={**shared,'purpose':'dfine_training_checkpoint_commit_v1','payload':{'path':'checkpoints/'+payload.name,'sha256':pin,'bytes':size},
        'receipt':rel('.receipt.json',side_raw),'previous_commit':None,'binding_sha256':c.fingerprint(plan['new_binding'])}
    commit_raw=c.canonical(commit);commit_path=store/(generation+'.commit.json');files.write(commit_path,commit_raw);stage('commit_flushed')
    pointer={'schema_version':1,'purpose':'dfine_training_checkpoint_pointer_v1','checkpoint_protocol':c.PROTOCOL,'selection':'latest',
        'generation_id':generation,'commit':rel('.commit.json',commit_raw)}
    pointer_path=folder/'latest.checkpoint.json';stage('before_pointer');files.atomic(pointer_path,c.canonical(pointer));stage('pointer_published')
    records={name:c.record(path,files.raw(path)) for name,path in [('checkpoint_pointer',pointer_path),('checkpoint_commit',commit_path),('checkpoint_receipt',side_path)]}
    return {'path':str(payload),'sha256':pin,'bytes':size,'binding':plan['new_binding'],'settings_sha256':c.SETTINGS_SHA,
        **c.PROGRESS,'purpose':'training','gradients_pending':False,'checkpoint_protocol':c.PROTOCOL,**c.PRECISION,
        'receipt':{k:records['checkpoint_receipt'][k] for k in ('path','sha256')},
        'commit':{k:records['checkpoint_commit'][k] for k in ('path','sha256')},
        'pointer':{k:records['checkpoint_pointer'][k] for k in ('path','sha256')}},records,equality


def run(manifest_path,contract_sha):
    global _FILES
    cwd=Path.cwd().absolute();project=Path(__file__).resolve().parents[1]
    if (os.name!='nt' or not sys.flags.isolated or not sys.flags.no_site or not sys.flags.dont_write_bytecode
            or manifest_path!=cwd/'manifest.json' or cwd.parent!=project/'runtime/dfine-windows-checkpoint-migration-v5'):
        raise ValueError('dfine_windows_migration_owned_isolated_startup_required')
    phase('owned_cpu_startup')
    raw=(project/'mnc_harness/dfine_windows_checkpoint_migration_v5.py').read_bytes()
    if hashlib.sha256(raw).hexdigest()!=contract_sha:raise ValueError('dfine_windows_migration_contract_source_changed')
    c=ModuleType('_windows_migration_contract');c.__file__=str(project/'mnc_harness/dfine_windows_checkpoint_migration_v5.py')
    sys.modules[c.__name__]=c;exec(compile(raw,c.__file__,'exec'),c.__dict__)
    manifest=c.parse(c.bounded_raw(manifest_path));registration=manifest['registration'];c.validate_registration(registration,project=project)
    if c.digest(c.bounded_raw(__file__,limit=512*1024))!=registration['sources']['worker']['sha256']:
        raise ValueError('dfine_windows_migration_worker_source_changed')
    # All code is verified before it is imported; no .pth/site execution.
    modules={}
    for name,relative in [('runtime','mnc_harness/dfine_windows_runtime.py'),('reference','mnc_harness/dfine_checkpoint_migration.py'),
            ('lab','mnc_harness/dfine_observability_recovery.py'),('guard','mnc_harness/lab_owned_worker_reap_guard.py'),
            ('parent_guard','mnc_harness/dfine_windows_parent_guard.py')]:
        modules[name]=c.load_verified(project/relative,c.FROZEN_SOURCES[relative],'_windows_migration_'+name)
    # Pin the package initializer and native ownership code before the runtime
    # imports process_runner. No incidental project package execution is trusted.
    for relative,pin in c.FROZEN_SOURCES.items():c.bounded_raw(project/relative,pin,512*1024)
    sys.path.insert(0,str(project))
    for name in ('fit_contract','transfer_parent'):
        p=registration['sources'][name];modules[name]=c.load_verified(project/p['path'],p['sha256'],'_windows_migration_'+name)
    runtime=modules['runtime'];owner=c.parse(c.bounded_raw(cwd/'owner-context.json'))
    header=manifest['parent_guard'];c.require(header['parent_source_sha256']==registration['sources']['parent']['sha256']
        and header['registration_sha256']==c.fingerprint(registration),'parent_guard_registered_source_changed')
    monitor=Monitor(runtime,owner,cwd,contract=c,parent_guard=modules['parent_guard'],header=header);monitor.sample();runtime.verify_base_python()
    phase('native_cpu_controls_verified')
    files=Files(c,monitor,owner['owner_sid'],[cwd,project/'runtime/dfine-development/local-windows-source-450-v1/payload'])
    _FILES=files
    lab_raw=files.raw(cwd/'lab450-cpu-report.json',c.CPU_REPORT_SHA,8*1024**2)
    source=c.qualified_lab_source(lab_raw,contract=modules['lab'],guard=modules['guard'])
    ledger_path=project/'qa-output/dfine-lab-training-v3/runs'/c.IDENTITY/'run.json'
    ledger_before=files.raw(ledger_path,c.LAB_LEDGER_SHA,2*1024**2);c.validate_history(ledger_before,source)
    fit_raw=files.raw(cwd/'fresh-windows-fit.json',registration['fresh_fit_report']['sha256'],8*1024**2)
    transfer_raw=files.raw(cwd/'protected-transfer.json',registration['transfer_report']['sha256'],8*1024**2)
    plan=c.make_plan(source,fit_raw,transfer_raw,registration,fit_validator=modules['fit_contract'].validate_actual_fit_report,
        transfer_validator=modules['transfer_parent'].validate_actual_transfer_report,project=project)
    if plan!=manifest['plan']:raise ValueError('dfine_windows_migration_plan_not_independently_rederived')
    phase('actual_lab_fit_transfer_proofs_verified')
    env=project/'runtime/environments/dfine-cuda-cp312-v1'
    files.bind_runtime(env/'installed-runtime-manifest.json',env);runtime.file_hash=files.runtime_hash
    phase('whole_runtime_before')
    before=runtime.verify_runtime(env/'installed-runtime-manifest.json',c.RUNTIME_SHA,env)
    path=Path(plan['local_checkpoint']['path']);source_before=key(files.checked(path))
    phase('source_payload_sha_before')
    if path.stat().st_size!=c.SOURCE_BYTES or files.hash(path)!=c.SOURCE_SHA:raise ValueError('dfine_windows_migration_source_payload_changed')
    if any(n=='torch' or n.startswith('torch.') for n in sys.modules):raise ValueError('dfine_windows_migration_torch_preloaded')
    sys.path.insert(0,str(env/'Lib/site-packages'))
    import torch
    # Pinned Torch imports two nested-tensor defaults. Remove the user-added
    # allowlist; never add a global or fall back to unsafe pickle.
    torch.serialization.clear_safe_globals()
    if (torch.__version__!='2.9.1+cu128' or not Path(torch.__file__).resolve().is_relative_to(env/'Lib/site-packages')
            or torch.cuda.is_initialized() or torch.serialization.get_safe_globals()!=[]):
        raise ValueError('dfine_windows_migration_cpu_weights_only_torch_required')
    torch.set_num_threads(4);torch.set_num_interop_threads(1)
    phase('source_weights_only_cpu_load')
    with files.reader(path) as stream:original=torch.load(stream,map_location='cpu',weights_only=True)
    durable,records,equality=publish_generation(original,plan,torch,files,modules['reference'],cwd/'training',project=project,stage=phase)
    del original
    import gc;gc.collect()
    phase('source_payload_sha_after')
    if files.hash(path)!=c.SOURCE_SHA or key(files.checked(path))!=source_before:raise ValueError('dfine_windows_migration_original_payload_changed_after')
    phase('whole_runtime_after')
    after=runtime.verify_runtime(env/'installed-runtime-manifest.json',c.RUNTIME_SHA,env);monitor.sample()
    if files.raw(ledger_path,c.LAB_LEDGER_SHA,2*1024**2)!=ledger_before:
        raise ValueError('dfine_windows_migration_original_run_history_changed_after')
    if before!=after or torch.cuda.is_initialized() or torch.serialization.get_safe_globals()!=[]:
        raise ValueError('dfine_windows_migration_runtime_or_cuda_changed_after')
    result={'schema_version':1,'purpose':c.PURPOSE,'state':'windows_checkpoint_migrated_and_cpu_reloaded','training_run_id':c.RUN,
        'plan_sha256':c.fingerprint(plan),'old_binding':plan['old_binding'],'new_binding':plan['new_binding'],**c.PROGRESS,**c.PRECISION,
        'checkpoint_protocol':c.PROTOCOL,'state_equality':equality,'durable_checkpoint':durable,**records,
        'runtime_prepost':{'before':before,'after':after},'native_controls_before':monitor.first,'native_controls_after':runtime.native_environment(owner,cpu_only=True),
        'parent_guard':monitor.evidence(),'io_diagnostic':files.io_evidence(),
        'source_sha256_before':c.SOURCE_SHA,'source_sha256_after':c.SOURCE_SHA,'torch_cpu_imported':True,
        'source_run_ledger_sha256_before':c.LAB_LEDGER_SHA,'source_run_ledger_sha256_after':c.LAB_LEDGER_SHA,
        'io_policy':{'aggregate_read_write_bytes_per_second':c.RATE,'actual_io_bytes':files.total,'checks':monitor.checks,'max_gap_seconds':monitor.max_gap,
            'windows_sequential_read_hint':True,'linux_dontneed_claimed':False},
        'storage_policy':'file_fsync_then_atomic_MoveFileExW_WRITE_THROUGH_pointer_v1',
        **{k:False for k in ('gpu_used','gpu_queried','model_constructed','optimizer_constructed','rng_restored','training_started',
            'original_files_modified','run_ledger_modified','training_resume_authorized','backend_training_bitwise_identity_claimed','power_loss_directory_durability_claimed')}}
    c.validate_result(result,plan);phase('completed_cpu_state_equality');files.write(cwd/'migration-result.json',c.canonical(result));return result


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--execute',action='store_true')
    p.add_argument('--manifest',type=Path);p.add_argument('--contract-sha256');a=p.parse_args(argv)
    if not a.execute:print(json.dumps({'state':'not_executed','torch_imported':False,'gpu_used':False}));return 0
    try:run(a.manifest.absolute(),a.contract_sha256);return 0
    except BaseException as error:
        code=str(error) if type(error) is ValueError and re.fullmatch(r'dfine_windows_migration_[a-z0-9_]+',str(error)) else None
        failure={'state':'windows_migration_not_qualified','error_type':type(error).__name__,'error_code':code,
            'diagnostic':diagnostic(error),'training_resume_authorized':False,'gpu_used':False,'original_files_modified':False}
        try:
            with (Path.cwd()/'migration-failure.json').open('x',encoding='utf8') as stream:json.dump(failure,stream)
        except OSError:pass
        return 1


if __name__=='__main__':raise SystemExit(main())
