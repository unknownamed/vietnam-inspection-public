"""Exact stopped return-TRAIN pressure lineage; frozen GEN verifies all bytes."""
from copy import deepcopy
import hashlib,json,stat,sys
from pathlib import Path
from types import ModuleType

PROJECT=Path(__file__).resolve().parents[1]
QA=PROJECT/'qa-output/dfine-lab-return-pressure-cpu-recovery'
ORIGINAL=('qa-output/dfine-lab-return-training-v1/00000000-0000-4000-8000-ba8ef1671fb2.json','2b9eb63db8ba262aac7e27b218d6e451e29218f523c335203ab8240a47e757fc')
PREVIOUS=('qa-output/dfine-lab-return-training-v1/00000000-0000-4000-8000-a56b2331b467.json','0d0b300d06e32a7cb3aa419b3e4027744016550bdb4f792531dd4fd8c0bdd71c')
LEDGER=('qa-output/dfine-lab-return-pressure-cpu-recovery/stopped-two-row-ledger.json','fbe0b974b5ab93e75b7ce978b1b6db603fa2d9363bffbfa2e2caa86b4db240f7')
LIVE='runtime/dfine-lab-return-continuation-v1/training-run.json'
EXPECTED={'updates':819,'committed_exposures':12974,'cursor':{'epoch':13,'index':0}}
FIXED={
 'generation_parent':('tools/run-lab-dfine-generation-recovery.py','067b0af6d95c025a41796d8ab8d765036032728995b3c68215dfc96a67108b94'),
 'generation_contract':('mnc_harness/dfine_generation_recovery.py','dc90b041afaf8ddc8d6290b5b14a4dd15a08c320bd26005842209fae199fcc2d'),
 'generation_helper':('tools/verify-dfine-generation-recovery.py','3e3b61940afba3cc6d4ea55e0f31731822bb64f4ff4edb2e3c0bbba9d8c14f08'),
 'cpu_guard':('mnc_harness/lab_owned_worker_reap_guard.py','3aa7ee2b750655e01b2cb3e3dfac9448c0e986d91ec876eddbfebc7cec09c7d0'),
 'training_parent':('tools/run-lab-dfine-train-v5.py','1462272b3f213ef49d8da08b855b55b7f66cdc05d66167c274e95395a99f75c5'),
 'training_guard':('profiles/dfine-shared-return-v1/mnc_harness/lab_training_guard_v5.py','a021f7e168ed040a46326c43cd41b2b4ad31f27df5644a3938da5b2d410839d7'),
 'training_wrapper':('tools/run-lab-dfine-train-return-v2.py','d3e63c2ea1b0b24dba401e103b50f1d7b75c7a04fc1c856a88c0e2e982e88c9d')}


def canonical(v):return json.dumps(v,sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False).encode()
def digest(raw):return hashlib.sha256(raw).hexdigest()
def require(ok,code):
    if ok is not True:raise ValueError('dfine_return_pressure_'+code)
def pin(pair):return dict(zip(('path','sha256'),pair))


def read(path,sha=None,limit=8*1024**2):
    path=Path(path)
    for p in (path,*path.parents):require(not p.is_symlink() and not getattr(p.lstat(),'st_file_attributes',0)&0x400,'source_alias')
    before=path.stat();key=lambda s:(s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_nlink)
    require(stat.S_ISREG(before.st_mode) and before.st_nlink==1 and 0<before.st_size<=limit,'bounded_plain_file_required')
    raw=path.read_bytes();require(len(raw)==before.st_size and key(before)==key(path.stat()) and (sha is None or digest(raw)==sha),'source_or_evidence_changed')
    return raw


def module(pair,name):
    path=PROJECT/pair[0];raw=read(path,pair[1],512*1024);m=ModuleType(name);m.__file__=str(path);sys.modules[name]=m
    exec(compile(raw,str(path),'exec'),m.__dict__);return m


def source_registration(generation):
    # These two path strings are the frozen dc90 role identifiers. The
    # physical guardian is separately explicit; no file at the old path is
    # asserted to contain the a021 bytes.
    return generation.source_registration({'schema_version':1,'purpose':'reviewed_fixed_dfine_generation_yield_sources_v1',
        'training_parent_path':FIXED['training_parent'][0],'training_guard_path':'mnc_harness/lab_training_guard_v5.py',
        'training_parent_sha256':FIXED['training_parent'][1],'training_guard_sha256':FIXED['training_guard'][1],
        'worker_sha256':generation.WORKER_SHA,'assets_sha256':generation.ASSETS_SHA,
        'asset_root':generation.ROOT+'/assets/dfine-transaction-v6','checkpoint_protocol':generation.PROTOCOL,
        'precision_policy':generation.PRECISION['precision_policy'],'cpu_guard_sha256':generation.CPU_GUARD_SHA,
        'review_ref':'repository:explicit-physical-a021-map-return-pressure-819-v1'})


