"""Actual caught branch with inert exceptions; never network/proc/model/control."""
import ast
from copy import deepcopy
import importlib.util
import json
from pathlib import Path
from types import SimpleNamespace
import subprocess

import pytest

ROOT=Path(__file__).parents[1]


def load():
    path=ROOT/'tools/check-lab-dfine-training-status-diagnostic.py'
    spec=importlib.util.spec_from_file_location('_readonly_observer_diagnostic_fixture',path)
    m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);return m


def derivation():
    m=load();v3=m.base();observer=v3.load_pin(v3.OBSERVER,v3.OBSERVER_SHA,'_frozen_diagnostic_branch_fixture')
    original=observer.REMOTE_OBSERVE;guard=v3.GUARD_SOURCE.read_bytes()
    source,proof=m.derive_remote(original,guard)
    return m,original,source,proof


def execute_failure(error=None,*,main=100,guardian_frame=False):
    m,original,source,proof=derivation();tree=ast.parse(source)
    target=next(node for node in tree.body if isinstance(node,ast.Try) and
        any(isinstance(n,ast.Constant) and n.value=='owned_unit_or_kernel_observation_unknown' for n in ast.walk(node)))
    guardian='/tmp/mnc-harness-1015/explicit-owned-job/lab_training_guard_v5.py'
    def read_identity(pid):raise error
    if guardian_frame:
        # Only inert raises; retain real function name/line location to check
        # the reviewed guardian-frame allowlist, with no /proc inspection.
        guard_tree=ast.parse((ROOT/'profiles/dfine-runtime-v6/mnc_harness/lab_training_guard_v5.py').read_bytes())
        node=deepcopy(next(n for n in guard_tree.body if isinstance(n,ast.FunctionDef) and n.name=='read_identity'))
        statement=ast.copy_location(ast.Raise(exc=ast.Name(id='fixture_error',ctx=ast.Load()),cause=None),node.body[0])
        node.args=ast.arguments(posonlyargs=[],args=[ast.arg(arg='pid')],kwonlyargs=[],kw_defaults=[],defaults=[])
        node.body=[statement];ast.fix_missing_locations(node)
        ns={'fixture_error':error};exec(compile(ast.Module(body=[node],type_ignores=[]),guardian,'exec'),ns)
        read_identity=ns['read_identity']
    result={'error_codes':[],'unit':{'ownership_verified':None,'kernel_limits_verified':None,'guardian':None,'worker':None}}
    spec=SimpleNamespace(unit='mnc-harness-explicit-owned-job.service',cwd='/tmp/mnc-harness-1015/explicit-owned-job',guardian_path=guardian)
    unit={'MainPID':str(main),'ControlGroup':'/user.slice/user-1015.slice/'+spec.unit}
    namespace={'result':result,'unit':unit,'spec':spec,'module':SimpleNamespace(read_identity=read_identity),'subprocess':subprocess}
    # Frozen remote_json prepends one constants line before compiling c427.
    node=ast.increment_lineno(deepcopy(target),1)
    exec(compile(ast.Module(body=[node],type_ignores=[]),'<mnc-fixed-helper>','exec'),namespace)
    return m,result,proof


def test_default_inert_does_not_prepare(monkeypatch,capsys):
    m=load();monkeypatch.setattr(m,'prepare',lambda:pytest.fail('no preparation without optin'))
    assert m.main([])==0 and json.loads(capsys.readouterr().out)['ssh_connected'] is False


def test_one_catch_instrumentation_preserves_other_logic_and_old_sources():
    m,original,source,proof=derivation()
    assert proof['changed_catch_count']==1 and proof['other_observation_logic_unchanged'] is True
    assert proof['original_failure_cause_confirmed'] is False
    assert proof['lease_or_control_or_model_changes'] is False
    old=ast.parse(original);new=ast.parse(source)
    functions=lambda t:{n.name:ast.dump(n,include_attributes=False) for n in t.body if isinstance(n,ast.FunctionDef)}
    assert functions(old)==functions(new)
    calls=lambda t:{n.func.attr for n in ast.walk(t) if isinstance(n,ast.Call) and isinstance(n.func,ast.Attribute)}
    assert not (calls(new)-calls(old))&{'kill','killpg','Popen','send','sendall','open_sftp','write_text','write_bytes'}
    assert m.digest((ROOT/'tools/check-lab-dfine-training-status.py').read_bytes())=='c4277ac205f72c3d51be1fca6020cf8451a3b6d0732ebf63250ed0e7195c8e03'
    assert m.digest((ROOT/'tools/check-lab-dfine-training-status-v3.py').read_bytes())==m.BASE_SHA


@pytest.mark.parametrize('error',[
    FileNotFoundError(2,'DO_NOT_EMIT_MESSAGE','/foreign/secret-pid'),
    PermissionError(13,'DO_NOT_EMIT_CREDENTIAL','/foreign/cwd'),
    ProcessLookupError(3,'DO_NOT_EMIT_PID'),
    KeyError('DO_NOT_EMIT_KEY'),ValueError('DO_NOT_EMIT_RAW_VALUE'),
    subprocess.TimeoutExpired(['SECRET_COMMAND','SECRET_TOKEN'],2),
])
def test_real_catch_retains_only_bounded_type_errno_and_reviewed_frame(error):
    m,result,proof=execute_failure(error)
    diagnostic=result[m.DIAGNOSTIC_FIELD]
    assert diagnostic['exception_type']==type(error).__name__
    assert diagnostic['error_code'] is None
    assert diagnostic['reviewed_source']=='frozen_observer_remote'
    assert diagnostic['reviewed_function']=='<module>'
    assert m.validate_diagnostic(diagnostic,result,proof)==diagnostic
    raw=m.canonical(result).decode()
    assert not any(word in raw for word in ('DO_NOT_EMIT','foreign','SECRET','secret-pid'))
    assert result['unit']['ownership_verified'] is None and result['unit']['guardian'] is None


