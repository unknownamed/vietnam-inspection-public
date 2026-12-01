"""Named epochs use explicit tiny publication fixtures; no ML or network."""
import ast
import base64
from copy import deepcopy
from dataclasses import asdict
import importlib.util
from pathlib import Path

import pytest
from mnc_harness import lab_dfine_inference_guard_v5 as guard
import test_lab_dfine_inference_guard_v4 as prior

ROOT=Path(__file__).resolve().parents[1]


def parent():
    path=ROOT/'tools/run-lab-dfine-dev-v4.py'
    spec=importlib.util.spec_from_file_location('_named_epoch_dev_test_parent',path)
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module);return module


def named_fixture(monkeypatch,epoch=10):
    f=prior.approved.__wrapped__(monkeypatch)
    for key in ('INFERENCE_TRAIN_CLIENT_SHA256','TRAINING_GUARD_SHA256','INFERENCE_DEV_VERIFIER_SHA256',
                'INFERENCE_DEV_UPLOADER_SHA256','INFERENCE_PYTHON_SHA256'):
        monkeypatch.setattr(guard,key,getattr(prior.guard,key))
    folder=f.folder;rows=[];facts=[]
    def generation(number,tag):
        update=number*63;name='checkpoint-u%08d-'%update+tag*32
        path=folder+'/checkpoints/'+name+'.pth';sha=tag*64;f.pins[path]=sha
        side={**deepcopy(f.sidecar),'path':name+'.pth','sha256':sha,'updates':update,'committed_exposures':number*998,
              'cursor':{'epoch':number,'index':0},'generation_id':name}
        side_pin=f.put(path[:-4]+'.receipt.json',side);side_row=prior.record(side_pin,side,inode=update+1)
        ref=lambda suffix,digest,size:{'path':'checkpoints/'+name+suffix,'sha256':digest,'bytes':size}
        commit={**deepcopy(f.commit),'generation_id':name,'payload':ref('.pth',sha,1000),
                'receipt':ref('.receipt.json',side_pin['sha256'],side_row['bytes']),
                **{k:side[k] for k in ('cursor','updates','committed_exposures')}}
        commit_pin=f.put(path[:-4]+'.commit.json',commit);commit_row=prior.record(commit_pin,commit,inode=update+2)
        rows.extend([side_row,commit_row]);facts.append({'path':path,'bytes':1000,'identity':deepcopy(side_row['identity'])})
        return {'path':path,'sha256':sha,'receipt':side_pin,'commit':commit_pin},side,ref,commit_row
    selected,selected_side,selected_ref,selected_commit=generation(epoch,'a')
    if epoch==40:
        latest,latest_side,latest_ref,latest_commit=selected,selected_side,selected_ref,selected_commit
    else:latest,latest_side,latest_ref,latest_commit=generation(epoch+1,'b')
    def pointer(which,checkpoint,ref,commit_row):
        value={'schema_version':1,'purpose':'dfine_training_checkpoint_pointer_v1','checkpoint_protocol':guard.CHECKPOINT_PROTOCOL,
               'selection':which,'generation_id':Path(checkpoint['path']).stem,
               'commit':ref('.commit.json',checkpoint['commit']['sha256'],commit_row['bytes'])}
        pin=f.put(folder+'/'+('latest' if which=='latest' else which)+'.checkpoint.json',value)
        row=prior.record(pin,value,inode=epoch+10+len(rows));rows.append(row);return pin,row
    latest_pin,latest_row=pointer('latest',latest,latest_ref,latest_commit)
    selected_pin,selected_row=pointer('epoch-%02d'%epoch,selected,selected_ref,selected_commit)
    selected={**selected,'pointer':selected_pin};latest={**latest,'pointer':latest_pin}
    audit=f.train['post_exit_audit'];indexed={row['path']:row for row in rows}
    audit.update(checkpoint_pointer=latest_row,checkpoint_receipt=indexed[latest['receipt']['path']],
                 checkpoint_commit=latest_commit,checkpoint_related_metadata=rows,checkpoint_related_payloads=facts)
    audit['checkpoint_readback'].update(path=latest['path'],sha256=latest['sha256'])
    f.train['durable_checkpoint']={**latest,**{key:latest_side[key] for key in ('bytes','binding','settings_sha256','cursor','updates',
        'committed_exposures','purpose','gradients_pending','checkpoint_protocol')},**guard.PRECISION_METADATA}
    f.train.update(training_run_id='00000000-0000-4000-8000-9b15371571e9',chunk_index=2)
    if epoch==40:
        f.train.update(state='training_chunk_complete_and_cleanup_verified',exit_code=0,training_completed=True)
        audit['receipt']['state']='worker_succeeded'
        audit['training_receipt']={'value':{**guard.PRECISION_METADATA,'training_completed':True,
            'binding':f.train['expected_binding'],'cursor':{'epoch':40,'index':0},'updates':2520,'committed_exposures':39920,
            'checkpoint_sha256':latest['sha256']}}
    raw=guard.canonical(f.train).encode()+b'\n'
    original=f.put(prior.legacy.ROOT+'/'+prior.legacy.JOB+'/training-original-report.json',f.train,guard.hashlib.sha256(raw).hexdigest())
    ledger={'schema_version':1,'training_run_id':f.train['training_run_id'],'identity_sha256':'c'*64,'state':'paused',
        'active_job_id':None,'attempts':[{'job_id':prior.legacy.TRAIN_JOB,'chunk_index':2,'state':f.train['state'],
        'report_sha256':original['sha256'],'cleanup_verified':True,'durable_updates':latest_side['updates']}]}
    ledger_pin=f.put(prior.legacy.ROOT+'/'+prior.legacy.JOB+'/training-run-ledger.json',ledger)
    f.approval['checkpoint'].clear();f.approval['checkpoint'].update(selected)
    f.approval['checkpoint_selection']={'kind':'registered_named_epoch','epoch':epoch,'training_run_id':f.train['training_run_id'],
        'source_training_job_id':prior.legacy.TRAIN_JOB,'source_chunk_index':2,'source_report_sha256':original['sha256'],
        'training_identity_sha256':'c'*64,'training_ledger':ledger_pin,'original_training_report':original}
    f.approval['training_parent_report']=f.put(f.approval['training_parent_report']['path'],f.train)
    f.ledger=ledger;f.epoch=epoch;f.original_raw=raw;f.selected=selected
    return f


