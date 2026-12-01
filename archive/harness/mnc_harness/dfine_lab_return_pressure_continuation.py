"""One explicit positive-host-pressure recovery; metadata only, never an executor."""
from __future__ import annotations
from copy import deepcopy
import hashlib,json,math,os,stat
from pathlib import Path
from types import ModuleType
import sys

BASE=('tools/run-lab-dfine-train-return-v2.py','d3e63c2ea1b0b24dba401e103b50f1d7b75c7a04fc1c856a88c0e2e982e88c9d')
ORIGINAL=('qa-output/dfine-lab-return-training-v1/00000000-0000-4000-8000-ba8ef1671fb2.json','2b9eb63db8ba262aac7e27b218d6e451e29218f523c335203ab8240a47e757fc')
PRIOR=('qa-output/dfine-lab-return-training-v1/00000000-0000-4000-8000-a56b2331b467.json','0d0b300d06e32a7cb3aa419b3e4027744016550bdb4f792531dd4fd8c0bdd71c')
SNAPSHOT=('qa-output/dfine-lab-return-pressure-cpu-recovery/stopped-two-row-ledger.json','fbe0b974b5ab93e75b7ce978b1b6db603fa2d9363bffbfa2e2caa86b4db240f7')
CPU_PARENT='tools/qualify-lab-dfine-return-published-generation.py'
PURPOSE='same_run_one_positive_pressure_CPU_qualified_tip_continuation_v1'
NORMAL={'training_chunk_paused_and_cleanup_verified','training_chunk_complete_and_cleanup_verified'}

def canonical(v):return json.dumps(v,sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False).encode()
def digest(raw):return hashlib.sha256(raw).hexdigest()
def require(ok,code):
    if ok is not True:raise ValueError('dfine_return_pressure_'+code)
def finite(v):return type(v) in (int,float) and math.isfinite(v)
def pin(v):
    require(type(v) is dict and set(v)=={'path','sha256'} and type(v['path']) is str
        and type(v['sha256']) is str and len(v['sha256'])==64 and all(x in '0123456789abcdef' for x in v['sha256']), 'pin_required')
    return v
def read(root,value,limit=16*1024**2):
    pin(value);path=Path(value['path']);path=path if path.is_absolute() else Path(root)/path
    for node in (path,*path.parents):
        info=node.lstat();require(not stat.S_ISLNK(info.st_mode) and not getattr(info,'st_file_attributes',0)&0x400,'metadata_alias')
    before=path.lstat();require(stat.S_ISREG(before.st_mode) and before.st_nlink==1 and 0<before.st_size<=limit,'bounded_plain_metadata_required')
    key=lambda s:(s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_nlink)
    fd=os.open(path,os.O_RDONLY|getattr(os,'O_NOFOLLOW',0))
    with os.fdopen(fd,'rb') as stream:
        opened=os.fstat(stream.fileno());raw=stream.read(limit+1);ended=os.fstat(stream.fileno())
    require(len(raw)==before.st_size and all(key(s)==key(before) for s in (opened,ended,path.lstat()))
        and digest(raw)==value['sha256'],'pinned_bytes_changed');return raw
def module(root,value,name):
    raw=read(root,value,512*1024);path=Path(root)/value['path'];m=ModuleType(name);m.__file__=str(path);sys.modules[name]=m
    exec(compile(raw,str(path),'exec'),m.__dict__);return m
def pair(v):return {'path':v[0],'sha256':v[1]}

def loss_evidence(proof):
    value=proof.get('loss_record');require(type(value) is dict,'provisional_loss_record_required')
    require(value.get('observed_optimizer_commit')=={'updates':819,'committed_exposures':12974,'cursor':{'epoch':13,'index':0}}
        and value.get('qualified_published_progress')=={'updates':800,'committed_exposures':12680,'cursor':{'epoch':12,'index':704}}
        and type(value.get('observed_unsaved_optimizer_updates')) is int and value['observed_unsaved_optimizer_updates']==19
        and type(value.get('observed_committed_crop_delta')) is int and value['observed_committed_crop_delta']==294
        and value.get('journal_raw_hash_recorded') is False and value.get('observed_progress_is_checkpoint_qualification') is False
        and value.get('observed_counts_are_provisional') is True
        and value.get('observation_basis')=='pinned_observation_without_original_journal_SHA'
        and value.get('partial_forward_or_accumulation_tail')=='unknown' and value.get('discarded_exposure_completeness')=='unknown'
        and value.get('exact_total_discarded_exposures','missing') is None
        and pin(value.get('observation_report'))['sha256']=='6047cb4259370a3bdf28c50186b7d58b068002d3c85e0968c987770f6c2e8a67',
        'provisional_observation_not_complete_discard_count')
    return value

