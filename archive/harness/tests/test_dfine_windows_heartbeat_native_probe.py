"""Opt-in, fixed tiny Windows file-I/O probe. No ML, Job or admission proof.

Only Root enables MNC_RUN_DFINE_HEARTBEAT_NATIVE_PROBE=1. The default test
collection never calls native APIs or starts threads. Retain own UUID files.
"""
from __future__ import annotations
import ast
from copy import deepcopy
import hashlib
import json
import os
from pathlib import Path
import re
import sys
import threading
import time
from types import ModuleType
from uuid import uuid4

import pytest

PROJECT=Path(__file__).resolve().parents[1]
GUARD=PROJECT/'mnc_harness/dfine_windows_parent_guard.py'
GUARD_SHA='9490b9cedae37349080fdc0b3ef5bf83398a25479c154e03fd7e19c3e5d8d4b8'
WRITER=PROJECT/'tools/run-dfine-windows-checkpoint-migration-v4.py'
WRITER_SHA='626db754ae6926aa43890697f898078d93398119e32f4134bc0ff4e3a9240276'
FLAG='MNC_RUN_DFINE_HEARTBEAT_NATIVE_PROBE'
ALLOWED={Path(__file__).name,GUARD.name,WRITER.name,'pathlib.py'}


def digest(raw):return hashlib.sha256(raw).hexdigest()
def fixed_module(path,pin,name):
    raw=path.read_bytes()
    if len(raw)>512*1024 or digest(raw)!=pin:raise ValueError('dfine_heartbeat_probe_frozen_source_changed')
    value=ModuleType(name);value.__file__=str(path);sys.modules[name]=value
    exec(compile(raw,str(path),'exec'),value.__dict__);return value


def writer_line_phases():
    raw=WRITER.read_bytes()
    if digest(raw)!=WRITER_SHA:raise ValueError('dfine_heartbeat_probe_frozen_writer_changed')
    fn=next(n for n in ast.parse(raw).body if isinstance(n,ast.FunctionDef) and n.name=='write')
    value={}
    for node in fn.body:
        label='canonicalize_and_temporary_path'
        if isinstance(node,ast.With):label='open_write_flush_fsync_close'
        elif any(isinstance(n,ast.Call) and isinstance(n.func,ast.Attribute) and n.func.attr=='replace' for n in ast.walk(node)):
            label='atomic_replace'
        for line in range(node.lineno,node.end_lineno+1):value[line]=label
    return value


def exception_record(error,operation):
    allowed_operations={'initialize','held_reader_publish','post_close_publish','concurrent_read','concurrent_publish','artifact_inventory','worker'}
    if operation not in allowed_operations:operation='worker'
    frames=[];writer_phase=None;tb=error.__traceback__;mapping=writer_line_phases()
    while tb:
        code=tb.tb_frame.f_code;source=Path(code.co_filename).name;function=code.co_name
        if source in ALLOWED and re.fullmatch(r'[A-Za-z_<>][A-Za-z0-9_<>.]{0,79}',function):
            frames.append({'source':source,'function':function,'line':tb.tb_lineno})
            if source==WRITER.name and function=='write':writer_phase=mapping.get(tb.tb_lineno,'writer_other')
        tb=tb.tb_next
    def number(name):
        value=getattr(error,name,None);return value if type(value) is int and 0<=value<=65535 else None
    return {'operation':operation,'exception_type':type(error).__name__ if re.fullmatch(r'[A-Za-z_][A-Za-z0-9_]{0,79}',type(error).__name__) else 'OtherException',
        'errno':number('errno'),'winerror':number('winerror'),'writer_phase':writer_phase,'frames':frames[-8:],
        'raw_message_saved':False,'exception_arguments_saved':False}


def write_attempt(writer,path,value,operation):
    try:writer.write(path,value);return None
    except Exception as error:return exception_record(error,operation)


