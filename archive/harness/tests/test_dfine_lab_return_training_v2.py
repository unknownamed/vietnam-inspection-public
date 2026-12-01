"""Explicit temporary publication/owner fixtures; no model/native/network calls."""
import ast
import hashlib
import importlib.util
import json
from pathlib import Path
import re
from types import SimpleNamespace

import pytest
from mnc_harness import dfine_backend_owner as owner
from test_dfine_lab_return_training import actual_source

ROOT=Path(__file__).resolve().parents[1]
OLD=ROOT/'tools/run-lab-dfine-train-return.py'
NEW=ROOT/'tools/run-lab-dfine-train-return-v2.py'
CORE=ROOT/'tools/run-lab-dfine-train-v5.py'
ACTUAL=ROOT/'qa-output/dfine-lab-return-training-v1/00000000-0000-4000-8000-a56b2331b467.json'
ACTUAL_SHA='0d0b300d06e32a7cb3aa419b3e4027744016550bdb4f792531dd4fd8c0bdd71c'

def canonical(v):return json.dumps(v,sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False).encode()
def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def require(ok,code):
    if ok is not True:raise ValueError(code)

def nodes(path):return {n.name:n for n in ast.parse(path.read_bytes()).body if isinstance(n,(ast.FunctionDef,ast.ClassDef))}

def test_only_metadata_save_and_truthful_exception_diagnostic_changed():
    assert sha(OLD)=='b10285bf9a388e0b34d201a358d5e49ce6c1efe3c495c0cd15aea317d651e2c2'
    before,after=nodes(OLD),nodes(NEW)
    assert set(before)==set(after)
    changed={k for k in before if ast.dump(before[k],include_attributes=False)!=ast.dump(after[k],include_attributes=False)}
    assert changed=={'configure','main'}
    old=ast.unparse(before['configure']);new=ast.unparse(after['configure'])
    assert old.replace("value = {**value, 'lab_return_source_profile': source_profile(p)}",
                       "value['lab_return_source_profile'] = source_profile(p)")==new
    oldtree,newtree=ast.parse(OLD.read_bytes()),ast.parse(NEW.read_bytes())
    constants=lambda tree:[ast.dump(n,include_attributes=False) for n in tree.body if isinstance(n,(ast.Assign,ast.Import,ast.ImportFrom))]
    assert constants(oldtree)==constants(newtree)


