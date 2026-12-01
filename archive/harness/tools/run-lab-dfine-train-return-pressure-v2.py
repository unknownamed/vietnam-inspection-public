"""One separately CPU-qualified positive-pressure continuation. Default closed.

Uses the same TRAIN journal, original two locks and frozen v2 run_chunk. No CPU
audit or fallback generation is launched here. A subsequent unknown stop holds.
"""
from __future__ import annotations
import argparse
from copy import deepcopy
import hashlib,json,signal
from pathlib import Path
from types import ModuleType
from uuid import UUID,uuid4

PROJECT=Path(__file__).resolve().parents[1]
HELPER=PROJECT/'mnc_harness/dfine_lab_return_pressure_continuation.py'
HELPER_SHA='a634553f88d5770fce4b8ebfa0c78a5039c8f7dcb112d08ad7b2b3733efb4d09'
REGISTRATION=PROJECT/'configs/dfine-lab-return-pressure-continuation-v1.json'
REGISTRATION_SHA='74b32979e8ed465190cc620cacc0fb7fa4bae58b60741f45a38af142b17e27e1'
QA=PROJECT/'qa-output/dfine-lab-return-training-v1'
LOCAL_ROOT=PROJECT/'runtime/dfine-lab-return-continuation-v1'

def prepare():
    if REGISTRATION_SHA is None or HELPER_SHA is None:raise ValueError('dfine_return_pressure_actual_CPU_registration_pending')
    raw=HELPER.read_bytes()
    if hashlib.sha256(raw).hexdigest()!=HELPER_SHA:raise ValueError('dfine_return_pressure_helper_changed')
    import sys
    h=ModuleType('_fixed_return_pressure_consumer');h.__file__=str(HELPER);sys.modules[h.__name__]=h
    exec(compile(raw,str(HELPER),'exec'),h.__dict__)
    registration=json.loads(h.read(PROJECT,{'path':str(REGISTRATION),'sha256':REGISTRATION_SHA},65536))
    c=h.prepare(PROJECT,registration);c['h']=h;c['parent_sha256']=hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    b=c['base_context'];b['source_pins'].update({str(HELPER):HELPER_SHA,str(REGISTRATION):REGISTRATION_SHA,
        str(Path(__file__).resolve()):c['parent_sha256']})
    for row in (h.pair(h.ORIGINAL),h.pair(h.PRIOR),h.pair(h.SNAPSHOT),registration['cpu_parent'],registration['cpu_qualification_report'],c['proof']['cpu_report']):
        path=Path(row['path']);path=path if path.is_absolute() else PROJECT/path;b['source_pins'][str(path)]=row['sha256']
    for path,pin in c['cpu_context'].get('source_pins',{}).items():b['source_pins'][str(path)]=pin
    configure(c);return c

def profile(c):
    return {'purpose':c['h'].PURPOSE,'parent_sha256':c['parent_sha256'],'helper_sha256':HELPER_SHA,
        'registration_sha256':REGISTRATION_SHA,'original_report':c['h'].pair(c['h'].ORIGINAL),
        'CPU_qualification_report':c['registration']['cpu_qualification_report'],'closed_two_row_ledger':c['h'].pair(c['h'].SNAPSHOT),
        'original_failed_attempt_rewritten':False,'same_core_guard_model_math_RNG':True,'automatic_future_failure_retry':False,
        'same800_global_tip_relabelled':False,'loss_record_sha256':c['h'].digest(c['h'].canonical(c['proof']['loss_record']))}

def unchanged(c):c['base'].unchanged(c['base_context'])

def configure(c):
    core=c['base_context']['core'];save=core.cuda.save_report
    def owned_save(path,value):
        path=Path(path)
        if path.parent==QA and type(value) is dict and path.name==value.get('job_id','')+'.json':
            c['h'].require(type(c.get('active_reservation')) is dict,'new_report_without_owned_reservation')
            # Mutate the actual report, preserving frozen publisher equality.
            value['lab_return_pressure_profile']=profile(c)
            value['pressure_owner_reservation']=deepcopy(c['active_reservation'])
        return save(path,value)
    core.cuda.save_report=owned_save

