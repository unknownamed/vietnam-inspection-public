"""One CPU-only renewal after the pinned interrupted controller was audited.

The original report/claim/cost and model/optimizer/RNG migration code are kept.
This entry never clears stale ownership, launches TRAIN, or queries the GPU.
"""
from __future__ import annotations
import argparse,ctypes,hashlib,json,os,sys,time
from copy import deepcopy
from ctypes import wintypes
from pathlib import Path
from uuid import uuid4

PROJECT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(PROJECT))
from mnc_harness import dfine_windows_lab800_migration as c

BASE=('tools/run-dfine-windows-lab800-migration.py','004267de1595c6ade768663843f8f091d331d0fcec37176298b789d92de71ad9')
ORIGINAL={'path':'qa-output/dfine-windows-lab800-migration-v1/00000000-0000-4000-8000-ef423c7e0c75.json',
    'sha256':'fffc7b7c6bb1d7cd9ea046ee8707c78ee18b60dd606df8d2131d33356d31df3f'}
CLAIM={'path':'runtime/dfine-windows-lab800-migration-v1/60fbcdf19cd8028a52b02600ac1fad0e2c4a04fcf6d67f85eeab0674c8f656e0.claim.json',
    'sha256':'c5f3f828289e4125e551ac338ba4a787838639325d1363fd39e12d67de761078'}
ABSENCE={'path':'qa-output/dfine-windows-lab800-migration-v1/f838-root-interrupted-absence.json',
    'sha256':'8ba8265bbd40aea036ae06840509b0f57f5a7cc32b551908e2d81d2fe4976bf8'}
RECOVERY={'path':'qa-output/dfine-windows-lab800-migration-v1/f838-root-owner-recovery.json',
    'sha256':'4cb45b4ec016c4281fcb8ac2799231d6c6d191add2f32c6849e37d03808e2f5f'}
ENTRY='tools/run-dfine-windows-lab800-migration-recovery.py'
JOB='00000000-0000-4000-8000-ef423c7e0c75'


def read(pin):return c.parse(c.bounded_raw(PROJECT/pin['path'],pin['sha256'],16*1024**2))


def evidence():
    old=read(ORIGINAL);claim=read(CLAIM);proof=read(ABSENCE);read(RECOVERY)
    c.require(old.get('job_id')==JOB and old.get('state')=='running_owned_cpu'
        and old.get('cleanup_verified') is None and old.get('overall_verified') is False
        and old.get('gpu_used') is False and old.get('training_started') is False
        and claim.get('job_id')==JOB,'pinned_nonterminal_CPU_only_attempt_required')
    c.require(proof.get('CPU_report')==ORIGINAL and proof.get('CPU_job_id')==JOB
        and proof.get('all_recorded_CPU_identities_absent_or_exited_or_reused') is True
        and proof.get('CPU_result_and_training_dir_absent') is True
        and proof.get('complete_actual_cost_known') is False
        and proof.get('GPU_queried_or_used_or_process_signals_sent') is False
        and proof.get('original_reports_claims_sources_unchanged') is True
        and proof.get('CPU_last_progress',{}).get('phase')=='whole_runtime_before',
        'pinned_independent_interruption_evidence_required')
    identities=[old['parent_guard']['header']['parent'],*old['observed_owned_members']]
    expected={(v['pid'],v['process_created_filetime']) for v in identities}
    rows=proof.get('native_audits')
    c.require(type(rows) is list and len(rows)==2 and rows[0]['observed_monotonic']<rows[1]['observed_monotonic'],
        'two_distinct_native_observations_required')
    for row in rows:
        values=row['CPU_identities']
        c.require({(v['pid'],v['expected_start']) for v in values}==expected
            and all(v['state'] in ('PID_absent','PID_reused','old_identity_exited') for v in values)
            and all(v['state']!='PID_reused' or v.get('current_start')!=v['expected_start'] for v in values)
            and row.get('CPU_result_absent') is True and row.get('CPU_training_directory_absent') is True,
            'every_original_native_identity_must_be_closed')
    cwd=PROJECT/c.ROOT_RELATIVE/JOB
    c.require(old['cwd']==str(cwd) and not (cwd/'migration-result.json').exists() and not (cwd/'training').exists(),
        'no_completed_migration_or_training_output_required')
    return old,identities


def provenance():
    return {'purpose':'single_CPU_only_renewal_after_controller_interruption_v1','entry':{
        'path':ENTRY,'sha256':c.digest(c.bounded_raw(PROJECT/ENTRY,limit=512*1024))},
        'frozen_execution_parent':{'path':BASE[0],'sha256':BASE[1]},'interrupted_report':ORIGINAL,
        'interrupted_claim':CLAIM,'independent_native_absence':ABSENCE,'owner_recovery':RECOVERY,
        'original_report_or_claim_rewritten':False,'original_complete_actual_cost_known':False,
        'prior_attempt_qualified':False,'same800_tip_advanced_or_relabelled':False}


def prepare():
    parent=c.load(BASE,'_CPU800_fixed_recovery_body');context=parent.prepare();old,_=evidence()
    c.require(old['plan']==context['plan'] and old['history_before']==context['history'],
        'same_original_model_state_plan_and_history_required')
    context['recovery_provenance']=provenance()
    for pin in (ORIGINAL,CLAIM,ABSENCE,RECOVERY,context['recovery_provenance']['entry']):
        context['source_pins'][str(PROJECT/pin['path'])]=pin['sha256']
    parent.unchanged(context);return context