@pytest.mark.parametrize('version',['old','v2'])
@pytest.mark.parametrize('cleanup',[True,None,False])
def test_actual_metadata_save_finish_publish_then_owner_CAS(tmp_path,version,cleanup):
    assert sha(ACTUAL)==ACTUAL_SHA
    actual=json.loads(ACTUAL.read_bytes());qa=tmp_path/'qa';qa.mkdir()
    path=qa/ACTUAL.name;calls=[]
    def write(path,value):path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes(canonical(value))
    save_node=next(n for n in nodes(OLD if version=='old' else NEW)['configure'].body if isinstance(n,ast.FunctionDef) and n.name=='save')
    ns={'Path':Path,'QA':qa,'r':SimpleNamespace(require=require),'p':None,'owned':set(),
        'unchanged':lambda _:None,'source_profile':lambda _:actual['lab_return_source_profile'],'original_save':write}
    exec(compile(ast.Module(body=[save_node],type_ignores=[]),'explicit_save_fixture','exec'),ns)
    save=ns['save'];save(path,{'job_id':actual['job_id'],'state':'created_not_connected'})
    report={k:v for k,v in actual.items() if k!='lab_return_source_profile'}
    if cleanup is not True:report.update(state='not_verified',cleanup_verified=cleanup,durable_checkpoint=None)
    save(path,report);calls.append('save')
    cuda=SimpleNamespace(save_report=save,hash_file=sha,read_json=lambda p:json.loads(p.read_bytes()),
        evaluate_cleanup=lambda audit,spec:{'cleanup_verified':cleanup})
    core=nodes(CORE);finish=next(n for n in core['RunLedger'].body if isinstance(n,ast.FunctionDef) and n.name=='finish')
    scope={'cuda':cuda,'QA':qa,'json':json,'hashlib':hashlib,'canonical_bytes':canonical,
        'classify_chunk':lambda value,spec,evidence:(report['state'],report['durable_checkpoint'],None)}
    exec(compile(ast.Module(body=[finish,core['publish_qualified_checkpoint']],type_ignores=[]),'explicit_frozen_ledger_publisher','exec'),scope)
    holder=SimpleNamespace(value={'attempts':[],'state':'active','active_job_id':actual['job_id']},save=lambda:write(tmp_path/'ledger.json',holder.value))
    registry=tmp_path/owner.RELATIVE;registry.parent.mkdir(parents=True)
    initial={'schema_version':1,'purpose':owner.PURPOSE,'training_run_id':owner.RUN,'identity_sha256':owner.IDENTITY,
        'revision':0,'previous_sha256':None,'selected_backend':'lab_cuda',
        'active':{'backend':'lab_cuda','attempt_id':'00000000-0000-4000-8000-e111400b2d4c',
            'parent_source_sha256':sha(OLD),'registration_sha256':'048f7b90b4ab13c1094610c8c6a0e09ff42bf04275a46f4ecd970ba7c987fa43'},
        'latest':{'source_report':{'path':'explicit-qualified700.json','sha256':'7'*64},'payload_sha256':'7'*64,
            'updates':700,'committed_exposures':11090,'cursor':{'epoch':11,'index':112},'scope':owner.SCOPE}}
    registry.write_bytes(owner.canonical(initial));before=registry.read_bytes();returned=None;failure=None
    try:
        scope['finish'](holder,report,path);calls.append('ledger.finish')
        scope['publish_qualified_checkpoint'](report,path,SimpleNamespace(job_id=actual['job_id']),{'binding':actual['expected_binding']})
        calls.append('publisher');returned=report
    except ValueError as error:failure=str(error)
    finally:
        if returned is not None and returned.get('cleanup_verified') is True:
            current,pin=owner.read(tmp_path,expected_sid='S-1-explicit-fixture',sid_reader=lambda p:'S-1-explicit-fixture')
            ended={**current,'revision':1,'previous_sha256':pin,'active':None,
                'latest':{'source_report':{'path':str(path),'sha256':sha(path)},'payload_sha256':actual['durable_checkpoint']['sha256'],
                    **{k:actual['durable_checkpoint'][k] for k in ('updates','committed_exposures','cursor')},'scope':owner.SCOPE}}
            owner.compare_exchange(tmp_path,pin,ended,expected_sid='S-1-explicit-fixture',sid_reader=lambda p:'S-1-explicit-fixture',
                locks_held=True,cleanup_verified=True);calls.append('owner.CAS')
    row=holder.value['attempts'][0]
    assert len(holder.value['attempts'])==1 and row['elapsed_wall_seconds']==1730.5886313915253
    assert row['report_sha256']==sha(path) and json.loads(path.read_bytes())['lab_return_source_profile']==actual['lab_return_source_profile']
    if cleanup is True and version=='old':
        assert failure=='dfine_train_original_qualified_report_changed' and calls==['save','ledger.finish']
        assert registry.read_bytes()==before and holder.value['state']=='paused'
    elif cleanup is True:
        assert failure is None and calls==['save','ledger.finish','publisher','owner.CAS']
        end=json.loads(registry.read_bytes());assert end['active'] is None and end['latest']['updates']==800
        assert (qa/'qualified-checkpoint.json').exists() and holder.value['state']=='paused'
    else:
        assert failure is None and registry.read_bytes()==before and 'owner.CAS' not in calls
        assert holder.value['state']=='blocked'
    assert sha(ACTUAL)==ACTUAL_SHA