def history(c,value):
    return c['h'].history(c,value,profile=profile(c),parent_sha=c['parent_sha256'],registration_sha=REGISTRATION_SHA,qa=QA)

def same_source_report(c,actual,expected):
    """Equivalent spelling of the SAME source file, never a SHA-only alias."""
    if actual==expected:return True
    if (type(actual) is not dict or type(expected) is not dict or set(actual)!={'path','sha256'}
            or set(expected)!={'path','sha256'} or actual['sha256']!=expected['sha256']
            or type(actual['path']) is not str or type(expected['path']) is not str):return False
    left,right=Path(actual['path']),Path(expected['path'])
    if '..' in left.parts or '..' in right.parts:return False
    left=left if left.is_absolute() else PROJECT/left
    right=right if right.is_absolute() else PROJECT/right
    if left.resolve()!=right.resolve():return False
    # This is metadata only. The original typed proof already pins expected;
    # also require the stored path to be a stable non-aliased file at that SHA.
    try:c['h'].read(PROJECT,actual)
    except (OSError,ValueError):return False
    return True


def same_training_tip(c,actual,expected):
    if type(actual) is not dict or type(expected) is not dict or set(actual)!=set(expected):return False
    return ({k:v for k,v in actual.items() if k!='source_report'}
        =={k:v for k,v in expected.items() if k!='source_report'}
        and same_source_report(c,actual.get('source_report'),expected.get('source_report')))


def synchronize_owner(c,current,current_sha,selected,*,owner,access):
    """Idempotent exact proof/report adoption, under the ORIGINAL two locks."""
    h=c['h'];target=h.tip(selected['source_report'],selected['durable_checkpoint'],owner)
    h.require(current['selected_backend']=='lab_cuda','backend_selection_changed')
    if current['active'] is None and same_training_tip(c,current['latest'],target):return current,current_sha
    last=selected['last_report']
    if last is None:
        expected=h.tip(h.pair(h.PRIOR),c['prior']['durable_checkpoint'],owner)
        h.require(current['active'] is None and same_training_tip(c,current['latest'],expected),'unknown_or_stale_owner_holds')
    else:
        h.require(current['active']==last['pressure_owner_reservation']
            and same_source_report(c,current['latest']['source_report'],selected['prior_source_report']),'unknown_or_stale_owner_holds')
    h.require(current['selected_backend']=='lab_cuda' and target['updates']>=current['latest']['updates'],'backend_or_rollback_changed')
    proposed={**current,'revision':current['revision']+1,'previous_sha256':current_sha,'active':None,'latest':target}
    return owner.compare_exchange(PROJECT,current_sha,proposed,locks_held=True,cleanup_verified=True,**access)

def validate_success(report,*,context):
    c=context;unchanged(c);core=c['base_context']['core'];value=json.loads((LOCAL_ROOT/'training-run.json').read_bytes())
    selected=history(c,value);job=report.get('job_id');row=next((r for r in value['attempts'][2:] if r['job_id']==job),None)
    c['h'].require(row is not None and core.canonical_bytes(json.loads(c['h'].read(PROJECT,
        {'path':str(QA/(job+'.json')),'sha256':row['report_sha256']})))==core.canonical_bytes(report),'exact_registered_retained_report_required')
    return {'state':report['state'],'durable_checkpoint':report['durable_checkpoint'],
        'original_report':{'path':str(QA/(job+'.json')),'sha256':row['report_sha256']},
        'training_completed':report['state']=='training_chunk_complete_and_cleanup_verified',
        'original_history_preserved':True,'performance_qualified':False,'confidence':None,
        'pressure_recovery_profile':profile(c),'CPU_cost_retained_separately':True}