def native_closed(identity):
    """Query-only identity proof; reused PIDs are never signalled or adopted."""
    k=ctypes.WinDLL('kernel32',use_last_error=True)
    k.OpenProcess.argtypes=[wintypes.DWORD,wintypes.BOOL,wintypes.DWORD];k.OpenProcess.restype=wintypes.HANDLE
    k.GetProcessTimes.argtypes=[wintypes.HANDLE,*[ctypes.POINTER(wintypes.FILETIME)]*4]
    k.WaitForSingleObject.argtypes=[wintypes.HANDLE,wintypes.DWORD];k.CloseHandle.argtypes=[wintypes.HANDLE]
    pid=identity['pid'];expected=identity['process_created_filetime'];handle=k.OpenProcess(0x1000|0x100000,False,pid)
    if not handle:
        c.require(ctypes.get_last_error()==87,'native_identity_unavailable')
        return {'pid':pid,'expected_start':expected,'state':'PID_absent'}
    try:
        a,b,d,e=[wintypes.FILETIME() for _ in range(4)]
        c.require(bool(k.GetProcessTimes(handle,ctypes.byref(a),ctypes.byref(b),ctypes.byref(d),ctypes.byref(e))),
            'native_creation_time_required')
        actual=(a.dwHighDateTime<<32)|a.dwLowDateTime
        state='PID_reused' if actual!=expected else 'old_identity_exited' if k.WaitForSingleObject(handle,0)==0 else None
        c.require(state is not None,'original_identity_still_live')
        return {'pid':pid,'expected_start':expected,'current_start':actual,'state':state}
    finally:k.CloseHandle(handle)


def validate_success(report,*,context):
    c.require(report.get('recovery_provenance')==context['recovery_provenance']==provenance(),
        'actual_recovery_entry_provenance_required')
    parent=c.load(BASE,'_CPU800_recovery_validation');return parent.validate_success(report,context=context)


def execute():
    c.require(os.name=='nt','windows_required');context=prepare();parent=c.load(BASE,'_CPU800_recovery_execution')
    support=context['modules']['support']
    with parent.same_lab_run_lock(),support.execution_lock():
        parent.unchanged(context);_,identities=evidence();access=parent.backend_access(context)
        current,pin=parent.backend_current(context,access)
        c.require(current['active'] is None,'independent_root_stale_owner_recovery_required')
        fresh=[]
        for index in range(2):
            fresh.append({'observed_monotonic':time.monotonic(),'identities':[native_closed(v) for v in identities]})
            evidence()
            if index==0:time.sleep(.1)
        signature=c.fingerprint({'registration':parent.REGISTRATION_SHA,'plan':context['plan'],
            'history':context['history']['sha256'],'recovery':context['recovery_provenance']})
        job=str(uuid4());cwd=parent.ROOT/job;marker=parent.ROOT/(signature+'.claim.json')
        with marker.open('x',encoding='utf-8') as stream:
            json.dump({'job_id':job,'signature':signature,'created_at':time.time(),'recovery_provenance':context['recovery_provenance'],
                'fresh_native_absence':fresh},stream);stream.flush();os.fsync(stream.fileno())
        cwd.mkdir();owner=context['modules']['backend_owner'];active=deepcopy(current)
        active.update(revision=current['revision']+1,previous_sha256=pin,active={'backend':current['selected_backend'],
            'attempt_id':job,'parent_source_sha256':context['registration']['sources']['parent']['sha256'],
            'registration_sha256':parent.REGISTRATION_SHA})
        active,active_pin=owner.compare_exchange(PROJECT,pin,active,locks_held=True,**access)
        ns=parent.lifecycle(context);original_write=ns['write']
        def retained_write(path,value):
            if Path(path).parent==parent.QA and isinstance(value,dict) and value.get('job_id')==job:
                c.require(context['recovery_provenance']==provenance(),'recovery_entry_changed')
                value['recovery_provenance']=context['recovery_provenance']
            return original_write(path,value)
        ns['write']=retained_write
        result=ns['execute_owned'](job,cwd,context)
        report=c.parse(c.bounded_raw(result['path'],result['sha256'],8*1024**2))
        if report.get('overall_verified') is True:
            validate_success(report,context=context)
            latest,latest_pin=owner.read(PROJECT,**access)
            c.require(latest==active and latest_pin==active_pin,'owner_changed_during_CPU_renewal')
            after=deepcopy(latest);after.update(revision=latest['revision']+1,previous_sha256=latest_pin,active=None)
            owner.compare_exchange(PROJECT,latest_pin,after,locks_held=True,cleanup_verified=True,**access)
        # A failed/unknown renewed operation holds ownership for independent review.
        return result


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--execute',action='store_true');args=parser.parse_args(argv)
    if not args.execute:print(json.dumps({'state':'not_executed','GPU_queried_or_used':False}));return 0
    try:result=execute()
    except BaseException as error:
        print(json.dumps({'state':'CPU_renewal_held','error_type':type(error).__name__}));return 1
    print(json.dumps(result,ensure_ascii=True));return 0 if result['overall_verified'] else 1


if __name__=='__main__':raise SystemExit(main())
