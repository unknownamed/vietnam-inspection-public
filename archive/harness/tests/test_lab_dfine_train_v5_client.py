"""Inert training controller contracts; no SSH, models or lab execution."""

import ast
from copy import deepcopy
from dataclasses import asdict
import importlib.util
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

SOURCE=Path(__file__).parents[1]/'tools/run-lab-dfine-train-v5.py'
loader=importlib.util.spec_from_file_location('fixed_train_v5_client_fixture',SOURCE)
train=importlib.util.module_from_spec(loader);loader.loader.exec_module(train)
train.load_fit_parent()


def test_default_is_inert_and_missing_real_fit_stops_before_credentials(tmp_path,monkeypatch,capsys):
    monkeypatch.setattr(train,'QA',tmp_path/'qa');monkeypatch.setattr(train,'FIT_SUCCESS',tmp_path/'missing.json')
    monkeypatch.setattr(train.cuda,'connect',lambda:pytest.fail('SSH or credentials'))
    assert train.main([])==0 and train.main(['--execute'])==2
    rows=[json.loads(line) for line in capsys.readouterr().out.splitlines()]
    assert rows[0]['state']=='not_executed' and rows[1]['execution_attempted'] is False
    assert not (tmp_path/'qa').exists()


def fit_report():
    from test_lab_dfine_fit_v5_client import spec,numeric_audit
    value=spec();args=train.fit.fit_arguments(value.cwd)
    payload=asdict(value);payload['command']['readonly_file_pins']=[[args[2],'1'*64],[args[4],'2'*64],[args[6],'3'*64]]
    value=train.fit.reconstruct_spec(payload);_,audit,binding=numeric_audit()
    # Rebind the pure checkpoint readback to this exact synthetic owned UUID.
    audit["checkpoint_readback"]["path"]=value.cwd+'/fit-probe/probe-roundtrip.pth'
    from test_lab_cuda_client import snapshot
    raw=audit['fit_receipt']['value'];side=audit['checkpoint_receipt']['value']
    audit['fit_receipt']['sha256']=train.cuda.fingerprint(raw)
    audit['checkpoint_receipt']['sha256']=train.cuda.fingerprint(side)
    audit.update(receipt={'job_id':value.job_id,'gpu_uuid':value.gpu_uuid,'worker_cleanup_verified':True,
        'state':'worker_succeeded','owned_identity_keys':[[222,1015,4567]]},unit_inactive=True,
        guardian_identity_absent=True,source_pins_unchanged=True,proc_scan_complete=True,
        cgroup_members=[],owned_cwd_processes=[],snapshot=snapshot(100),observed_monotonic=100.1)
    return {'job_id':value.job_id,'state':'fit_probe_and_cleanup_verified','exit_code':0,'cleanup_verified':True,
        'model_loaded':True,'gpu_used':True,'fit_probe_verified':True,'spec':asdict(value),
        'expected_binding':binding,'post_exit_audit':audit,'source_pins':{str(train.FIT_CLIENT):train.FIT_CLIENT_SHA}}


def test_actual_fit_triplet_is_required_and_probe_checkpoint_is_evidence_only():
    report=fit_report();evidence=train.fit_evidence(report)
    pins=dict(evidence['readonly_file_pins'])
    assert pins[evidence['fit_receipt']['path'].replace('fit-probe-receipt.json','probe-roundtrip.pth')]=='e'*64
    assert evidence['fit_job_id']==report['job_id']
    args=train.training_arguments('/owned/new',evidence['fit_receipt'])
    assert args[0]=='train' and '--resume' not in args and args[args.index('--assets')+1].endswith('/assets.v6.json')
    assert '--fit-receipt' in args


@pytest.mark.parametrize('scope,field,value',[
    ('report','state','diagnostic_captured_and_cleanup_verified'),('report','cleanup_verified',False),
    ('report','fit_probe_verified',False),('fit_receipt','checkpoint_roundtrip',False),
    ('checkpoint_receipt','purpose','training'),('checkpoint_receipt','committed_exposures',3),
    ('checkpoint_readback','sha256','0'*64),('runtime_receipt','tree_reverified_after_entrypoint',False),
])
def test_failed_diagnostic_or_falsified_fit_cannot_admit_training(scope,field,value):
    report=fit_report()
    target=report if scope=='report' else report['post_exit_audit'][scope]
    target=target.get('value',target);target[field]=value
    with pytest.raises(ValueError):train.fit_evidence(report)


