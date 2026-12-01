"""Read-only recovery of failed training metadata and external cleanup evidence.

Default inert. Never launch/resume/adopt training, write its ledger, signal a
process, read checkpoint payloads or turn a failed attempt into success.
"""
import argparse
from dataclasses import asdict
from datetime import datetime, timezone
import hashlib
import importlib.util
import json
from pathlib import Path
import re
from uuid import UUID, uuid4

PROJECT=Path(__file__).resolve().parent.parent
TRAIN=PROJECT/'tools/run-lab-dfine-train-v3.py'
TRAIN_SHA='64944abc05337424102f0ecd095600f9d9f6a066e29ad208a89b3e98892e5abf'
GUARD_SHA='6554d372abf20c87a1365a904fa1c7cf9600a6d01e5b6dea6124a330c0b42f78'
QA=PROJECT/'qa-output/dfine-training-metadata-audit'
LIMITS={'training-result.json':512*1024,'latest.receipt.json':128*1024,
    'numeric-diagnostics.json':256*1024,'failure-details.json':32768}


def sha(raw):return hashlib.sha256(raw).hexdigest()


def load_parent():
    if sha(TRAIN.read_bytes())!=TRAIN_SHA:raise ValueError('training_metadata_frozen_parent_changed')
    loader=importlib.util.spec_from_file_location('mnc_failed_training_metadata_parent',TRAIN)
    train=importlib.util.module_from_spec(loader);loader.loader.exec_module(train);train.load_fit_parent()
    if train.GUARD_SHA!=GUARD_SHA:raise ValueError('training_metadata_guard_changed')
    return train,train.guard_module()


def retained_job(job,train,guard):
    if type(job) is not str or str(UUID(job))!=job:raise ValueError('training_metadata_canonical_job_required')
    path=train.QA/(job+'.json')
    if path.is_symlink() or not path.is_file() or path.stat().st_size>4*1024**2:raise ValueError('training_metadata_original_report_invalid')
    raw=path.read_bytes();report=json.loads(raw);spec=train.reconstruct_spec(report['spec'],guard)
    if (report.get('job_id')!=job or spec.job_id!=job or report.get('execution_attempted') is not True
            or report.get('source_pins',{}).get(str(TRAIN))!=TRAIN_SHA
            or report.get('source_pins',{}).get(str(train.GUARD_SOURCE))!=GUARD_SHA
            or report.get('runtime_registration')!=asdict(spec.command.runtime_registration)):
        raise ValueError('training_metadata_original_binding_required')
    identity=train.training_identity({'binding':report['expected_binding'],'registration':report['runtime_registration']})
    ledger_path=train.QA/'runs'/identity/'run.json'
    if ledger_path.is_symlink() or ledger_path.stat().st_size>2*1024**2:raise ValueError('training_metadata_ledger_invalid')
    ledger_raw=ledger_path.read_bytes();ledger=json.loads(ledger_raw)
    attempts=ledger.get('attempts') or []
    retained=any(row.get('job_id')==job and row.get('report_sha256')==sha(raw) for row in attempts)
    if (ledger.get('identity_sha256')!=identity or ledger.get('training_run_id')!=report.get('training_run_id')
            or not retained and ledger.get('active_job_id')!=job):raise ValueError('training_metadata_exact_retained_attempt_required')
    return {'spec':spec,'report':report,'raw':raw,'path':path,'ledger_sha256':sha(ledger_raw)}


def audit_constants(context,train):
    spec=context['spec'];assets=train.fit.FP32_ROOT+'/assets.v5.json';pins=dict(spec.command.readonly_file_pins)
    if assets not in pins:raise ValueError('training_metadata_assets_pin_missing')
    return {'cwd':spec.cwd,'job_id':spec.job_id,'unit':spec.unit,'gpu_uuid':spec.gpu_uuid,
        'guard_path':spec.guardian_path,'guard_sha256':spec.guardian_sha256,
        'pins':[[spec.guardian_path,spec.guardian_sha256],[spec.command.entrypoint,spec.command.entrypoint_sha256],
            [spec.command.python_executable,spec.command.python_sha256],[assets,pins[assets]],
            [spec.cwd+'/spec.json',sha(train.canonical_bytes(asdict(spec)))]],
        'max_memory_psi_full_avg10':spec.policy.max_memory_psi_full_avg10,
        'host_memory_reserve_bytes':spec.policy.host_memory_reserve_bytes}


