"""Explicit fake native/model stages only; all temporary metadata is isolated."""
import ast,hashlib,importlib.util,json,sys
from contextlib import contextmanager
from copy import deepcopy
from pathlib import Path
from types import SimpleNamespace
from uuid import uuid4
import pytest
from mnc_harness import dfine_windows_training_contract_v9 as c
from mnc_harness import dfine_windows_checkpoint_migration_v5 as mc,dfine_windows_training_io as io,dfine_backend_owner as owner
from mnc_harness import dfine_windows_local_pilot as pilot
import test_dfine_windows_training_v8 as old
import test_dfine_windows_training_v4 as typed

PROJECT=Path(__file__).resolve().parents[1]

def module(relative,name):
    spec=importlib.util.spec_from_file_location(name,PROJECT/relative);value=importlib.util.module_from_spec(spec)
    sys.modules[name]=value;spec.loader.exec_module(value);return value

def progress(update):
    if update==2520:return {'updates':2520,'committed_exposures':39920,'cursor':{'epoch':40,'index':0}}
    epoch,index=divmod(update,63);return {'updates':update,'committed_exposures':epoch*998+index*16,'cursor':{'epoch':epoch,'index':index*16}}

def shift(value,before,after,initial,durable):
    if type(value) is dict:
        if value==progress(before)['cursor']:return deepcopy(initial['cursor'])
        if value==progress(after)['cursor']:return deepcopy(durable['cursor'])
        return {key:(initial['updates'] if key=='updates' and item==before else durable['updates'] if key=='updates' and item==after else
            initial['committed_exposures'] if key=='committed_exposures' and item==progress(before)['committed_exposures'] else
            durable['committed_exposures'] if key=='committed_exposures' and item==progress(after)['committed_exposures'] else
            shift(item,before,after,initial,durable)) for key,item in value.items()}
    if type(value) is list:return [shift(item,before,after,initial,durable) for item in value]
    return value

@pytest.fixture
def sample(tmp_path,monkeypatch):
    previous=old.normal.__wrapped__(tmp_path,monkeypatch)
    parent=module('tools/run-dfine-windows-training-v9.py','_explicit_v9_parent')
    parent.PROJECT=tmp_path;parent.ROOT=tmp_path/c.STAGE_ROOT;parent.QA=tmp_path/'qa';parent.ROOT.mkdir(parents=True);parent.QA.mkdir()
    monkeypatch.setattr(c,'PROJECT',tmp_path);monkeypatch.setattr(c._base,'PROJECT',tmp_path)
    monkeypatch.setitem(c._validators,'PROJECT',tmp_path)
    def load(path,pin,name):
        if Path(path).name=='dfine_windows_parent_guard.py':return typed.GUARD
        if Path(path).name=='dfine_windows_checkpoint_migration_v5.py':return mc
        raise AssertionError('explicit fake dependency only')
    monkeypatch.setattr(c._base,'load',load);monkeypatch.setitem(c._validators,'load',load)
    monkeypatch.setitem(c._validators,'pilot_modules',lambda _:(pilot,owner))
    fixed={**c.FIXED_CONTROL_SOURCES,'io':c.IO_SHA,'runtime':c.RUNTIME_SOURCE_SHA,'diagnostics':c.DIAGNOSTICS_SHA,
        'resource_observation':c.RESOURCE_OBSERVATION_SHA,'local_pilot':c.LOCAL_PILOT_SHA,'backend_owner':c.BACKEND_OWNER_SHA}
    registration={'schema_version':1,'purpose':c.PURPOSE,'sources':{role:{'path':path,'sha256':fixed.get(role,'a'*64)} for role,path in c.SOURCES.items()},
        'migration_parent':{'path':c.MIGRATION_PARENT,'sha256':'b'*64},'migration_report':{'path':'qa-output/explicit-native800.json','sha256':'c'*64},
        'native_migration_worker_sha256':'d'*64,'origin_report':deepcopy(c.ORIGIN),'origin_payload_sha256':c.ORIGIN_PAYLOAD,'normal_policy':deepcopy(c.NORMAL_POLICY)}
    initial={**deepcopy(previous.initial),**progress(800),'sha256':'e'*64};global_initial={**deepcopy(initial),'sha256':c.ORIGIN_PAYLOAD}
    report=shift(deepcopy(previous.report),675,725,initial,progress(850))
    report.update(initial_resume=initial,global_initial_checkpoint=global_initial,initial_qualified_report={'path':str(tmp_path/c.ORIGIN['path']),'sha256':c.ORIGIN['sha256']},
        same_run_LAB800_migration=deepcopy(registration['migration_report']),original_history_preserved=True,migration_did_not_advance_global_tip=True,
        source_registration_sha256=c.fingerprint(registration))
    reservation=report['backend_owner_reservation']['value'];reservation['active'].update(parent_source_sha256=registration['sources']['parent']['sha256'],
        registration_sha256=c.fingerprint(registration));reservation['latest'].update(source_report=report['initial_qualified_report'],payload_sha256=c.ORIGIN_PAYLOAD,**progress(800))
    report['backend_owner_reservation']['sha256']=c.fingerprint(reservation)
    report['gpu_stage']['result.json']['value']['normal_measurement']['measurement_source_sha256']=c.LOCAL_PILOT_SHA
    report['audit_stage']['result.json']['value']['publication_source_sha256']=c.IO_SHA
    def resign():
        report['source_registration_sha256']=c.fingerprint(registration)
        for stage in (report['gpu_stage'],report['audit_stage']):typed.decorate(stage,registration,parent.ROOT)
    resign()
    return SimpleNamespace(parent=parent,registration=registration,report=report,initial=initial,global_initial=global_initial,resign=resign)