@pytest.mark.skipif(os.environ.get(FLAG)!='1',reason='Root-only opt-in native file-I/O diagnostic')
def test_actual_frozen_heartbeat_reader_and_atomic_writer(tmp_path):
    assert os.name=='nt','The explicit native diagnostic requires Windows.'
    guard=fixed_module(GUARD,GUARD_SHA,'_actual_heartbeat_probe_guard')
    writer=fixed_module(WRITER,WRITER_SHA,'_actual_heartbeat_probe_writer')
    job=str(uuid4());cwd=tmp_path/job;cwd.mkdir();target=cwd/'parent-control-heartbeat.json'
    result={'schema_version':1,'purpose':'actual_windows_atomic_heartbeat_file_io_probe_v1','probe_id':job,'cwd':str(cwd),
        'guard_sha256':GUARD_SHA,'writer_sha256':WRITER_SHA,'fixture_identity_and_native_resource_facts':True,
        'native_job_exercised':False,'resource_admission_proven':False,'migration_qualified':False,
        'original_migration_failure_cause_proven':False,'torch_imported':False,'gpu_used':False,'ssh_network_used':False,
        'reader_iterations':0,'published_versions':0,'errors':[],'phase':'not_started','duration_seconds':None}
    stop=threading.Event();lock=threading.Lock();reader_holder=[]
    def record(error):
        if error is not None:
            with lock:
                if len(result['errors'])<8:result['errors'].append(error)
            stop.set()
    def run():
        started=time.monotonic();reader=None
        try:
            seed=cwd/'owner-seed.bin';seed.write_bytes(b'owned UUID file-I/O fixture')
            with guard._heartbeat_stream(seed) as stream:sid=guard._stream_owner_sid(stream)
            # These identities/native values are explicitly synthetic. Only
            # the Windows file handles, FD SID, bytes and sharing are actual.
            header=guard.make_header(job_id=job,cwd=cwd,owner={'pid':102,'owner_sid':sid,'process_created_filetime':202},
                parent_identity={'pid':101,'owner_sid':sid,'process_created_filetime':201},parent_source_sha256=WRITER_SHA,
                registration_sha256=digest(b'explicit native-file-I/O diagnostic fixture; no Job authority'),controls={'cpu_affinity_mask':15})
            def value(sequence):
                now=time.monotonic()
                return {'schema_version':1,'purpose':guard.PURPOSE,'header':header,'sequence':sequence,'sampled_monotonic':now,
                    'sample_duration_seconds':0.,'observed_max_gap_seconds':0.,
                    'native_controls':{'job_limit_flags':0x2300,'process_memory_max_bytes':guard.MEMORY,'job_memory_max_bytes':guard.MEMORY,
                        'members':[dict(header['child'],cpu_affinity_mask=15,priority_class_value=0x4000)]},
                    'host':{'available_ram_bytes':8*1024**3,'disk_free_bytes':32*1024**3,'observed_monotonic':now}}
            result['phase']='initialize';record(write_attempt(writer,target,value(1),'initialize'))
            if stop.is_set():return
            result['phase']='held_reader_publish'
            with guard._heartbeat_stream(target) as held:
                result['held_fd_owner_matches']=guard._stream_owner_sid(held)==sid
                result['held_fd_bytes_before']=len(held.read(65537));record(write_attempt(writer,target,value(2),'held_reader_publish'))
                held.seek(0);result['held_fd_bytes_after']=len(held.read(65537))
            result['held_fd_closed']=True;result['phase']='post_close_publish'
            # Always try after closing our held handle, even if the held case
            # failed, to preserve the causal boundary without any retry policy.
            post_error=write_attempt(writer,target,value(3),'post_close_publish');record(post_error)
            result['post_close_publish_succeeded']=post_error is None
            if stop.is_set():return
            def read_loop():
                previous=0
                try:
                    while not stop.is_set():
                        raw=guard.read_heartbeat_snapshot(target,header);body=json.loads(raw)
                        previous=guard.validate_heartbeat(body,header,now=time.monotonic(),previous_sequence=previous)
                        with lock:result['reader_iterations']+=1
                except Exception as error:record(exception_record(error,'concurrent_read'))
            reader=threading.Thread(target=read_loop,name='owned-heartbeat-file-reader',daemon=True);reader_holder.append(reader);reader.start()
            result['phase']='concurrent_read_publish';deadline=time.monotonic()+2.5;sequence=3
            while time.monotonic()<deadline and not stop.is_set():
                sequence+=1;error=write_attempt(writer,target,value(sequence),'concurrent_publish');record(error)
                if error is None:
                    with lock:result['published_versions']+=1
                stop.wait(.01)
        except Exception as error:record(exception_record(error,'worker'))
        finally:
            stop.set()
            if reader is not None:reader.join(1.)
            result['duration_seconds']=time.monotonic()-started
    worker=threading.Thread(target=run,name='owned-heartbeat-native-probe',daemon=True);worker.start();worker.join(6.)
    stop.set()
    if worker.is_alive():worker.join(.25)
    for reader in reader_holder:
        if reader.is_alive():reader.join(.25)
    with lock:proof=deepcopy(result)
    proof['worker_thread_joined']=not worker.is_alive();proof['reader_threads_joined']=all(not t.is_alive() for t in reader_holder)
    proof['all_own_threads_joined']=proof['worker_thread_joined'] and proof['reader_threads_joined']
    inventory=[]
    try:
        paths=sorted(cwd.glob('parent-control-heartbeat.json*'))[:16] if proof['all_own_threads_joined'] else []
        for p in paths:
            raw=p.read_bytes() if 0<p.stat().st_size<=65536 else b''
            row={'basename':p.name,'bytes':len(raw),'sha256':digest(raw) if raw else None,'sequence':None}
            if raw:
                try:row['sequence']=json.loads(raw).get('sequence')
                except (ValueError,UnicodeError):pass
            inventory.append(row)
    except Exception as error:proof['errors'].append(exception_record(error,'artifact_inventory'))
    proof['permission_error_observed']=any(e['exception_type']=='PermissionError' for e in proof['errors'])
    proof['finished_without_errors']=proof['all_own_threads_joined'] and not proof['errors']
    proof['retained_file_versions']=inventory;proof['probe_source_sha256']=digest(Path(__file__).read_bytes())
    qa=PROJECT/'qa-output/dfine-windows-heartbeat-native-probe';qa.mkdir(exist_ok=True);path=qa/(job+'.json')
    with path.open('xb') as stream:stream.write(json.dumps(proof,sort_keys=True,separators=(',',':'),allow_nan=False).encode())
    print(json.dumps({'path':str(path),'sha256':digest(path.read_bytes()),'permission_error_observed':proof['permission_error_observed'],
        'errors':proof['errors'],'phase':proof['phase'],'reader_iterations':proof['reader_iterations'],'published_versions':proof['published_versions'],
        'all_own_threads_joined':proof['all_own_threads_joined'],'native_job_exercised':False,'migration_qualified':False},ensure_ascii=False))
    assert proof['all_own_threads_joined'],'Native file-I/O thread cleanup remains unverified.'
    assert not proof['errors'],'Actual frozen file-I/O boundary failed; retained diagnostic identifies only this probe.'
    assert proof['reader_iterations']>0 and proof['published_versions']>0
