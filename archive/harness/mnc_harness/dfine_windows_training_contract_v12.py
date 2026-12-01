"""Stdlib-only registered bootstrap for the unchanged950 continuation.

The frozen V10 contract imports its V9 dependency from a package which is not
available at the isolated worker boundary. Load the exact verified dependency
directly and replace that one import with the same module object. No package
path or synthetic package is installed; original asset imports follow later.
"""
from __future__ import annotations
import ast,hashlib,sys
from pathlib import Path
from types import ModuleType
PROJECT=Path(__file__).resolve().parents[1]
V9=('mnc_harness/dfine_windows_training_contract_v9.py','56ca68423d3194fc0f4fd3a2a217673494a589f038a6125a70a2c05186c637c4')
BASE=('mnc_harness/dfine_windows_training_contract_v10.py','c1f9b0eda49b2bbd5925811f6b125938bc5e2b438da67459ff8e592e3274372c')


def fixed_stdlib_module(relative,pin,name,*,v9=None):
    path=PROJECT/relative;raw=path.read_bytes()
    if len(raw)>512*1024 or hashlib.sha256(raw).hexdigest()!=pin:raise ValueError('dfine_windows_train_fixed_source_changed')
    module=ModuleType(name);module.__file__=str(path);sys.modules[name]=module
    tree=ast.parse(raw)
    if v9 is not None:
        imports=[node for node in tree.body if isinstance(node,ast.ImportFrom) and node.module=='mnc_harness']
        if len(imports)!=1 or ast.unparse(imports[0])!='from mnc_harness import dfine_windows_training_contract_v9 as previous':
            raise ValueError('dfine_windows_train_fixed_V10_dependency_import_shape_changed')
        tree.body.remove(imports[0]);module.previous=v9
    ast.fix_missing_locations(tree);exec(compile(tree,str(path),'exec'),module.__dict__)
    module.__verified_source_raw__=raw;return module


pinned=fixed_stdlib_module(*V9,'_v12_direct_stdlib_V9')
_fixed=fixed_stdlib_module(*BASE,'_v12_fixed_V10_contract',v9=pinned)
_fixed.STAGE_ROOT='runtime/dfine-windows-training-v12'
_fixed.PURPOSE='reviewed_same950_stdlib_isolated_bootstrap_continuation_v12'
_fixed.SOURCES.update(contract='mnc_harness/dfine_windows_training_contract_v12.py',
    worker='mnc_harness/adapters/dfine_windows_training_worker_v12.py',parent='tools/run-dfine-windows-training-v12.py',
    parent_guard='profiles/dfine-windows-training-v11/mnc_harness/dfine_windows_parent_guard.py',
    frozen_v10_contract=BASE[0],frozen_v10_worker='mnc_harness/adapters/dfine_windows_training_worker_v10.py',
    frozen_v10_parent='tools/run-dfine-windows-training-v10.py',frozen_v9_contract=V9[0])
_fixed.FIXED_CONTROL_SOURCES.update(parent_guard='350dd0f67785e784cbc1b3df685f6b2788fe11d8321e1172edd44797231f6983',
    frozen_v10_contract=BASE[1],frozen_v10_worker='9153aebcb1eb13129fa9b7d5adfa2ce7d8ca7b5005a99b13cb6aa4ec3013b7c0',
    frozen_v10_parent='d91ef7d75a3f581a1cb0fe7ed7446006bdd33ec08668a72b3362e402dc275c0b',frozen_v9_contract=V9[1])
_fixed._validators=_fixed.build_validators()
for _name in ('native','snapshot','checkpoint_memory_lifecycle','validate_stage_parent_guard','validate_publication',
    'validate_stage_publication','validate_normal_measurements','classify'):
    setattr(_fixed,_name,_fixed._validators[_name])
for _name,_value in vars(_fixed).copy().items():
    if not _name.startswith('__') and _name not in ('BASE','PROJECT','_fixed'):globals()[_name]=_value

FAILED_V11={'attempt':{'path':'qa-output/dfine-windows-training-v11/00000000-0000-4000-8000-880af772ae34-attempt.json',
        'sha256':'b215ccc13627eb428bc132290a7f89393c77e74353940d7f5d7b69d6e6be95d5'},
    'stage':{'path':'qa-output/dfine-windows-training-v11/00000000-0000-4000-8000-d249f2e2b13d.json',
        'sha256':'e8da2bef5fe7506a00861dca9e32fcf2c457f8b61734283e71cde5886d9a43e1'},
    'ledger':{'path':'runtime/dfine-windows-training-v11/run.json',
        'sha256':'ea8341593d308dbf101aaa22dc110b765c378d7cd325e561967e59ed91399a98'}}
V11_CONTRACT=('mnc_harness/dfine_windows_training_contract_v11.py','0de5fcf713e1da429f3432cd1ab5270f584d8ee8b41afc54b8efb325502523ca')


def preserve_failed_bootstraps(context):
    # Reuse only the frozen metadata reader, not its package bootstrap.
    old_path=PROJECT/V11_CONTRACT[0];raw=old_path.read_bytes()
    require(digest(raw)==V11_CONTRACT[1],'frozen_V11_history_reader_required')
    tree=ast.parse(raw)
    node=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='preserve_failed_v10')
    failed=next(n.value for n in tree.body if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='FAILED_V10' for t in n.targets))
    history={'PROJECT':PROJECT,'require':require,'FAILED_V10':ast.literal_eval(failed)}
    exec(compile(ast.Module(body=[node],type_ignores=[]),str(old_path),'exec'),history)
    history['preserve_failed_v10'](context)
    records={role:context['mc'].parse(context['mc'].bounded_raw(PROJECT/pin['path'],pin['sha256'],4*1024**2))
        for role,pin in FAILED_V11.items()}
    stage=records['stage'];attempt=records['attempt'];ledger=records['ledger']
    require(stage.get('execution_attempted') is True and stage.get('gpu_used') is None
        and stage.get('cleanup_verified') is True and stage.get('gpu_cleanup_verified') is True
        and stage.get('post_gpu_all_owned_members_absent') is True and stage.get('remaining_processes')==0
        and stage.get('failure.json',{}).get('value',{}).get('error_type')=='ModuleNotFoundError'
        and stage.get('failure.json',{}).get('value',{}).get('bootstrap_diagnostic',{}).get('phase')=='registered_contract_and_manifest'
        and ledger.get('state')=='blocked' and ledger['attempts'][-1]['report']['sha256']==FAILED_V11['attempt']['sha256']
        and attempt.get('state')=='not_qualified' and attempt['gpu_report']['sha256']==FAILED_V11['stage']['sha256'],
        'original_V11_isolated_import_failure_and_cleanup_required')
    for pin in (*FAILED_V11.values(),{'path':V11_CONTRACT[0],'sha256':V11_CONTRACT[1]}):context['source_pins'][str(PROJECT/pin['path'])]=pin['sha256']
    context['history_anchor']['original_V11_isolated_contract_import_failure']={
        'reports':FAILED_V11,'original_elapsed_wall_seconds':attempt['elapsed_wall_seconds'],
        'stage_elapsed_wall_seconds_included':stage['elapsed_wall_seconds'],'stage_cost_not_counted_twice':True,
        'model_execution':False,'original_failed_state_rewritten':False,'cause':'package_import_before_registered_assets_package_path'}
    return context
