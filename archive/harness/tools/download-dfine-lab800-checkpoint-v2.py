"""Fixed local byte-only downloader and its separately guarded remote FD role."""
from __future__ import annotations
import argparse,base64,hashlib,json,os,platform,re,shlex,stat,sys,time,traceback
from pathlib import Path
from types import ModuleType
from dataclasses import asdict

PROJECT=Path(__file__).resolve().parents[1]
PAYLOAD='/tmp/mnc-harness-1015/00000000-0000-4000-8000-a56b2331b467/training/checkpoints/checkpoint-u00000800-af5c51a571784fa8adaaaeceabab254a.pth'
SHA='0f0316de9525b942b09e92d5d62e78a7b0428d075e6e7c3442a6e832573740c2'
SIZE=751602840;RATE=16*1024**2

def require(ok,code):
    if ok is not True:raise ValueError('lab800_transfer_'+code)

def canonical(v):return json.dumps(v,sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False).encode()
def identity(s):return {'device':s.st_dev,'inode':s.st_ino,'uid':s.st_uid,'mode':format(stat.S_IMODE(s.st_mode),'04o'),'nlink':s.st_nlink,'regular_file':stat.S_ISREG(s.st_mode)}
def fullkey(s):return [s.st_dev,s.st_ino,s.st_uid,s.st_mode,s.st_nlink,s.st_size,s.st_mtime_ns,s.st_ctime_ns]

def hash_open_payload(stream,*,expected_bytes,expected_sha256,check,clock=time.monotonic,sleep=time.sleep,rate=RATE):
    """Reviewed streaming math, with the real FD/path/owner check each chunk."""
    stream.seek(0);h=hashlib.sha256();done=0;begin=clock();check()
    while done<expected_bytes:
        check();block=stream.read(min(256*1024,expected_bytes-done))
        require(type(block) is bytes and bool(block),'short_payload')
        h.update(block);done+=len(block);check()
        delay=done/rate-(clock()-begin)
        if delay>0:sleep(delay)
    require(not stream.read(1),'extra_payload');check()
    require(h.hexdigest()==expected_sha256,'payload_full_hash_changed');return h.hexdigest()

def artifact_source(cuda):
    return cuda.COMMON+"\nfolder=pathlib.Path(c['cwd']);directory(folder);p=folder/c['artifact_name']\nif not p.exists(): print(json.dumps({'missing':True}))\nelse:\n raw=content(p,65536);print(json.dumps({'missing':False,'sha256':hashlib.sha256(raw).hexdigest(),'value':json.loads(raw)}))\n"