def metadata_source(cuda):
    base=cuda.POST_AUDIT.replace('print(json.dumps({','audit={',1).rstrip()
    if not base.endswith('}))'):raise ValueError('training_metadata_fixed_base_shape_changed')
    return 'import signal\nsignal.alarm(15)\n'+base[:-2]+r'''
# This is metadata recovery, never the fit/training qualification path. Pressure
# is recorded honestly; it forbids bulk hashing, not bounded failure retrieval.
snap=audit['snapshot'];psi=snap.get('memory_psi_full_avg10');available=snap.get('memory_available_bytes')
numeric=lambda v:type(v) in(int,float) and __import__('math').isfinite(v)
pressure=(not numeric(psi) or psi>c['max_memory_psi_full_avg10'] or type(available) is not int or available<c['host_memory_reserve_bytes'])
audit['metadata_recovery']={'read_only':True,'unit_inactive_required':True,'bulk_checkpoint_read':False,
 'runtime_payload_hashed':False,'training_qualification_allowed':False,'pressure_observed':pressure,
 'memory_available_bytes':available,'memory_psi_full_avg10':psi,'metadata':{},'errors':[]}
recovery=audit['metadata_recovery']
def artifact(path,limit):
    if not path.exists():return None
    raw=content(path,limit)
    parsed=json.loads(raw,parse_constant=lambda _:(_ for _ in ()).throw(ValueError('training_metadata_nonfinite_json')))
    return {'path':str(path),'sha256':hashlib.sha256(raw).hexdigest(),'bytes':len(raw),'value':parsed}
if audit['unit_inactive'] is True:
    limits={'training-result.json':524288,'latest.receipt.json':131072,'numeric-diagnostics.json':262144,'failure-details.json':32768}
    for name,limit in limits.items():
        try:recovery['metadata'][name]=artifact(folder/'training'/name,limit)
        except(OSError,ValueError):recovery['errors'].append(name+'_unavailable_or_changed')
    try:
        recovery['metadata']['guardian-runtime-postexit.json']=artifact(folder/'guardian-runtime-postexit.json',512*1024)
    except(OSError,ValueError):recovery['errors'].append('guardian_runtime_postexit_unavailable_or_changed')
    failures=sorted((folder/'training').glob('failure-*.json'))
    if len(failures)>16:recovery['errors'].append('failure_receipts_limit');failures=[]
    for path in failures:
        if not __import__('re').fullmatch(r'failure-[A-Za-z0-9_-]{1,96}\.json',path.name):
            recovery['errors'].append('failure_receipt_name_invalid');continue
        try:recovery['metadata'][path.name]=artifact(path,32768)
        except(OSError,ValueError):recovery['errors'].append('failure_receipt_unavailable_or_changed')
else:recovery['errors'].append('owned_unit_not_inactive_metadata_skipped')
audit['source_pin_scope']='guardian_worker_python_assets_spec_only_no_bulk_model_or_training_inventory'
signal.alarm(0)
print(json.dumps(audit,allow_nan=False))
'''


def write_once(path,value):
    with path.open('xb') as stream:stream.write(json.dumps(value,sort_keys=True,ensure_ascii=False,allow_nan=False).encode())


