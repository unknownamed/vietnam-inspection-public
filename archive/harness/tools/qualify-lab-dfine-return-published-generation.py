"""Metadata-only qualification of an already completed frozen CPU800 audit.

No CPU worker, payload reader, SSH or model is invoked. The failed strict819
adapter stays failed. A bounded unhashed-journal observation is advisory only.
"""
from copy import deepcopy
import argparse,base64,hashlib,json,math,sys,time
from pathlib import Path
from types import ModuleType

PROJECT=Path(__file__).resolve().parents[1]
QA=PROJECT/'qa-output/dfine-lab-return-pressure-cpu-recovery'
ADAPTER=('tools/run-lab-dfine-return-pressure-cpu-recovery.py','0eb69776ead6cf93a49c8473a3984f45b530606c46e794a61af9a0363f750bf2')
JOB='00000000-0000-4000-8000-be49d7ea1119'
CPU=('qa-output/dfine-lab-return-pressure-cpu-recovery/protected/'+JOB+'.json','c2a5099208ff75ddb9c40a40f9fb19e7c117abe71084e3a44dc134066e163324')
FAILED=('qa-output/dfine-lab-return-pressure-cpu-recovery/'+JOB+'-recovery.json','f1ebd19c1f555c876d70b584c76256af3c3e0f7de04e5da116e48f43133752f0')
OBSERVATION=('qa-output/dfine-lab-return-training-v1/00000000-0000-4000-8000-ba8ef1671fb2-readonly-progress-1.json','6047cb4259370a3bdf28c50186b7d58b068002d3c85e0968c987770f6c2e8a67')
STATE='return_pressure_published800_CPU_and_cleanup_verified'
OUTPUT=QA/(JOB+'-published800-qualification.json')
PROGRESS={'updates':800,'committed_exposures':12680,'cursor':{'epoch':12,'index':704}}


def digest(raw):return hashlib.sha256(raw).hexdigest()
def canonical(v):return json.dumps(v,sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False).encode()
def require(ok,code):
    if ok is not True:raise ValueError('dfine_published_generation_'+code)
def pin(pair):return dict(zip(('path','sha256'),pair))
def finite(v):return type(v) in (int,float) and math.isfinite(v)


def loss_record(observation,durable):
    require(observation.get('schema_version')==1 and observation.get('purpose')=='bounded_readonly_active_TRAIN_journal_observation'
        and observation.get('job_id')=='00000000-0000-4000-8000-ba8ef1671fb2' and observation.get('journal_present') is True
        and observation.get('progress_is_not_qualification') is True and observation.get('ssh_connection_closed') is True
        and observation.get('GPU_or_model_or_signal_called') is False,'original_advisory_observation_required')
    last=observation.get('last_optimizer_commit') or {};observed={k:last.get(k) for k in PROGRESS}
    require(observed=={'updates':819,'committed_exposures':12974,'cursor':{'epoch':13,'index':0}}
        and all(type(last.get(k)) is int for k in ('updates','committed_exposures'))
        and all(type(v) is int for v in last['cursor'].values()),'unchanged_provisional_observed_progress_required')
    return {'observation_report':pin(OBSERVATION),'observed_optimizer_commit':observed,
        'qualified_published_progress':{k:durable[k] for k in PROGRESS},
        'observed_unsaved_optimizer_updates':last['updates']-durable['updates'],
        'observed_committed_crop_delta':last['committed_exposures']-durable['committed_exposures'],
        'observed_counts_are_provisional':True,'observation_basis':'pinned_observation_without_original_journal_SHA',
        'journal_raw_hash_recorded':False,'observed_progress_is_checkpoint_qualification':False,
        'partial_forward_or_accumulation_tail':'unknown','discarded_exposure_completeness':'unknown',
        'exact_total_discarded_exposures':None}