def remote_FD(context_sha,*,clock=time.monotonic,sleep=time.sleep):
    """Only called inside the pinned3aa CPU Job, never an unguarded SSH helper."""
    require(os.name=='posix' and os.getuid()==1015 and sys.flags.isolated and sys.flags.no_site
        and sys.dont_write_bytecode,'remote_private_nosite_UID_required')
    cwd=Path.cwd();require(cwd.parent==Path('/tmp/mnc-harness-1015'),'fixed_remote_root_required')
    for path in (cwd,cwd.parent):
        st=path.lstat();require(stat.S_ISDIR(st.st_mode) and st.st_uid==1015 and stat.S_IMODE(st.st_mode)==0o700,'remote_directory_required')
    def small(path,limit,sha=None):
        st=path.lstat();require(stat.S_ISREG(st.st_mode) and st.st_uid==1015 and st.st_nlink==1
            and stat.S_IMODE(st.st_mode)==0o600 and 0<st.st_size<=limit,'private_control_required')
        with os.fdopen(os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK),'rb') as stream:
            require(fullkey(os.fstat(stream.fileno()))==fullkey(st),'control_FD_changed');raw=stream.read(limit+1)
            require(fullkey(os.fstat(stream.fileno()))==fullkey(st),'control_FD_changed')
        require(fullkey(path.lstat())==fullkey(st) and len(raw)==st.st_size and (sha is None or hashlib.sha256(raw).hexdigest()==sha),'control_bytes_changed')
        return json.loads(raw)
    request=small(cwd/'remote-context.json',65536,context_sha);context=request['transfer_context'];payload=context['plan']['payload']
    require(payload['remote_path']==PAYLOAD and payload['sha256']==SHA and payload['bytes']==SIZE
        and request['job_id']==cwd.name,'exact_source800_required')
    path=Path(PAYLOAD)
    for node in path.parents:
        if node==Path('/tmp'):break
        st=node.lstat();require(stat.S_ISDIR(st.st_mode) and st.st_uid==1015 and stat.S_IMODE(st.st_mode)==0o700,'source_directory_required')
    initial=path.lstat();require(identity(initial)==context['payload_identity'] and initial.st_size==SIZE,'source_identity_changed')
    group=Path('/proc/self/cgroup').read_text().strip().split(':',2)[-1]
    require(group.endswith('/mnc-harness-'+cwd.name+'.service'),'remote_CPU_unit_required')
    # Independent guard still monitors real host, members, CPU/RAM and lease.
    require(platform.machine()=='x86_64' and len(os.sched_getaffinity(0))==4
        and os.getpriority(os.PRIO_PROCESS,0)==19,'fixed_remote_CPU_controls_required')
    libc=__import__('ctypes').CDLL(None,use_errno=True)
    require(libc.syscall(251,1,0,3<<13)==0 and libc.syscall(252,1,0)==3<<13,'idle_IO_required')
    started=clock()
    def boundary():require(clock()-started<=520,'remote_FD_deadline')
    def publish(name,value):
        target=cwd/name;temp=cwd/(name+'.'+str(os.getpid())+'.tmp');require(not target.exists(),'control_already_published')
        with os.fdopen(os.open(temp,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600),'wb') as out:
            out.write(canonical(value));out.flush();os.fsync(out.fileno())
        require(not target.exists(),'control_already_published');os.replace(temp,target)
    with os.fdopen(os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK),'rb') as stream:
        require(fullkey(os.fstat(stream.fileno()))==fullkey(initial),'payload_FD_changed')
        def whole():
            def check():
                boundary();require(fullkey(os.fstat(stream.fileno()))==fullkey(initial)
                    and fullkey(path.lstat())==fullkey(initial),'payload_FD_or_path_changed')
            return hash_open_payload(stream,expected_bytes=SIZE,expected_sha256=SHA,check=check,clock=clock,sleep=sleep)
        first=whole();publish('remote-before.json',{'job_id':cwd.name,'sha256':first,'bytes':SIZE,'stat_key':fullkey(initial)})
        while not (cwd/'download-done.json').exists():
            boundary();require(fullkey(path.lstat())==fullkey(initial)
                and fullkey(os.fstat(stream.fileno()))==fullkey(initial),'retained_FD_changed');sleep(.1)
        done=small(cwd/'download-done.json',4096)
        require(done=={'job_id':cwd.name,'download_sha256':SHA,'bytes':SIZE},'download_completion_changed')
        second=whole()
        value={'state':'owned_FD_fullhash_before_and_after_verified','job_id':cwd.name,
            'source_registration_sha256':hashlib.sha256(canonical(request['source_registration'])).hexdigest(),
            'path':PAYLOAD,'bytes':SIZE,'sha256_before':first,'sha256_after':second,'payload_identity':identity(initial),
            'same_open_FD_retained':True,'before_stat_key':fullkey(initial),'after_stat_key':fullkey(os.fstat(stream.fileno())),
            'rate_limit_bytes_per_second':RATE,'checkpoint_deserialized':False,'GPU_used':False,'source_modified':False}
        publish('remote-after.json',value)
    return 0