def test_default_closed_before_outputs_or_native(monkeypatch):
    parent=module('tools/run-dfine-windows-training-v9.py','_v9_closed')
    monkeypatch.setattr(parent,'REGISTRATION_SHA',None)
    monkeypatch.setattr(c,'load',lambda *a,**kw:pytest.fail('no dependency or native admission before registration'))
    with pytest.raises(ValueError,match='registration_pending'):parent.prepare()
    assert parent.main([])==0

def test_actual_worker_derivation_preserves_run_math_and_fixed_FD_helper():
    worker=module('mnc_harness/adapters/dfine_windows_training_worker_v9.py','_v9_derived_worker')
    namespace=worker.build_worker();assert namespace['__file__']==str((PROJECT/'mnc_harness/adapters/dfine_windows_training_worker_v9.py').resolve())
    raw=worker.BASE.read_bytes();assert hashlib.sha256(raw).hexdigest()==worker.BASE_SHA
    names=namespace['run'].__closure__[0].cell_contents.__code__.co_names
    assert 'MIGRATION' in names
    constants=namespace['run'].__closure__[0].cell_contents.__code__.co_consts
    assert 'mnc_harness/dfine_windows_training_contract_v9.py' in constants and 'native_migration_worker_sha256' in constants
    assert namespace['verified_assets_code'].__code__.co_code==module('mnc_harness/adapters/dfine_windows_training_worker_v8.py','_v9_frozen_worker_compare').verified_assets_code.__code__.co_code

def test_actual_classifier_accepts_native800_while_global_tip_keeps_LAB_bytes(sample):
    f=sample;proof=c.classify(f.report,registration_value=f.registration,initial_resume=f.initial,io=io)
    assert proof['state']=='windows_training_chunk_paused' and proof['durable_checkpoint']['updates']==850
    assert f.initial['sha256']!=f.report['backend_owner_reservation']['value']['latest']['payload_sha256']