@pytest.mark.parametrize('epoch',[10,20,40])
def test_named_epoch_can_be_older_than_unmodified_latest_qualification(monkeypatch,epoch):
    f=named_fixture(monkeypatch,epoch);before=guard.canonical(f.train)
    assert guard.validate_inference_approval(f.build(),read_json=f.read)==f.approval
    selected=guard.named_epoch_checkpoint(f.train,epoch)
    assert selected['updates']==epoch*63 and selected['cursor']=={'epoch':epoch,'index':0}
    assert guard.canonical(f.train)==before
    if epoch<40:assert selected['updates']<f.train['durable_checkpoint']['updates']


@pytest.mark.parametrize('mutation',['epoch_bool','epoch_unregistered','missing_named','latest_selected','wrong_sha',
    'original_changed','ledger_sha','ledger_run','ledger_active','protected_active','ledger_state','ledger_duplicate',
    'ledger_source','ledger_cleanup','source_chunk','source_report','private_owner','raw_metadata','payload_missing',
    'counts','ahead','failure','runtime_failed'])
def test_named_requires_original_run_complete_metadata_and_actual_latest_proof(monkeypatch,mutation):
    f=named_fixture(monkeypatch);s=f.approval['checkpoint_selection'];audit=f.train['post_exit_audit']
    if mutation=='epoch_bool':s['epoch']=True
    if mutation=='epoch_unregistered':s['epoch']=15
    if mutation=='missing_named':audit['checkpoint_related_metadata']=[r for r in audit['checkpoint_related_metadata'] if 'epoch-10' not in r['path']]
    if mutation=='latest_selected':f.approval['checkpoint'].update({k:f.train['durable_checkpoint'][k] for k in ('path','sha256','receipt','commit','pointer')})
    if mutation=='wrong_sha':f.approval['checkpoint']['sha256']='0'*64
    if mutation=='original_changed':f.docs[s['original_training_report']['path']]={'wrong':'report'}
    if mutation=='ledger_sha':f.ledger['attempts'][0]['report_sha256']='0'*64
    if mutation=='ledger_run':f.ledger['training_run_id']='00000000-0000-4000-8000-303617b97302'
    if mutation=='ledger_active':f.ledger['active_job_id']='active'
    if mutation=='protected_active':f.ledger['active_protected_job_id']='active'
    if mutation=='ledger_state':f.ledger['state']='blocked'
    if mutation=='ledger_duplicate':f.ledger['attempts']*=2
    if mutation=='ledger_source':f.ledger['attempts'][0]['chunk_index']=3
    if mutation=='ledger_cleanup':f.ledger['attempts'][0]['cleanup_verified']=False
    if mutation=='source_chunk':s['source_chunk_index']=3
    if mutation=='source_report':s['source_report_sha256']='0'*64
    if mutation=='private_owner':audit['checkpoint_related_metadata'][0]['identity']['uid']=1008
    if mutation=='raw_metadata':audit['checkpoint_related_metadata'][0]['raw_base64']=base64.b64encode(b'{}').decode()
    if mutation=='payload_missing':audit['checkpoint_related_payloads']=audit['checkpoint_related_payloads'][1:]
    if mutation=='counts':audit['checkpoint_related_metadata'][0]['value']['updates']=629
    if mutation=='ahead':f.train['durable_checkpoint']['updates']=1
    if mutation=='failure':audit['failure_details']={'phase':'failed'}
    if mutation=='runtime_failed':audit['receipt']['training_runtime_postexit_verified']=False
    with pytest.raises((ValueError,KeyError,TypeError)):
        guard.validate_inference_approval(f.build(),read_json=f.read)


