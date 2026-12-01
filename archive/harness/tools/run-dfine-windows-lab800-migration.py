"""Fixed CPU800 migration parent. Inert until reviewed actual download pins exist."""
from __future__ import annotations
import argparse,json,os,sys,time
from copy import deepcopy
from pathlib import Path
from types import FunctionType
from uuid import uuid4

PROJECT=Path(__file__).resolve().parents[1]
if str(PROJECT) not in sys.path:sys.path.insert(0,str(PROJECT))
from mnc_harness import dfine_windows_lab800_migration as c

ROOT=PROJECT/c.ROOT_RELATIVE
QA=PROJECT/'qa-output/dfine-windows-lab800-migration-v1'
REGISTRATION=PROJECT/'configs/dfine-windows-lab800-migration-v1.json'
REGISTRATION_SHA='9ce11b65ed4bc3924c18f8aa1537479ecbe0faea2d19488656354acaf9e73523'
ENV=PROJECT/'runtime/environments/dfine-cuda-cp312-v1'
MANIFEST=ENV/'installed-runtime-manifest.json'
LEDGER=PROJECT/c.HISTORY_PATH
FIT_REPORT={'path':'qa-output/dfine-local-fit-v2/00000000-0000-4000-8000-3e8aa7cc9a8d.json','sha256':'7f519b7c93a53a6e182e8f09dd15183eb283b1ae1e8608b9270850bd12082523'}

def effective_registration(raw):
    value=c.parse(raw);roles=set(c.OWN_PATHS)|set(c.DOWNLOAD_PATHS)|set(c.FIT_PATHS)
    c.require(type(value) is dict and type(value.get('sources')) is dict and set(value['sources'])==roles-{'parent'},'raw_registration_roles_required')
    value=deepcopy(value);value['sources']['parent']={'path':c.OWN_PATHS['parent'],'sha256':c.digest(c.bounded_raw(Path(__file__),limit=512*1024))}
    c.validate_registration(value);return value

def metadata_modules():
    for relative,pin in c.FROZEN_SOURCES.items():c.bounded_raw(PROJECT/relative,pin,512*1024)
    return {name:c.load((relative,pin),'_CPU800_'+name) for name,relative,pin in (
        ('runtime',c.RUNTIME_SOURCE,c.RUNTIME_SOURCE_SHA),('parent_guard',c.PARENT_GUARD_SOURCE,c.PARENT_GUARD_SHA),
        ('support','tools/run-patchcore-local-feature-smoke-v3.py',c.FROZEN_SOURCES['tools/run-patchcore-local-feature-smoke-v3.py']),
        ('control_publish','mnc_harness/dfine_windows_control_publish.py',c.FROZEN_SOURCES['mnc_harness/dfine_windows_control_publish.py']),
        ('backend_owner',*c.BACKEND_SOURCE))}