@pytest.mark.parametrize('change',['migration','origin_sha','origin_path','source','native_cleanup','heartbeat','publication','rng','allocator','no_advance'])
def test_each_history_and_native_boundary_stays_closed(sample,change):
    f=sample;r=f.report
    if change=='migration':r['same_run_LAB800_migration']['sha256']='9'*64
    elif change=='origin_sha':r['global_initial_checkpoint']['sha256']='9'*64
    elif change=='origin_path':r['initial_qualified_report']['path']=str(f.parent.PROJECT/'other.json')
    elif change=='source':f.registration['sources']['io']['sha256']='9'*64
    elif change=='native_cleanup':r['gpu_stage']['cleanup_verified']=False
    elif change=='heartbeat':r['gpu_stage']['parent_guard']['final_freshness_checked']=False
    elif change=='publication':(Path(r['gpu_stage']['cwd'])/'control-publication-receipt.json').unlink()
    elif change=='rng':r['gpu_stage']['result.json']['value']['restore_evidence']['cuda_rng_equal']=False;f.resign()
    elif change=='allocator':r['gpu_stage']['result.json']['value']['training_result']['peak_reserved_bytes']=7*1024**3;f.resign()
    else:
        for stage in (r['gpu_stage'],r['audit_stage']):stage['result.json']['value']['durable_checkpoint'].update(progress(800))
        f.resign()
    with pytest.raises((ValueError,FileNotFoundError)):c.classify(r,registration_value=f.registration,initial_resume=f.initial,io=io)

def test_owned_stage_is_exact_frozen_V8_body_bound_to_new_root():
    parent=module('tools/run-dfine-windows-training-v9.py','_v9_owned_stage_compare');native=parent.native_parent()
    original=module(parent.BASE_PARENT[0],'_v9_original_parent_compare')
    assert native.own_stage.__code__.co_code==original.own_stage.__code__.co_code
    assert native.ROOT==parent.ROOT and native.QA==parent.QA and native.c is c and native.unchanged is parent.unchanged
    assert c.LIMITS==c._base.LIMITS and c.NORMAL_POLICY==c._base.NORMAL_POLICY