def verify_completed(p,cpu,failed,observation):
    """Replay old067/dc90 completely, bypassing only the new819 expectation."""
    c=p['c'];c.unchanged(p)
    require(failed.get('state')=='return_pressure_generation_not_qualified' and failed.get('error_type')=='ValueError'
        and failed.get('error_code')=='dfine_return_pressure_declared_current819_required_no800_fallback'
        and failed.get('job_id')==JOB==cpu.get('job_id') and failed.get('adapter_source_sha256')==ADAPTER[1]
        and failed.get('registration_sha256')=='4cee3b68d225743cbd2fa3f3cd8358bd6445874547cd73839334636cb8f03929'
        and failed.get('original_report')==c.pin(c.ORIGINAL) and failed.get('old_ledger_pin')==c.pin(c.LEDGER)
        and failed.get('source_pins')==p['source_pins'] and failed.get('physical_training_guard')==c.pin(c.FIXED['training_guard'])
        and failed.get('frozen_GEN_parent')==c.pin(c.FIXED['generation_parent'])
        and failed.get('cpu_report')=={'path':str(PROJECT/CPU[0]),'sha256':CPU[1]}
        and failed.get('original_failed_attempt_rewritten') is False and failed.get('owner_cleanup_error_type') is None
        and failed.get('source_final_error_type') is None,'exact_failed_expectation_adapter_required')
    value=p['parent'].validate_success(cpu,p['source_registration'],p['tools']);durable=value['durable_checkpoint']
    require({k:durable[k] for k in PROGRESS}==PROGRESS and all(type(durable[k]) is int for k in ('updates','committed_exposures'))
        and all(type(v) is int for v in durable['cursor'].values())
        and durable['pointer']=={'path':'/tmp/mnc-harness-1015/00000000-0000-4000-8000-ba8ef1671fb2/training/latest.checkpoint.json',
            'sha256':'536c405c00d1b490f428dba8c7e6f7de1474d537ab9b317921684b792223a598'}
        and all(durable[k]==p['previous_checkpoint'][k] for k in ('binding','settings_sha256','checkpoint_protocol','gradients_pending',
            'purpose','sha256','bytes',*PROGRESS,*p['tools'][0].PRECISION)),'actual_current800_same_previous_payload_required')
    expected={'checkpoint_pointer':('latest.checkpoint.json','536c405c00d1b490f428dba8c7e6f7de1474d537ab9b317921684b792223a598'),
        'checkpoint_commit':('checkpoints/checkpoint-u00000800-abb285a9464940be8a07db31b1187925.commit.json','f45b595a9a6cfac5cfb32fd9e20aabfb875f76cc22d2dab435cbff3d05368a4b'),
        'checkpoint_receipt':('checkpoints/checkpoint-u00000800-abb285a9464940be8a07db31b1187925.receipt.json','0459fa9d098b3120babe0c690ac507683ca81bf7d6fcf9984f4dc857e6ff5691')}
    folder='/tmp/mnc-harness-1015/00000000-0000-4000-8000-ba8ef1671fb2/training/'
    require(all(value['metadata_before'][k]['path']==folder+v[0] and value['metadata_before'][k]['sha256']==v[1] for k,v in expected.items())
        and len(value['related_metadata_before'])==3
        and {v['path'] for v in value['related_metadata_before']}=={folder+v[0] for v in expected.values()},'exact_audited_current800_closure_required')
    clearance=base64.b64decode(cpu['resource_clearance_raw_base64'],validate=True)
    resource=p['tools'][0].resource_report(json.loads(clearance),guard=p['tools'][4],registration=p['source_registration'],
        expected_parent_sha256=c.FIXED['generation_parent'][1])
    require(resource['kind']=='resource_clearance_verified' and 0<=cpu['started_at']-resource['observed_at_unix']<=5
        and failed['resource_report']=={'path':str(p['parent'].QA/'resources'/(digest(clearance)+'.json')),
            'sha256':digest(clearance),'observed_at_unix':resource['observed_at_unix']},'frozen_actual_fresh_clearance_required')
    intent=json.loads(c.read(QA/'intents'/(failed['registration_sha256']+'.json'),limit=16384))
    require(intent=={'job_id':JOB,'registration_sha256':failed['registration_sha256'],'original_report':c.pin(c.ORIGINAL),
        'old_ledger_pin':c.pin(c.LEDGER),'state':'reserved_never_reset','resource_report':failed['resource_report'],'adapter_source_sha256':ADAPTER[1]},
        'original_never_reset_CPU_intent_required')
    require(failed['cpu_elapsed_wall_seconds']==463.41319155693054 and cpu['elapsed_wall_seconds']==454.71118903160095
        and failed['cpu_elapsed_wall_seconds']>=cpu['elapsed_wall_seconds']>0,'actual_GPU_CPU_costs_preserved')
    return value,loss_record(observation,durable)