def prepare():
    c.require(c.sha(REGISTRATION_SHA),'reviewed_registration_not_published')
    raw=c.bounded_raw(REGISTRATION,REGISTRATION_SHA,65536);registration=effective_registration(raw)
    for p in registration['sources'].values():c.bounded_raw(PROJECT/p['path'],p['sha256'],512*1024)
    c.require(registration['fresh_fit_report']==FIT_REPORT,'unchanged_actual_fit_report_required')
    modules=metadata_modules()
    for role in ('download_parent','fit_contract'):
        p=registration['sources'][role];modules[role]=c.load((p['path'],p['sha256']),'_CPU800_'+role)
    downloaded=modules['download_parent'].prepare()
    fit_raw=c.bounded_raw(PROJECT/FIT_REPORT['path'],FIT_REPORT['sha256'])
    p=registration['download_report'];transfer_raw=c.bounded_raw(PROJECT/p['path'],p['sha256'],16*1024**2)
    manifest_raw=c.bounded_raw(MANIFEST,c.RUNTIME_SHA,8*1024**2)
    download_proof={}
    def checked_download(report,*,context):
        value=modules['download_parent'].validate_success(report,context=context);download_proof.update(deepcopy(value));return value
    plan=c.make_plan(downloaded,fit_raw,transfer_raw,registration,
        fit_validator=modules['fit_contract'].validate_actual_fit_report,download_validator=checked_download,
        download_context=downloaded,manifest=c.parse(manifest_raw))
    lab_raw=c.bounded_raw(PROJECT/c.SOURCE_REPORT['path'],c.SOURCE_REPORT['sha256'],16*1024**2)
    history_raw=c.bounded_raw(LEDGER,c.LAB_LEDGER_SHA,2*1024**2);history=c.validate_history(history_raw)
    for p in (c.WINDOWS_HISTORY,c.LATE_JOURNAL):c.bounded_raw(PROJECT/p['path'],p['sha256'],16*1024**2)
    modules['runtime'].verify_base_python()
    pins={**downloaded['source_pins'],**{str(PROJECT/p):h for p,h in c.FROZEN_SOURCES.items()},
        **{str(PROJECT/p['path']):p['sha256'] for p in registration['sources'].values()},str(REGISTRATION):REGISTRATION_SHA,
        str(MANIFEST):c.RUNTIME_SHA,str(LEDGER):c.LAB_LEDGER_SHA,
        **{str(PROJECT/p['path']):p['sha256'] for p in (FIT_REPORT,registration['download_report'],c.SOURCE_REPORT,c.WINDOWS_HISTORY,c.LATE_JOURNAL)}}
    return {'modules':modules,'source':downloaded,'download_context':downloaded,'plan':plan,'registration':registration,
        'registration_raw':raw,'history_raw':history_raw,'history':history,'lab_raw':lab_raw,'fit_raw':fit_raw,'transfer_raw':transfer_raw,
        'fit_report':c.parse(fit_raw),'binding':plan['new_binding'],'source_checkpoint':plan['source_checkpoint'],'source_pins':pins,
        'validated_download_proof':download_proof}

def unchanged(context):
    for path,pin in context['source_pins'].items():c.bounded_raw(path,pin,32*1024**2)
    # Actual original ledgers must still match their closed immutable snapshots.
    c.bounded_raw(PROJECT/'runtime/dfine-lab-return-continuation-v1/training-run.json',c.LAB_LEDGER_SHA,2*1024**2)
    c.bounded_raw(PROJECT/'runtime/dfine-windows-training-v2/run.json',c.WINDOWS_HISTORY['sha256'],2*1024**2)
    return True
source_pins_unchanged=unchanged

def lifecycle(context):
    """Retain the frozen CPU lifecycle; declare every adaptation explicitly.

    No policy, polling, ownership, cleanup or CONTROL-publication branch changes.
    Metadata names, new manifest closure and the reviewed 12GiB profile differ.
    """
    old=c.load(c.OLD_PARENT,'_CPU800_frozen_parent_lifecycle');ns=dict(old.__dict__)
    ns.update(c=c,PROJECT=PROJECT,ROOT=ROOT,QA=QA,REGISTRATION=REGISTRATION,REGISTRATION_SHA=REGISTRATION_SHA,
        LEDGER=LEDGER,source_pins_unchanged=unchanged)
    for name in ('publication_evidence','parent_error_diagnostic','validate_parent_guard','validate_publication','validate_success'):
        f=getattr(old,name);ns[name]=FunctionType(f.__code__,ns,f.__name__,f.__defaults__,f.__closure__)
    original_write=FunctionType(old.write.__code__,ns,'write',old.write.__defaults__,old.write.__closure__)
    def write(path,value):
        if Path(path).name=='manifest.json':value={**value,'source_pins':context['source_pins'],'registration_sha256':REGISTRATION_SHA,
            'validated_download_proof':context['validated_download_proof']}
        return original_write(path,value)
    ns['write']=write
    # Compatibility name in the old proof is changed to an honest origin label.
    c.CPU_REPORT_SHA=c.SOURCE_REPORT['sha256']
    c.adapted_function(c.OLD_PARENT,'validate_execution',[(8,12,1),
        ('source_cpu_report_sha256','origin_report_sha256',1),('same_lab_four_attempts_preserved','original_histories_preserved',1)],ns)
    c.adapted_function(c.OLD_PARENT,'execute_owned',[(8192,12288,1),(8,12,1),
        ('lab450-cpu-report.json','origin-qualified800.json',1),('protected-transfer.json','protected-download.json',1)],ns)
    return ns

