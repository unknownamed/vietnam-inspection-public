"""No model/native calls. Deny package imports even when pytest cached them."""
import ast,builtins,hashlib,json,runpy
from pathlib import Path
import pytest
PROJECT=Path(__file__).resolve().parents[1]


def module(path):return runpy.run_path(str(PROJECT/path),run_name='_v12_source_only_test')


def test_old_registered_contract_reproduces_the_package_import_failure(monkeypatch):
    original=builtins.__import__
    def deny(name,*a,**kw):
        if name=='mnc_harness' or name.startswith('mnc_harness.'):raise ModuleNotFoundError('explicit_denied_project_package')
        return original(name,*a,**kw)
    monkeypatch.setattr(builtins,'__import__',deny)
    with pytest.raises(ModuleNotFoundError):module('mnc_harness/dfine_windows_training_contract_v11.py')


def test_new_full_contract_graph_executes_with_all_project_and_ML_package_imports_denied(monkeypatch):
    original=builtins.__import__;denied=('mnc_harness','torch','torchvision','numpy')
    def imports(name,*a,**kw):
        if any(name==v or name.startswith(v+'.') for v in denied):pytest.fail('package import before registered assets: '+name)
        return original(name,*a,**kw)
    monkeypatch.setattr(builtins,'__import__',imports)
    c=module('mnc_harness/dfine_windows_training_contract_v12.py')
    assert c['LIMITS']['job_memory_max_bytes']==16*1024**3
    assert c['RUNTIME_SOURCE_SHA']=='1955ffa06c1f727d8a4494b88d29fe9c0efb9d394de7a1472ff5346bab4a0ba5'
    assert c['SOURCES']['parent_guard']=='profiles/dfine-windows-training-v11/mnc_harness/dfine_windows_parent_guard.py'
    assert c['FIXED_CONTROL_SOURCES']['parent_guard']=='350dd0f67785e784cbc1b3df685f6b2788fe11d8321e1172edd44797231f6983'


def test_only_frozen_V10_package_import_is_replaced_with_exact_verified_module():
    c=module('mnc_harness/dfine_windows_training_contract_v12.py')
    assert c['_fixed'].previous is c['pinned']
    raw=(PROJECT/c['BASE'][0]).read_bytes();assert hashlib.sha256(raw).hexdigest()==c['BASE'][1]
    assert c['_fixed'].__verified_source_raw__==raw
    with pytest.raises(ValueError,match='fixed_source_changed'):
        c['fixed_stdlib_module'](*[c['V9'][0],'f'*64,'_explicit_wrong_pin'])


def test_actual_worker_math_and_save_body_unchanged_and_probe_stops_before_first_native_query():
    p=module('mnc_harness/adapters/dfine_windows_training_worker_v12.py');worker=p['build_worker']()
    old=module('mnc_harness/adapters/dfine_windows_training_worker_v10.py')['build_worker']()
    assert worker['run'].__code__.co_code==old['run'].__code__.co_code
    assert 'mnc_harness/dfine_windows_training_contract_v12.py' in worker['run'].__code__.co_consts
    source=ast.parse((PROJECT/'mnc_harness/adapters/dfine_windows_training_worker_v8.py').read_bytes())
    run=next(n for n in source.body if isinstance(n,ast.FunctionDef) and n.name=='run')
    phase=next(i for i,n in enumerate(run.body) if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='_PHASE' for t in n.targets) and isinstance(n.value,ast.Constant) and n.value.value=='actual_owned_native_context')
    assert ast.unparse(run.body[phase+1]).startswith("owner = mc.parse(")
    assert 'runtime.native_environment' in ast.unparse(run.body[phase+2])


def test_default_remains_inert_and_both_original_bootstrap_failures_are_preserved():
    p=module('tools/run-dfine-windows-training-v12.py');assert p['main']([])==0
    from mnc_harness import dfine_windows_checkpoint_migration_v5 as mc
    context=p['c'].preserve_failed_bootstraps({'mc':mc,'source_pins':{},'history_anchor':{}})
    assert len(context['source_pins'])==7
    assert set(context['history_anchor'])=={'original_V10_suspended_host_schema_failure','original_V11_isolated_contract_import_failure'}
    assert context['history_anchor']['original_V11_isolated_contract_import_failure']['original_elapsed_wall_seconds']==1.577999999979511