def audit(job,train,guard):
    context=retained_job(job,train,guard);spec=context['spec'];constants=audit_constants(context,train)
    folder=QA/job/str(uuid4());folder.mkdir(parents=True,exist_ok=False)
    # Preserve original failed bytes as an immutable audit input; never modify
    # the original report, its state, its costs, or its controller ledger.
    with (folder/'original-report.json').open('xb') as stream:stream.write(context['raw'])
    sources=[Path(__file__),TRAIN,train.GUARD_SOURCE];pins={str(p):sha(p.read_bytes()) for p in sources}
    for index,path in enumerate(sources):
        with (folder/('%02d-%s'%(index,path.name))).open('xb') as stream:stream.write(path.read_bytes())
    result={'schema_version':1,'purpose':'failed_fp32_training_readonly_metadata_recovery_v1','job_id':job,
        'created_at':datetime.now(timezone.utc).isoformat(),'state':'audit_unverified','source_pins':pins,
        'original_report_sha256':sha(context['raw']),'original_state':context['report'].get('state'),
        'original_cleanup_verified':context['report'].get('cleanup_verified'),'ledger_sha256':context['ledger_sha256'],
        'original_report_modified':False,'ledger_modified':False,'training_launched':False,'training_qualification_allowed':False,
        'checkpoint_bytes_reverified':False,'metadata_audit':None,'fresh_cleanup_audit':None,
        'external_cleanup_verified':None,'ssh_closed':None}
    client=None
    try:
        client=train.cuda.connect()
        result['metadata_audit']=train.cuda.remote_json(client,metadata_source(train.cuda),constants,timeout=20,limit=3*1024**2)
    except Exception as error:
        result['metadata_error_type']=type(error).__name__
        if isinstance(error,train.cuda.FixedHelperFailure):result['metadata_helper_failure']=error.diagnostic
    finally:
        if client is not None:
            try:
                fresh=train.cuda.remote_json(client,train.cuda.POST_AUDIT,constants,timeout=15,limit=2*1024**2)
                result['fresh_cleanup_audit']=fresh
                result['external_cleanup_verified']=train.cuda.evaluate_cleanup(fresh,spec).get('cleanup_verified')
                result['cleanup_source_pin_scope']='guardian_worker_python_assets_spec_only_no_bulk_model_or_training_inventory'
            except Exception as error:result['cleanup_error_type']=type(error).__name__
            try:client.close();result['ssh_closed']=True
            except Exception:result['ssh_closed']=False
        if any(sha(p.read_bytes())!=pins[str(p)] for p in sources):result['local_sources_changed']=True
        if(result['metadata_audit'] is not None and result['fresh_cleanup_audit'] is not None
                and result['ssh_closed'] is True and not result.get('local_sources_changed')):
            result['state']='readonly_metadata_and_external_cleanup_observed'
        write_once(folder/'audit.json',result)
    return result


def summary(result):
    metadata=(result.get('metadata_audit') or {}).get('metadata_recovery') or {}
    receipt=(result.get('fresh_cleanup_audit') or {}).get('receipt') or {}
    return {'state':result['state'],'job_id':result['job_id'],'original_state':result['original_state'],
        'original_cleanup_verified':result['original_cleanup_verified'],'external_cleanup_verified':result['external_cleanup_verified'],
        'guard_state':receipt.get('state'),'guard_stop_reasons':receipt.get('stop_reasons'),
        'metadata_files_collected':sorted(name for name,row in metadata.get('metadata',{}).items() if row is not None),
        'host_pressure_observed':metadata.get('pressure_observed'),'checkpoint_bytes_reverified':False,
        'training_qualification_allowed':False,'ledger_modified':False,'ssh_closed':result['ssh_closed']}


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--audit',action='store_true');parser.add_argument('--job')
    args=parser.parse_args(argv)
    if not args.audit:print(json.dumps({'state':'not_executed','ssh_connected':False}));return 0
    try:
        if type(args.job) is not str or str(UUID(args.job))!=args.job:raise ValueError('training_metadata_canonical_job_required')
        train,guard=load_parent();result=audit(args.job,train,guard);print(json.dumps(summary(result),ensure_ascii=False))
        return 0 if result['state']=='readonly_metadata_and_external_cleanup_observed' else 2
    except Exception as error:
        print(json.dumps({'state':'audit_unverified','exception_type':type(error).__name__,'training_launched':False}));return 2


if __name__=='__main__':raise SystemExit(main())