def test_latest_qualification_and_all_resource_lifecycle_functions_unchanged():
    def functions(path):return {n.name:n for n in ast.parse(Path(path).read_text(encoding='utf-8')).body if isinstance(n,(ast.FunctionDef,ast.AsyncFunctionDef,ast.ClassDef))}
    old=functions(ROOT/'mnc_harness/lab_dfine_inference_guard_v4.py');new=functions(guard.__file__)
    for name,node in old.items():
        if name in ('_inference_checkpoint','validate_inference_approval','run_guarded'):continue
        other=deepcopy(new[name])
        if name=='JobSpec':
            for item in ast.walk(other):
                if isinstance(item,ast.Constant) and item.value=='/lab_dfine_inference_guard_v5.py':item.value='/lab_dfine_inference_guard_v4.py'
        if name=='run_guardian':
            removed=0
            for item in ast.walk(other):
                if isinstance(item,ast.Call):
                    before=len(item.keywords);item.keywords=[key for key in item.keywords if key.arg!='checkpoint_selection']
                    removed+=before-len(item.keywords)
            assert removed==1
        assert ast.dump(node)==ast.dump(other),name
    renamed=deepcopy(new['_inference_latest_checkpoint']);renamed.name='_inference_checkpoint'
    assert ast.dump(renamed)==ast.dump(old['_inference_checkpoint'])
    ast.parse(Path(guard.__file__).read_text(encoding='utf-8'),feature_version=(3,10))


def test_coherently_rehashed_original_latest_cannot_be_relabelled_named(monkeypatch):
    f=named_fixture(monkeypatch);selected=guard.named_epoch_checkpoint(f.train,10)
    f.train['durable_checkpoint']=selected
    audit=f.train['post_exit_audit'];rows={r['path']:r for r in audit['checkpoint_related_metadata']}
    for key in ('pointer','commit','receipt'):audit['checkpoint_'+key]=rows[selected[key]['path']]
    audit['checkpoint_readback'].update(path=selected['path'],sha256=selected['sha256'])
    raw=guard.canonical(f.train).encode()+b'\n';source=guard.hashlib.sha256(raw).hexdigest()
    s=f.approval['checkpoint_selection'];s['source_report_sha256']=source;s['original_training_report']['sha256']=source
    f.pins[s['original_training_report']['path']]=source
    f.ledger['attempts'][0].update(report_sha256=source,durable_updates=630)
    f.approval['training_parent_report']=f.put(f.approval['training_parent_report']['path'],f.train)
    with pytest.raises(ValueError,match='original_latest_pointer_required'):
        guard.validate_inference_approval(f.build(),read_json=f.read)


