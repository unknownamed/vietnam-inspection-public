"""One protected CPU819 generation audit; --observe is read-only SSH, default inert."""
import argparse,hashlib,json,sys,time
from copy import deepcopy
from pathlib import Path
from types import ModuleType
from uuid import UUID,uuid4

PROJECT=Path(__file__).resolve().parents[1]
CONTRACT=PROJECT/'mnc_harness/dfine_lab_return_pressure_recovery.py'
CONTRACT_SHA='0ffe254dbbdb0fc83c0235adc52b0c4fb64ecbc5b209093ba3659ecced620b53'
REGISTRATION=PROJECT/'configs/dfine-lab-return-pressure-cpu-recovery-v1.json'
REGISTRATION_SHA='4cee3b68d225743cbd2fa3f3cd8358bd6445874547cd73839334636cb8f03929'
QA=PROJECT/'qa-output/dfine-lab-return-pressure-cpu-recovery'


def digest(raw):return hashlib.sha256(raw).hexdigest()
def prepare():
    if type(CONTRACT_SHA) is not str or type(REGISTRATION_SHA) is not str:raise ValueError('dfine_return_pressure_registration_pending')
    raw=CONTRACT.read_bytes()
    if len(raw)>512*1024 or digest(raw)!=CONTRACT_SHA:raise ValueError('dfine_return_pressure_contract_changed')
    c=ModuleType('_return_pressure_CPU_adapter');c.__file__=str(CONTRACT);sys.modules[c.__name__]=c;exec(compile(raw,str(CONTRACT),'exec'),c.__dict__)
    p=c.prepare(json.loads(c.read(REGISTRATION,REGISTRATION_SHA,65536)));p.update(c=c,adapter_source_sha256=digest(Path(__file__).read_bytes()))
    p['source_pins'].update({str(CONTRACT):CONTRACT_SHA,str(REGISTRATION):REGISTRATION_SHA,str(Path(__file__).resolve()):p['adapter_source_sha256']})
    return p


def current_owner(p):
    returned=p['training']['return_context'];owner=returned['backend_owner'];cp=p['previous_checkpoint']
    access={'expected_sid':returned['registry_expected_sid'],'sid_reader':returned['registry_sid_reader']}
    value,sha=owner.require_latest(PROJECT,expected_source_report_sha256=p['c'].PREVIOUS[1],expected_payload_sha256=cp['sha256'],
        progress={k:cp[k] for k in ('updates','committed_exposures','cursor')},requested_backend='lab_cuda',**access)
    p['c'].require(value['selected_backend']=='lab_cuda','Root_LAB_selection_required')
    return owner,access,value,sha


def fresh_observation(p):
    c=p['c'];parent=p['parent'];registration=p['source_registration'];generation=p['tools'][0]
    pin=parent.poll_resources(p['original_raw'],registration=registration)
    raw=c.read(pin['path'],pin['sha256'],1024**2);value=json.loads(raw)
    proof=generation.resource_report(value,guard=p['tools'][4],registration=registration,
        expected_parent_sha256=c.FIXED['generation_parent'][1])
    return pin,raw,proof


def observe():
    p=prepare();windows=p['training']['return_context']['windows_context'];c=p['c']
    with windows['migration'].same_lab_run_lock(),windows['support'].execution_lock():
        c.unchanged(p,current=True);current_owner(p)
        pin,_,proof=fresh_observation(p);c.unchanged(p,current=True)
        return {'state':proof['kind'],'resource_report':pin,'stop_reasons':proof.get('resource_stop_reasons'),
            'model_imported':False,'gpu_used':False,'CPU_verification_started':False,'resource_limits_unchanged':True}


