"""Runtime-prefix cooperation only; no ML/Linux/process/network execution."""
import ast
from copy import deepcopy
from dataclasses import asdict
import hashlib
import importlib.util
import json
from pathlib import Path
import stat
import sys
from types import SimpleNamespace

import pytest

PROJECT=Path(__file__).resolve().parents[1]


def module(version):
    path=PROJECT/('mnc_harness/lab_training_guard_v%d.py'%version)
    name='_runtime_cooperative_fixture_v%d'%version
    spec=importlib.util.spec_from_file_location(name,path);value=importlib.util.module_from_spec(spec)
    sys.modules[name]=value;spec.loader.exec_module(value);return value


def monitor(g,monkeypatch,*,control_seconds=0.,resource_seconds=0.):
    clock=[100.]
    spec=SimpleNamespace(policy=SimpleNamespace(poll_seconds=.1,lease_ttl_seconds=15),unit='fixture',gpu_uuid=None)
    def control(_):clock[0]+=control_seconds;return SimpleNamespace(members=(42,))
    def resource():clock[0]+=resource_seconds;return object()
    monkeypatch.setattr(g,'_control_reasons',lambda *a,**k:[])
    monkeypatch.setattr(g,'pressure_reasons',lambda *a,**k:[])
    value=g.TrainingAuditMonitor(spec,baseline=object(),control_reader=control,snapshot_reader=resource,
        deadline=280.,clock=lambda:clock[0],guardian_pid=42,lease_reader=lambda:b'lease\n')
    return value,clock


def metadata_fixture(g,monkeypatch,*,entries=4000):
    original=json.loads((PROJECT/'qa-output/dfine-lab-training-v3/00000000-0000-4000-8000-e808b732001c.json').read_bytes())
    values=dict(original['runtime_registration']);root=Path(values['root']);uid=values['owner_uid']
    files={'pkg/item%05d.py'%i:{'bytes':1,'mode':0o600,'sha256':hashlib.sha256(b'a').hexdigest()} for i in range(entries)}
    owner={'schema_version':1,'uid':uid,'target':str(root),'lock_sha256':values['lock_sha256'],
        'source_sha256':values['installer_source_sha256'],'python_sha256':values['python_sha256'],'input_sha256':values['input_sha256']}
    value={'schema_version':1,'kind':'private_linux_cp310_cuda_wheel_tree_metadata_only','owner':owner,
        'tree_sha256':g.fingerprint(files),'requirements_audit_sha256':values['requirements_audit_sha256'],
        'pth_processing':'not_processed; future_entry_must_use_isolated_no_site_and_explicit_sys_path',
        'wheel_entry_scripts_executed':False,'package_code_imported':False,'model_loaded':False,'gpu_used':False,'gpu_ready':None,'files':files}
    values.update(tree_sha256=value['tree_sha256'],file_count=entries,site_bytes=entries,manifest_sha256=g.fingerprint(value))
    registration=g.LinuxRuntimeRegistration(**values)
    def read(path,uid,*,limit,expected_sha256):
        selected=value if Path(path).name=='tree-manifest.json' else owner
        assert g.fingerprint(selected)==expected_sha256
        return g.canonical(selected).encode()
    monkeypatch.setattr(g,'_runtime_stat',lambda *a,**k:SimpleNamespace(st_mode=stat.S_IFDIR|0o700,st_uid=uid))
    monkeypatch.setattr(g,'_runtime_bytes',read)
    return registration,value,files


def test_all_unrelated_definitions_and_global_policy_ast_unchanged():
    old=ast.parse((PROJECT/'mnc_harness/lab_training_guard_v5.py').read_text(encoding='utf-8'))
    new=ast.parse((PROJECT/'mnc_harness/lab_training_guard_v6.py').read_text(encoding='utf-8'))
    definitions=lambda tree:{node.name:ast.dump(node,include_attributes=False) for node in tree.body if isinstance(node,(ast.FunctionDef,ast.ClassDef))}
    before,after=definitions(old),definitions(new)
    changed={name for name in before if before[name]!=after[name]}
    assert changed=={'verify_linux_runtime','TrainingAuditMonitor','run_guardian','bounded_diagnostic'}
    assert set(after)-set(before)=={'_runtime_phase','_runtime_fingerprint','_runtime_manifest_metadata'}
    globals_=lambda t:[ast.dump(n,include_attributes=False) for n in t.body if not isinstance(n,(ast.FunctionDef,ast.ClassDef)) and not isinstance(n,ast.Expr)]
    assert globals_(old)==globals_(new)  # Resource caps, mode/scope, imports, hashes unchanged.