def test_parent_default_inert_and_original_named_selection_does_not_change_raw_report(monkeypatch,capsys):
    m=parent();assert m.main([])==0
    assert 'not_executed' in capsys.readouterr().out
    f=named_fixture(monkeypatch);selected=guard.named_epoch_checkpoint(f.train,10)
    trained={'checkpoint':selected,'report':f.train}
    before=deepcopy(f.train)
    docs=m.checkpoint_publication_documents(trained)
    assert {p['path'] for p,raw in docs}=={r['path'] for r in f.train['post_exit_audit']['checkpoint_related_metadata']}
    assert m.selected_publication_row(trained,'receipt')['value']['updates']==630
    assert f.train==before


def test_final_registered_guard_worker_and_unchanged_scorer_sources():
    m=parent();registered=m.guard_module()
    assert m.GUARD_SHA==m.file_digest(registered.__file__)
    assert registered.INFERENCE_TRAIN_CLIENT_SHA256==m.file_digest(m.TRAIN_CLIENT)
    assert m.BRIDGE_SHA==m.file_digest(ROOT/'mnc_harness/dfine_evaluation.py')
    assert m.WORKER_SHA==m.file_digest(ROOT/'mnc_harness/adapters/dfine_worker_v5.py')
    assert m.file_digest(ROOT/'tools/run-lab-dfine-dev-v3.py')=='50a6f55cb6ca9d4e5da3ee4b8ce13b19b86acbba2ec2339a9e5aa25ea0fa9ac4'
    policy=m.read(ROOT/'runtime/dfine-development/dev175-v1/inference-policy.json')
    assert {k:policy[k] for k in ('image_threshold','region_threshold','score_floor','global_nms_iou','global_top_k','common_top_k')}=={
        'image_threshold':.3,'region_threshold':.1,'score_floor':.005,'global_nms_iou':.5,'global_top_k':100,'common_top_k':5}


@pytest.mark.parametrize('epoch',[10,20,40])
def test_epoch_candidate_identity_is_distinct_without_changing_payload_version(epoch):
    m=parent();assert m.selected_model_id({'trained':{'selection':{'epoch':epoch}}})==f'dfine-x-full-fp32-train542-epoch{epoch}'


def test_real_parent_named_discovery_binds_original_report_and_same_run_ledger(tmp_path,monkeypatch):
    from types import SimpleNamespace
    m=parent();f=named_fixture(monkeypatch);train=SimpleNamespace(QA=tmp_path,training_identity=lambda _: 'c'*64)
    ledger=deepcopy(f.ledger);job=f.train['job_id'];raw=m.canonical(f.train)+b'\n';sha=m.digest(raw)
    ledger['attempts'][0]['report_sha256']=sha
    (tmp_path/(job+'.json')).write_bytes(raw)
    path=tmp_path/'runs'/('c'*64)/'run.json';path.parent.mkdir(parents=True);path.write_bytes(m.canonical(ledger))
    original=deepcopy(f.train);original_ledger=path.read_bytes()
    context={'train':train,'guard':guard,'trained':{'context':{'fit_evidence':{}}}}
    monkeypatch.setattr(m,'latest_parent_evidence',lambda:dict(context))
    context['trained']['context']['recovery']={}
    monkeypatch.setattr(m,'validate_original_history',lambda *args:None)
    monkeypatch.setattr(m,'training_evidence',lambda t,r,g:{'report':r,'context':{'fit_evidence':{}},'binding':r['expected_binding']})
    found=m.parent_evidence(10)['trained']
    assert found['checkpoint']['updates']==630 and found['original_latest']['updates']==693
    assert found['original_raw']==raw and found['training_ledger_raw']==original_ledger
    assert path.read_bytes()==original_ledger and m.read(tmp_path/(job+'.json'))==original
    ledger['active_job_id']='currently-reserved';path.write_bytes(m.canonical(ledger))
    with pytest.raises(ValueError,match='not_quiescent'):m.parent_evidence(10)