def validate_success(report,*,context):
    p=context;c=p['c'];c.unchanged(p)
    job=report.get('job_id');c.require(type(job) is str and str(UUID(job))==job,'canonical_CPU_uuid_required')
    own=QA/(job+'-recovery.json');raw=c.read(own,limit=8*1024**2)
    c.require(json.loads(raw)==report and report.get('state')=='return_pressure_generation_CPU819_and_cleanup_verified'
        and report.get('adapter_source_sha256')==p['adapter_source_sha256'] and report.get('registration_sha256')==REGISTRATION_SHA
        and report.get('original_report')==c.pin(c.ORIGINAL) and report.get('old_ledger_pin')==c.pin(c.LEDGER)
        and report.get('physical_training_guard')==c.pin(c.FIXED['training_guard'])
        and report.get('frozen_GEN_parent')==c.pin(c.FIXED['generation_parent'])
        and report.get('owner_cleanup_error_type') is None
        and report.get('original_failed_attempt_rewritten') is False,'actual_adapter_provenance_required')
    cpupin=report['cpu_report'];c.require(Path(cpupin['path'])==p['parent'].QA/(job+'.json'),'actual_frozen_CPU_report_path_required')
    cpu_raw=c.read(cpupin['path'],cpupin['sha256'],4*1024**2);cpu=json.loads(cpu_raw)
    value=p['parent'].validate_success(cpu,p['source_registration'],p['tools']);durable=c.qualified_progress(value)
    clearance=__import__('base64').b64decode(cpu['resource_clearance_raw_base64'],validate=True)
    resource=p['tools'][0].resource_report(json.loads(clearance),guard=p['tools'][4],registration=p['source_registration'],
        expected_parent_sha256=c.FIXED['generation_parent'][1])
    c.require(resource['kind']=='resource_clearance_verified' and 0<=cpu['started_at']-resource['observed_at_unix']<=5
        and report['resource_report']=={'path':str(p['parent'].QA/'resources'/(digest(clearance)+'.json')),
            'sha256':digest(clearance),'observed_at_unix':resource['observed_at_unix']},'actual_fresh_resource_clearance_required')
    claim=json.loads(c.read(QA/'intents'/(REGISTRATION_SHA+'.json'),limit=16384))
    c.require(claim=={'job_id':job,'registration_sha256':REGISTRATION_SHA,'original_report':c.pin(c.ORIGINAL),'old_ledger_pin':c.pin(c.LEDGER),
        'state':'reserved_never_reset','resource_report':report['resource_report'],'adapter_source_sha256':p['adapter_source_sha256']},'actual_single_CPU_intent_required')
    c.require(cpu.get('original_training_report_raw_base64')==__import__('base64').b64encode(p['original_raw']).decode()
        and cpu.get('job_id')==job and cpu.get('generation_recovery_plan',{}).get('source_registration')==p['source_registration']
        and report.get('source_pins')==p['source_pins'] and p['tools'][0].finite(report.get('cpu_elapsed_wall_seconds'))
        and report['cpu_elapsed_wall_seconds']>0,'exact_original_and_CPU_cost_required')
    receipt={'path':'/tmp/mnc-harness-1015/'+job+'/generation-recovery-receipt.json',
        'sha256':cpu['post_exit_audit']['generation_recovery_receipt_sha256']}
    return {'state':report['state'],'durable_checkpoint':durable,'original_report':report['original_report'],
        'cpu_report':cpupin,'cpu_receipt':receipt,'source_registration':p['source_registration'],
        'cpu_elapsed_wall_seconds':report['cpu_elapsed_wall_seconds'],'cpu_qualification_report':{'path':str(own),'sha256':digest(raw)},
        'old_ledger_pin':{'path':str(PROJECT/c.LEDGER[0]),'sha256':c.LEDGER[1]},'positive_resource_cause_observed':True,
        'original_failed_attempt_rewritten':False,'checkpoint_deserialized':False,'training_resume_authorized':False}


