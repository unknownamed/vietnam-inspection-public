"""Real retained81da/17bd/66bc → reviewed wrapper main; inert SSH only."""
from copy import deepcopy
import base64
import hashlib
import importlib.util
import io
import json
from pathlib import Path
import sys
from types import SimpleNamespace

import pytest

from mnc_harness import dfine_deadline_continuation as continuation

PROJECT=Path(__file__).parents[1]


def retained_guardian_admission(core,guard,context,recovery,uploaded,report,monkeypatch):
    """Real approval through pinned compiled validators; Linux FD boundary is a fixture.

    Rebuild immutable historical approval/claim bytes from their frozen schema,
    then require the actual raw observed SHA. No invented old fields or pins.
    """
    c=continuation;available=dict(uploaded)
    old=c.module(PROJECT,c.CORE,c.CORE_SHA,'_deadline_original_claim_reconstruction')
    old_context=old.parent_evidence();old_guard=old.guard_module()
    cpu_path=PROJECT/'qa-output/dfine-generation-recovery/00000000-0000-4000-8000-f02b42329433.json'
    cpu_raw=cpu_path.read_bytes();cpu_report=json.loads(cpu_raw)
    assert c.digest(cpu_raw)=='df09b46169e93692add9d40b74eeb43df5a56a632a148d3abdcd3d15038db7d5'
    workflow,coordinator,generation,cpu=old.yield_modules()
    registration=cpu_report['generation_recovery_plan']['source_registration']
    cpu_receipt=generation.validate_cpu_report(cpu_report,guard=cpu,source_registration=registration,
        expected_helper_sha256=old.YIELD_HELPER_SHA,expected_contract_sha256=old.YIELD_CONTRACT_SHA,
        expected_parent_sha256=old.YIELD_PARENT_SHA)
    pressure_raw=(PROJECT/'qa-output/dfine-lab-training-v3/00000000-0000-4000-8000-76862a15ac4e.json').read_bytes()
    pressure=json.loads(pressure_raw)
    previous_recovery={'report_raw':cpu_raw,'original_raw':pressure_raw,'registration_raw':c.canonical(registration),
        'original_report':pressure,'durable_checkpoint':cpu_receipt['durable_checkpoint'],
        'successor_intent':{'cpu_receipt':{'path':old.ROOT+'/'+cpu_report['job_id']+'/generation-recovery-receipt.json',
            'sha256':cpu_report['post_exit_audit']['generation_recovery_receipt_sha256']}}}
    original=recovery['original_report'];original_spec=old.reconstruct_spec(original['spec'],old_guard)
    previous,_=old.resource_yield_predecessor(previous_recovery,c.ORIGINAL_JOB,old_context['fit_evidence'],old_guard)
    prior_sha=c.digest(c.canonical(previous));original_pins=dict(original['spec']['command']['readonly_file_pins'])
    assert prior_sha==original_pins[original_spec.cwd+'/prior-chunk-report.json']
    approval=old.approval(c.ORIGINAL_JOB,c.RUN,2,original_spec.gpu_uuid,original_spec.policy,old_context['fit_evidence'],
        old_context['plan'],c.digest(c.canonical(old_context['fit_report'])),prior=previous,prior_sha=prior_sha)
    approval_raw=c.canonical(approval)
    assert c.digest(approval_raw)==original['training_approval_sha256']
    available[original_spec.cwd+'/training-approval.json']=approval_raw
    original_receipt=original['post_exit_audit']['receipt']
    previous_claim=pressure['post_exit_audit']['receipt']['training_claim']
    claim={'schema_version':1,'scope':old_guard.TRAINING_SCOPE,'claim_key':old_guard.training_claim_key(approval),
        'training_run_id':c.RUN,'chunk_index':2,'job_id':c.ORIGINAL_JOB,
        'approval_sha256':original['training_approval_sha256'],'guardian':original_receipt['guardian'],
        'binding':approval['binding'],'lineage_binding':approval['lineage_binding'],
        'previous_claim':{k:previous_claim[k] for k in ('path','sha256')},'binding_migration':None,
        'prior_chunk_report':approval['prior_chunk_report'],'state':'reserved_pending_external_cleanup'}
    claim_raw=c.canonical(claim);claim_pin=original_receipt['training_claim']
    assert c.digest(claim_raw)==claim_pin['sha256']
    available[claim_pin['path']]=claim_raw
    for plan_path in (PROJECT/'runtime/dfine-development/lab-stage-v2/transfer-plan.json',
                      PROJECT/'runtime/dfine-development/transaction-v6/patch-plan.json'):
        plan=json.loads(plan_path.read_bytes())
        for row in plan['files']:
            local=Path(row['local_path'])
            if local.suffix=='.json':available[row.get('remote_path',plan.get('root','')+'/'+row['relative_path'])]=local.read_bytes()
    def records(value):
        if isinstance(value,dict):
            if {'path','sha256','raw_base64'}<=set(value):
                raw=base64.b64decode(value['raw_base64'],validate=True);assert c.digest(raw)==value['sha256']
                available[value['path']]=raw
            for item in value.values():records(item)
        elif isinstance(value,list):
            for item in value:records(item)
    records(context['fit_report']);records(recovery['report'])
    available[recovery['receipt_pin']['path']]=c.canonical(recovery['receipt'])
    fit_root=old.ROOT+'/'+context['fit_evidence']['fit_job_id']+'/fit-probe/'
    for name,basename in (('fit_receipt','fit-probe-receipt.json'),('checkpoint_receipt','probe-roundtrip.receipt.json'),
                          ('numeric_diagnostics','numeric-diagnostics.json')):
        retained=context['fit_report']['post_exit_audit'][name];raw=c.canonical(retained['value'])
        assert c.digest(raw)==retained['sha256'];available[fit_root+basename]=raw
    def read_json(spec,pin):
        guard._training_pin(spec,pin);raw=available[pin['path']]
        assert c.digest(raw)==pin['sha256'],pin['path'];return json.loads(raw)
    def runtime_bytes(path,uid,*,limit,expected_sha256):
        remote=str(path).replace('\\','/');remote=remote[remote.index(old.ROOT):];raw=available[remote]
        assert uid==1015 and len(raw)<=limit and c.digest(raw)==expected_sha256
        return raw
    monkeypatch.setattr(guard,'_runtime_bytes',runtime_bytes)
    rebuilt=core.reconstruct_spec(report['spec'],guard)
    approved=guard.validate_training_approval(rebuilt,read_json=read_json)
    assert approved==json.loads(uploaded[rebuilt.cwd+'/training-approval.json'])
    return approved,claim