def prepare(root,registration):
    require(type(registration) is dict and set(registration)=={'schema_version','purpose','cpu_parent','cpu_qualification_report'}
        and type(registration['schema_version']) is int and registration['schema_version']==1
        and registration['purpose']==PURPOSE and pin(registration['cpu_parent'])['path']==CPU_PARENT,'registration_required')
    base=module(root,pair(BASE),'_return_pressure_frozen_v2');b=base.prepare()
    parent=module(root,registration['cpu_parent'],'_return_pressure_registered_CPU_parent');cpu_context=parent.prepare()
    raw=read(root,registration['cpu_qualification_report']);report=json.loads(raw)
    proof=parent.validate_success(report,context=cpu_context)
    require(proof.get('state')=='return_pressure_published800_CPU_and_cleanup_verified'
        and proof.get('checkpoint_deserialized') is False and proof.get('training_resume_authorized') is False,'separate_CPU_qualification_required')
    loss_evidence(proof)
    original_raw=read(root,pair(ORIGINAL));prior_raw=read(root,pair(PRIOR));original=json.loads(original_raw);prior=json.loads(prior_raw)
    snapshot_raw=read(root,pair(SNAPSHOT));snapshot=json.loads(snapshot_raw)
    require(snapshot.get('state')=='blocked' and snapshot.get('active_job_id') is None
        and snapshot.get('active_protected_job_id') is None and len(snapshot.get('attempts',[]))==2,'closed_two_rows_required')
    anchor=base.ledger_anchor(b);require(all(snapshot.get(k)==v for k,v in anchor.items()),'original_anchor_changed')
    for index,(value,body) in enumerate(((prior,prior_raw),(original,original_raw))):
        row=snapshot['attempts'][index];spec=b['core'].reconstruct_spec(value['spec'],b['guard'])
        require(row['job_id']==value['job_id'] and row['report_sha256']==digest(body)
            and row['state']==value['state'] and row['elapsed_wall_seconds']==value['elapsed_wall_seconds']
            and finite(row['elapsed_wall_seconds']) and row['elapsed_wall_seconds']>0
            and value['chunk_index']==index+4 and value.get('ssh_connection_closed') is True
            and value.get('lab_return_source_profile')==base.source_profile(b)
            and b['core'].cuda.evaluate_cleanup(value['post_exit_audit'],spec).get('cleanup_verified') is True,'retained_prefix_changed')
        state,durable,_=b['core'].classify_chunk(value,spec,b['context']['fit_evidence'])
        require(state==value['state'] and durable==value.get('durable_checkpoint'),'retained_prefix_classification_changed')
    require(prior['state'] in NORMAL and original['initial_resume']==prior['durable_checkpoint'],'qualified800_origin_changed')
    # The original core returns workflow, coordinator, contract, CPU guard.
    workflow,coordinator,contract,cpu=b['core'].yield_modules()
    source=proof.get('source_registration');contract.source_registration(source)
    cause=contract.prior_report(original,guard=b['guard'],registration=source)
    require(cause['positive_resource_cause_observed'] is True and cause['stop_reasons']==['host_memory_pressure'],'positive_cause_required')
    recovered=proof.get('durable_checkpoint');contract.counts(recovered)
    previous=prior['durable_checkpoint']
    require(recovered['updates']==previous['updates']==800 and recovered['committed_exposures']==previous['committed_exposures']==12680
        and recovered['cursor']==previous['cursor']=={'epoch':12,'index':704} and recovered['sha256']==previous['sha256']
        and recovered['binding']==original['expected_binding']
        and recovered['pointer']['path']==original['spec']['cwd']+'/training/latest.checkpoint.json','authentic_current_published800_required')
    require(proof.get('original_report')==pair(ORIGINAL) and proof.get('original_failed_attempt_rewritten') is False
        and proof.get('positive_resource_cause_observed') is True and finite(proof.get('cpu_elapsed_wall_seconds'))
        and proof['cpu_elapsed_wall_seconds']>0 and finite(proof.get('metadata_qualification_elapsed_wall_seconds'))
        and proof['metadata_qualification_elapsed_wall_seconds']>=0
        and pin(proof.get('failed_strict819_outer'))['sha256']=='f1ebd19c1f555c876d70b584c76256af3c3e0f7de04e5da116e48f43133752f0',
        'CPU_origin_cost_and_loss_provenance_required')
    cpu_raw=read(root,proof['cpu_report']);cpu_report=json.loads(cpu_raw)
    receipt=contract.validate_cpu_report(cpu_report,guard=cpu,source_registration=source,
        expected_helper_sha256=b['core'].YIELD_HELPER_SHA,expected_contract_sha256=b['core'].YIELD_CONTRACT_SHA,
        expected_parent_sha256=b['core'].YIELD_PARENT_SHA)
    require(receipt['durable_checkpoint']==recovered and receipt['original_report_sha256']==ORIGINAL[1]
        and proof['cpu_receipt']=={'path':b['core'].ROOT+'/'+cpu_report['job_id']+'/generation-recovery-receipt.json',
            'sha256':cpu_report['post_exit_audit']['generation_recovery_receipt_sha256']},'exact_frozen_CPU_body_required')
    return {'root':Path(root),'registration':registration,'base':base,'base_context':b,'cpu_parent':parent,'cpu_context':cpu_context,
        'cpu_qualification_raw':raw,'cpu_qualification_report':report,'proof':proof,'cpu_report':cpu_report,'cpu_raw':cpu_raw,
        'receipt':receipt,'source_registration':source,'original':original,'original_raw':original_raw,'prior':prior,
        'snapshot':snapshot,'snapshot_raw':snapshot_raw,'durable_checkpoint':recovered}