def execute():
    started=time.time();p=prepare();c=p['c'];windows=p['training']['return_context']['windows_context']
    with windows['migration'].same_lab_run_lock(),windows['support'].execution_lock():
        c.unchanged(p,current=True);owner,access,tip,tipsha=current_owner(p)
        resource,clearance,proof=fresh_observation(p)
        c.require(proof['kind']=='resource_clearance_verified' and 0<=time.time()-proof['observed_at_unix']<=5,'fresh_unchanged_resource_clearance_required')
        QA.mkdir(exist_ok=True);claims=QA/'intents';claims.mkdir(exist_ok=True);job=str(uuid4())
        claim={'job_id':job,'registration_sha256':REGISTRATION_SHA,'original_report':c.pin(c.ORIGINAL),'old_ledger_pin':c.pin(c.LEDGER),
            'state':'reserved_never_reset','resource_report':resource,'adapter_source_sha256':p['adapter_source_sha256']}
        with (claims/(REGISTRATION_SHA+'.json')).open('xb') as stream:stream.write(c.canonical(claim))
        active={'backend':'lab_cuda','attempt_id':job,'parent_source_sha256':p['adapter_source_sha256'],'registration_sha256':REGISTRATION_SHA}
        selected={**deepcopy(tip),'revision':tip['revision']+1,'previous_sha256':tipsha,'active':active}
        owner.compare_exchange(PROJECT,tipsha,selected,locks_held=True,**access)
        report={'schema_version':1,'job_id':job,'state':'return_pressure_generation_not_qualified','started_at':started,
            'adapter_source_sha256':p['adapter_source_sha256'],'registration_sha256':REGISTRATION_SHA,
            'original_report':c.pin(c.ORIGINAL),'old_ledger_pin':c.pin(c.LEDGER),'physical_training_guard':c.pin(c.FIXED['training_guard']),
            'frozen_GEN_parent':c.pin(c.FIXED['generation_parent']),'source_pins':p['source_pins'],'original_failed_attempt_rewritten':False,
            'resource_report':resource}
        try:
            result=p['parent'].run_protected(p['original_raw'],clearance,registration=p['source_registration'],job_id=job)
            report['cpu_report']={k:result[k] for k in ('path','sha256')}
            cpu=json.loads(c.read(result['path'],result['sha256'],4*1024**2))
            value=p['parent'].validate_success(cpu,p['source_registration'],p['tools']);c.qualified_progress(value)
            report['state']='return_pressure_generation_CPU819_and_cleanup_verified'
        except BaseException as error:
            report.update(error_type=type(error).__name__)
            code=str(error);report['error_code']=code if len(code)<=160 and code.startswith('dfine_') and all(v in 'abcdefghijklmnopqrstuvwxyz0123456789_' for v in code) else None
            raise
        finally:
            original=sys.exc_info()[1];final_error=None
            try:
                if report.get('cpu_report'):
                    cpu=json.loads(c.read(report['cpu_report']['path'],report['cpu_report']['sha256'],4*1024**2))
                    p['tools'][0].cpu_context(cpu,guard=p['tools'][4],source_registration=p['source_registration'],
                        expected_helper_sha256=p['parent'].HELPER_SHA,expected_contract_sha256=p['parent'].CONTRACT_SHA,
                        expected_parent_sha256=c.FIXED['generation_parent'][1])
                    current,sha=owner.read(PROJECT,**access);c.require(current['active']==active,'CPU_owner_changed')
                    owner.compare_exchange(PROJECT,sha,{**current,'revision':current['revision']+1,'previous_sha256':sha,'active':None},
                        locks_held=True,cleanup_verified=True,**access)
            except Exception as error:report['owner_cleanup_error_type']=type(error).__name__
            report.update(ended_at=time.time(),cpu_elapsed_wall_seconds=time.time()-started)
            try:c.unchanged(p,current=True)
            except BaseException as error:
                final_error=error;report.update(state='return_pressure_generation_not_qualified',source_final_error_type=type(error).__name__)
            with (QA/(job+'-recovery.json')).open('xb') as stream:stream.write(c.canonical(report))
            if final_error is not None and original is None:raise final_error
        return validate_success(report,context=p)


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__);group=parser.add_mutually_exclusive_group()
    group.add_argument('--execute',action='store_true');group.add_argument('--observe',action='store_true');a=parser.parse_args(argv)
    if not a.execute and not a.observe:print(json.dumps({'state':'not_executed','ssh_connected':False,'GPU_or_model_used':False}));return 0
    value=execute() if a.execute else observe()
    print(json.dumps(value,ensure_ascii=False));return 0


if __name__=='__main__':raise SystemExit(main())
