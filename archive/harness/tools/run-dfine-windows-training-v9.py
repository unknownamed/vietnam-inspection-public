"""Same72403 LAB800 -> native Windows normal TRAIN. Default closed.

The source LAB and seven-row Windows journals are immutable ancestors. A new
private continuation journal carries their full cost/state provenance. Native
state migration never changes the logical800 tip; only audited TRAIN advances.
"""
from __future__ import annotations
import argparse,hashlib,json,os,re,sys,time
from pathlib import Path
from uuid import uuid4,UUID
PROJECT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(PROJECT))
from mnc_harness import dfine_windows_training_contract_v9 as c

BASE_PARENT=('tools/run-dfine-windows-training-v8.py','470026c071f455a07e39eeedfc1284251d1774cd7a30ee90eb3bd3684d5c3f75')
REGISTRATION=PROJECT/'configs/dfine-windows-training-v9.json'
REGISTRATION_SHA='d1b479aff8856a2ec2bb2d0565fa673815bbe71a422209da321ad913c5aefc26'
ROOT=PROJECT/c.STAGE_ROOT
QA=PROJECT/'qa-output/dfine-windows-training-v9'
FIT_REPORT=('qa-output/dfine-local-fit-v2/00000000-0000-4000-8000-3e8aa7cc9a8d.json',
    '7f519b7c93a53a6e182e8f09dd15183eb283b1ae1e8608b9270850bd12082523')
FIT_CONTRACT=('mnc_harness/dfine_windows_fit_contract_v2.py','587136a83075cb9eda00395b1bfc7ab5b844b75c02de7ff6f322c09c7d04cbea')
FIT_PARENT_SHA='b366ec087bc9bc0e9e3b1e9659c722e6c40ba31d7ec90ef3748d4b139f5d4353'

