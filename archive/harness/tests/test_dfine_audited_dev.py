"""New source-profile admission, explicit future TRAIN fixtures; no SSH/ML."""
import ast
from copy import deepcopy
from dataclasses import asdict
import importlib.util
import io
import json
from pathlib import Path
import sys
from contextlib import contextmanager
from dataclasses import dataclass
from types import SimpleNamespace

import pytest

from mnc_harness import dfine_deadline_continuation as continuation
from mnc_harness import lab_dfine_inference_guard_v6 as guard
import test_dfine_named_epoch_dev as named

PROJECT=Path(__file__).parents[1]


def parent():
    path=PROJECT/'tools/run-lab-dfine-dev-v5.py'
    spec=importlib.util.spec_from_file_location('_audited_dev_fixture_parent',path);m=importlib.util.module_from_spec(spec)
    sys.modules[spec.name]=m;spec.loader.exec_module(m);return m


def fixture(monkeypatch,epoch=10):
    monkeypatch.setattr(named,'guard',guard)
    actual={key:getattr(guard,key) for key in ('INFERENCE_TRAIN_CLIENT_SHA256','TRAINING_GUARD_SHA256')}
    f=named.named_fixture(monkeypatch,10 if epoch is None else epoch)
    for key,value in actual.items():monkeypatch.setattr(guard,key,value)
    report=f.train;profile=continuation.profile_value(PROJECT);profile_path=PROJECT/'configs/dfine-training-runtime-v6.json'
    report['audit_reader_profile']=continuation.report_profile(profile,profile_path,guard.TRAINING_RUNTIME_PROFILE_SHA256)
    report.setdefault('source_pins',{}).update({str(PROJECT/row['path']):row['sha256'] for row in
        [profile[key] for key in ('core','wrapper','continuation','guardian')]})
    report['source_pins'][str(profile_path)]=guard.TRAINING_RUNTIME_PROFILE_SHA256
    report['spec']['guardian_sha256']=guard.TRAINING_GUARD_SHA256
    report['post_exit_audit']['receipt']['guardian_sha256']=guard.TRAINING_GUARD_SHA256
    f.post['guardian_sha256']=guard.TRAINING_GUARD_SHA256
    post=report['post_exit_audit'];post_pin=f.put(report['spec']['cwd']+'/guardian-runtime-postexit.json',f.post)
    post['receipt']['training_runtime_postexit']=post_pin;post['guardian_runtime_postexit_sha256']=post_pin['sha256']
    f.approval['training_runtime_profile']=f.put(f.approval['job_id'] and named.prior.legacy.ROOT+'/'+named.prior.legacy.JOB+'/training-runtime-profile.json',
        json.loads(profile_path.read_bytes()),guard.TRAINING_RUNTIME_PROFILE_SHA256)
    if epoch is None:
        f.approval['checkpoint'].clear()
        f.approval['checkpoint'].update({key:report['durable_checkpoint'][key] for key in ('path','sha256','receipt','commit','pointer')})
        f.approval['checkpoint_selection'].update(kind='registered_latest',epoch=None)
    original=f.approval['checkpoint_selection']['original_training_report'];raw=guard.canonical(report).encode()+b'\n';sha=guard.hashlib.sha256(raw).hexdigest()
    original['sha256']=sha;f.pins[original['path']]=sha;f.docs[original['path']]=report
    f.approval['checkpoint_selection']['source_report_sha256']=sha;f.ledger['attempts'][0]['report_sha256']=sha
    f.approval['training_parent_report']=f.put(f.approval['training_parent_report']['path'],report)
    f.report_raw=raw;f.report_sha=sha
    return f


@pytest.mark.parametrize('epoch',[None,10,20,40])
def test_new_guard_accepts_only_complete_future_audited_latest_or_named_protocol(monkeypatch,epoch):
    f=fixture(monkeypatch,epoch);before=deepcopy(f.train)
    assert guard.validate_inference_approval(f.build(),read_json=f.read)==f.approval
    assert f.train==before
    if epoch is not None:assert guard.named_epoch_checkpoint(f.train,epoch)['updates']==epoch*63