def test_historical_report_write_refused_without_touching_original(tmp_path):
    actual=json.loads(ACTUAL.read_bytes());path=tmp_path/ACTUAL.name;path.write_bytes(ACTUAL.read_bytes());before=path.read_bytes()
    save_node=next(n for n in nodes(NEW)['configure'].body if isinstance(n,ast.FunctionDef) and n.name=='save')
    ns={'Path':Path,'QA':tmp_path,'r':SimpleNamespace(require=require),'p':None,'owned':set(),
        'unchanged':lambda _:None,'source_profile':lambda _:actual['lab_return_source_profile'],
        'original_save':lambda path,value:pytest.fail('historical write must not be reached')}
    exec(compile(ast.Module(body=[save_node],type_ignores=[]),'explicit_historical_fixture','exec'),ns)
    with pytest.raises(ValueError,match='historical_report_write_forbidden'):ns['save'](path,actual)
    assert path.read_bytes()==before and sha(ACTUAL)==ACTUAL_SHA


@pytest.mark.parametrize('message,expected',[('dfine_train_original_qualified_report_changed','dfine_train_original_qualified_report_changed'),
    ('sensitive path or arbitrary message',None)])
def test_after_execution_exception_never_claims_training_did_not_start(monkeypatch,capsys,message,expected):
    spec=importlib.util.spec_from_file_location('_explicit_return_v2',NEW);p=importlib.util.module_from_spec(spec);spec.loader.exec_module(p)
    monkeypatch.setattr(p,'execute',lambda **kw:(_ for _ in ()).throw(ValueError(message)))
    monkeypatch.setattr(p.signal,'signal',lambda *a:None)
    assert p.main(['--execute'])==2
    v=json.loads(capsys.readouterr().out);assert v['training_started'] is None
    assert v['execution_state']=='unknown_after_exception' and v['error_code']==expected
    assert message not in v.values() or message==expected


def test_reviewed_3600_spec_approval_runtime_uploads_before_fake_dispatch(actual_source,tmp_path,monkeypatch):
    """Run the retained real make-spec/upload seam with a 3600s fixture choice."""
    import test_dfine_lab_return_training as prior
    tree=ast.parse((ROOT/'tests/test_dfine_lab_return_training.py').read_bytes())
    node=next(n for n in tree.body if isinstance(n,ast.FunctionDef)
              and n.name=='test_actual_patched_run_chunk_stages_return_approval_and_all_sources_before_fake_dispatch')
    class ReviewedChoice(ast.NodeTransformer):
        def visit_keyword(self,n):
            if n.arg=='seconds' and isinstance(n.value,ast.Constant) and n.value.value==1800:n.value.value=3600
            return n
    node=ReviewedChoice().visit(node)
    node.body+=ast.parse("""
assert spec['policy']['max_runtime_seconds']==3600
assert approved['policy_sha256']==g.fingerprint(spec['policy'])
quiet_profile=json.loads(uploaded[cwd+'/quiescence-profile.json'])
assert quiet_profile['policy_sha256']==approved['policy_sha256']
assert quiet_profile['execution_scope']=='same_run_training'
assert core.reconstruct_spec(spec,g).policy.max_runtime_seconds==3600
""").body
    namespace=dict(vars(prior));original=prior.module
    namespace['module']=lambda path,name:original('tools/run-lab-dfine-train-return-v2.py' if path=='tools/run-lab-dfine-train-return.py' else path,name)
    ast.fix_missing_locations(node)
    exec(compile(ast.Module(body=[node],type_ignores=[]),'explicit_3600_fake_dispatch_fixture','exec'),namespace)
    namespace[node.name](actual_source,tmp_path,monkeypatch)


def test_quiet_protocol_count_above_256_is_supported_without_policy_change():
    from mnc_harness import lab_gpu_quiescence_v2 as q
    assert q.ack_name(1024)=='quiescence-ack-001024.json'
    assert q.release_name(1024)=='quiescence-release-001024.json'
    assert (q.BURST_SECONDS,q.BOUNDARY_GRACE_SECONDS,q.SAMPLE_GAP_SECONDS,q.QUIET_SECONDS,q.SETTLE_SECONDS)==(4.,3.,.5,2.1,1.1)
    source=(ROOT/'mnc_harness/dfine_audit_reader.py').read_text(encoding='utf-8')
    assert 'quiescence-ack' not in source and 'quiescence-release' not in source