def test_known_value_error_and_guardian_frame_are_whitelisted():
    m,result,proof=execute_failure(ValueError('lab_process_ownership_changed'),guardian_frame=True)
    diagnostic=result[m.DIAGNOSTIC_FIELD]
    assert diagnostic['reviewed_source']=='registered_guardian' and diagnostic['reviewed_function']=='read_identity'
    assert diagnostic['error_code']=='lab_process_ownership_changed'
    assert m.validate_diagnostic(diagnostic,result,proof)==diagnostic


def test_actual_remote_own_unit_value_error_keeps_original_reason():
    m,result,proof=execute_failure(main=0)
    assert result[m.DIAGNOSTIC_FIELD]['error_code']=='training_status_unit_not_running_or_changed'
    assert result['error_codes']==['owned_unit_or_kernel_observation_unknown']


@pytest.mark.parametrize('error',[TypeError('UNREVIEWED'),KeyboardInterrupt()])
def test_original_uncaught_types_are_not_broadened(error):
    with pytest.raises(type(error)):execute_failure(error)


@pytest.mark.parametrize('mutation',['raw_message','path','pid','unknown_function','bad_line','unknown_code','bool_errno','not_caught'])
def test_outbound_diagnostic_rejects_raw_or_unreviewed_details(mutation):
    m,result,proof=execute_failure(FileNotFoundError(2,'hidden','/hidden'))
    value=deepcopy(result[m.DIAGNOSTIC_FIELD])
    if mutation in ('raw_message','path','pid'):value[mutation]='DO_NOT_EMIT'
    elif mutation=='unknown_function':value['reviewed_function']='foreign_function'
    elif mutation=='bad_line':value['reviewed_line']=999999
    elif mutation=='unknown_code':value['error_code']='ValueError_raw_secret'
    elif mutation=='bool_errno':value['errno']=True
    else:result['error_codes']=[]
    with pytest.raises(ValueError):m.validate_diagnostic(value,result,proof)


def test_frozen_validator_still_checks_every_core_field(tmp_path):
    from test_lab_dfine_training_status import projection,spec
    m=load();wrapper,o,t,g,c,p,a,proof=m.prepare()
    core=projection();core[m.DIAGNOSTIC_FIELD]=None
    assert o.validate_observation(core,spec())['qualification_granted'] is False
    core['qualification_granted']=True
    with pytest.raises(ValueError):o.validate_observation(core,spec())


def test_real_main_keeps_diagnostic_separate_with_inert_connection_and_actual_profile(tmp_path,monkeypatch,capsys):
    from test_lab_dfine_training_status_v3 import private_context,JOB
    from test_lab_dfine_training_status import projection
    fixture=private_context(tmp_path);m=load();wrapper,o,train,g,c,profile,audited,proof=m.prepare()
    o.QA=tmp_path/'diagnostic-observations';train=fixture.train
    _,failure,_=execute_failure(FileNotFoundError(2,'SECRET','/foreign/SECRET'))
    value=projection();value['job_id']=JOB
    value['error_codes'].append('owned_unit_or_kernel_observation_unknown')
    value[m.DIAGNOSTIC_FIELD]=failure[m.DIAGNOSTIC_FIELD]
    closed=[];calls=[]
    class Client:
        def close(self):closed.append(True)
    def remote(client,source,constants,**kw):
        calls.append(source)
        assert m.digest(source.encode())==proof['diagnostic_remote_sha256']
        assert constants['spec']['job_id']==JOB and kw=={'timeout':15,'limit':128*1024}
        return value
    monkeypatch.setattr(train.cuda,'connect',lambda:Client())
    monkeypatch.setattr(train.cuda,'remote_json',remote)
    monkeypatch.setattr(m,'prepare',lambda:(wrapper,o,train,g,c,profile,audited,proof))
    before_report=fixture.report_path.read_bytes();before_ledger=fixture.ledger_path.read_bytes()
    assert m.main(['--observe'])==0
    out=capsys.readouterr().out;summary=json.loads(out)
    assert summary[m.DIAGNOSTIC_FIELD]['exception_type']=='FileNotFoundError'
    assert summary['unit']['ownership_verified'] is None and summary['qualification_granted'] is False
    assert not any(word in out for word in ('SECRET','foreign','sample_id')) and len(out.encode())<16384
    assert len(closed)==len(calls)==1 and summary['ssh_closed'] is True
    folder=Path(summary['observation_path']).parent
    provenance=json.loads((folder/'diagnostic-provenance.json').read_bytes())
    assert provenance['original_failure_cause_confirmed'] is False
    assert provenance['derivation']==proof
    assert m.digest((folder/'diagnostic-remote-source.py').read_bytes())==proof['diagnostic_remote_sha256']
    assert fixture.ledger_path.read_bytes()==before_ledger and fixture.report_path.read_bytes()==before_report
