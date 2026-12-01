"""Fixed final LAB-return TRAIN to exposed DEV admission. Pure metadata only.

This checks a trusted registration and externally frozen TRAIN proof; it does
not independently confer provenance, execution, performance or release authority.
"""
from __future__ import annotations
import hashlib,json,math,re
from pathlib import PurePosixPath

RUN='00000000-0000-4000-8000-9b15371571e9'
IDENTITY='f0e02508a21e96002cfcdbfdfa006e6256069e3646776bc3bddedab643cf0fba'
FINAL={'updates':2520,'committed_exposures':39920,'cursor':{'epoch':40,'index':0}}
WRAPPER=('tools/run-lab-dfine-train-return-v2.py','d3e63c2ea1b0b24dba401e103b50f1d7b75c7a04fc1c856a88c0e2e982e88c9d')
CORE_SHA='1462272b3f213ef49d8da08b855b55b7f66cdc05d66167c274e95395a99f75c5'
GUARD_SHA='a021f7e168ed040a46326c43cd41b2b4ad31f27df5644a3938da5b2d410839d7'
SCORER_SHA='c1b60547184fffd560e5adba2d0c5466f832b0bcf99aa442b982a6425a8180f2'
DATASET_SHA='79b8f52b6d774cf23a0320b8b526ce67e0b4a9bee23f55b0fa8bb9c7b04f5ac6'
COHORT_SHA='401de4de7e71606306a1b537ae90d85e35c28fe8c6ed623d78f25b825f1b0b29'
POLICY_SHA='0c7146f6d1a57df498e6d0037deb179f884efcceccb29cac847879f997251f66'
EXPECTED_TRAIN_PROFILE={'purpose': 'reviewed_latest_tip_shared_LAB_training_return_v1', 'registration_sha256': '048f7b90b4ab13c1094610c8c6a0e09ff42bf04275a46f4ecd970ba7c987fa43', 'helper_sha256': 'd418e665fac70d6167a769bcc3b21b12320e8f27ec3c913a51b8b8cb0c5d41ca', 'guardian': {'path': 'profiles/dfine-shared-return-v1/mnc_harness/lab_training_guard_v5.py', 'sha256': 'a021f7e168ed040a46326c43cd41b2b4ad31f27df5644a3938da5b2d410839d7'}, 'frontend': {'path': 'mnc_harness/adapters/dfine_lab_quiescent_worker_v3.py', 'sha256': 'cd060cd0f85b20c9de3de113cb88be5b243913c1a18135a9e40c62dc85ac9dc6'}, 'warmup_report': {'path': 'qa-output/lab-quiescent-cuda-smoke-v4/00000000-0000-4000-8000-c8a66970dcc5.json', 'sha256': '63f0dfa0eccd9d7568784c47610e2ef59b980f3cd51cbda2c0ef07a454ff5791'}, 'return_CPU_report': {'path': 'qa-output/dfine-lab-return-migration-v1/00000000-0000-4000-8000-048dac3207b7.json', 'sha256': '81c3441b7b4df49d7dd5e3f7d55bd6e7f04b781dc44d314603d0265344dc0329'}, 'original_LAB_claim_job': '00000000-0000-4000-8000-45db37dc376a', 'G4_pending_algorithm_and_protection_code_unchanged': True, 'TRAIN_marker_and_return_admission_added': True, 'old_ledgers_read_only': True, 'automatic_unknown_failure_retry': False}

def canonical(v):return json.dumps(v,sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False).encode()
def digest(raw):return hashlib.sha256(raw).hexdigest()
def sha(v):return type(v) is str and re.fullmatch('[0-9a-f]{64}',v) is not None
def require(ok,code):
    if ok is not True:raise ValueError('dfine_dev_return_'+code)
def pin(v,prefix):
    require(type(v) is dict and set(v)=={'path','sha256'} and sha(v.get('sha256'))
        and type(v.get('path')) is str and str(PurePosixPath(v['path']))==v['path']
        and v['path'].startswith(prefix) and not any(p in ('.','..') for p in v['path'].split('/'))
        and '\\' not in v['path'] and '\x00' not in v['path'],'exact_evidence_pin_required')
    return v