@pytest.mark.parametrize('mutation',[None,'remove_original','cost','time','source','migration'])
def test_real_frozen_original_failure_cost_and_migration_history_gate(mutation):
    m=parent();train=m.frozen_module(m.TRAIN_CLIENT,m.TRAIN_CLIENT_SHA,'_named_original_history_test')
    original=m.read(train.QA/(train.RECOVERY_ORIGINAL_JOB+'.json'),expected=train.RECOVERY_REPORT_SHA)
    keys=('job_id','chunk_index','state','cleanup_verified','started_at','ended_at','elapsed_wall_seconds','stop_reason')
    first={key:original.get(key) for key in keys};first['report_sha256']=train.RECOVERY_REPORT_SHA
    bridge='00000000-0000-4000-8000-6cc9b1298c8f'
    ledger={'training_run_id':train.RECOVERY_RUN_ID,'attempts':[first,{'job_id':bridge,'chunk_index':1}],
        'recoveries':[{'original_report_sha256':train.RECOVERY_REPORT_SHA,'recovery_cpu_original_report_sha256':'a'*64,'successor_job_id':bridge}]}
    recovery={'original_report':original,'cpu_original_sha256':'a'*64};before=deepcopy(ledger)
    if mutation=='remove_original':ledger['attempts']=ledger['attempts'][1:]
    if mutation=='cost':ledger['attempts'][0]['elapsed_wall_seconds']=0
    if mutation=='time':ledger['attempts'][0]['ended_at']=0
    if mutation=='source':ledger['attempts'][0]['report_sha256']='0'*64
    if mutation=='migration':ledger['recoveries'][0]['recovery_cpu_original_report_sha256']='0'*64
    if mutation is None:
        m.validate_original_history(train,ledger,recovery);assert ledger==before
    else:
        with pytest.raises(ValueError):m.validate_original_history(train,ledger,recovery)


def test_real_parent_make_batch_pins_both_payloads_and_all_original_named_documents(tmp_path,monkeypatch):
    import test_lab_dfine_transaction_dev_integration_peer as previous_integration
    # Real retained DEV CPU evidence + real immutable TRAIN701 plan, no SSH.
    old,unused,old_context=previous_integration.make_context(monkeypatch)
    actual={key:getattr(prior.guard,key) for key in ('INFERENCE_PYTHON_SHA256','INFERENCE_DEV_VERIFIER_SHA256','INFERENCE_DEV_UPLOADER_SHA256')}
    f=named_fixture(monkeypatch);m=parent()
    for key,value in actual.items():monkeypatch.setattr(guard,key,value)
    registration=deepcopy(old_context['trained']['registration']);command=f.train['spec']['command']
    command.update(runtime_registration=registration,python_sha256=m.PYTHON_SHA)
    f.post['registration']=registration;a=f.train['post_exit_audit'];a['receipt']['runtime_registration']=registration
    pin=f.put(f.folder.rsplit('/training',1)[0]+'/guardian-runtime-postexit.json',f.post)
    a['receipt']['training_runtime_postexit']=pin;a['guardian_runtime_postexit_sha256']=pin['sha256']
    raw=m.canonical(f.train)+b'\n';source=m.digest(raw);f.ledger['attempts'][0]['report_sha256']=source
    selection={k:v for k,v in f.approval['checkpoint_selection'].items() if k not in ('training_ledger','original_training_report')}
    selection['source_report_sha256']=source
    trained={'report':f.train,'checkpoint':guard.named_epoch_checkpoint(f.train,10),'original_latest':f.train['durable_checkpoint'],
        'original_raw':raw,'training_ledger_raw':m.canonical(f.ledger),'selection':selection,
        'binding':f.train['expected_binding'],'registration':registration,'gpu_uuid':prior.legacy.GPU,
        'context':old_context['trained']['context']}
    context={'trained':trained,'guard':guard,'dev':old_context['dev']}
    monkeypatch.setattr(m,'GUARD_SHA',m.file_digest(guard.__file__))
    spec,metadata,uploads=m.make_batch(context,prior.legacy.RUN,prior.legacy.JOB,0,tmp_path)
    pins=dict(spec.command.readonly_file_pins)
    def read(_,pin):
        assert pins[pin['path']]==pin['sha256']
        return m.read(tmp_path/metadata[pin['path']]['local_name'],expected=pin['sha256'])
    approved=guard.validate_inference_approval(spec,read_json=read)
    assert approved['checkpoint_selection']['epoch']==10
    assert pins[trained['checkpoint']['path']]==trained['checkpoint']['sha256']
    assert pins[trained['original_latest']['path']]==trained['original_latest']['sha256']
    assert uploads['training-original-report.json']==raw
    assert read(spec,approved['training_parent_report'])==f.train
    assert approved['checkpoint']['path']!=trained['original_latest']['path']