def test_original_manifest_prefix_checks_are_identical_after_callback_removal():
    old=ast.parse((PROJECT/'mnc_harness/lab_training_guard_v5.py').read_text(encoding='utf-8'))
    new=ast.parse((PROJECT/'mnc_harness/lab_training_guard_v6.py').read_text(encoding='utf-8'))
    original=next(n for n in old.body if isinstance(n,ast.FunctionDef) and n.name=='verify_linux_runtime')
    prefix=[]
    for node in original.body[1:]:
        if isinstance(node,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='site' for t in node.targets):break
        prefix.append(node)
    helper=next(n for n in new.body if isinstance(n,ast.FunctionDef) and n.name=='_runtime_manifest_metadata')
    class Normalize(ast.NodeTransformer):
        def visit_Expr(self,node):
            if isinstance(node.value,ast.Call) and isinstance(node.value.func,ast.Name) and node.value.func.id=='_runtime_phase':return None
            return self.generic_visit(node)
        def visit_Call(self,node):
            if isinstance(node.func,ast.Name) and node.func.id=='_runtime_fingerprint':
                node.func.id='fingerprint';node.keywords=[]
            return self.generic_visit(node)
    normalized=Normalize().visit(ast.Module(body=deepcopy(helper.body[1:-1]),type_ignores=[]))
    assert ast.dump(normalized,include_attributes=False)==ast.dump(ast.Module(body=prefix,type_ignores=[]),include_attributes=False)


@pytest.mark.parametrize('value',[{},[],{'z':'한글','a':[0,True,False,None,1.25]}, {str(i):{'bytes':i,'sha256':'a'*64} for i in range(1000)}])
def test_cooperative_fingerprint_exact_canonical_bytes(value):
    g=module(6);calls=[]
    assert g._runtime_fingerprint(value,monitor=lambda:calls.append(True))==g.fingerprint(value)
    assert calls


def test_long_metadata_prefix_stays_cooperative_without_reset(monkeypatch):
    g=module(6);registration,manifest,files=metadata_fixture(g,monkeypatch)
    watch,clock=monitor(g,monkeypatch);original=g.PurePosixPath
    def timed_path(*args):clock[0]+=.0002;return original(*args)
    monkeypatch.setattr(g,'PurePosixPath',timed_path)
    result=g._runtime_manifest_metadata(registration,own_uid=registration.owner_uid,python_sha256=registration.python_sha256,monitor=watch)
    assert result[2]==manifest and result[3]==files and result[-1]==len(files)
    assert clock[0]>100.8 and watch.check_count>=8 and watch.max_gap<.11
    assert watch.evidence()['runtime_audit_phase']=='manifest_complete'


@pytest.mark.parametrize('reader,code',[('control','control_reader_stale'),('resource','resource_reader_stale')])
def test_reader_slowness_is_measured_and_never_hidden_by_reset(monkeypatch,reader,code):
    g=module(6);watch,clock=monitor(g,monkeypatch,**{reader+'_seconds':.6})
    with pytest.raises(ValueError,match='lab_training_audit_'+code):watch()
    assert watch.last_check==100. and watch.check_count==1
    assert watch.evidence()['max_'+reader+'_read_seconds']>.5


def test_combined_reader_latency_and_stale_gap_remain_fail_closed(monkeypatch):
    g=module(6);watch,clock=monitor(g,monkeypatch,control_seconds=.3,resource_seconds=.3)
    with pytest.raises(ValueError,match='monitor_call_stale'):watch()
    watch,clock=monitor(g,monkeypatch);watch();clock[0]+=.6937389047816396
    with pytest.raises(ValueError,match='monitor_stale'):watch()
    assert watch.check_count==1 and watch.max_gap>.5


def test_runtime_failure_retains_allowlisted_code_phase_without_raw_secret():
    g=module(6)
    proof=g.bounded_diagnostic(ValueError('lab_training_audit_monitor_stale'),'manifest_entries')
    assert proof['error_code']=='lab_training_audit_monitor_stale'
    assert proof['phase']=='manifest_entries' and proof['raw_message_stored'] is False
    assert g.bounded_diagnostic(ValueError('secret-value'),'manifest_entries')['error_code'] is None