def execute(*,continuous=False,seconds=3600):
    c=prepare();h=c['h'];b=c['base_context'];core=b['core'];returned=b['return_context'];windows=returned['windows_context']
    owner=returned['backend_owner'];access={'expected_sid':returned['registry_expected_sid'],'sid_reader':returned['registry_sid_reader']}
    with windows['migration'].same_lab_run_lock(),windows['support'].execution_lock():
        unchanged(c);path=LOCAL_ROOT/'training-run.json';value=json.loads(path.read_bytes());selected=history(c,value)
        holder=core.RunLedger(value['identity_sha256']);holder.root=LOCAL_ROOT;holder.path=path;holder.value=value
        holder.pending_recovery=holder.pending_yield=None
        if not value.get('positive_pressure_recoveries'):
            value['positive_pressure_recoveries']=[h.recovery_link(c)];holder.save()
        current,current_sha=owner.read(PROJECT,**access)
        synchronize_owner(c,current,current_sha,selected,owner=owner,access=access)
        while True:
            selected=history(c,holder.value)
            if selected['last_report'] is not None and selected['last_report']['state']=='training_chunk_complete_and_cleanup_verified':
                return selected['last_report']
            if len(holder.value['attempts'])==2:
                h.require(seconds==c['original']['spec']['policy']['max_runtime_seconds'],'same_yield_policy_required')
                holder.attach_resource_yield(h.recovery(c,str(uuid4())))
            target=selected['durable_checkpoint'];tip,pin=owner.require_latest(PROJECT,
                expected_source_report_sha256=selected['source_report']['sha256'],expected_payload_sha256=target['sha256'],
                progress={k:target[k] for k in ('updates','committed_exposures','cursor')},requested_backend='lab_cuda',**access)
            reservation={'backend':'lab_cuda','attempt_id':str(uuid4()),'parent_source_sha256':c['parent_sha256'],
                'registration_sha256':REGISTRATION_SHA};c['active_reservation']=reservation
            active={**tip,'revision':tip['revision']+1,'previous_sha256':pin,'active':reservation}
            active,active_sha=owner.compare_exchange(PROJECT,pin,active,locks_held=True,**access)
            report=None
            try:report=core.run_chunk(b['context'],b['guard'],holder,seconds=seconds)
            finally:
                if report is not None and report.get('cleanup_verified') is True and report.get('ssh_connection_closed') is True:
                    spec=core.reconstruct_spec(report['spec'],b['guard'])
                    clean=core.cuda.evaluate_cleanup(report['post_exit_audit'],spec).get('cleanup_verified') is True
                    h.require(clean,'actual_typed_cleanup_required_to_clear_owner')
                    latest,latest_sha=owner.read(PROJECT,**access)
                    h.require(latest==active and latest_sha==active_sha,'shared_owner_changed_during_TRAIN')
                    ended={**latest,'revision':latest['revision']+1,'previous_sha256':latest_sha,'active':None}
                    if report.get('state') in h.NORMAL:
                        verified=history(c,holder.value);ended['latest']=h.tip(verified['source_report'],verified['durable_checkpoint'],owner)
                    owner.compare_exchange(PROJECT,latest_sha,ended,locks_held=True,cleanup_verified=True,**access)
            if report is None or report['state']=='training_chunk_complete_and_cleanup_verified':return report
            if not continuous or report['state']!='training_chunk_paused_and_cleanup_verified':return report

def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--execute',action='store_true');p.add_argument('--continue-until-complete',action='store_true')
    p.add_argument('--chunk-seconds',type=int,choices=(1800,3600),default=3600);a=p.parse_args(argv)
    if not a.execute:print(json.dumps({'state':'not_executed','training_started':False}));return 0
    def interrupted(signum,frame):raise InterruptedError('dfine_return_pressure_parent_interrupted')
    handlers={n:signal.signal(n,interrupted) for n in (signal.SIGINT,signal.SIGTERM)}
    try:
        try:v=execute(continuous=a.continue_until_complete,seconds=a.chunk_seconds)
        except Exception as error:
            code=str(error);code=code if len(code)<=160 and code.startswith('dfine_') and all(x in 'abcdefghijklmnopqrstuvwxyz0123456789_' for x in code) else None
            print(json.dumps({'state':'return_pressure_failed_or_not_ready','error_type':type(error).__name__,'error_code':code,'training_started':None}));return 2
    finally:
        for n,handler in handlers.items():signal.signal(n,handler)
    return 0 if v and v.get('state')=='training_chunk_complete_and_cleanup_verified' else 2

if __name__=='__main__':raise SystemExit(main())