def prepare():
    c.require(c.sha(REGISTRATION_SHA),'lab800_native_migration_registration_pending')
    mc=c.load(PROJECT/c.MIGRATION['contract'][0],c.MIGRATION['contract'][1],'_v9_fixed_metadata')
    raw=mc.bounded_raw(REGISTRATION,REGISTRATION_SHA,65536);value=mc.parse(raw)
    c.require(type(value) is dict and 'parent' not in value.get('sources',{}),'parent_identity_is_fixed_entrypoint_only')
    parent_raw=mc.bounded_raw(Path(__file__),limit=512*1024)
    value['sources']={**value['sources'],'parent':{'path':c.SOURCES['parent'],'sha256':c.digest(parent_raw)}}
    registration=c.registration(value)
    migration_pin=registration['migration_parent'];migration_parent=c.load(PROJECT/migration_pin['path'],migration_pin['sha256'],'_v9_actual_migration_parent')
    migration_context=migration_parent.prepare()
    migration_raw=mc.bounded_raw(PROJECT/registration['migration_report']['path'],registration['migration_report']['sha256'])
    migration_report=mc.parse(migration_raw)
    proof=migration_parent.validate_success(migration_report,context=migration_context)
    initial=proof['durable_checkpoint'];origin=proof['source_checkpoint']
    c.require(proof.get('state')=='windows_checkpoint_migrated_and_cpu_cleanup_verified'
        and migration_report.get('overall_verified') is True and migration_report.get('cleanup_verified') is True
        and type(migration_report.get('remaining_processes')) is int and migration_report['remaining_processes']==0
        and migration_report.get('gpu_used') is False and all(origin.get(k)==v for k,v in c.SOURCE_PROGRESS.items())
        and origin.get('sha256')==c.ORIGIN_PAYLOAD and all(initial.get(k)==origin[k] for k in c.SOURCE_PROGRESS)
        and initial['binding']!=origin['binding'] and initial['sha256']!=origin['sha256']
        and proof.get('origin_report')==c.ORIGIN
        and proof.get('publication_source_sha256')==registration['native_migration_worker_sha256'],
        'actual_native800_state_equality_and_cleanup_required')
    history=proof.get('history');c.require(type(history) is dict and history.get('original_histories_preserved') is True,
        'immutable_old_windows7_and_lab3_histories_required')
    runtime=c.load(PROJECT/c.RUNTIME_SOURCE,c.RUNTIME_SOURCE_SHA,'_v9_fixed_native_runtime');runtime.verify_base_python()
    fit_raw=mc.bounded_raw(PROJECT/FIT_REPORT[0],FIT_REPORT[1]);fit=mc.parse(fit_raw)
    fit_contract=c.load(PROJECT/FIT_CONTRACT[0],FIT_CONTRACT[1],'_v9_actual_fit_validator')
    fit_contract.validate_actual_fit_report(fit,expected_parent_sha256=FIT_PARENT_SHA)
    fit_root=Path(fit['cwd']);train_raw=mc.bounded_raw(fit_root/'train-manifest.json',limit=2*1024**2)
    settings_raw=mc.bounded_raw(fit_root/'settings.json',mc.SETTINGS_SHA,65536)
    geometry=c.load(PROJECT/'mnc_harness/dfine_training.py',c.GEOMETRY_SHA,'_v9_fixed_geometry')
    train=geometry.validate_original_training_manifest(mc.parse(train_raw));geometry.TrainSettings(**mc.parse(settings_raw))
    c.require(train['member_fingerprint']==initial['binding']['train_member_fingerprint'],'original_train_members_changed')
    receipt=fit['fit-probe_fit-probe-receipt.json'];fit_receipt_raw=c.canonical(receipt['value'])
    c.require(c.digest(fit_receipt_raw)==receipt['sha256'],'actual_fit_receipt_raw_changed')
    modules={role:c.load(PROJECT/pin['path'],pin['sha256'],'_v9_fixed_'+role) for role,pin in registration['sources'].items()
        if role in ('io','parent_guard','control_publisher','local_pilot','backend_owner')}
    support=c.load(PROJECT/'tools/run-patchcore-local-feature-smoke-v3.py',
        '1006f8afe78b9c8f6cd25a629572f5933281beac8c2d4feedd4667eebc0d272b','_v9_native_owner')
    locks=c.load(PROJECT/c.MIGRATION['parent'][0],c.MIGRATION['parent'][1],'_v9_original_run_lock')
    pins={str(REGISTRATION):REGISTRATION_SHA,str(Path(__file__).resolve()):c.digest(parent_raw),
        str(PROJECT/BASE_PARENT[0]):BASE_PARENT[1],str(PROJECT/c.BASE[0]):c.BASE[1],
        str(PROJECT/FIT_REPORT[0]):FIT_REPORT[1],str(PROJECT/FIT_CONTRACT[0]):FIT_CONTRACT[1]}
    for pin in registration['sources'].values():pins[str(PROJECT/pin['path'])]=pin['sha256']
    for pin in (registration['migration_parent'],registration['migration_report']):pins[str(PROJECT/pin['path'])]=pin['sha256']
    pins.update({str(path):pin for path,pin in migration_context.get('source_pins',{}).items()})
    context={'registration':registration,'mc':mc,'migration_parent':migration_parent,'migration_context':migration_context,
        'migration_proof':proof,'migration':locks,'runtime':runtime,'support':support,**modules,
        'pilot':modules['local_pilot'],'binding':initial['binding'],'initial_resume':initial,'global_initial':origin,
        'train_raw':train_raw,'settings_raw':settings_raw,'fit_receipt_raw':fit_receipt_raw,
        'assets_code_pins':fit['manifest.json']['value']['source_pins'],'source_pins':pins,
        'history_anchor':{'purpose':'same72403_LAB800_native_return_v1','migration_report':registration['migration_report'],
            'origin_report':c.ORIGIN,'history':history,'source_checkpoint':origin,'native_checkpoint':initial,
            'migration_did_not_advance_global_tip':True,'future_training_bitwise_identity_claimed':False}}
    worker=c.load(PROJECT/c.SOURCES['worker'],registration['sources']['worker']['sha256'],'_v9_bootstrap_preflight')
    worker.build_worker()['verified_assets_code'](mc,PROJECT/'runtime/dfine-windows-assets-v1',context['assets_code_pins'])
    unchanged(context);return context

def unchanged(context):
    for path,pin in context['source_pins'].items():context['mc'].bounded_raw(path,pin,16*1024**2)

def native_parent():
    """Exact V8 ownedStage, baseline ordering and finally cleanup; new globals."""
    parent=c.verified_module(*BASE_PARENT,'_v9_pinned_owned_stage')
    parent.c=c;parent.PROJECT=PROJECT;parent.ROOT=ROOT;parent.QA=QA;parent.unchanged=unchanged
    return parent

def own_stage(context,manifest,*,gpu,job_id):return native_parent().own_stage(context,manifest,gpu=gpu,job_id=job_id)
def prelaunch_admission(context):return native_parent().prelaunch_admission(context)
def backend_access(context):return native_parent().backend_access(context)
def write(path,value):return native_parent().write(path,value)