def load_wrapper():
    path=PROJECT/continuation.WRAPPER
    spec=importlib.util.spec_from_file_location('_deadline_actual_main_fixture',path)
    value=importlib.util.module_from_spec(spec);sys.modules[spec.name]=value;spec.loader.exec_module(value)
    return value


@pytest.fixture
def prepared(tmp_path):
    wrapper=load_wrapper()
    profile_path=tmp_path/'runtime-profile.json'
    raw=continuation.canonical(continuation.profile_value(PROJECT));profile_path.write_bytes(raw)
    sha=continuation.digest(raw)
    core,reviewed,profile,recovery=wrapper.prepare(profile_path,sha)
    return SimpleNamespace(wrapper=wrapper,core=core,reviewed=reviewed,profile=profile,
        recovery=recovery,profile_path=profile_path,profile_sha=sha)


@pytest.mark.parametrize('stop',['setup','preflight_unknown','dispatch'])
def test_actual_main_preserves_all_three_cost_rows_and_stages_exact_normal_proof_before_dispatch(prepared,tmp_path,monkeypatch,stop):
    t=prepared;core=t.core;c=t.reviewed
    # No source/evidence/actualsuccess lookup pin is overridden here.
    context=core.parent_evidence();guard=core.guard_module()
    identity=core.training_identity(context['fit_evidence']);assert identity==c.IDENTITY
    historical=PROJECT/c.HISTORY;original=historical.read_bytes();assert c.digest(original)==c.HISTORY_SHA
    old_value=json.loads(original);old_qa=core.QA
    assert len(old_value['attempts'])==3 and old_value['active_job_id'] is None
    live=old_qa/'runs'/identity/'run.json';live_raw=live.read_bytes()
    qa=tmp_path/'qa';copied=qa/'runs'/identity/'run.json';copied.parent.mkdir(parents=True);copied.write_bytes(original)
    protected=[]
    for row in old_value['attempts']:
        path=old_qa/(row['job_id']+'.json');raw=path.read_bytes();(qa/path.name).write_bytes(raw);protected.append((path,raw))
    monkeypatch.setattr(core,'QA',qa)
    monkeypatch.setattr(t.wrapper,'prepare',lambda *a:(core,c,t.profile,t.recovery))
    uploaded={};closed=[];remote_calls=[];dispatch=[]
    class Sink(io.BytesIO):
        def __init__(self,name):super().__init__();self.name=name
        def __exit__(self,*args):
            assert self.name not in uploaded,'duplicate wx staging is a real protocol failure'
            uploaded[self.name]=self.getvalue();self.close()
    class Sftp:
        def mkdir(self,name,mode):assert name.startswith(core.ROOT+'/') and mode==0o700
        def file(self,name,mode):assert mode=='wx';return Sink(name)
        def chmod(self,name,mode):assert mode==0o600
        def close(self):closed.append('sftp')
    class Client:
        def open_sftp(self):return Sftp()
        def get_transport(self):
            def halted(**kw):
                dispatch.append(False);raise RuntimeError('explicit inert fixture ends before guardian dispatch')
            return SimpleNamespace(is_active=lambda:True,open_session=halted)
        def close(self):closed.append('ssh_fixture')
    def remote(client,source,*a,**kw):
        remote_calls.append(source)
        if source==core.cuda.SETUP:
            if stop=='setup':raise RuntimeError('explicit inert fixture setup failure')
            return {'own_uid':1015,'root':core.ROOT,'python_sha256':core.PYTHON_SHA,
                'python_version':[3,10,12],'isolated':True,'no_site':True}
        if source==core.cuda.PREFLIGHT:
            if stop=='preflight_unknown':return {'runtime_ready':None,'gpu_telemetry_complete':False}
            return context['fit_report']['preflight']
        if source==core.cuda.NO_LAUNCH_AUDIT:return {'explicit_no_launch_fixture':True}
        pytest.fail('No CPU replay, real transport, model, GPU or worker dispatch is allowed')
    monkeypatch.setattr(core.cuda,'connect',lambda:Client())
    monkeypatch.setattr(core.cuda,'remote_json',remote)
    monkeypatch.setattr(core.cuda,'evaluate_no_launch',lambda *a,**kw:{'cleanup_verified':True})
    assert t.wrapper.main(['--execute','--continue-until-complete','--runtime-profile',str(t.profile_path),
        '--runtime-profile-sha256',t.profile_sha])==2
    assert live.read_bytes()==live_raw and historical.read_bytes()==original
    for path,raw in protected:assert path.read_bytes()==raw
    current=json.loads(copied.read_bytes());assert current['attempts'][:3]==old_value['attempts']
    assert current['recoveries']==old_value['recoveries']
    assert current['resource_yield_recoveries']==old_value['resource_yield_recoveries']
    assert current['resource_yield_workflows']==old_value['resource_yield_workflows']
    link=current['normal_deadline_recoveries'][0];job=link['successor_job_id']
    report=json.loads((qa/(job+'.json')).read_bytes())
    assert report['chunk_index']==3 and report['training_run_id']==c.RUN
    assert report['initial_resume']==t.recovery['durable_checkpoint']
    assert report['initial_resume']['updates']==378 and report['initial_resume']['cursor']=={'epoch':6,'index':0}
    assert report['execution_attempted'] is False and report['ssh_connection_closed'] is True
    assert report['state']=='training_chunk_not_launched' and report['cleanup_verified'] is True
    assert report['audit_reader_profile']==c.report_profile(t.profile,t.profile_path,t.profile_sha)
    assert link['protected_cpu_elapsed_wall_seconds']==t.recovery['report']['elapsed_wall_seconds']>0
    assert link['resource_pressure_cause'] is False
    for source in (Path(t.wrapper.__file__),PROJECT/c.SELF,PROJECT/c.GUARD,t.profile_path,PROJECT/c.META_REPORT):
        assert report['source_pins'][str(source)]==c.digest(source.read_bytes())
        assert Path(report['local_source_snapshot_files'][str(source)]).read_bytes()==source.read_bytes()
    if stop=='setup':assert not uploaded and not dispatch
    elif stop=='preflight_unknown':
        assert not dispatch and len(uploaded)==1
        assert next(iter(uploaded)).endswith('/lab_training_guard_v5.py')
        assert report.get('spec') is None and report['execution_attempted'] is False
    else:
        assert dispatch==[False]
        spec=report['spec'];cwd=spec['cwd'];pins=dict(spec['command']['readonly_file_pins'])
        assert json.loads(uploaded[cwd+'/spec.json'])==spec
        assert c.digest(uploaded[spec['guardian_path']])==spec['guardian_sha256']==core.GUARD_SHA
        assert spec['guardian_path']==cwd+'/lab_training_guard_v5.py'
        assert report['audit_reader_profile']['guardian_physical_source']==c.GUARD
        for path,sha in pins.items():
            if path.startswith(cwd+'/'):assert c.digest(uploaded[path])==sha,path
        prior=json.loads(uploaded[cwd+'/prior-chunk-report.json']);approval=json.loads(uploaded[cwd+'/training-approval.json'])
        assert prior['purpose']==c.PURPOSE and prior['original_job_id']==c.ORIGINAL_JOB
        assert approval['training_mode']==guard.NORMAL_DEADLINE_MODE
        assert approval['normal_deadline_origin_job_id']==c.ORIGINAL_JOB and approval['resource_yield_origin_job_id'] is None
        assert approval['binding_migration'] is None
        assert approval['resume_checkpoint']['sha256']==t.recovery['durable_checkpoint']['sha256']
        for key in ('original_claim','original_approval'):
            assert pins[prior[key]['path']]==prior[key]['sha256']
        assert uploaded[cwd+'/deadline-cpu-parent-report.json']==t.recovery['report_raw']
        assert uploaded[cwd+'/deadline-original-report.json']==t.recovery['original_raw']
        assert uploaded[cwd+'/runtime-metadata-proof.json']==(PROJECT/c.META_REPORT).read_bytes()
        for row in t.recovery['receipt']['related_metadata_before']:assert pins[row['path']]==row['sha256']
        approved,claim=retained_guardian_admission(core,guard,context,t.recovery,uploaded,report,monkeypatch)
        assert approved['normal_deadline_origin_job_id']==claim['job_id']==c.ORIGINAL_JOB
    assert len(remote_calls)<=3 and 'ssh_fixture' in closed