def prepare():
    raw=(PROJECT/ADAPTER[0]).read_bytes();require(len(raw)<=512*1024 and digest(raw)==ADAPTER[1],'frozen_adapter_source_changed')
    m=ModuleType('_published_generation_original_adapter');m.__file__=str(PROJECT/ADAPTER[0]);sys.modules[m.__name__]=m
    exec(compile(raw,m.__file__,'exec'),m.__dict__);previous=m.prepare();c=previous['c']
    cpu_raw=c.read(PROJECT/CPU[0],CPU[1]);failed_raw=c.read(PROJECT/FAILED[0],FAILED[1]);observed_raw=c.read(PROJECT/OBSERVATION[0],OBSERVATION[1],16384)
    cpu=json.loads(cpu_raw);failed=json.loads(failed_raw);observation=json.loads(observed_raw)
    value,loss=verify_completed(previous,cpu,failed,observation)
    sources={**previous['source_pins'],str(Path(__file__).resolve()):digest(Path(__file__).read_bytes()),
        str(PROJECT/CPU[0]):CPU[1],str(PROJECT/FAILED[0]):FAILED[1],str(PROJECT/OBSERVATION[0]):OBSERVATION[1]}
    return {'c':c,'previous_context':previous,'cpu_report':cpu,'failed_outer':failed,'observation':observation,
        'verified_CPU_value':value,'loss_record':loss,'source_pins':sources,'source_registration':previous['source_registration'],
        'source_registration_raw':previous['source_registration_raw']}


def unchanged(context):
    for path,sha in context['source_pins'].items():context['c'].read(path,sha)


def proof(context):
    p=context['previous_context'];return {'state':STATE,'durable_checkpoint':context['verified_CPU_value']['durable_checkpoint'],
        'original_report':p['c'].pin(p['c'].ORIGINAL),'cpu_report':{'path':str(PROJECT/CPU[0]),'sha256':CPU[1]},
        'cpu_receipt':{'path':'/tmp/mnc-harness-1015/'+JOB+'/generation-recovery-receipt.json',
            'sha256':context['cpu_report']['post_exit_audit']['generation_recovery_receipt_sha256']},
        'source_registration':p['source_registration'],'cpu_elapsed_wall_seconds':context['failed_outer']['cpu_elapsed_wall_seconds'],
        'cpu_stage_elapsed_wall_seconds':context['cpu_report']['elapsed_wall_seconds'],'old_ledger_pin':{'path':str(PROJECT/p['c'].LEDGER[0]),'sha256':p['c'].LEDGER[1]},
        'failed_strict819_outer':pin(FAILED),'strict819_adapter_originally_qualified':False,
        'positive_resource_cause_observed':True,'original_failed_attempt_rewritten':False,
        'checkpoint_deserialized':False,'training_resume_authorized':False,'loss_record':deepcopy(context['loss_record']),
        'failure_observations':deepcopy(context['verified_CPU_value']['failure_artifacts_before']),
        'logical_training_tip_may_be_relabelled_at_same_updates':False,'new_CPU_SSH_payload_or_GPU_work_performed':False}


def validate_success(report,*,context):
    unchanged(context);require(type(report) is dict and set(report)=={'schema_version','purpose','proof','source_pins','metadata_qualification_elapsed_wall_seconds'}
        and type(report.get('schema_version')) is int and report['schema_version']==1
        and report.get('purpose')=='completed_CPU_published_generation_metadata_qualification_v1'
        and report.get('proof')==proof(context) and report.get('source_pins')==context['source_pins']
        and finite(report.get('metadata_qualification_elapsed_wall_seconds')) and report['metadata_qualification_elapsed_wall_seconds']>=0,
        'actual_metadata_qualification_required')
    raw=context['c'].read(OUTPUT);require(json.loads(raw)==report,'original_qualification_report_changed')
    result=deepcopy(report['proof']);result['cpu_qualification_report']={'path':str(OUTPUT),'sha256':digest(raw)}
    result['metadata_qualification_elapsed_wall_seconds']=report['metadata_qualification_elapsed_wall_seconds'];return result


def qualify():
    started=time.monotonic();context=prepare();value={'schema_version':1,'purpose':'completed_CPU_published_generation_metadata_qualification_v1',
        'proof':proof(context),'source_pins':context['source_pins'],'metadata_qualification_elapsed_wall_seconds':time.monotonic()-started}
    unchanged(context)
    with OUTPUT.open('xb') as stream:stream.write(canonical(value))
    return validate_success(value,context=context)


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--execute',action='store_true');a=p.parse_args(argv)
    if not a.execute:print(json.dumps({'state':'not_executed','CPU_SSH_GPU_model_or_payload_work':False}));return 0
    value=qualify();print(json.dumps({k:value[k] for k in ('state','cpu_qualification_report','loss_record')}));return 0


if __name__=='__main__':raise SystemExit(main())