def chunk_fixture(monkeypatch,*,epoch=0,index=800,guard_state='worker_timeout'):
    monkeypatch.setattr(train,'GUARD_SHA','f'*64)
    spec=SimpleNamespace(cwd=train.ROOT+'/00000000-0000-4000-8000-bd7662a5eeb4',job_id='00000000-0000-4000-8000-bd7662a5eeb4',approved_root=train.ROOT,own_uid=1015)
    binding={'settings_sha256':'a'*64};registration={'root':'fixture-runtime'}
    side={**train.PRECISION_EVIDENCE,'schema_version':1,'path':'latest.pth','binding':binding,'purpose':'training','settings_sha256':'a'*64,
        'sha256':'b'*64,'gradients_pending':False,'cursor':{'epoch':epoch,'index':index},
        'updates':epoch*63+index//16,'committed_exposures':epoch*998+index}
    runtime={'state':'training_runtime_postexit_verified','job_id':spec.job_id,'registration':registration,
        'gpu_work_continued':False,'guardian_sha256':train.GUARD_SHA,'monitor_checks':10,'observed_max_monitor_gap_seconds':.2}
    sha=train.cuda.fingerprint(runtime)
    audit={'checkpoint_receipt':{'value':side,'sha256':train.cuda.fingerprint(side)},
        'checkpoint_readback':{'path':spec.cwd+'/training/latest.pth','sha256':'b'*64,'bytes':2*1024**3,
            'deserialized':False,'io_priority_idle_verified':True},'guardian_runtime_postexit':runtime,'guardian_runtime_postexit_sha256':sha,
        'receipt':{'state':guard_state,'training_scope':train.TRAINING_SCOPE,'training_runtime_postexit_verified':True,
            'training_runtime_postexit':{'path':spec.cwd+'/guardian-runtime-postexit.json','sha256':sha}}}
    import base64
    from mnc_harness import lab_training_guard_v5 as actual_guard
    monkeypatch.setattr(train,'guard_module',lambda:actual_guard)
    generation='checkpoint-u%08d-'%side['updates']+'a'*32;relative='checkpoints/'+generation;folder=spec.cwd+'/training'
    side.update(path=generation+'.pth',bytes=2*1024**3,checkpoint_protocol=actual_guard.CHECKPOINT_PROTOCOL,
        generation_id=generation,publication_source_sha256=actual_guard.TRAINING_WORKER_SHA256,migration_attestation_sha256=None)
    def record(path,value):
        raw=train.canonical_bytes(value)
        return {'path':path,'sha256':train.cuda.fingerprint(value),'bytes':len(raw),'value':value,'raw_base64':base64.b64encode(raw).decode(),
            'identity':{'device':1,'inode':len(path)+100,'uid':1015,'mode':'0600','nlink':1,'regular_file':True}}
    side_row=record(folder+'/'+relative+'.receipt.json',side)
    commit={'schema_version':1,'purpose':'dfine_training_checkpoint_commit_v1','checkpoint_protocol':actual_guard.CHECKPOINT_PROTOCOL,
        'generation_id':generation,'payload':{'path':relative+'.pth','sha256':side['sha256'],'bytes':side['bytes']},
        'receipt':{'path':relative+'.receipt.json','sha256':side_row['sha256'],'bytes':side_row['bytes']},'previous_commit':None,
        'binding_sha256':train.cuda.fingerprint(binding),**{k:side[k] for k in ('settings_sha256','cursor','updates','committed_exposures',
        'gradients_pending','publication_source_sha256','migration_attestation_sha256')},**train.PRECISION_EVIDENCE}
    commit_row=record(folder+'/'+relative+'.commit.json',commit)
    pointer={'schema_version':1,'purpose':'dfine_training_checkpoint_pointer_v1','checkpoint_protocol':actual_guard.CHECKPOINT_PROTOCOL,
        'selection':'latest','generation_id':generation,'commit':{'path':relative+'.commit.json','sha256':commit_row['sha256'],'bytes':commit_row['bytes']}}
    pointer_row=record(folder+'/latest.checkpoint.json',pointer)
    audit.update(checkpoint_receipt=side_row,checkpoint_commit=commit_row,checkpoint_pointer=pointer_row,
        checkpoint_related_metadata=[side_row,commit_row,pointer_row],checkpoint_related_payloads=[{'path':folder+'/'+relative+'.pth',
            'bytes':side['bytes'],'identity':dict(side_row['identity'])}])
    audit['checkpoint_readback']['path']=folder+'/'+relative+'.pth'
    report={'cleanup_verified':True,'post_exit_audit':audit,'initial_resume':None}
    return report,spec,{'binding':binding,'registration':registration}


def test_resume_requires_advancing_complete_pair_and_discards_partial_accumulation(monkeypatch):
    report,spec,evidence=chunk_fixture(monkeypatch)
    state,durable,_=train.classify_chunk(report,spec,evidence)
    assert state=='training_chunk_paused_and_cleanup_verified' and durable['updates']==50
    assert durable['gradients_pending'] is False and durable['purpose']=='training'
    report['initial_resume']=dict(durable)
    assert train.classify_chunk(report,spec,evidence)[0]=='training_chunk_stopped_and_cleanup_verified'


@pytest.mark.parametrize('mutation',['cleanup','runtime','postpin','gap','checkpoint_sha','purpose','size','cursor','bool_count','partial_gradient'])
def test_unverified_cleanup_runtime_or_checkpoint_cannot_pause_for_automatic_resume(monkeypatch,mutation):
    report,spec,evidence=chunk_fixture(monkeypatch);audit=report['post_exit_audit']
    if mutation=='cleanup':report['cleanup_verified']=None
    if mutation=='runtime':audit['guardian_runtime_postexit']['gpu_work_continued']=True
    if mutation=='postpin':audit['guardian_runtime_postexit_sha256']='0'*64
    if mutation=='gap':audit['guardian_runtime_postexit']['observed_max_monitor_gap_seconds']=.6
    if mutation=='checkpoint_sha':audit['checkpoint_readback']['sha256']='0'*64
    if mutation=='purpose':audit['checkpoint_receipt']['value']['purpose']='fit_probe_discarded'
    if mutation=='size':audit['checkpoint_readback']['bytes']=2*1024**3+1
    if mutation=='cursor':audit['checkpoint_receipt']['value']['cursor']['index']=801
    if mutation=='bool_count':audit['checkpoint_receipt']['value']['updates']=True
    if mutation=='partial_gradient':audit['checkpoint_receipt']['value']['gradients_pending']=True
    assert train.classify_chunk(report,spec,evidence)[0]!='training_chunk_paused_and_cleanup_verified'


@pytest.mark.parametrize('reason',['worker_failed','resource_pressure_stop_ours_first','ssh_lease_pipe_closed','guardian_interrupted'])
def test_engine_pressure_lease_or_unknown_controls_hold_even_with_old_durable_checkpoint(monkeypatch,reason):
    report,spec,evidence=chunk_fixture(monkeypatch,guard_state=reason)
    assert train.classify_chunk(report,spec,evidence)[0]=='training_chunk_stopped_and_cleanup_verified'


def test_forty_epoch_completion_does_not_claim_performance_or_factory_qualification(monkeypatch):
    report,spec,evidence=chunk_fixture(monkeypatch,epoch=40,index=0,guard_state='worker_succeeded')
    report['exit_code']=0
    report['post_exit_audit']['training_receipt']={'value':{**train.PRECISION_EVIDENCE,'training_completed':True,'binding':evidence['binding'],
        'cursor':{'epoch':40,'index':0},'updates':2520,'committed_exposures':39920,'checkpoint_sha256':'b'*64}}
    state,_,reason=train.classify_chunk(report,spec,evidence)
    assert state=='training_chunk_complete_and_cleanup_verified' and reason.endswith('performance_unverified')


def test_ledger_prevents_duplicate_owners_active_adoption_and_retains_attempt_cost(tmp_path,monkeypatch):
    monkeypatch.setattr(train,'QA',tmp_path)
    identity='a'*64;job='00000000-0000-4000-8000-bd7662a5eeb4'
    with train.RunLedger(identity) as ledger:
        with pytest.raises(ValueError,match='already_active'):
            with train.RunLedger(identity):pass
        ledger.reserve(job,0)
        with pytest.raises(ValueError,match='adoption_audit'):ledger.next_chunk()
        report={'job_id':job,'chunk_index':0,'started_at':1,'ended_at':10,'elapsed_wall_seconds':9,
            'state':'training_chunk_stopped_and_cleanup_verified','cleanup_verified':True,'stop_reason':'engine',
            'durable_checkpoint':None}
        path=tmp_path/(job+'.json');train.cuda.save_report(path,report);ledger.finish(report,path)
        with pytest.raises(ValueError,match='prior_failure'):ledger.next_chunk()
    with train.RunLedger(identity) as ledger:
        assert len(ledger.value['attempts'])==1 and ledger.value['attempts'][0]['elapsed_wall_seconds']==9


def test_corrupt_ledger_validation_releases_os_lock(tmp_path,monkeypatch):
    monkeypatch.setattr(train,'QA',tmp_path);identity='a'*64
    folder=tmp_path/'runs'/identity;folder.mkdir(parents=True)
    path=folder/'run.json';path.write_text(json.dumps({'identity_sha256':'b'*64,'attempts':[]}))
    with pytest.raises(ValueError):
        with train.RunLedger(identity):pass
    path.unlink()
    with train.RunLedger(identity) as ledger:assert ledger.value['state']=='new'


def test_explicit_loop_continues_only_verified_normal_pause(tmp_path,monkeypatch):
    monkeypatch.setattr(train,'QA',tmp_path)
    context={'fit_evidence':{'binding':{'fixture':True},'registration':{'fixture':True},'legacy_binding':{'fixture':True},
        'legacy_training_identity':train.cuda.fingerprint({'binding':{'fixture':True},'runtime_registration':{'fixture':True}}),
        'migration_report_sha256':'a'*64},'recovery':{}}
    monkeypatch.setattr(train.RunLedger,'attach_recovery',lambda self,r:setattr(self,'pending_recovery',None))
    monkeypatch.setattr(train,'parent_evidence',lambda:context);monkeypatch.setattr(train,'guard_module',lambda:object())
    monkeypatch.setattr(train,'yield_modules',lambda:None)
    calls=[];states=iter(['training_chunk_paused_and_cleanup_verified','training_chunk_complete_and_cleanup_verified'])
    def run(*args,**kwargs):calls.append(kwargs);return {'state':next(states)}
    monkeypatch.setattr(train,'run_chunk',run)
    assert train.main(['--execute','--continue-until-complete'])==0 and len(calls)==2
    calls.clear();monkeypatch.setattr(train,'run_chunk',lambda *a,**k: calls.append(k) or {'state':'training_chunk_stopped_and_cleanup_verified'})
    assert train.main(['--execute','--continue-until-complete'])==2 and len(calls)==1


def test_progress_cost_records_exposure_replay_without_carrying_partial_gradients():
    report={'initial_resume':{'updates':50,'committed_exposures':800},'durable_checkpoint':{'updates':100,'committed_exposures':1600},
        'elapsed_wall_seconds':100,'post_exit_audit':{'progress_journal':{'event_counts':{'crop_exposed':900,'optimizer_committed':55},
            'first_attempt':{'updates':50},'last_optimizer_commit':{'updates':105},'sha256':'a'*64,'partial_tail_bytes':0}}}
    value=train.cost_summary(report)
    assert value['observed_updates_after_last_durable_checkpoint']==5 and value['observed_exposures_after_last_durable_checkpoint']==100
    assert value['partial_accumulation_carried_into_resume'] is False


def test_remote_readback_has_two_gib_absolute_ceiling_and_no_deserialization():
    tree=ast.parse('c="{}"\n'+train.POST_AUDIT,feature_version=(3,10))
    imports={alias.name for node in ast.walk(tree) if isinstance(node,ast.Import) for alias in node.names}
    assert not imports&{'torch','torchvision','numpy'}
    assert 'st.st_size<=2*1024**3' in train.POST_AUDIT and 'hash_deadline=time.monotonic()+40' in train.POST_AUDIT
    assert "audit['progress_journal']=None" in train.POST_AUDIT and "own_artifact('training-result.json'" in train.POST_AUDIT
    assert 'guardian-runtime-postexit.json' in train.POST_AUDIT and 'POSIX_FADV_DONTNEED' in train.POST_AUDIT


def test_v3_fit_requires_both_independent_numeric_and_checkpoint_gates(monkeypatch):
    report=fit_report();calls=[]
    monkeypatch.setattr(train.fit,'fit_result_verified',lambda *a:calls.append('checkpoint') or True)
    monkeypatch.setattr(train.fit,'numeric_result_verified',lambda *a:calls.append('numeric') or False)
    with pytest.raises(ValueError):train.fit_evidence(report)
    assert calls==['checkpoint','numeric']


def test_numeric_artifact_pin_is_carried_into_actual_training_command():
    report=fit_report();evidence=train.fit_evidence(report)
    pin=evidence['numeric_diagnostics']
    assert dict(evidence['readonly_file_pins'])[pin['path']]==report['post_exit_audit']['numeric_diagnostics']['sha256']
    assert pin['path'].endswith('/fit-probe/numeric-diagnostics.json')


@pytest.mark.parametrize('field,value',[
    ('failure_details',{'value':{'error_code':'dfine_probe_nonfinite_scaled_gradient'}}),
    ('training_failure_receipts',[{'value':{'error_code':'dfine_worker_failed'}}]),
    ('fit_failure_receipts',[{'value':{'error_code':'dfine_worker_failed'}}]),
    ('numeric_diagnostics',{'value':{'phase':'training_gradient_failure_recorded'}})])
def test_failure_unwinding_at_deadline_never_becomes_automatic_normal_pause(monkeypatch,field,value):
    report,spec,evidence=chunk_fixture(monkeypatch)
    report['post_exit_audit'][field]=value
    state,durable,reason=train.classify_chunk(report,spec,evidence)
    assert state=='training_chunk_stopped_and_cleanup_verified'
    assert durable['updates']==50 and reason=='training_failure_artifact_requires_repair'


def test_source_snapshot_retains_distinct_same_basename_plans(tmp_path):
    first=tmp_path/'first';second=tmp_path/'second';out=tmp_path/'snapshot'
    for path in (first,second,out):path.mkdir()
    a=first/'patch-plan.json';b=second/'patch-plan.json';a.write_bytes(b'first');b.write_bytes(b'second')
    pins,retained=train.retain_source_snapshot([a,b],out)
    assert len(set(retained.values()))==2
    assert Path(retained[str(a)]).read_bytes()==b'first' and Path(retained[str(b)]).read_bytes()==b'second'
    assert all(train.cuda.hash_file(path)==pins[key] for key,path in retained.items())


def test_audit_preserves_each_original_raw_report_and_cost_before_revision(tmp_path,monkeypatch):
    monkeypatch.setattr(train,'QA',tmp_path)
    path=tmp_path/'00000000-0000-4000-8000-bd7662a5eeb4.json';path.write_bytes(b'{"cost":37,"cleanup_verified":null}')
    first=train.retain_pre_audit_report(path)
    path.write_bytes(b'{"cost":37,"cleanup_verified":true}')
    second=train.retain_pre_audit_report(path)
    assert first['path']!=second['path'] and Path(first['path']).read_bytes()==b'{"cost":37,"cleanup_verified":null}'
    assert train.cuda.hash_file(first['path'])==first['sha256']


@pytest.mark.parametrize('adopted_state',['training_chunk_paused_and_cleanup_verified','not_verified'])
def test_continue_restarts_by_auditing_only_exact_owned_active_uuid(tmp_path,monkeypatch,adopted_state):
    monkeypatch.setattr(train,'QA',tmp_path)
    context={'fit_evidence':{'binding':{'fixture':True},'registration':{'fixture':True},'legacy_binding':{'fixture':True},
        'legacy_training_identity':train.cuda.fingerprint({'binding':{'fixture':True},'runtime_registration':{'fixture':True}}),
        'migration_report_sha256':'a'*64},'recovery':{}}
    monkeypatch.setattr(train.RunLedger,'attach_recovery',lambda self,r:setattr(self,'pending_recovery',None))
    identity=train.training_identity(context['fit_evidence']);job='00000000-0000-4000-8000-bd7662a5eeb4'
    with train.RunLedger(identity) as ledger:ledger.reserve(job,0)
    monkeypatch.setattr(train,'parent_evidence',lambda:context);monkeypatch.setattr(train,'guard_module',lambda:object())
    monkeypatch.setattr(train,'yield_modules',lambda:None)
    calls=[]
    def run(context,guard,ledger,**kwargs):
        calls.append(kwargs['audit_job'])
        if len(calls)==1:
            assert kwargs['audit_job']==job
            if adopted_state.endswith('cleanup_verified'):ledger.value['active_job_id']=None
            return {'state':adopted_state}
        assert kwargs['audit_job'] is None
        return {'state':'training_chunk_complete_and_cleanup_verified'}
    monkeypatch.setattr(train,'run_chunk',run)
    assert train.main(['--execute','--continue-until-complete'])==(0 if adopted_state.endswith('cleanup_verified') else 2)
    assert calls==([job,None] if adopted_state.endswith('cleanup_verified') else [job])


def publication_fixture(tmp_path,monkeypatch,*,index=800):
    monkeypatch.setattr(train,'QA',tmp_path)
    report,spec,evidence=chunk_fixture(monkeypatch,index=index)
    state,durable,_=train.classify_chunk(report,spec,evidence)
    report.update(job_id=spec.job_id,state=state,expected_binding=evidence['binding'],
        runtime_registration=evidence['registration'],durable_checkpoint=durable)
    path=tmp_path/(spec.job_id+'.json');train.cuda.save_report(path,report)
    monkeypatch.setattr(train.cuda,'evaluate_cleanup',lambda *args:{'cleanup_verified':True})
    return report,path,spec,evidence


def test_qualified_pointer_retains_original_even_when_attempt_is_audit_revised(tmp_path,monkeypatch):
    report,path,spec,evidence=publication_fixture(tmp_path,monkeypatch)
    destination=train.publish_qualified_checkpoint(report,path,spec,evidence)
    pointer=train.cuda.read_json(destination)
    original=train.published_checkpoint_report(pointer)
    path.write_text('{"state":"later_audit_variant"}')
    assert train.published_checkpoint_report(pointer)==original
    assert original['durable_checkpoint']['updates']==50


@pytest.mark.parametrize('change',['body','snapshot','cleanup'])
def test_qualified_pointer_rejects_changed_body_snapshot_or_unverified_cleanup(tmp_path,monkeypatch,change):
    report,path,spec,evidence=publication_fixture(tmp_path,monkeypatch)
    destination=train.publish_qualified_checkpoint(report,path,spec,evidence)
    pointer=train.cuda.read_json(destination)
    if change=='body':pointer['state']='not_verified'
    if change=='snapshot':Path(pointer['original_report_path']).write_text('{}')
    if change=='cleanup':
        monkeypatch.setattr(train.cuda,'evaluate_cleanup',lambda *a:{'cleanup_verified':None})
        with pytest.raises(ValueError):train.publish_qualified_checkpoint(report,path,spec,evidence)
    else:
        with pytest.raises(ValueError):train.published_checkpoint_report(pointer)


def test_qualified_pointer_never_downgrades_and_never_publishes_engine_failure(tmp_path,monkeypatch):
    report,path,spec,evidence=publication_fixture(tmp_path,monkeypatch)
    destination=train.publish_qualified_checkpoint(report,path,spec,evidence)
    first=destination.read_bytes()
    older,path,spec,evidence=publication_fixture(tmp_path,monkeypatch,index=784)
    train.publish_qualified_checkpoint(older,path,spec,evidence)
    assert destination.read_bytes()==first
    older['post_exit_audit']['receipt']['state']='worker_failed'
    assert train.publish_qualified_checkpoint(older,path,spec,evidence) is None
    assert destination.read_bytes()==first


@pytest.mark.parametrize('field,value',[('scaler_enabled',True),('tf32_allowed',True),
    ('effective_grad_scaler_scale',True),('precision_policy','model_amp_fp16_loss_explicit_fp32_v1')])
def test_durable_fp32_precision_cannot_be_replaced_by_amp_or_boolean_scale(monkeypatch,field,value):
    report,spec,evidence=chunk_fixture(monkeypatch)
    report['post_exit_audit']['checkpoint_receipt']['value'][field]=value
    with pytest.raises(ValueError,match='durable_generation_unverified'):
        train.durable_checkpoint(report['post_exit_audit'],spec,evidence['binding'])


def recovery_fixture():
    return {'report':{'job_id':'00000000-0000-4000-8000-f6222a1106ee'},'cpu_original_sha256':'c'*64,
        'original_report':{'job_id':train.RECOVERY_ORIGINAL_JOB,'chunk_index':0,'state':'not_verified','cleanup_verified':None,
            'started_at':446.95822,'ended_at':1000.,'elapsed_wall_seconds':553.04178,'stop_reason':'owned_cleanup_unverified'},
        'durable_checkpoint':{'path':train.ROOT+'/'+train.RECOVERY_ORIGINAL_JOB+'/training/latest.pth',
            'sha256':'0'*64,'binding':{'fixture':True},'updates':63,'committed_exposures':998}}


def stopped_ledger(ledger):
    row={'job_id':train.RECOVERY_ORIGINAL_JOB,'chunk_index':0,'report_sha256':train.RECOVERY_REPORT_SHA,
        'state':'not_verified','cleanup_verified':None,'started_at':446.95822,'ended_at':1000.,'elapsed_wall_seconds':553.04178,
        'stop_reason':'owned_cleanup_unverified','durable_updates':None}
    ledger.value.update(training_run_id=train.RECOVERY_RUN_ID,state='blocked',active_job_id=train.RECOVERY_ORIGINAL_JOB,
        reserved_chunk_index=0,attempts=[row]);ledger.save();return deepcopy(row)


def test_same_run_recovery_atomically_links_successor_without_resetting_failure_or_cost(tmp_path,monkeypatch):
    monkeypatch.setattr(train,'QA',tmp_path);proof=recovery_fixture();new='00000000-0000-4000-8000-f1d11edf5c5c'
    with train.RunLedger('a'*64) as ledger:
        old=stopped_ledger(ledger);before=deepcopy(ledger.value)
        ledger.attach_recovery(proof)
        assert ledger.value==before  # Attaching proof alone never clears a stale pointer.
        index,prior=ledger.next_chunk();assert index==1 and prior['durable_checkpoint']['updates']==63
        ledger.reserve(new,index)
        assert ledger.value['training_run_id']==train.RECOVERY_RUN_ID and ledger.value['attempts']==[old]
        assert ledger.value['active_job_id']==new and ledger.value['reserved_chunk_index']==1
        link=ledger.value['recoveries'][0]
        assert link['resume_updates']==63 and link['resume_committed_exposures']==998
        assert link['old_active_pointer_replaced_only_after_verified_quiescence'] is True
        ledger.attach_recovery(proof)
        assert ledger.pending_recovery is None
        with pytest.raises(ValueError,match='adoption_audit'):ledger.next_chunk()


@pytest.mark.parametrize('change',['run','active_other','history','not_ended','state','cost','timing'])
def test_recovery_never_adopts_other_live_jobs_or_changed_original_history(tmp_path,monkeypatch,change):
    monkeypatch.setattr(train,'QA',tmp_path)
    with train.RunLedger('a'*64) as ledger:
        stopped_ledger(ledger)
        if change=='run':ledger.value['training_run_id']='00000000-0000-4000-8000-f6222a1106ee'
        if change=='active_other':ledger.value['active_job_id']='00000000-0000-4000-8000-f6222a1106ee'
        if change=='history':ledger.value['attempts'][0]['cleanup_verified']=True
        if change=='not_ended':ledger.value['attempts'][0]['ended_at']=None
        if change=='state':ledger.value['state']='active'
        if change=='cost':ledger.value['attempts'][0]['elapsed_wall_seconds']=0
        if change=='timing':ledger.value['attempts'][0]['ended_at']=1001.
        before=deepcopy(ledger.value)
        with pytest.raises(ValueError):ledger.attach_recovery(recovery_fixture())
        assert ledger.value==before


def test_after_recovered_chunk_normal_advancing_chunks_continue_in_original_ledger(tmp_path,monkeypatch):
    monkeypatch.setattr(train,'QA',tmp_path);new='00000000-0000-4000-8000-f1d11edf5c5c';proof=recovery_fixture()
    with train.RunLedger('a'*64) as ledger:
        old=stopped_ledger(ledger);ledger.attach_recovery(proof);ledger.reserve(new,1)
        report={'job_id':new,'chunk_index':1,'state':'training_chunk_paused_and_cleanup_verified','cleanup_verified':True,
            'started_at':1001.,'ended_at':2000.,'elapsed_wall_seconds':999.,'durable_checkpoint':{'updates':100}}
        path=tmp_path/(new+'.json');train.cuda.save_report(path,report);ledger.finish(report,path)
        ledger.attach_recovery(proof)
        index,prior=ledger.next_chunk()
        assert index==2 and prior['durable_checkpoint']['updates']==100 and ledger.value['attempts'][0]==old
        assert len(ledger.value['recoveries'])==1


def test_unregistered_protected_cpu_proof_is_closed_before_network(monkeypatch):
    monkeypatch.setattr(train,'RECOVERY_CONTRACT_SHA',None)
    monkeypatch.setattr(train.cuda,'connect',lambda:pytest.fail('no SSH before actual protected CPU proof'))
    with pytest.raises(ValueError,match='registration_unavailable'):train.recovery_contract()


@pytest.mark.parametrize('failure',['expanded','basic'])
def test_actual_finally_retains_basic_cleanup_when_expanded_pressure_hash_fails(tmp_path,monkeypatch,failure):
    """Execute the real run_chunk finally block with explicit transport fakes."""
    tree=ast.parse(SOURCE.read_text(encoding='utf-8'))
    run=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='run_chunk')
    body=next(n.finalbody for n in run.body if isinstance(n,ast.Try) and n.finalbody)
    function=ast.FunctionDef(name='exercise',args=ast.arguments(posonlyargs=[],args=[],kwonlyargs=[],kw_defaults=[],defaults=[]),
        body=[ast.Global(names=['client']),*body],decorator_list=[]);module=ast.fix_missing_locations(ast.Module(body=[function],type_ignores=[]))
    events=[]
    class Failure(Exception):
        diagnostic={'exception_type':'ValueError','source_line':124,'error_code':None}
    initial={'unit_inactive':True,'receipt':{'state':'resource_pressure_stop_ours_first','training_runtime_postexit_verified':False}}
    def remote(client,source,*a,**k):
        events.append(source)
        if failure=='basic' or source=='expanded':raise Failure()
        return deepcopy(initial)
    fakecuda=SimpleNamespace(POST_AUDIT='basic',FixedHelperFailure=Failure,remote_json=remote,
        evaluate_cleanup=lambda *a:{'cleanup_verified':True},save_report=lambda *a:None)
    client=SimpleNamespace(get_transport=lambda:SimpleNamespace(is_active=lambda:True),close=lambda:events.append('closed'))
    report={'connected':True,'execution_attempted':True,'cleanup_verified':None,'started_at':1.}
    namespace={'channel':None,'sftp':None,'client':client,'report':report,'cuda':fakecuda,'spec':object(),
        'post_constants':lambda *a:{},'plan':{},'prior':None,'time':__import__('time'),'POST_AUDIT':'expanded','path':tmp_path/'report.json'}
    exec(compile(module,'actual-frozen-finally-fixture','exec'),namespace);namespace['exercise']()
    assert report['expanded_post_exit_audit_verified'] is False and report['ssh_connection_closed'] is True
    assert report['cleanup_verified'] is (True if failure=='expanded' else None)
    if failure=='expanded':
        assert report['basic_post_exit_audit']==initial and report['post_exit_audit']['receipt']['training_runtime_postexit_verified'] is False
    assert events[-1]=='closed'