@pytest.mark.parametrize('change',['old_guard','old_profile','wrapper_pin','continuation_pin','physical_source','config_pin',
    'runtime_false','runtime_gap','cleanup_false','active_gpu','active_cpu','pressure','numeric_failure','latest_substitution',
    'profile_bool','original_raw','wrong_core'])
def test_audited_admission_rejects_wrong_sources_unknown_cleanup_or_named_relabel(monkeypatch,change):
    f=fixture(monkeypatch);report=f.train;audit=report['post_exit_audit'];profile=report['audit_reader_profile']
    if change=='old_guard':report['spec']['guardian_sha256']='ca1b7c9a2cbb077a5948c2f0f9348ca0b9f41ee3bf519e3564e3a79c71b6885a'
    elif change=='old_profile':profile['profile_version']=1
    elif change=='wrapper_pin':report['source_pins'][str(PROJECT/continuation.WRAPPER)]='0'*64
    elif change=='continuation_pin':report['source_pins'][str(PROJECT/continuation.SELF)]='0'*64
    elif change=='physical_source':report['source_pins'][str(PROJECT/continuation.GUARD)]='0'*64
    elif change=='config_pin':report['source_pins'][profile['profile']['path']]='0'*64
    elif change=='runtime_false':audit['receipt']['training_runtime_postexit_verified']=False
    elif change=='runtime_gap':f.post['observed_max_monitor_gap_seconds']=.51
    elif change=='cleanup_false':report['cleanup_verified']=False
    elif change=='active_gpu':f.ledger['active_job_id']='another'
    elif change=='active_cpu':f.ledger['active_protected_job_id']='another'
    elif change=='pressure':audit['receipt']['state']='resource_pressure_stop_ours_first'
    elif change=='numeric_failure':audit['failure_details']={'phase':'training_failed'}
    elif change=='latest_substitution':report['durable_checkpoint']=guard.named_epoch_checkpoint(report,10)
    elif change=='profile_bool':profile['normal_deadline_is_resource_pressure']=0
    elif change=='original_raw':f.docs[f.approval['checkpoint_selection']['original_training_report']['path']]={}
    elif change=='wrong_core':report['source_pins']={k:v for k,v in report['source_pins'].items() if not k.endswith('run-lab-dfine-train-v5.py')}
    with pytest.raises((ValueError,KeyError,TypeError)):guard.validate_inference_approval(f.build(),read_json=f.read)


