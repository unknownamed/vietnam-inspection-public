"""Private-Job child of the fixed LAB450 readonly downloader; not a model worker."""
from __future__ import annotations
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import sys
from types import ModuleType

PROJECT=Path(__file__).resolve().parents[1]


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--execute',action='store_true');p.add_argument('--request-sha256');a=p.parse_args(argv)
    if not a.execute:print(json.dumps({'state':'not_executed','network_used':False,'model_imported':False,'gpu_used':False}));return 0
    # No site startup or .pth execution. Reuse the existing parent SSH packages.
    if not (sys.flags.isolated and sys.flags.no_site and sys.flags.dont_write_bytecode) or not re.fullmatch('[0-9a-f]{64}',a.request_sha256 or ''):
        return 2
    cwd=Path.cwd();raw=(cwd/'request.json').read_bytes()
    if len(raw)>256*1024 or hashlib.sha256(raw).hexdigest()!=a.request_sha256:return 2
    request=json.loads(raw);source=PROJECT/'tools/run-dfine-checkpoint-transfer-v3.py';source_raw=source.read_bytes()
    if hashlib.sha256(source_raw).hexdigest()!=request['parent_sha256']:return 2
    # Verify imported reviewed sources before executing any of them.
    fixed=('tools/run-lab-cuda-smoke.py','tools/check-lab-resources.py','tools/run-patchcore-local-feature-smoke-v3.py',
        'mnc_harness/process_runner.py','mnc_harness/local_gpu_job.py','mnc_harness/lab_guard.py')
    pins=request.get('source_pins')
    if type(pins) is not dict or set(pins)!=set(fixed):return 2
    for relative,pin in [*pins.items(),('mnc_harness/dfine_checkpoint_transfer_v3.py',request['core_sha256']),
            ('tools/download-dfine-checkpoint-450-v3.py',request['worker_sha256'])]:
        path=PROJECT/relative
        if path.is_symlink() or path.stat().st_size>256*1024 or hashlib.sha256(path.read_bytes()).hexdigest()!=pin:return 2
    sys.path.insert(0,str(PROJECT));sys.path.insert(1,str(PROJECT/'.venv/Lib/site-packages'))
    parent=ModuleType('_fixed_450_transfer_parent');parent.__file__=str(source);sys.modules[parent.__name__]=parent
    exec(compile(source_raw,str(source),'exec'),parent.__dict__)
    c=parent.c;client=None;error=None;leaf=None;status=1
    try:
        context,fit=parent.metadata()
        if (request!={'schema_version':1,'purpose':c.PURPOSE,'job_id':cwd.name,'context':context,'fresh_fit_report':fit,
                'prior_timeout_lineage':parent.prior_timeout_lineage(),
                'parent_sha256':hashlib.sha256(source_raw).hexdigest(),'core_sha256':parent.CORE_SHA,'worker_sha256':parent.WORKER_SHA,'source_pins':parent.SOURCES}
                or cwd.parent!=parent.ROOT or parent.sha(Path(__file__))!=parent.WORKER_SHA):
            raise ValueError('checkpoint_transfer_fixed_request_changed')
        owner=c.parse(c.read(cwd/'owner-context.json',16384));controls=c.native_owner(owner)
        # Metadata only: verify already installed versions, not a new environment.
        if {name:parent.importlib.metadata.version(name) for name in parent.VERSIONS}!=parent.VERSIONS:
            raise ValueError('checkpoint_transfer_parent_dependency_versions_changed')
        cuda=parent.load(PROJECT/'tools/run-lab-cuda-smoke.py',parent.SOURCES['tools/run-lab-cuda-smoke.py'],'_fixed_450_ssh')
        client=cuda.connect()
        def observe(phase):
            c.native_owner(owner)
            return cuda.remote_json(client,c.REMOTE_OBSERVATION,{**context,'verify_python_hash':phase in ('before','after')},timeout=5,limit=65536)
        def host(remaining):c.check_host(c.host_resources(cwd),remaining=remaining)
        part=cwd/('checkpoint-'+cwd.name+'.part')
        proof=c.transfer(client,context,part,observe=observe,host_check=host)
        # Validate source/local evidence again before exclusive publication.
        parent.metadata();after_controls=c.native_owner(owner)
        if controls!=after_controls:raise ValueError('checkpoint_transfer_native_controls_changed')
        c.write_new(cwd/'publication-intent.json',{'schema_version':1,'state':'publication_not_yet_confirmed',
            'part_path':str(part),'destination_path':context['plan']['payload']['local_destination'],
            'expected_bytes':proof['bytes'],'expected_sha256':proof['sha256'],'automatic_reconciliation_allowed':False})
        published=c.publish(part,context['plan']['payload']['local_destination'],proof)
        leaf={'schema_version':1,'state':'readonly_checkpoint_bytes_verified','transfer_plan_sha256':c.PLAN_SHA,
            'source_cpu_report_sha256':c.CPU_REPORT_SHA,'fresh_fit_report':fit,'stream':proof,'published':published,
            'native_controls_before':controls,'native_controls_after':after_controls,'source_pins_unchanged':True,
            'checkpoint_deserialized':False,'model_imported':False,'gpu_used':False,'remote_files_modified':False,
            'remote_ledger_modified':False,'local_binding_migrated':False,'processes_signalled':False}
        status=0
    except BaseException as failure:
        error={'schema_version':1,'error_type':type(failure).__name__,
            'error_code':str(failure) if type(failure) is ValueError and re.fullmatch(r'checkpoint_transfer_[a-z0-9_]+',str(failure)) else None,
            'checkpoint_deserialized':False,'model_imported':False,'gpu_used':False}
        if isinstance(failure,c.PublicationHold):error['publication_hold']=failure.publication_hold
        diagnostic=getattr(failure,'diagnostic',None)
        if (type(diagnostic) is dict and set(diagnostic)=={'exception_type','source_line','error_code'}
                and type(diagnostic['exception_type']) is str and re.fullmatch(r'[A-Za-z_][A-Za-z0-9_]{0,79}',diagnostic['exception_type'])
                and (diagnostic['source_line'] is None or type(diagnostic['source_line']) is int and 0<diagnostic['source_line']<100000)
                and (diagnostic['error_code'] is None or type(diagnostic['error_code']) is str and re.fullmatch(r'[a-z][a-z0-9_]{1,120}',diagnostic['error_code']))):
            error['remote_diagnostic']=diagnostic
    finally:
        closed=client is None
        if client is not None:
            try:
                transport=client.get_transport();client.close();closed=transport is None or not transport.is_active()
            except BaseException as failure:
                closed=False
                if error is None:error={'schema_version':1,'error_type':type(failure).__name__,'error_code':'checkpoint_transfer_ssh_close_unverified'}
                status=1
        if leaf is not None:
            leaf['ssh_connection_closed']=closed;c.write_new(cwd/'transfer-result.json',leaf)
            if not closed:status=1
        if error is not None:
            error['ssh_connection_closed']=closed;c.write_new(cwd/'transfer-failure.json',error)
    return status


if __name__=='__main__':raise SystemExit(main())