def recovery_link(c):
    p=c['proof'];return {'purpose':PURPOSE,'original_report':pair(ORIGINAL),'original_two_row_ledger':pair(SNAPSHOT),
        'original_GPU_elapsed_wall_seconds':c['original']['elapsed_wall_seconds'],'cpu_qualification_report':c['registration']['cpu_qualification_report'],
        'cpu_report':p['cpu_report'],'cpu_receipt':p['cpu_receipt'],'protected_cpu_elapsed_wall_seconds':p['cpu_elapsed_wall_seconds'],
        'CPU_cost_includes_original_GPU_cost':False,'original_failed_attempt_rewritten':False,
        'metadata_qualification_elapsed_wall_seconds':p['metadata_qualification_elapsed_wall_seconds'],
        'durable_checkpoint':c['durable_checkpoint'],'source_registration_sha256':digest(canonical(c['source_registration'])),
        'global_same_update_tip_relabelled':False,'failed_strict819_outer':p['failed_strict819_outer'],'loss_record':p['loss_record']}

def recovery(c,job):
    p=c['proof'];source=canonical(c['source_registration']);yield_id=digest(c['original_raw']+c['cpu_raw'])
    return {'status':{'yield_id':yield_id},'successor_intent':{'job_id':job,'cpu_report':p['cpu_report'],'cpu_receipt':p['cpu_receipt'],
        'source_registration_sha256':digest(source)},'report':c['cpu_report'],'report_raw':c['cpu_raw'],'report_path':Path(p['cpu_report']['path']),
        'receipt':c['receipt'],'original_report':c['original'],'original_raw':c['original_raw'],'durable_checkpoint':c['durable_checkpoint'],
        'registration':c['source_registration'],'registration_raw':source}

def tip(source,cp,owner):
    return {'source_report':source,'payload_sha256':cp['sha256'],**{k:cp[k] for k in ('updates','committed_exposures','cursor')},'scope':owner.SCOPE}