def validate_success(report,*,context):
    unchanged(context)  # Metadata/source closure only; never rehash weights here.
    job=report.get('job_id');c.require(type(job) is str and str(__import__('uuid').UUID(job))==job
        and report.get('cwd')==str(ROOT/job) and report.get('migration-result.json',{}).get('path')==str(ROOT/job/'migration-result.json'),
        'exact_owned_CPU_artifact_path_required')
    proof=lifecycle(context)['validate_success'](report,context=context)
    c.require(report.get('history_before')==report.get('history_after')==context['history'],'all_original_histories_required')
    leaf=report['migration-result.json']['value'];c.require(leaf.get('publication_source_sha256')==context['registration']['sources']['worker']['sha256'],'actual_native_publisher_required')
    return {**proof,'source_checkpoint':deepcopy(context['plan']['source_checkpoint']),'origin_report':deepcopy(c.SOURCE_REPORT),
        'download_report':deepcopy(context['registration']['download_report']),'history':deepcopy(context['history']),
        'original_histories_preserved':True,'source_pins':dict(context['source_pins']),
        'publication_source_sha256':context['registration']['sources']['worker']['sha256'],
        'same800_global_tip_relabelled':False,'training_resume_authorized':False}

def same_lab_run_lock():
    # Exact original f0 lock, never a new migration-specific substitute.
    return c.load(c.OLD_PARENT,'_CPU800_original_lock').same_lab_run_lock()

def backend_access(context):
    from mnc_harness.process_runner import _WindowsJob
    api=_WindowsJob().api;io=c.load(c.OLD_WORKER,'_CPU800_registry_SID_reader')
    return {'expected_sid':api.owner_sid(api.kernel.GetCurrentProcess()),'sid_reader':io.owner_sid}

def backend_current(context,access):
    owner=context['modules']['backend_owner'];before,_=owner.read(PROJECT,**access)
    selected=before['selected_backend'];c.require(selected in owner.BACKENDS,'existing_selected_backend_required')
    v,pin=owner.require_latest(PROJECT,
        expected_source_report_sha256=c.SOURCE_REPORT['sha256'],expected_payload_sha256=c.SOURCE_SHA,
        progress=c.PROGRESS,requested_backend=selected,**access)
    # Relative/absolute serialization must resolve to the SAME registered file.
    p=v['latest']['source_report'];source=Path(p['path']);source=source if source.is_absolute() else PROJECT/source
    c.require(source.resolve()==(PROJECT/c.SOURCE_REPORT['path']).resolve() and v['selected_backend']==selected,'selected_exact_origin_required')
    return v,pin

def owner_cleanup_authorized(report,context,ns):
    if report.get('cleanup_verified') is not True or type(report.get('remaining_processes')) is not int or report['remaining_processes']!=0:return False
    if report.get('source_pins_unchanged') is not True or report.get('history_before')!=report.get('history_after'):return False
    if report.get('overall_verified') is True:validate_success(report,context=context);return True
    # Failure is retained and never qualified. A separately completed final
    # report publication plus native cleanup is sufficient only to clear owner.
    path=ROOT/report['job_id']/'control-publication-receipt.json'
    value=c.parse(c.bounded_raw(path,limit=65536))
    c.require(value.get('purpose')=='completed_owned_CPU_failure_report_publication_v1' and value.get('job_id')==report['job_id']
        and value.get('report_sha256')==c.fingerprint(report) and value.get('cleanup_verified') is True
        and type(value.get('remaining_processes')) is int and value['remaining_processes']==0
        and value.get('parent_source_sha256')==context['registration']['sources']['parent']['sha256']
        and value.get('registration_sha256')==REGISTRATION_SHA,'failure_cleanup_publication_required')
    ns['validate_publication'](value['control_publication'])
    c.require(value['control_publication']['completed_calls']==report['control_publication']['completed_calls']+1
        and value['control_publication']['last_by_kind']['heartbeat']==report['control_publication']['last_by_kind']['heartbeat'],
        'failure_final_publication_counter_required')
    return True