@pytest.mark.parametrize('epoch',[None,10,20,40])
def test_actual_make_batch_uploads_profile_original_ledger_and_all_publication_pins(monkeypatch,tmp_path,epoch):
    import test_lab_dfine_transaction_dev_integration_peer as previous
    old,unused,actual=previous.make_context(monkeypatch)
    dev_pins={key:getattr(guard,key) for key in ('INFERENCE_DEV_VERIFIER_SHA256','INFERENCE_DEV_UPLOADER_SHA256','INFERENCE_PYTHON_SHA256')}
    f=fixture(monkeypatch,epoch);m=parent();registration=deepcopy(actual['trained']['registration'])
    for key,value in dev_pins.items():monkeypatch.setattr(guard,key,value)
    report=f.train;report['spec']['command'].update(runtime_registration=registration,python_sha256=m.PYTHON_SHA)
    f.post['registration']=registration;audit=report['post_exit_audit'];audit['receipt']['runtime_registration']=registration
    post=f.put(report['spec']['cwd']+'/guardian-runtime-postexit.json',f.post)
    audit['receipt']['training_runtime_postexit']=post;audit['guardian_runtime_postexit_sha256']=post['sha256']
    raw=m.canonical(report)+b'\n';sha=m.digest(raw);f.ledger['attempts'][0]['report_sha256']=sha
    selection={key:value for key,value in f.approval['checkpoint_selection'].items() if key not in ('training_ledger','original_training_report')}
    selection['source_report_sha256']=sha
    selected=report['durable_checkpoint'] if epoch is None else guard.named_epoch_checkpoint(report,epoch)
    trained={'report':report,'checkpoint':selected,'original_latest':report['durable_checkpoint'],
        'original_raw':raw,'training_ledger_raw':m.canonical(f.ledger),'selection':selection,
        'binding':report['expected_binding'],'registration':registration,'gpu_uuid':named.prior.legacy.GPU,
        'context':actual['trained']['context']}
    context={'trained':trained,'guard':guard,'dev':actual['dev']}
    monkeypatch.setattr(m,'GUARD_SHA',m.file_digest(guard.__file__))
    spec,metadata,uploads=m.make_batch(context,named.prior.legacy.RUN,named.prior.legacy.JOB,0,tmp_path)
    pins=dict(spec.command.readonly_file_pins)
    def read(_,pin):
        assert pins[pin['path']]==pin['sha256']
        return m.read(tmp_path/metadata[pin['path']]['local_name'],expected=pin['sha256'])
    approval=guard.validate_inference_approval(spec,read_json=read)
    assert approval['checkpoint_selection']['epoch']==epoch
    assert uploads['training-original-report.json']==raw
    assert uploads['training-run-ledger.json']==trained['training_ledger_raw']
    assert uploads['training-runtime-profile.json']==(PROJECT/'configs/dfine-training-runtime-v6.json').read_bytes()
    for value in (selected,trained['original_latest']):assert pins[value['path']]==value['sha256']
    for row in audit['checkpoint_related_metadata']:assert pins[row['path']]==row['sha256']
    assert m.selected_model_id(context).endswith('latest' if epoch is None else 'epoch%d'%epoch)


def test_all_resource_ownership_postexit_and_scoring_definitions_remain_identical():
    def defs(path):return {n.name:ast.dump(n,include_attributes=False) for n in ast.parse(Path(path).read_text(encoding='utf8')).body if isinstance(n,(ast.FunctionDef,ast.ClassDef))}
    old=defs(PROJECT/'mnc_harness/lab_dfine_inference_guard_v5.py');new=defs(guard.__file__)
    assert {key for key,value in old.items() if new[key]!=value}=={'JobSpec','verify_linux_runtime','InferenceAuditMonitor',
        '_inference_latest_checkpoint','_inference_checkpoint','validate_inference_approval'}
    base=defs(PROJECT/'mnc_harness/lab_training_guard_v6.py')
    for key in ('_runtime_phase','_runtime_fingerprint','_runtime_manifest_metadata','verify_linux_runtime'):assert new[key]==base[key]
    old_parent=defs(PROJECT/'tools/run-lab-dfine-dev-v4.py');new_parent=defs(PROJECT/'tools/run-lab-dfine-dev-v5.py')
    for key in ('scoring_projection','ConcreteDfineExecutionVerifier','dependency_preflight','training_idle_lease',
        'run_batch','EvaluationLedger','result_summary','download_checkpoint','checkpoint_publication_documents'):
        assert old_parent[key]==new_parent[key].replace('lab_dfine_inference_guard_v6.py','lab_dfine_inference_guard_v5.py'),key
    assert parent().BRIDGE_SHA=='c1b60547184fffd560e5adba2d0c5466f832b0bcf99aa442b982a6425a8180f2'


def test_default_is_inert_even_while_train_active(monkeypatch,capsys):
    m=parent();monkeypatch.setattr(m,'parent_evidence',lambda *a:pytest.fail('default cannot read or adopt activeTRAIN'))
    assert m.main([])==0 and json.loads(capsys.readouterr().out)['metrics'] is None