def report_bytes(context,pin):
    c.require(type(pin) is dict and set(pin)=={'path','sha256'} and c.sha(pin['sha256']),'actual_report_pin_required')
    return context['mc'].bounded_raw(pin['path'],pin['sha256'],16*1024**2)

def read_report(context,pin):return context['mc'].parse(report_bytes(context,pin))

def validate_attempt(context,report,pin,initial,global_initial,initial_pin):
    c.require(report.get('initial_resume')==initial and report.get('global_initial_checkpoint')==global_initial
        and same_report(report.get('initial_qualified_report'),initial_pin,context)
        and report.get('history_anchor_sha256')==c.fingerprint(context['history_anchor']),
        'same_native_state_and_original_global_tip_required')
    for role in ('gpu','audit'):
        stage=report.get(role+'_stage');stage_pin=report.get(role+'_report')
        c.require(type(stage) is dict and type(stage_pin) is dict and stage_pin.get('path')==str(QA/(stage['job_id']+'.json'))
            and read_report(context,stage_pin)==stage,'actual_reserved_stage_raw_required')
    proof=c.classify(report,registration_value=context['registration'],initial_resume=initial,io=context['io'])
    c.require(report.get('qualification')==proof and report.get('state')==proof['state'],'actual_native_stage_qualification_required')
    return proof

def ledger(context):
    path=ROOT/'run.json';anchor=context['history_anchor']
    if not path.exists():return {'schema_version':1,'training_run_id':c.RUN,'identity_sha256':c.IDENTITY,
        'anchor':anchor,'state':'ready','active_job_id':None,'active_stage_job_id':None,'active_stage_role':None,'attempts':[]}
    value=context['mc'].parse(context['mc'].bounded_raw(path,limit=8*1024**2))
    c.require(value.get('schema_version')==1 and type(value.get('schema_version')) is int and value.get('training_run_id')==c.RUN
        and value.get('identity_sha256')==c.IDENTITY and value.get('anchor')==anchor and type(value.get('attempts')) is list,
        'same_run_immutable_ancestor_anchor_required')
    c.require(value.get('state')!='blocked' and all(value.get(k) is None for k in ('active_job_id','active_stage_job_id','active_stage_role')),
        'new_failed_or_unknown_attempt_holds')
    initial=context['initial_resume'];global_initial=context['global_initial'];initial_pin={'path':str(PROJECT/c.ORIGIN['path']),'sha256':c.ORIGIN['sha256']}
    for row in value['attempts']:
        report=read_report(context,row['report'])
        c.require(type(report.get('attempt_id')) is str and str(UUID(report['attempt_id']))==report['attempt_id']
            and row['report']['path']==str(QA/(report['attempt_id']+'-attempt.json'))
            and c.finite(row.get('elapsed_wall_seconds')) and row['elapsed_wall_seconds']>0
            and row['elapsed_wall_seconds']==report.get('elapsed_wall_seconds'),'original_cost_and_attempt_required')
        proof=validate_attempt(context,report,row['report'],initial,global_initial,initial_pin)
        c.require(row.get('state')==proof['state'],'retained_actual_state_required')
        initial=global_initial=proof['durable_checkpoint'];initial_pin=row['report']
    expected='ready' if not value['attempts'] else 'completed' if report['qualification']['training_completed'] else 'paused'
    c.require(value['state']==expected,'continuation_state_changed');return value

def latest(context,state):
    if not state['attempts']:return context['initial_resume'],context['global_initial'],{'path':str(PROJECT/c.ORIGIN['path']),'sha256':c.ORIGIN['sha256']}
    row=state['attempts'][-1];proof=read_report(context,row['report'])['qualification'];cp=proof['durable_checkpoint'];return cp,cp,row['report']

def same_report(actual,expected,context):
    if type(actual) is not dict or type(expected) is not dict or set(actual)!=set(expected) or set(expected)!={'path','sha256'}:return False
    if actual['sha256']!=expected['sha256'] or type(actual['path']) is not str or type(expected['path']) is not str:return False
    left,right=Path(actual['path']),Path(expected['path'])
    if '..' in left.parts or '..' in right.parts:return False
    left=left if left.is_absolute() else PROJECT/left;right=right if right.is_absolute() else PROJECT/right
    if left.resolve()!=right.resolve():return False
    try:context['mc'].bounded_raw(left,actual['sha256'],16*1024**2)
    except (OSError,ValueError):return False
    return True