def test_actual_new_recovery_dependencies_are_pinned_and_keep_their_own_cpu_namespace():
    contract=train.recovery_contract();namespace,validator=train.recovery_verifiers()
    assert contract.CPU_GUARD_SHA==train.RECOVERY_CPU_GUARD_SHA
    assert contract.TINY_PARENT_SHA==train.RECOVERY_RETIREMENT_VALIDATOR_SHA
    assert contract.LIVE_PROOF_SHA=='046022c3ac61175b54f56f34b589ffdf95c57f20c0aaa5a6898e56da25064c1e'
    assert namespace.__name__=='_training_v5_actual_retired_cpu_guard' and callable(validator)
    assert train.cuda.hash_file(train.RECOVERY_PARENT_SOURCE)==train.RECOVERY_PARENT_SHA
    assert train.cuda.hash_file(train.RECOVERY_HELPER_SOURCE)==train.RECOVERY_HELPER_SHA


def test_new_parent_preserves_ledger_classifier_runtime_and_audit_logic_ast():
    root=Path(__file__).parents[1]
    assert train.cuda.hash_file(root/'tools/run-lab-dfine-train-v4.py')=='9d0ea5d1ec4677aa73d4f9686965468455497704dc7307a54a2318938351f0c9'
    def defs(path):return {n.name:ast.dump(n) for n in ast.parse(path.read_text(encoding='utf-8')).body if isinstance(n,(ast.ClassDef,ast.FunctionDef))}
    old,new=defs(root/'tools/run-lab-dfine-train-v4.py'),defs(SOURCE)
    changed={name for name in old if old[name]!=new[name]}
    assert changed=={'RunLedger','_build_post_audit','approval','durable_checkpoint','guard_module','load_fit_parent','reconstruct_spec','recovery_evidence','recovery_predecessor','run_chunk','training_identity','main'}
    for name in ('classify_chunk','post_constants','publish_qualified_checkpoint'):
        assert old[name]==new[name],name
    assert train.QA==root/'qa-output/dfine-lab-training-v3'