def local_download(request_sha):
    require(sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode,'private_nosite_required')
    cwd=Path.cwd();raw=(cwd/'request.json').read_bytes();require(len(raw)<=256*1024 and hashlib.sha256(raw).hexdigest()==request_sha,'request_pin_changed')
    request=json.loads(raw);source=PROJECT/'tools/run-dfine-lab800-checkpoint-transfer-v2.py';body=source.read_bytes()
    require(hashlib.sha256(body).hexdigest()==request['parent_sha256'],'parent_source_changed')
    sys.path.insert(0,str(PROJECT));sys.path.insert(1,str(PROJECT/'.venv/Lib/site-packages'))
    parent=ModuleType('_fixed_LAB800_local_parent');parent.__file__=str(source);sys.modules[parent.__name__]=parent;exec(compile(body,str(source),'exec'),parent.__dict__)
    parent.load_contract();c=parent.c
    require(cwd.parent==parent.ROOT and request['job_id']==cwd.name,'fixed_owned_directory_required')
    owner=c.parse(c.read(cwd/'owner-context.json',16384));native_before=c.native_owner(owner)
    context=parent.owned_child_context(request)
    old=context['old'];require({name:old.importlib.metadata.version(name) for name in old.VERSIONS}==old.VERSIONS,'SSH_dependencies_changed')
    cuda=c.load(('tools/run-lab-cuda-smoke.py',old.SOURCES['tools/run-lab-cuda-smoke.py']),'_LAB800_fixed_SSH')
    guard=c.load(c.CPU_GUARD,'_LAB800_remote_CPU_guard');utility=c.load(c.UTILITY,'_LAB800_cleanup_utility')
    client=sftp=channel=None;spec=None;remote_clean=False;leaf=None;error=None;status=1;audits=[]
    try:
        client=cuda.connect();require(cuda.remote_json(client,cuda.SETUP)=={'own_uid':1015,'root':cuda.ROOT,'python_sha256':cuda.PYTHON_SHA,'python_version':[3,10,12],'isolated':True,'no_site':True},'remote_platform_changed')
        spec=parent.remote_spec(context,cwd.name,guard,cuda);folder=spec.cwd
        remote_request={'job_id':cwd.name,'transfer_context':context['transfer_context'],'source_registration':context['source_registration']}
        documents={'lab_owned_worker_reap_guard.py':c.raw(c.CPU_GUARD),'lab800-byte-worker.py':Path(__file__).read_bytes(),
            'remote-context.json':c.canonical(remote_request),'spec.json':c.canonical(asdict(spec))}
        sftp=client.open_sftp();sftp.mkdir(folder,mode=0o700)
        for name,body in documents.items():
            with sftp.file(folder+'/'+name,'wx') as out:sftp.chmod(folder+'/'+name,0o600);out.write(body)
        channel=client.get_transport().open_session(timeout=10)
        channel.exec_command(shlex.join(['env','XDG_RUNTIME_DIR=/run/user/1015','DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/1015/bus',*guard.systemd_launch_arguments(spec,folder+'/spec.json')]))
        last=[0.];started=time.monotonic()
        def lease():
            c.native_owner(owner)
            if time.monotonic()-last[0]>=.5:channel.sendall(b'lease\n');last[0]=time.monotonic()
            require(time.monotonic()-started<c.REMOTE_SECONDS+10,'remote_guard_deadline')
            if channel.exit_status_ready():require(channel.recv_exit_status()==0,'remote_CPU_guard_failed')
        def artifact(name,missing=False):
            value=cuda.remote_json(client,artifact_source(cuda),{**cuda.audit_constants(spec),'artifact_name':name},timeout=5,limit=131072)
            if value['missing']:
                require(missing,'remote_artifact_missing');return None
            require(c.digest(c.canonical(value['value']))==value['sha256'],'remote_artifact_raw_hash_changed');return value['value']
        while True:
            lease();ready=artifact('remote-before.json',True)
            if ready is not None:break
            time.sleep(.1)
        require(ready['job_id']==cwd.name and ready['sha256']==c.PAYLOAD_SHA and ready['bytes']==c.PAYLOAD_BYTES,'remote_hash_before_required')
        def observe(phase):
            lease();return cuda.remote_json(client,c.remote_observation_source(),{**context['transfer_context'],'verify_python_hash':phase in ('before','after')},timeout=5,limit=65536)
        def host(remaining):lease();c.check_host(c.host_resources(cwd),remaining=remaining)
        part=cwd/('checkpoint-'+cwd.name+'.part');proof=c.transfer(client,context['transfer_context'],part,observe=observe,host_check=host)
        marker=c.canonical({'job_id':cwd.name,'download_sha256':proof['sha256'],'bytes':proof['bytes']})
        with sftp.file(folder+'/download-done.tmp','wx') as out:sftp.chmod(folder+'/download-done.tmp',0o600);out.write(marker)
        sftp.rename(folder+'/download-done.tmp',folder+'/download-done.json')
        while not channel.exit_status_ready():lease();time.sleep(.05)
        require(channel.recv_exit_status()==0,'remote_CPU_guard_failed');fdproof=artifact('remote-after.json')
        c.validate_FD_proof(fdproof,context,job=cwd.name)
        # Physical remote cleanup twice, with fresh raw typed evidence.
        audits=[]
        for _ in range(2):
            a=cuda.remote_json(client,cuda.POST_AUDIT,cuda.audit_constants(spec),timeout=10,limit=2*1024**2)
            require(utility.cleanup(cuda,a,spec).get('cleanup_verified') is True,'remote_CPU_cleanup_unverified');audits.append(a)
        remote_clean=True;c.unchanged(context);native_after=c.native_owner(owner);require(native_after==native_before,'native_controls_changed')
        published=c.publish(part,context['transfer_context']['plan']['payload']['local_destination'],proof)
        leaf={'state':'readonly_LAB800_checkpoint_bytes_verified','source_registration':context['source_registration'],'stream':proof,
            'remote_FD_proof':fdproof,'remote_guard_job_id':cwd.name,'remote_spec':asdict(spec),'remote_audits':audits,
            'published':published,'native_controls_before':native_before,'native_controls_after':native_after,
            'checkpoint_deserialized':False,'model_imported':False,'gpu_used':False,'remote_source_files_modified':False,
            'training_ledger_modified':False,'binding_migrated':False,'parent_metadata_route':c.METADATA_ROUTE,
            'prepared_metadata_sha256':c.digest(c.canonical(request['prepared_metadata']))};status=0
    except BaseException as failure:
        error={'error_type':type(failure).__name__,'error_code':str(failure) if type(failure) is ValueError and re.fullmatch('(?:lab800_transfer|checkpoint_transfer)_[a-zA-Z0-9_]+',str(failure)) else None}
    finally:
        if channel is not None:
            try:channel.shutdown_write();channel.close()
            except Exception:remote_clean=False
        if client is not None and spec is not None and not remote_clean:
            try:
                deadline=time.monotonic()+20;audits=[]
                while time.monotonic()<deadline:
                    a=cuda.remote_json(client,cuda.POST_AUDIT,cuda.audit_constants(spec),timeout=10,limit=2*1024**2)
                    if utility.cleanup(cuda,a,spec).get('cleanup_verified') is True:
                        audits.append(a)
                        if len(audits)==2:remote_clean=True;break
                    else:audits=[]
                    time.sleep(.25)
            except BaseException:remote_clean=False
        if sftp is not None:
            try:sftp.close()
            except Exception:remote_clean=False
        closed=client is None
        if client is not None:
            try:transport=client.get_transport();client.close();closed=transport is None or not transport.is_active()
            except BaseException:closed=False
        if leaf is not None:leaf.update(ssh_connection_closed=closed,remote_cleanup_verified=remote_clean);c.write_new(cwd/'transfer-result.json',leaf)
        if error is not None:
            error.update(ssh_connection_closed=closed,remote_cleanup_verified=remote_clean,
                remote_guard_job_id=cwd.name,remote_spec=asdict(spec) if spec is not None else None,remote_audits=audits)
            c.write_new(cwd/'transfer-failure.json',error)
        if not (closed and remote_clean):status=1
    return status