def reserve_backend(context,global_initial,source_pin,access,attempt):
    owner=context['backend_owner'];value,pin=owner.require_latest(PROJECT,
        expected_source_report_sha256=source_pin['sha256'],expected_payload_sha256=global_initial['sha256'],
        progress={k:global_initial[k] for k in c.SOURCE_PROGRESS},requested_backend='windows_cuda',**access)
    c.require(value['active'] is None and same_report(value['latest']['source_report'],source_pin,context),'current_latest800_or_native_successor_required')
    proposed=json.loads(c.canonical(value));proposed.update(revision=value['revision']+1,previous_sha256=pin,
        active={'backend':'windows_cuda','attempt_id':attempt,'parent_source_sha256':context['registration']['sources']['parent']['sha256'],
            'registration_sha256':c.fingerprint(context['registration'])})
    actual,pin=owner.compare_exchange(PROJECT,pin,proposed,locks_held=True,**access)
    return {'value':actual,'sha256':pin,'original_two_locks_held':True}

def finish_backend(context,access,reservation,report,pin,*,cleanup_verified):
    # The existing V8 method advances only an actual qualification. No migration
    # or same800 publication can enter this branch; classify requires advance.
    return native_parent().finish_backend(context,access,reservation,report,pin,cleanup_verified=cleanup_verified)

def reconcile_backend(context,state,access):
    owner=context['backend_owner'];value,pin=owner.read(PROJECT,**access);native,global_initial,source_pin=latest(context,state)
    if value['active'] is not None:
        c.require(bool(state['attempts']),'unknown_owner_holds');row=state['attempts'][-1];report=read_report(context,row['report'])
        reservation=report['backend_owner_reservation'];c.require(value==reservation['value'] and pin==reservation['sha256'],'unknown_owner_holds')
        finish_backend(context,access,reservation,report,row['report'],cleanup_verified=True)
    value,pin=owner.require_latest(PROJECT,expected_source_report_sha256=source_pin['sha256'],expected_payload_sha256=global_initial['sha256'],
        progress={k:global_initial[k] for k in c.SOURCE_PROGRESS},requested_backend='windows_cuda',**access)
    c.require(value['active'] is None and same_report(value['latest']['source_report'],source_pin,context),'current_tip_or_backend_changed')

def validate_success(report,*,context):
    unchanged(context);state=ledger(context);attempt=report.get('attempt_id')
    pin={'path':str(QA/(str(attempt)+'-attempt.json')),'sha256':c.fingerprint(report)}
    c.require(any(row.get('report')==pin for row in state['attempts']) and read_report(context,pin)==report,'actual_retained_attempt_required')
    return {**report['qualification'],'original_attempt_report':pin,'training_run_id':c.RUN,
        'original_history_preserved':True,'history_anchor':context['history_anchor'],'migration_did_not_advance_global_tip':True,
        'retained_ledger_sha256':c.digest(context['mc'].bounded_raw(ROOT/'run.json'))}

