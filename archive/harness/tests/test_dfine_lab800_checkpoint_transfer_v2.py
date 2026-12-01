"""Explicit fake native/connect boundaries; real immutable metadata only."""
import ast,builtins,hashlib,json,sys
from copy import deepcopy
from pathlib import Path
from types import SimpleNamespace
import pytest
from test_dfine_lab800_checkpoint_transfer import module,leaf_fixture,Clock

ROOT=Path(__file__).resolve().parents[1]
PARENT='tools/run-dfine-lab800-checkpoint-transfer-v2.py'
WORKER='tools/download-dfine-lab800-checkpoint-v2.py'

@pytest.fixture(scope='module')
def actual():
    p=module(PARENT,'_LAB800_v2_actual_metadata')
    p.CORE_SHA=hashlib.sha256(p.CORE.read_bytes()).hexdigest();p.WORKER_SHA=hashlib.sha256(p.WORKER.read_bytes()).hexdigest()
    x=p.prepare();return SimpleNamespace(p=p,c=p.c,x=x)


def test_default_inert_and_pending_gate(monkeypatch,capsys):
    p=module(PARENT,'_LAB800_v2_closed');w=module(WORKER,'_LAB800_v2_closed_worker')
    monkeypatch.setattr(p,'prepare',lambda:pytest.fail('default must not prepare'))
    assert p.main([])==w.main([])==0
    p.CORE_SHA=None
    with pytest.raises(ValueError,match='registration_pending'):p.load_contract()


def test_parent_metadata_actual_origin_and_old_failure_preserved(actual):
    x=actual.x;c=actual.c
    assert x['source_checkpoint']['updates']==800 and len(x['history']['attempts'])==3
    assert c.verify_prepared_metadata(c.metadata_document(x))==c.metadata_document(x)
    assert x['bootstrap_repair']['actual_bootstrap_diagnostic']['sha256']==c.DIAGNOSTIC[1]
    assert c.parse(c.raw(c.FAILED))['overall_verified'] is False
    assert all(name not in sys.modules for name in ('torch','torchvision','transformers'))


@pytest.mark.parametrize('change',['path','hash','metadata','source_report','repair','missing_pin','raw_pin'])
def test_prepared_manifest_tampering_rejected(actual,change):
    c=actual.c;value=deepcopy(c.metadata_document(actual.x))
    if change=='path':value['transfer_context']['plan']['payload']['remote_path']+='.other'
    elif change=='hash':value['transfer_context']['plan']['payload']['sha256']='0'*64
    elif change=='metadata':value['transfer_context']['metadata'].pop()
    elif change=='source_report':value['source_registration']['source_report']['sha256']='0'*64
    elif change=='repair':value['bootstrap_repair']['original_parent_environment_gate_unchanged']=False
    elif change=='missing_pin':value['source_pins'].pop(str(ROOT/c.SOURCE[0]))
    else:value['source_pins'][str(ROOT/c.SOURCE[0])]='0'*64
    with pytest.raises(ValueError):c.verify_prepared_metadata(value)


def test_direct_base_owned_context_never_calls_parent_prepare(actual,monkeypatch):
    p=actual.p;request=p.request(actual.x,'00000000-0000-4000-8000-287b5ddbe266')
    monkeypatch.setattr(sys,'prefix',sys.base_prefix)
    monkeypatch.setattr(p,'prepare',lambda:pytest.fail('owned child cannot assemble parent context'))
    x=p.owned_child_context(request)
    assert p.request(x,request['job_id'])==request
    assert x['source_registration']==actual.x['source_registration']
    assert 'base_context' not in x and 'pressure_context' not in x


def test_real_compiled_worker_direct_base_bootstrap_reaches_blocked_connect(actual,monkeypatch):
    """Different sys.prefix reproduces the actual failed child's environment.

    Keep real source/raw-pin metadata replay; fake only native Job and connect.
    Any ancestor prepare call immediately fails before the connect sentinel.
    """
    p=actual.p;w=module(WORKER,'_LAB800_v2_real_owned_bootstrap')
    job='00000000-0000-4000-8000-c33d5f443443';cwd=p.ROOT/job
    request=p.request(actual.x,job);raw=actual.c.canonical(request);saved=[];connected=[];phases=[]
    real_read=Path.read_bytes;real_exec=builtins.exec
    monkeypatch.setattr(Path,'cwd',classmethod(lambda cls:cwd))
    monkeypatch.setattr(Path,'read_bytes',lambda path:raw if path==cwd/'request.json' else real_read(path))
    flags={n:getattr(sys.flags,n) for n in dir(sys.flags) if not n.startswith('_') and not callable(getattr(sys.flags,n))}
    flags.update(isolated=1,no_site=1,dont_write_bytecode=1)
    monkeypatch.setattr(sys,'flags',SimpleNamespace(**flags));monkeypatch.setattr(sys,'prefix',sys.base_prefix)
    monkeypatch.setattr(sys,'path',list(sys.path))
    def controlled_exec(code,globals=None,locals=None):
        real_exec(code,globals,locals)
        if globals is not None and globals.get('__file__')==str(ROOT/PARENT):
            globals['CORE_SHA']=p.CORE_SHA;globals['WORKER_SHA']=p.WORKER_SHA
            globals['prepare']=lambda:pytest.fail('direct-base child invoked historical prepare')
            original=globals['load_contract']
            def load_contract():
                c=original();read=c.read;load=c.load
                c.read=lambda path,*a,**kw:c.canonical({}) if Path(path)==cwd/'owner-context.json' else read(path,*a,**kw)
                def native(_):phases.append('actual-native-fixture');return {'explicit_native_fixture':True}
                c.native_owner=native;c.write_new=lambda path,value:saved.append((str(path),deepcopy(value)))
                def fixed_load(pair,name):
                    value=load(pair,name)
                    if pair[0]=='tools/run-lab-cuda-smoke.py':
                        def stopped_connect():connected.append(True);raise ValueError('lab800_transfer_explicit_connect_boundary')
                        value.connect=stopped_connect
                    return value
                c.load=fixed_load;return c
            globals['load_contract']=load_contract
    monkeypatch.setattr(builtins,'exec',controlled_exec)
    assert w.local_download(hashlib.sha256(raw).hexdigest())==1
    assert phases==['actual-native-fixture'] and connected==[True]
    assert len(saved)==1 and saved[0][1]['error_code']=='lab800_transfer_explicit_connect_boundary'
    assert saved[0][1]['remote_cleanup_verified'] is False