def profile():
    return {'schema_version':1,'purpose':'reviewed_return_TRAIN_positive_pressure_CPU819_v1',
        'dependencies':{k:pin(v) for k,v in FIXED.items()},'original_report':pin(ORIGINAL),'previous_qualified_report':pin(PREVIOUS),
        'stopped_ledger':pin(LEDGER),'live_ledger_path':LIVE,'expected_declared_progress':deepcopy(EXPECTED),
        'physical_training_guard':pin(FIXED['training_guard']),
        'frozen_training_guard_role':'mnc_harness/lab_training_guard_v5.py','no_fallback_to_previous800':True}


def prepare(value):
    require(value==profile(),'fixed_profile_changed')
    for pair in FIXED.values():read(PROJECT/pair[0],pair[1],512*1024)
    raw=read(PROJECT/ORIGINAL[0],ORIGINAL[1],4*1024**2);original=json.loads(raw)
    ledger_raw=read(PROJECT/LEDGER[0],LEDGER[1],4*1024**2);ledger=json.loads(ledger_raw)
    train=module(FIXED['training_wrapper'],'_pressure_return_original_TRAIN_wrapper');training=train.prepare()
    require(all(ledger.get(k)==v for k,v in train.ledger_anchor(training).items())
        and ledger.get('active_job_id') is None and ledger.get('state')=='blocked' and len(ledger.get('attempts',[]))==2,'exact_stopped_two_row_history_required')
    previous=json.loads(read(PROJECT/PREVIOUS[0],PREVIOUS[1],4*1024**2))
    for index,(report,pair) in enumerate(((previous,PREVIOUS),(original,ORIGINAL))):
        row=ledger['attempts'][index]
        require(row['job_id']==report['job_id'] and row['report_sha256']==pair[1]
            and all(row.get(k)==report.get(k) for k in ('chunk_index','state','started_at','ended_at','elapsed_wall_seconds','stop_reason','cleanup_verified'))
            and report['lab_return_source_profile']==train.source_profile(training),'original_rows_cost_or_source_changed')
    core=training['core'];guard=training['guard'];spec=core.reconstruct_spec(previous['spec'],guard)
    state,durable,_=core.classify_chunk(previous,spec,training['context']['fit_evidence'])
    require(state=='training_chunk_paused_and_cleanup_verified' and durable==original['initial_resume']
        and durable['updates']==800 and durable['sha256']=='0f0316de9525b942b09e92d5d62e78a7b0428d075e6e7c3442a6e832573740c2','previous_qualified800_required')
    parent=module(FIXED['generation_parent'],'_pressure_fixed_GEN_parent')
    parent.TRAIN_GUARD=PROJECT/FIXED['training_guard'][0];parent.QA=QA/'protected'
    tools=parent.tools();generation=tools[0];registration=source_registration(generation)
    prior=generation.prior_report(original,guard=tools[4],registration=registration)
    require(prior['kind']=='known_resource_yield' and prior['positive_resource_cause_observed'] is True
        and prior['durable_checkpoint'] is None and prior['failure_artifact_verification_pending'] is True,'actual_positive_pressure_stop_required')
    sources={str(PROJECT/path):sha for path,sha in FIXED.values()}
    sources.update(training['source_pins']);sources.update({str(PROJECT/ORIGINAL[0]):ORIGINAL[1],str(PROJECT/PREVIOUS[0]):PREVIOUS[1],str(PROJECT/LEDGER[0]):LEDGER[1]})
    return {'profile':value,'parent':parent,'tools':tools,'source_registration':registration,'source_registration_raw':canonical(registration),
        'original_raw':raw,'original_report':original,'original_proof':prior,'ledger_raw':ledger_raw,'ledger':ledger,
        'previous_checkpoint':durable,'training_parent':train,'training':training,'source_pins':sources}


def unchanged(p,*,current=False):
    for path,sha in p['source_pins'].items():read(path,sha)
    if current:require(read(PROJECT/LIVE,limit=4*1024**2)==p['ledger_raw'],'current_history_changed_or_active')


def qualified_progress(value):
    durable=value['durable_checkpoint']
    require({k:durable[k] for k in EXPECTED}==EXPECTED and all(type(durable[k]) is int for k in ('updates','committed_exposures'))
        and all(type(v) is int for v in durable['cursor'].values())
        and durable['pointer']['path']=='/tmp/mnc-harness-1015/00000000-0000-4000-8000-ba8ef1671fb2/training/latest.checkpoint.json',
        'declared_current819_required_no800_fallback')
    return durable