@pytest.fixture
def controller(sample,monkeypatch):
    f=sample;p=f.parent;held=[];calls=[]
    @contextmanager
    def lock(name):
        held.append(name)
        try:yield
        finally:assert held.pop()==name
    anchor={'purpose':'explicit_LAB3_Windows7_with_all_costs','original_histories_preserved':True,'original_LAB_rows':3,'original_Windows_rows':7}
    context={'registration':f.registration,'mc':mc,'io':io,'initial_resume':f.initial,'global_initial':f.global_initial,
        'history_anchor':anchor,'backend_owner':owner,'migration':SimpleNamespace(same_lab_run_lock=lambda:lock('original-f0')),
        'support':SimpleNamespace(execution_lock=lambda:lock('common-local'))}
    path=p.PROJECT/owner.RELATIVE;path.parent.mkdir(parents=True,exist_ok=True)
    source={'path':str(p.PROJECT/c.ORIGIN['path']),'sha256':c.ORIGIN['sha256']};source_path=Path(source['path']);source_path.parent.mkdir(parents=True,exist_ok=True)
    # Source identity checks are explicit fake records, not actual LAB authority.
    source_path.write_bytes(b'explicit origin source');source['sha256']=hashlib.sha256(source_path.read_bytes()).hexdigest()
    # Initial fixed origin pin is patched only in this isolated fixture.
    monkeypatch.setitem(c.ORIGIN,'sha256',source['sha256'])
    f.registration['origin_report']=deepcopy(c.ORIGIN)
    registry={'schema_version':1,'purpose':owner.PURPOSE,'training_run_id':c.RUN,'identity_sha256':c.IDENTITY,'revision':0,'previous_sha256':None,
        'selected_backend':'windows_cuda','active':None,'latest':{'source_report':source,'payload_sha256':c.ORIGIN_PAYLOAD,**progress(800),'scope':owner.SCOPE}}
    path.write_bytes(owner.canonical(registry));access={'expected_sid':'S-1-fixture','sid_reader':lambda _:'S-1-fixture'}
    monkeypatch.setattr(p,'prepare',lambda:context);monkeypatch.setattr(p,'unchanged',lambda _:None);monkeypatch.setattr(p,'backend_access',lambda _:access)
    native=module(p.BASE_PARENT[0],'_v9_explicit_temp_publisher');native.c=c;native.PROJECT=p.PROJECT;native.ROOT=p.ROOT;native.QA=p.QA
    monkeypatch.setattr(p,'native_parent',lambda:native)
    monkeypatch.setattr(p,'prelaunch_admission',lambda _:deepcopy(f.report['prelaunch_resource_admission']))
    target=SimpleNamespace(updates=850,fail=None,gpu_job=None,report=None)
    def stage(ctx,manifest,*,gpu,job_id):
        assert held==['original-f0','common-local'];state=json.loads((p.ROOT/'run.json').read_bytes())
        assert state['active_stage_job_id']==job_id and state['anchor']==anchor
        if gpu:
            target.gpu_job=job_id;initial=manifest['resume'];report=shift(deepcopy(f.report),800,850,initial,progress(target.updates))
            outer=json.loads((p.QA/(state['active_job_id']+'-attempt.json')).read_bytes())
            report.update({k:outer[k] for k in ('attempt_id','initial_resume','global_initial_checkpoint','initial_qualified_report','backend_owner_reservation')})
            target.report=report
        result=target.report['gpu_stage' if gpu else 'audit_stage'];result['job_id']=job_id
        body=result['result.json']['value'];durable=body['durable_checkpoint'];durable.update(path=str(p.ROOT/target.gpu_job/'training/checkpoints/fake.pth'),sha256='7'*64,**progress(target.updates))
        if not gpu:body['gpu_stage_job_id']=target.gpu_job
        typed.decorate(result,f.registration,p.ROOT)
        if target.updates==2520 and gpu:result['exit_code']=0;body['training_result']['training_completed']=True;body['stop_requested']=None;typed.decorate(result,f.registration,p.ROOT)
        if target.fail==('gpu' if gpu else 'cpu'):result['cleanup_verified']=False
        pin={'path':str(p.QA/(job_id+'.json')),'sha256':c.fingerprint(result)};Path(pin['path']).write_bytes(c.canonical(result))
        calls.append(manifest['role']);return result,pin
    monkeypatch.setattr(p,'own_stage',stage)
    return SimpleNamespace(f=f,p=p,context=context,registry=path,target=target,calls=calls,held=held)

def test_real_main_newledger_two_stages_and_restart_to_completion(controller):
    t=controller;first=t.p.execute();assert first['state']=='paused' and t.calls==['train_gpu','post_exit_cpu_audit']
    ledger=t.p.ledger(t.context);assert len(ledger['attempts'])==1 and ledger['anchor']==t.context['history_anchor']
    current=owner.validate(json.loads(t.registry.read_bytes()));assert current['latest']['updates']==850 and current['active'] is None
    t.target.updates=2520;second=t.p.execute();assert second['state']=='completed'
    assert owner.validate(json.loads(t.registry.read_bytes()))['latest']['updates']==2520
    assert t.p.execute()['state']=='already_completed' and len(t.calls)==4 and not t.held

def test_unknown_GPU_cleanup_keeps_active_owner_and_failed_cost(controller):
    t=controller;t.target.fail='gpu';result=t.p.execute();assert result['state']=='blocked'
    state=json.loads((t.p.ROOT/'run.json').read_bytes());assert len(state['attempts'])==1 and state['attempts'][0]['elapsed_wall_seconds']>0
    assert owner.validate(json.loads(t.registry.read_bytes()))['active'] is not None
    with pytest.raises(ValueError,match='new_failed_or_unknown_attempt_holds'):t.p.execute()
    assert len(t.calls)==1