@pytest.mark.parametrize('control_delay,resource_delay,error',[(.51,0,'control_reader_stale'),(0,.51,'resource_reader_stale'),(.3,.3,'monitor_call_stale')])
def test_cooperative_monitor_never_hides_slow_native_readers(monkeypatch,control_delay,resource_delay,error):
    @dataclass
    class Control:members:tuple=(42,)
    now=[100.];spec=SimpleNamespace(policy=SimpleNamespace(poll_seconds=.1,lease_ttl_seconds=15),unit='fixture',gpu_uuid=None)
    def controls(_):now[0]+=control_delay;return Control()
    def resources():now[0]+=resource_delay;return object()
    monkeypatch.setattr(guard,'_control_reasons',lambda *a,**k:[])
    monkeypatch.setattr(guard,'pressure_reasons',lambda *a,**k:[])
    monitor=guard.InferenceAuditMonitor(spec,baseline=object(),control_reader=controls,snapshot_reader=resources,
        deadline=280,clock=lambda:now[0],guardian_pid=42,lease_reader=lambda:b'lease\n')
    with pytest.raises(ValueError,match=error):monitor()


def test_monitor_phase_never_resets_stale_clock(monkeypatch):
    @dataclass
    class Control:members:tuple=(42,)
    now=[100.];spec=SimpleNamespace(policy=SimpleNamespace(poll_seconds=.1,lease_ttl_seconds=15),unit='fixture',gpu_uuid=None)
    monkeypatch.setattr(guard,'_control_reasons',lambda *a,**k:[]);monkeypatch.setattr(guard,'pressure_reasons',lambda *a,**k:[])
    m=guard.InferenceAuditMonitor(spec,baseline=object(),control_reader=lambda _:Control(),snapshot_reader=lambda:object(),
        deadline=280,clock=lambda:now[0],guardian_pid=42,lease_reader=lambda:b'lease\n')
    m();assert m.evidence()['kernel_control_last']=={'members':(42,)}
    now[0]+=.51;m.set_phase('manifest_entries')
    with pytest.raises(ValueError,match='monitor_stale'):m()
    assert m.last_check==100.


def test_same_training_os_lock_is_held_through_dev_and_blocks_other_controller(tmp_path,monkeypatch):
    c=continuation;profile=PROJECT/'configs/dfine-training-runtime-v6.json'
    wrapper=c.module(PROJECT,c.WRAPPER,c.digest((PROJECT/c.WRAPPER).read_bytes()),'_dev_private_lock_wrapper')
    train,reviewed,registered,recovery=wrapper.prepare(profile,c.digest(profile.read_bytes()))
    value=json.loads((PROJECT/c.HISTORY).read_bytes());job='00000000-0000-4000-8000-11e594f48195'
    value['normal_deadline_recoveries']=[c.recovery_link(recovery,job,c.digest(profile.read_bytes()),train.GUARD_SHA)]
    value['attempts'].append({'job_id':job,'chunk_index':3,'state':'training_chunk_paused_and_cleanup_verified'})
    value.update(state='paused',active_job_id=None,active_protected_job_id=None,reserved_chunk_index=3)
    qa=tmp_path/'qa';path=qa/'runs'/c.IDENTITY/'run.json';path.parent.mkdir(parents=True);raw=c.canonical(value);path.write_bytes(raw)
    monkeypatch.setattr(train,'QA',qa)
    context={'train':train,'trained':{'context':{'fit_evidence':{'legacy_training_identity':c.IDENTITY}},
        'training_ledger':value,'training_ledger_raw':raw,'training_ledger_path':path}}
    # Identity arithmetic is independently checked by the real parent evidence
    # tests; this local lock fixture injects only that already-fixed identity.
    monkeypatch.setattr(train,'training_identity',lambda _:c.IDENTITY)
    m=parent()
    with m.training_idle_lease(context):
        with pytest.raises(ValueError,match='controller_already_active'):
            with train.RunLedger(c.IDENTITY):pytest.fail('duplicate controller must not acquire our lock')
        assert path.read_bytes()==raw
    assert path.read_bytes()==raw
    with train.RunLedger(c.IDENTITY):pass


