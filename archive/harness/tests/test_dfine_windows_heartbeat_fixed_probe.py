"""Root-only native bounded CONTROL-publication probe; no Job/ML authority."""
from __future__ import annotations
import hashlib
import json
import os
from pathlib import Path
import threading
import time
import sys
from types import ModuleType
from uuid import uuid4

import pytest

PROJECT=Path(__file__).resolve().parents[1]
ORIGINAL=PROJECT/'tests/test_dfine_windows_heartbeat_native_probe.py'
ORIGINAL_SHA='b0e6722380bea8668aa1c3724b202a13b041a3d218be445d3d6119dacd975e8a'
CONTROL=PROJECT/'mnc_harness/dfine_windows_control_publish.py'
CONTROL_SHA='df21c0e424fdbc98373668faab6765b356ba0b99aa93bea530e404b142135aae'
ORIGINAL_REPORT=PROJECT/'qa-output/dfine-windows-heartbeat-native-probe/00000000-0000-4000-8000-94928c228acc.json'
ORIGINAL_REPORT_SHA='4469cf91f9222b581d0d1264b0ce614e8303648def5a69e540c63e38d58afe35'
FLAG='MNC_RUN_DFINE_HEARTBEAT_FIXED_PROBE'


@pytest.mark.skipif(os.environ.get(FLAG)!='1',reason='Root-only actual native file-I/O fixed probe')
def test_actual_bounded_control_replace_after_own_reader_release(tmp_path):
    assert os.name=='nt' and type(CONTROL_SHA) is str and len(CONTROL_SHA)==64
    original_raw=ORIGINAL.read_bytes();assert hashlib.sha256(original_raw).hexdigest()==ORIGINAL_SHA
    original=ModuleType('_frozen_original_heartbeat_probe');original.__file__=str(ORIGINAL);sys.modules[original.__name__]=original
    exec(compile(original_raw,str(ORIGINAL),'exec'),original.__dict__)
    control=original.fixed_module(CONTROL,CONTROL_SHA,'_fixed_control_publish_native_probe')
    guard=original.fixed_module(original.GUARD,original.GUARD_SHA,'_fixed_probe_heartbeat_guard')
    writer=original.fixed_module(original.WRITER,original.WRITER_SHA,'_fixed_probe_original_writer')
    raw=ORIGINAL_REPORT.read_bytes();assert hashlib.sha256(raw).hexdigest()==ORIGINAL_REPORT_SHA
    observed=json.loads(raw)
    assert observed['permission_error_observed'] is True and observed['post_close_publish_succeeded'] is True
    job=str(uuid4());cwd=tmp_path/job;cwd.mkdir();target=cwd/'parent-control-heartbeat.json'
    result={'schema_version':1,'purpose':'actual_native_bounded_control_publication_probe_v1','probe_id':job,'cwd':str(cwd),
        'original_probe_report_sha256':ORIGINAL_REPORT_SHA,'original_probe_source_sha256':ORIGINAL_SHA,
        'control_publisher_sha256':CONTROL_SHA,'guard_sha256':original.GUARD_SHA,'original_writer_sha256':original.WRITER_SHA,
        'header_native_and_resource_facts_are_explicit_fixtures':True,'native_job_exercised':False,'resource_admission_proven':False,
        'migration_qualified':False,'original_migration_failure_cause_proven':False,'torch_imported':False,'gpu_used':False,
        'ssh_network_used':False,'cases':[],'unexpected_errors':[]}
    publishers=[];completed=threading.Event()
    def run():
        try:
            seed=cwd/'owner-seed.bin';seed.write_bytes(b'owned fixed native file-I/O fixture')
            with guard._heartbeat_stream(seed) as stream:sid=guard._stream_owner_sid(stream)
            header=guard.make_header(job_id=job,cwd=cwd,owner={'pid':102,'owner_sid':sid,'process_created_filetime':202},
                parent_identity={'pid':101,'owner_sid':sid,'process_created_filetime':201},parent_source_sha256=original.WRITER_SHA,
                registration_sha256=hashlib.sha256(b'fixed native control-publish fixture only').hexdigest(),controls={'cpu_affinity_mask':15})
            def value(sequence):
                now=time.monotonic()
                return {'schema_version':1,'purpose':guard.PURPOSE,'header':header,'sequence':sequence,'sampled_monotonic':now,
                    'sample_duration_seconds':0.,'observed_max_gap_seconds':0.,
                    'native_controls':{'job_limit_flags':0x2300,'process_memory_max_bytes':guard.MEMORY,'job_memory_max_bytes':guard.MEMORY,
                        'members':[dict(header['child'],cpu_affinity_mask=15,priority_class_value=0x4000)]},
                    'host':{'available_ram_bytes':8*1024**3,'disk_free_bytes':32*1024**3,'observed_monotonic':now}}
            writer.write(target,value(1))
            for case,sequence in (('reader_released_after_0_1_seconds',2),('reader_held_beyond_budget',3)):
                outcome={'case':case,'success':False,'error_code':None,'publication':None,'freshness_callback_calls':0};sample=value(sequence)
                expected_raw=control.canonical(sample);outcome['prepared_bytes_sha256']=hashlib.sha256(expected_raw).hexdigest()
                def freshness():outcome['freshness_callback_calls']+=1  # Counter only, never native-resource proof.
                def publish():
                    try:
                        outcome['publication']=control.publish_control(target,sample,cwd=cwd,job_id=job,check_fresh=freshness)
                        outcome['success']=True
                    except control.ControlPublishError as error:
                        outcome['error_code']=str(error);outcome['publication']=error.publication
                    except Exception as error:outcome['unexpected_error']=original.exception_record(error,'concurrent_publish')
                with guard._heartbeat_stream(target) as held:
                    outcome['held_fd_owner_matches']=guard._stream_owner_sid(held)==sid
                    publisher=threading.Thread(target=publish,name='owned-bounded-control-publisher',daemon=True);publishers.append(publisher);publisher.start()
                    if sequence==2:time.sleep(.1)
                    else:publisher.join(1.5)
                outcome['held_fd_closed']=True;publisher.join(1.)
                outcome['publisher_thread_joined']=not publisher.is_alive()
                if not publisher.is_alive():
                    published=guard.read_heartbeat_snapshot(target,header)
                    outcome['published_sequence']=json.loads(published)['sequence'];outcome['published_bytes_sha256']=hashlib.sha256(published).hexdigest()
                result['cases'].append(outcome)
                if publisher.is_alive():break
        except Exception as error:result['unexpected_errors'].append(original.exception_record(error,'worker'))
        finally:completed.set()
    worker=threading.Thread(target=run,name='owned-bounded-control-native-probe',daemon=True);interruption=None
    try:worker.start();worker.join(5.)
    except BaseException as error:interruption=error
    finally:
        if worker.is_alive():worker.join(.25)
        for publisher in publishers:
            if publisher.is_alive():publisher.join(.25)
    proof=json.loads(json.dumps(result));proof['worker_thread_joined']=not worker.is_alive()
    proof['all_publisher_threads_joined']=all(not p.is_alive() for p in publishers)
    proof['all_own_threads_joined']=proof['worker_thread_joined'] and proof['all_publisher_threads_joined']
    proof['source_sha256']=hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    qa=PROJECT/'qa-output/dfine-windows-heartbeat-fixed-probe';qa.mkdir(exist_ok=True);path=qa/(job+'.json')
    with path.open('xb') as stream:stream.write(json.dumps(proof,sort_keys=True,separators=(',',':'),allow_nan=False).encode())
    print(json.dumps({'path':str(path),'sha256':hashlib.sha256(path.read_bytes()).hexdigest(),'cases':proof['cases'],
        'unexpected_errors':proof['unexpected_errors'],'all_own_threads_joined':proof['all_own_threads_joined'],
        'native_job_exercised':False,'migration_qualified':False},ensure_ascii=False))
    if interruption is not None:raise interruption
    assert proof['all_own_threads_joined'] and not proof['unexpected_errors'] and len(proof['cases'])==2
    released,held=proof['cases']
    assert released['success'] and released['publication']['retries']>=1 and set(released['publication']['retry_winerrors'])=={5}
    assert released['publication']['elapsed_seconds']<=.5 and released['publication']['sample_values_regenerated'] is False
    assert released['published_bytes_sha256']==released['prepared_bytes_sha256'] and released['published_sequence']==2
    assert not held['success'] and held['error_code']=='dfine_windows_migration_control_publish_budget_exhausted'
    assert held['publication']['atomic_publish_succeeded'] is False and held['publication']['retries']>=1
    assert held['published_sequence']==2