def test_default_inert_does_not_even_prepare_profile(monkeypatch,capsys):
    wrapper=load_wrapper();monkeypatch.setattr(wrapper,'prepare',lambda *a:pytest.fail('default must be inert'))
    assert wrapper.main([])==0
    assert json.loads(capsys.readouterr().out)['execution_attempted'] is False


@pytest.mark.parametrize('key',['active_job_id','active_protected_job_id'])
def test_existing_owned_resource_is_never_adopted(prepared,tmp_path,monkeypatch,key):
    t=prepared;core=t.core;c=t.reviewed
    value=json.loads((PROJECT/c.HISTORY).read_bytes());value[key]='00000000-0000-4000-8000-11e594f48195'
    qa=tmp_path/'owned';path=qa/'runs'/c.IDENTITY/'run.json';path.parent.mkdir(parents=True);path.write_bytes(c.canonical(value))
    monkeypatch.setattr(core,'QA',qa)
    with pytest.raises(ValueError,match='existing_resource_requires_owner_handoff'):
        with core.RunLedger(c.IDENTITY):pytest.fail('must reject before dispatch')
    assert json.loads(path.read_bytes())==value


def test_pressure_recovery_parent_is_explicitly_bound_to_new_physical_guard(prepared):
    core=prepared.core;workflow,coordinator,contract,cpu=core.yield_modules()
    _,parent,_=coordinator._sources()
    assert parent.TRAIN_GUARD==PROJECT/continuation.GUARD
    assert parent.digest(parent.TRAIN_GUARD.read_bytes())==core.GUARD_SHA
    assert parent.TRAIN_PARENT==PROJECT/continuation.CORE


def test_historical_audit_and_report_overwrites_stay_forbidden(prepared):
    t=prepared;core=t.core
    with pytest.raises(ValueError,match='historical_audit_forbidden'):
        core.run_chunk(None,None,None,seconds=1800,audit_job=continuation.ORIGINAL_JOB)
    original=PROJECT/continuation.ORIGINAL;raw=original.read_bytes()
    with pytest.raises(ValueError,match='historical_report_write_forbidden'):
        core.cuda.save_report(original,json.loads(raw))
    assert original.read_bytes()==raw