def test_worker_remote_hash_and_transport_unchanged_and_no_prepare_call():
    old=ast.parse((ROOT/'tools/download-dfine-lab800-checkpoint.py').read_bytes())
    new=ast.parse((ROOT/WORKER).read_bytes())
    for name in ('require','canonical','identity','fullkey','hash_open_payload','artifact_source','remote_FD'):
        a=next(v for v in old.body if isinstance(v,ast.FunctionDef) and v.name==name)
        b=next(v for v in new.body if isinstance(v,ast.FunctionDef) and v.name==name)
        assert ast.dump(a)==ast.dump(b)
    local=next(v for v in new.body if isinstance(v,ast.FunctionDef) and v.name=='local_download')
    assert not any(isinstance(v,ast.Call) and isinstance(v.func,ast.Attribute) and v.func.attr=='prepare' for v in ast.walk(local))


@pytest.mark.parametrize('interrupt',[False,True])
def test_pretry_error_retains_bounded_diagnostic_without_cleanup_authority(monkeypatch,tmp_path,interrupt):
    w=module(WORKER,'_LAB800_v2_early_diagnostic');monkeypatch.setattr(Path,'cwd',classmethod(lambda _:tmp_path))
    def failed(_):
        if interrupt:raise KeyboardInterrupt()
        raise ValueError('dfine_dev_non_ml_parent_environment_required')
    monkeypatch.setattr(w,'local_download',failed)
    if interrupt:
        with pytest.raises(KeyboardInterrupt):w.main(['--execute','--request-sha256','a'*64])
    else:assert w.main(['--execute','--request-sha256','a'*64])==1
    v=json.loads((tmp_path/'transfer-failure.json').read_bytes())
    assert v['bootstrap_failed_before_transfer_body'] is True and v['remote_cleanup_verified'] is False
    assert v['ssh_connection_closed'] is None and len(v['frames'])<=12
    assert 'traceback' not in v and 'error_message' not in v


def test_existing_exact_typed_cleanup_qualifier_unchanged(actual):
    p,c,x=actual.p,actual.c,actual.x;leaf=leaf_fixture(actual)
    assert c.validate_leaf(leaf,x)==leaf['published']
    assert p.validate_remote(leaf,x).job_id==leaf['remote_guard_job_id']
    leaf['remote_audits'][1]=deepcopy(leaf['remote_audits'][0])
    with pytest.raises(ValueError,match='distinct_fresh'):p.validate_remote(leaf,x)

@pytest.mark.parametrize('change',['none','missing_route','wrong_manifest_hash'])
def test_full_fake_success_binds_parent_prepared_metadata(actual,tmp_path,monkeypatch,change):
    import test_dfine_lab800_checkpoint_transfer as old
    monkeypatch.setattr(actual.p,'c',actual.c)  # Restore this fixture namespace after independent child loads.
    original=old.leaf_fixture
    def fixture(a):
        leaf=original(a)
        leaf.update(parent_metadata_route=a.c.METADATA_ROUTE,
            prepared_metadata_sha256=a.c.digest(a.c.canonical(a.c.metadata_document(a.x))))
        if change=='missing_route':leaf.pop('parent_metadata_route')
        elif change=='wrong_manifest_hash':leaf['prepared_metadata_sha256']='0'*64
        return leaf
    monkeypatch.setattr(old,'leaf_fixture',fixture)
    if change=='none':old.test_complete_explicit_fake_parent_report_replays_all_layers(actual,tmp_path,monkeypatch,'none')
    else:
        with pytest.raises(ValueError,match='prepared_metadata_handoff'):
            old.test_complete_explicit_fake_parent_report_replays_all_layers(actual,tmp_path,monkeypatch,'none')