def test_complete_evaluation_math_and_all_seven_batches_are_unchanged():
    def node(path,name):return next(n for n in ast.parse(path.read_text(encoding='utf8')).body if isinstance(n,ast.FunctionDef) and n.name==name)
    old=node(PROJECT/'tools/run-lab-dfine-dev-v4.py','evaluate_complete')
    new=node(PROJECT/'tools/run-lab-dfine-dev-v5.py','evaluate_complete')
    added=[n for n in new.body if isinstance(n,ast.Assign) and any(isinstance(t,ast.Subscript)
        and isinstance(t.slice,ast.Constant) and t.slice.value=='training_runtime_profile' for t in n.targets)]
    assert len(added)==1;new.body.remove(added[0]);assert ast.dump(old)==ast.dump(new)
    m=parent();assert m.incomplete('fixture',6)['metrics'] is None
    assert m.incomplete('fixture',6)['common_clean_counts']=={'samples':157,'positive':35,'negative':122,'ground_truth_instances':59}


@pytest.mark.parametrize('stop',['setup','dispatch'])
def test_real_main_never_scores_partial_batch_and_holds_own_mode_lock_through_cleanup(tmp_path,monkeypatch,stop):
    import test_lab_dfine_transaction_dev_integration_peer as previous
    _,_,actual=previous.make_context(monkeypatch)
    actual_pins={k:getattr(guard,k) for k in ('INFERENCE_DEV_VERIFIER_SHA256','INFERENCE_DEV_UPLOADER_SHA256','INFERENCE_PYTHON_SHA256')}
    f=fixture(monkeypatch,10);m=parent()
    for key,value in actual_pins.items():monkeypatch.setattr(guard,key,value)
    real_train=continuation.module(PROJECT,continuation.CORE,continuation.CORE_SHA,'_audited_dev_real_main_retained_context')
    runtime_context=real_train.parent_evidence()
    registration=deepcopy(runtime_context['fit_evidence']['registration']);f.train['spec']['command'].update(runtime_registration=registration,python_sha256=m.PYTHON_SHA)
    f.post['registration']=registration;a=f.train['post_exit_audit'];a['receipt']['runtime_registration']=registration
    post=f.put(f.train['spec']['cwd']+'/guardian-runtime-postexit.json',f.post)
    a['receipt']['training_runtime_postexit']=post;a['guardian_runtime_postexit_sha256']=post['sha256']
    raw=m.canonical(f.train)+b'\n';sha=m.digest(raw);f.ledger['attempts'][0]['report_sha256']=sha
    selection={k:v for k,v in f.approval['checkpoint_selection'].items() if k not in ('training_ledger','original_training_report')}
    selection['source_report_sha256']=sha
    trained={'report':f.train,'checkpoint':guard.named_epoch_checkpoint(f.train,10),'original_latest':f.train['durable_checkpoint'],
        'original_raw':raw,'training_ledger_raw':m.canonical(f.ledger),'selection':selection,'original':{'path':'explicit-fixture-report.json','sha256':sha},
        'binding':f.train['expected_binding'],'registration':registration,
        'gpu_uuid':runtime_context['fit_report']['spec']['gpu_uuid'],'context':runtime_context}
    cuda=m.cuda_module();context={'trained':trained,'guard':guard,'dev':actual['dev'],'cuda':cuda}
    # Keep this Windows fixture below the legacy MAX_PATH boundary, as the
    # actual project QA path is; pytest's long descriptive leaf adds60chars.
    monkeypatch.setattr(m,'GUARD_SHA',m.file_digest(guard.__file__))
    monkeypatch.setattr(m,'QA',tmp_path.parent/('dev-'+__import__('uuid').uuid4().hex[:8]))
    monkeypatch.setattr(m,'parent_evidence',lambda epoch:context)
    # Native remote checkpoint download is an explicit inert I/O seam. The
    # production whole-byte path is AST-preserved and tested separately.
    monkeypatch.setattr(m,'checkpoint_model_path',lambda *a:tmp_path/'never_deserialized.pth')
    monkeypatch.setattr(m,'download_checkpoint',lambda *a:None)
    monkeypatch.setattr(m,'evaluate_complete',lambda *a:pytest.fail('one failed batch cannot be scored'))
    original_run_batch=m.run_batch
    unbounded_errors=[]
    def run_batch(*args,**kwargs):
        try:return original_run_batch(*args,**kwargs)
        except Exception as error:
            unbounded_errors.append(__import__('traceback').format_exc())
            pytest.fail('fixture failed before bounded batch report: '+repr(error))
    monkeypatch.setattr(m,'run_batch',run_batch)
    held=[];closed=[];uploaded={};dispatch=[]
    @contextmanager
    def lease(_):
        held.append(True)
        try:yield
        finally:held.pop()
    monkeypatch.setattr(m,'training_idle_lease',lease)
    class Sink(io.BytesIO):
        def __init__(self,name):super().__init__();self.name=name
        def __exit__(self,*args):uploaded[self.name]=self.getvalue();self.close()
    class Sftp:
        def mkdir(self,path,mode):assert held and mode==0o700
        def file(self,path,mode):assert mode=='wx';return Sink(path)
        def chmod(self,path,mode):assert mode==0o600
        def close(self):closed.append('sftp')
    class Client:
        def open_sftp(self):assert held;return Sftp()
        def get_transport(self):
            def halt(**kw):
                dispatch.append(True);raise RuntimeError('explicit inert fixture stops before remote guardian dispatch')
            return SimpleNamespace(is_active=lambda:True,open_session=halt)
        def close(self):assert held;closed.append('ssh_fixture')
    def remote(client,source,*a,**kw):
        assert held
        if source==cuda.SETUP:
            if stop=='setup':raise RuntimeError('explicit inert setup failure')
            return {'own_uid':1015,'root':m.ROOT,'python_sha256':m.PYTHON_SHA,'python_version':[3,10,12],'isolated':True,'no_site':True}
        if source==cuda.PREFLIGHT:return runtime_context['fit_report']['preflight']
        if source==cuda.NO_LAUNCH_AUDIT:return {'explicit_no_launch_fixture':True}
        if source==cuda.POST_AUDIT:return {'unit_inactive':True,'explicit_no_launch_fixture':True}
        pytest.fail('no real SSH, lease, ML, GPU or output scoring allowed')
    monkeypatch.setattr(cuda,'connect',lambda:Client());monkeypatch.setattr(cuda,'remote_json',remote)
    monkeypatch.setattr(cuda,'evaluate_no_launch',lambda *a,**kw:{'cleanup_verified':True})
    monkeypatch.setattr(cuda,'evaluate_cleanup',lambda *a,**kw:{'cleanup_verified':True})
    assert m.main(['--execute','--epoch','10'])==2
    assert not unbounded_errors
    result_paths=list(m.QA.rglob('evaluation-result.json'));assert len(result_paths)==1
    result=m.read(result_paths[0]);assert result['metrics'] is None and result['complete'] is False
    assert result['release_qualified'] is False and result['factory_qualified'] is False and not held
    reports=list(m.QA.rglob('batch-report.json'));assert len(reports)==1
    report=m.read(reports[0]);assert report['execution_attempted'] is (stop=='dispatch') and report['ssh_connection_closed'] is True
    if stop=='setup':assert not uploaded and not dispatch
    else:
        assert dispatch==[True]
        spec=report['spec'];cwd=spec['cwd'];pins=dict(spec['command']['readonly_file_pins'])
        for path,pin in pins.items():
            if path.startswith(cwd+'/'):assert m.digest(uploaded[path])==pin
        assert m.digest(uploaded[spec['guardian_path']])==m.GUARD_SHA
        assert uploaded[cwd+'/training-runtime-profile.json']==(PROJECT/'configs/dfine-training-runtime-v6.json').read_bytes()
    assert closed[-1]=='ssh_fixture'