def test_wait_resources_precedes_reservation_and_journal(controller,monkeypatch):
    t=controller;before=t.registry.read_bytes();monkeypatch.setattr(t.p,'prelaunch_admission',lambda _:{'admitted':False,'reason':'explicit_pressure'})
    assert t.p.execute()['state']=='waiting_resources' and t.registry.read_bytes()==before and not (t.p.ROOT/'run.json').exists() and not t.calls

def test_actual_retained_registry16_paths_and_ancestor_bytes(tmp_path,monkeypatch):
    """Actual metadata only. This frozen snapshot is never fresh admission."""
    p=module('tools/run-dfine-windows-training-v9.py','_v9_registry16_metadata')
    path=PROJECT/'qa-output/dfine-lab-return-training-v1/b62cc615-registry16-after-shared-yield.json'
    raw=mc.bounded_raw(path,'d21b5ecf8da0608f6af8a68158869fb4f70184e5b36a978dfb8c4ebd04efba3e')
    value=owner.validate(mc.parse(raw));context={'mc':mc,'backend_owner':owner,'registration':{'sources':{'parent':{'sha256':'a'*64}}}}
    expected={'path':str(PROJECT/c.ORIGIN['path']),'sha256':c.ORIGIN['sha256']}
    assert value['revision']==16 and value['active'] is None and value['selected_backend']=='lab_cuda'
    assert value['latest']['payload_sha256']==c.ORIGIN_PAYLOAD and p.same_report(value['latest']['source_report'],expected,context)
    duplicate={**expected,'path':expected['path'].replace('\\','\\\\')}
    assert p.same_report(duplicate,expected,context)
    assert not p.same_report({**expected,'path':str(tmp_path/'other.json')},expected,context)
    lineage=mc.parse(mc.bounded_raw(PROJECT/'qa-output/dfine-lab-return-training-v1/b62cc615-independent-donor800-qualification.json',
        '0e551a1412d7556f907626d5f7bd0b870e09906e7c19d8c421bd0088a249e3df'))
    lab=mc.parse(mc.bounded_raw(PROJECT/'qa-output/dfine-lab-return-training-v1/00000000-0000-4000-8000-0c49907d730e-closed-three-row-ledger.json',
        'ffa3c757fc7aed8e3e747a8a27a899d297d8bcffb59c8826d5c7873ed25a6447'))
    windows=mc.parse(mc.bounded_raw(PROJECT/'qa-output/dfine-windows-training-v7/closed-seven-row-failed-ledger.json',
        '0fbaa3ad64857669ba03ca0a7c7f8110765305dc5bccf0214c04cb5a13b6058c'))
    assert len(lab['attempts'])==3 and len(windows['attempts'])==7 and lab['attempts'][-1]['state']=='training_chunk_stopped_and_cleanup_verified'
    assert lineage['donor']['original_qualified_report']==c.ORIGIN and lineage['history']['rows']==3
    # Reservation is tested only against an explicitly copied temporary record.
    monkeypatch.setattr(p,'PROJECT',tmp_path);copy=tmp_path/owner.RELATIVE;copy.parent.mkdir(parents=True);copy.write_bytes(raw)
    access={'expected_sid':'S-1-explicit-fixture','sid_reader':lambda _:'S-1-explicit-fixture'}
    cp=lineage['donor']['original_qualified_checkpoint']
    with pytest.raises(ValueError,match='other_backend_or_unknown_owner_holds'):
        p.reserve_backend(context,cp,expected,access,str(uuid4()))
    assert copy.read_bytes()==raw
    selected=deepcopy(value);selected['selected_backend']='windows_cuda';copy.write_bytes(owner.canonical(selected))
    reservation=p.reserve_backend(context,cp,expected,access,str(uuid4()))
    assert reservation['value']['latest']==value['latest'] and reservation['value']['active']['backend']=='windows_cuda'
    assert path.read_bytes()==raw  # no real registry/CAS/native query was used