def execute():
    context=prepare();c.require(os.name=='nt','windows_required');support=context['modules']['support']
    with same_lab_run_lock(),support.execution_lock():
        context=prepare();unchanged(context);access=backend_access(context);current,pin=backend_current(context,access)
        ROOT.mkdir(parents=True,exist_ok=True);QA.mkdir(parents=True,exist_ok=True)
        signature=c.fingerprint({'registration':REGISTRATION_SHA,'plan':context['plan'],'history':context['history']['sha256']})
        marker=ROOT/(signature+'.claim.json');job=str(uuid4());cwd=ROOT/job
        with marker.open('x',encoding='utf8') as stream:json.dump({'job_id':job,'signature':signature,'created_at':time.time()},stream)
        cwd.mkdir();owner=context['modules']['backend_owner'];active=deepcopy(current)
        # This CPU utility reserves the currently selected TRAIN lineage. It
        # neither selects a backend nor asserts that CPU work used that GPU.
        active.update(revision=current['revision']+1,previous_sha256=pin,active={'backend':current['selected_backend'],'attempt_id':job,
            'parent_source_sha256':context['registration']['sources']['parent']['sha256'],'registration_sha256':REGISTRATION_SHA})
        active,active_pin=owner.compare_exchange(PROJECT,pin,active,locks_held=True,**access)
        ns=lifecycle(context);result=None
        try:
            result=ns['execute_owned'](job,cwd,context)
            report=c.parse(c.bounded_raw(result['path'],result['sha256'],8*1024**2))
            if report.get('overall_verified') is not True and report.get('cleanup_verified') is True and report.get('remaining_processes')==0:
                receipt={'schema_version':1,'purpose':'completed_owned_CPU_failure_report_publication_v1','job_id':job,
                    'report_sha256':c.fingerprint(report),'cleanup_verified':True,'remaining_processes':0,
                    'parent_source_sha256':context['registration']['sources']['parent']['sha256'],'registration_sha256':REGISTRATION_SHA,
                    'control_publication':ns['publication_evidence'](ns['_CONTROL'])}
                with (cwd/'control-publication-receipt.json').open('xb') as stream:
                    stream.write(c.canonical(receipt));stream.flush();os.fsync(stream.fileno())
            if owner_cleanup_authorized(report,context,ns):
                latest,latest_pin=owner.read(PROJECT,**access);c.require(latest==active and latest_pin==active_pin,'owner_changed_during_migration')
                # CPU migration preserves the original qualified logical tip.
                value=deepcopy(latest);value.update(revision=latest['revision']+1,previous_sha256=latest_pin,active=None)
                owner.compare_exchange(PROJECT,latest_pin,value,locks_held=True,cleanup_verified=True,**access)
            return result
        finally:
            # No finally reset: missing/unknown cleanup persists active ownership.
            pass

def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--execute',action='store_true');p.add_argument('--inspect-plan',action='store_true');a=p.parse_args(argv)
    if not a.execute and not a.inspect_plan:print(json.dumps({'state':'not_executed','torch_imported':False,'gpu_used':False}));return 0
    try:
        if a.execute:r=execute()
        else:
            x=prepare();r={'state':'registered_CPU800_plan_only','updates':800,'plan_sha256':c.fingerprint(x['plan']),'execution_attempted':False}
    except BaseException as error:
        print(json.dumps({'state':'not_started_or_unqualified','error_type':type(error).__name__,'execution_attempted':None}));return 2
    print(json.dumps(r,ensure_ascii=False));return 0 if not a.execute or r['overall_verified'] else 1

if __name__=='__main__':raise SystemExit(main())