def history(c,value,*,profile,parent_sha,registration_sha,qa):
    base=c['snapshot'];rows=value.get('attempts');require(type(rows) is list and len(rows)>=2,'history_required')
    require(all(value.get(k)==v for k,v in base.items() if k not in ('attempts','state','active_job_id','reserved_chunk_index'))
        and rows[:2]==base['attempts'],'original_two_rows_or_cost_changed')
    links=value.get('positive_pressure_recoveries',[]);require(links in ([],[recovery_link(c)]),'CPU_cost_or_proof_link_changed')
    require(value.get('active_job_id') is None and value.get('active_protected_job_id') is None,'unknown_active_holds')
    # Current stopped-folder publication authenticates the SAME800 payload.
    # 8130 must retain the existing qualified800 report until new TRAIN advances.
    previous=c['durable_checkpoint'];source=pair(PRIOR);previous_source=pair(PRIOR)
    selected=None;reservations=[];b=c['base_context'];core=b['core']
    for i,row in enumerate(rows[2:],6):
        path=Path(qa)/(row['job_id']+'.json');raw=read(c['root'],{'path':str(path),'sha256':row['report_sha256']});report=json.loads(raw)
        spec=core.reconstruct_spec(report['spec'],b['guard']);reservation=report.get('pressure_owner_reservation')
        require(row['chunk_index']==report['chunk_index']==i and report.get('job_id')==row['job_id']
            and report.get('training_run_id')==base['training_run_id'] and row.get('cleanup_verified') is report.get('cleanup_verified') is True
            and report.get('initial_resume')==previous
            and report.get('lab_return_pressure_profile')==profile and report.get('lab_return_source_profile')==c['base'].source_profile(b)
            and report['elapsed_wall_seconds']==row['elapsed_wall_seconds'] and finite(row['elapsed_wall_seconds']) and row['elapsed_wall_seconds']>0
            and report.get('ssh_connection_closed') is True and type(reservation) is dict
            and reservation.get('backend')=='lab_cuda' and reservation.get('parent_source_sha256')==parent_sha
            and reservation.get('registration_sha256')==registration_sha and reservation.get('attempt_id') not in reservations,
            'same_run_qualified_suffix_required')
        require(all(report.get('source_pins',{}).get(path)==pin for path,pin in b.get('source_pins',{}).items()),'actual_suffix_source_pins_required')
        reservations.append(reservation['attempt_id'])
        require(core.cuda.evaluate_cleanup(report['post_exit_audit'],spec).get('cleanup_verified') is True,'typed_suffix_cleanup_required')
        state,cp,_=core.classify_chunk(report,spec,b['context']['fit_evidence'])
        require(state==row['state']==report['state'] and state in NORMAL and cp==report.get('durable_checkpoint')
            and cp['updates']>previous['updates'],'new_failed_or_unqualified_suffix_holds')
        previous_source=source;source={'path':str(path),'sha256':row['report_sha256']};previous=cp;selected=report
    require(value.get('state')==('blocked' if len(rows)==2 else 'complete' if selected['state']=='training_chunk_complete_and_cleanup_verified' else 'paused'),
        'history_state_changed')
    if len(rows)>2:
        require(links==[recovery_link(c)] and len(value.get('resource_yield_recoveries',[]))==1,'one_recovery_link_required')
        expected=recovery(c,rows[2]['job_id']);link=value['resource_yield_recoveries'][0];intent=expected['successor_intent']
        require(link=={'yield_id':expected['status']['yield_id'],'original_job_id':c['original']['job_id'],'original_report_sha256':ORIGINAL[1],
            'cpu_parent_report':intent['cpu_report'],'cpu_receipt':intent['cpu_receipt'],'successor_job_id':rows[2]['job_id'],
            'successor_chunk_index':6,'resume_updates':c['durable_checkpoint']['updates'],
            'resume_checkpoint_sha256':c['durable_checkpoint']['sha256'],'source_registration_sha256':intent['source_registration_sha256']},
            'original_resource_recovery_link_changed')
    else:require(not value.get('resource_yield_recoveries'),'unexpected_prior_recovery_link')
    return {'source_report':source,'durable_checkpoint':previous,'last_report':selected,'prior_source_report':previous_source}