def registration(v):
    require(type(v) is dict and set(v)=={'schema_version','purpose','training_wrapper','training_source_profile','training_report',
        'training_ledger','scorer_sha256','dataset_manifest_sha256','common_clean_cohort_sha256','inference_policy_sha256','scope'}
        and type(v.get('schema_version')) is int and v['schema_version']==1
        and v.get('purpose')=='reviewed_completed_LAB_return_to_fixed_DEV175_v1'
        and v.get('training_wrapper')=={'path':WRAPPER[0],'sha256':WRAPPER[1]}
        and v.get('training_source_profile')==EXPECTED_TRAIN_PROFILE
        and v.get('scorer_sha256')==SCORER_SHA and v.get('dataset_manifest_sha256')==DATASET_SHA
        and v.get('common_clean_cohort_sha256')==COHORT_SHA and v.get('inference_policy_sha256')==POLICY_SHA
        and v.get('scope')=='exposed_DEV175_all_or_none_then_common_clean157_iou_0_5','fixed_completed_DEV_registration_required')
    pin(v.get('training_report'),'qa-output/dfine-lab-return-training-v1/')
    require(v.get('training_ledger',{}).get('path')=='runtime/dfine-lab-return-continuation-v1/training-run.json',
        'exact_return_ledger_required')
    pin(v['training_ledger'],'runtime/dfine-lab-return-continuation-v1/')
    return v

def validate_report(profile,report,*,report_sha256):
    registration(profile)
    cp=report.get('durable_checkpoint') or {}
    require(report_sha256==profile['training_report']['sha256'] and sha(report_sha256)
        and report.get('state')=='training_chunk_complete_and_cleanup_verified'
        and report.get('training_run_id')==RUN and report.get('lab_return_source_profile')==EXPECTED_TRAIN_PROFILE
        and all(type(cp.get(k)) is type(x) and cp[k]==x for k,x in FINAL.items())
        and type(cp['cursor'].get('epoch')) is int and type(cp['cursor'].get('index')) is int
        and report.get('cleanup_verified') is True and report.get('ssh_connection_closed') is True
        and type(report.get('exit_code')) is int and report['exit_code']==0,
        'actual_final2520_report_and_cleanup_required')
    require(all(type(cp.get(k)) is str and cp[k] for k in ('path','sha256')) and sha(cp['sha256'])
        and all(type(cp.get(k)) is dict and sha(cp[k].get('sha256')) for k in ('receipt','commit','pointer')),
        'full_final_publication_required')
    return cp

def validate_ledger(profile,report,ledger,*,ledger_sha256):
    require(ledger_sha256==profile['training_ledger']['sha256'] and sha(ledger_sha256)
        and ledger.get('schema_version')==1 and type(ledger.get('schema_version')) is int
        and ledger.get('training_run_id')==RUN and ledger.get('identity_sha256')==IDENTITY
        and ledger.get('state')=='complete' and ledger.get('active_job_id') is None
        and ledger.get('active_protected_job_id') is None and type(ledger.get('attempts')) is list
        and 1<=len(ledger['attempts'])<=512,'final_complete_idle_return_history_required')
    last=ledger['attempts'][-1]
    require(last.get('job_id')==report.get('job_id') and last.get('report_sha256')==profile['training_report']['sha256']
        and last.get('state')==report.get('state') and last.get('cleanup_verified') is True
        and last.get('chunk_index')==report.get('chunk_index')
        and type(last.get('elapsed_wall_seconds')) in (int,float) and math.isfinite(last['elapsed_wall_seconds'])
        and last['elapsed_wall_seconds']>0 and last['elapsed_wall_seconds']==report.get('elapsed_wall_seconds'),
        'last_qualified_final_report_membership_required')

def validate_frozen_proof(profile,report,ledger,proof,*,report_sha256,ledger_sha256):
    cp=validate_report(profile,report,report_sha256=report_sha256)
    validate_ledger(profile,report,ledger,ledger_sha256=ledger_sha256)
    require(type(proof) is dict and proof.get('state')==report['state'] and proof.get('durable_checkpoint')==cp
        and proof.get('training_completed') is True and proof.get('original_history_preserved') is True
        and proof.get('original_report',{}).get('sha256')==report_sha256
        and proof.get('performance_qualified') is False and proof.get('confidence','missing') is None,
        'frozen_full_wrapper_qualification_required')
    return cp

def validate_current_tip(value,profile,cp,*,backend):
    value=backend.validate(value);latest=value['latest']
    require(value.get('selected_backend')=='lab_cuda' and value.get('active') is None
        and latest.get('source_report',{}).get('sha256')==profile['training_report']['sha256']
        and latest.get('payload_sha256')==cp['sha256'] and all(latest.get(k)==v for k,v in FINAL.items()),
        'same_final_current_tip_inactive_required')
    return value