def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--execute',action='store_true');p.add_argument('--request-sha256');p.add_argument('--remote-hash',action='store_true');p.add_argument('--context-sha256');a=p.parse_args(argv)
    if a.remote_hash:return remote_FD(a.context_sha256)
    if not a.execute:print(json.dumps({'state':'not_executed','model_imported':False,'gpu_used':False}));return 0
    try:return local_download(a.request_sha256)
    except BaseException as error:
        # An early bootstrap failure has no remote-cleanup authority. Preserve a
        # bounded static diagnostic instead of losing all child evidence.
        code=str(error) if type(error) is ValueError else None
        if code is not None and not re.fullmatch('(?:lab800_transfer|checkpoint_transfer|dfine)_[A-Za-z0-9_]{1,140}',code):code=None
        frames=[]
        for row in traceback.extract_tb(error.__traceback__):
            where=Path(row.filename).resolve()
            if where.is_relative_to(PROJECT):frames.append({'source':where.name,'function':row.name,'line':row.lineno})
        target=Path.cwd()/'transfer-failure.json'
        if not target.exists():
            value={'error_type':type(error).__name__,'error_code':code,'frames':frames[-12:],
                'bootstrap_failed_before_transfer_body':True,'remote_cleanup_verified':False,'ssh_connection_closed':None}
            with target.open('xb') as stream:stream.write(canonical(value));stream.flush();os.fsync(stream.fileno())
        if isinstance(error,(KeyboardInterrupt,SystemExit)):raise
        return 1

if __name__=='__main__':raise SystemExit(main())