def execute(continuous=False):
    context=prepare();c.require(os.name=='nt','windows_required')
    with context['migration'].same_lab_run_lock(),context['support'].execution_lock():
        unchanged(context);ROOT.mkdir(parents=True,exist_ok=True);QA.mkdir(parents=True,exist_ok=True)
        state=ledger(context);access=backend_access(context);reconcile_backend(context,state,access)
        if state['state']=='completed':return {'state':'already_completed','new_execution':False}
        while True:
            admission=prelaunch_admission(context)
            if admission['admitted'] is not True:return {'state':'waiting_resources','new_execution':False,'training_attempt_reserved':False,
                'model_execution_attempted':False,'next_poll_seconds':60,'admission':admission}
            initial,global_initial,initial_pin=latest(context,state);attempt=str(uuid4());path=QA/(attempt+'-attempt.json')
            reservation=reserve_backend(context,global_initial,initial_pin,access,attempt)
            report={'schema_version':1,'attempt_id':attempt,'training_run_id':c.RUN,'mode':'continue_training','initial_resume':initial,
                'global_initial_checkpoint':global_initial,'initial_qualified_report':reservation['value']['latest']['source_report'],
                'source_registration_sha256':c.fingerprint(context['registration']),'history_anchor_sha256':c.fingerprint(context['history_anchor']),
                'same_run_LAB800_migration':context['registration']['migration_report'],'original_history_preserved':True,
                'migration_did_not_advance_global_tip':True,'prelaunch_resource_admission':admission,'backend_owner_reservation':reservation,
                'normal_policy_sha256':c.fingerprint(c.NORMAL_POLICY),'confidence':None,'state':'not_qualified'}
            state.update(state='active',active_job_id=attempt);write(ROOT/'run.json',state);started=time.monotonic();interruption=None
            try:
                job=str(uuid4());report['reserved_gpu_job_id']=job;state.update(active_stage_job_id=job,active_stage_role='train_gpu')
                write(path,report);write(ROOT/'run.json',state)
                gpu,gpu_pin=own_stage(context,{'role':'train_gpu','mode':'continue_training','resume':initial,
                    'soft_deadline_monotonic':time.monotonic()+c.NORMAL_POLICY['gpu_soft_deadline_seconds']},gpu=True,job_id=job)
                report.update(gpu_stage=gpu,gpu_report=gpu_pin);c.native(gpu,gpu=True)
                c.require(gpu.get('error_type') is None and gpu.get('failure.json') is None and gpu.get('result.json') is not None,'gpu_failure_holds_before_audit')
                audit_job=str(uuid4());report['reserved_audit_job_id']=audit_job;state.update(active_stage_job_id=audit_job,active_stage_role='post_exit_cpu_audit')
                write(path,report);write(ROOT/'run.json',state)
                audit,audit_pin=own_stage(context,{'role':'post_exit_cpu_audit','mode':'continue_training','resume':initial,
                    'selected_output':str(Path(gpu['cwd'])/'training'),'gpu_stage_externally_cleaned':True,'gpu_stage_job_id':job},gpu=False,job_id=audit_job)
                report.update(audit_stage=audit,audit_report=audit_pin);unchanged(context)
                report.update(source_pins_unchanged=True,original_ledger_unchanged=True)
                proof=c.classify(report,registration_value=context['registration'],initial_resume=initial,io=context['io'])
                report.update(qualification=proof,state=proof['state'])
            except BaseException as error:
                code=str(error) if type(error) is ValueError else ''
                report.update(error_type=type(error).__name__,error_code=code if len(code)<=160 and re.fullmatch(r'(dfine_windows_train_|local_smoke_)[a-z0-9_]+',code) else None)
                state['state']='blocked'
                if isinstance(error,(KeyboardInterrupt,SystemExit)):interruption=error;report['interrupted']=True
            finally:
                clean=False;stage_job=state.get('active_stage_job_id')
                if stage_job is not None:
                    try:
                        raw=context['mc'].bounded_raw(QA/(stage_job+'.json'));stage=context['mc'].parse(raw)
                        c.native(stage,gpu=state['active_stage_role']=='train_gpu');clean=True
                        report['last_stage_cleanup_report']={'path':str(QA/(stage_job+'.json')),'sha256':c.digest(raw)}
                    except BaseException as error:report['last_stage_cleanup_error_type']=type(error).__name__
                report['elapsed_wall_seconds']=time.monotonic()-started;write(path,report);pin={'path':str(path),'sha256':c.digest(context['mc'].bounded_raw(path))}
                state['attempts'].append({'report':pin,'state':report['state'],'elapsed_wall_seconds':report['elapsed_wall_seconds']})
                if clean:state.update(active_job_id=None,active_stage_job_id=None,active_stage_role=None)
                if 'qualification' in report:state['state']='completed' if report['qualification']['training_completed'] else 'paused'
                write(ROOT/'run.json',state);finish_backend(context,access,reservation,report,pin,cleanup_verified=clean)
            if interruption is not None:raise interruption
            if state['state']=='blocked' or not continuous or state['state']=='completed':return {'state':state['state'],'report':pin,'new_execution':True}

def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--execute',action='store_true');parser.add_argument('--continue-until-complete',action='store_true')
    args=parser.parse_args(argv)
    if not args.execute:print(json.dumps({'state':'not_executed','model_imported':False,'gpu_used':False}));return 0
    try:value=execute(args.continue_until_complete)
    except BaseException as error:
        text=str(error) if type(error) is ValueError else '';print(json.dumps({'state':'held','error_type':type(error).__name__,
            'error_code':text if len(text)<=160 and re.fullmatch('dfine_windows_train_[a-z0-9_]+',text) else None}));return 1
    print(json.dumps(value,ensure_ascii=True));return 0 if value['state'] in ('paused','completed','already_completed','waiting_resources') else 1

if __name__=='__main__':raise SystemExit(main())
