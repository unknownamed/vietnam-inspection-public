"""Completed V12 -> unchanged DEV175/clean157 scoring,16GiB native profile.

Only source/admission bindings change. The registered contract import graph is
stdlib-only; original GT,7x25 batches,C1 policy and scoring arithmetic remain.
"""
from __future__ import annotations
import ast as _ast
import hashlib as _hashlib
from pathlib import Path as _Path
_base=_Path(__file__).with_name('dfine_windows_evaluation_v3.py')
_raw=_base.read_bytes()
if _hashlib.sha256(_raw).hexdigest()!='5239cccc44b9cc39b8dbaf0a7c7007cee290de73ded25e3d5c5bdb767d9e601d':
    raise ValueError('dfine_windows_dev_fixed_V3_contract_changed')
_changes={
    'runtime/dfine-windows-dev-v3':'runtime/dfine-windows-dev-v4',
    'mnc_harness/dfine_windows_evaluation_v3.py':'mnc_harness/dfine_windows_evaluation_v4.py',
    'mnc_harness/adapters/dfine_windows_prediction_worker_v3.py':'mnc_harness/adapters/dfine_windows_prediction_worker_v4.py',
    'tools/run-dfine-windows-dev-v3.py':'tools/run-dfine-windows-dev-v4.py',
    'tools/run-dfine-windows-training-v9.py':'tools/run-dfine-windows-training-v12.py',
    'mnc_harness/dfine_windows_training_contract_v9.py':'mnc_harness/dfine_windows_training_contract_v12.py',
    '2b7e12a55d5f19b22d9d313d0a1bec817188cebee4c9c5c0d420af22c4d9a56b':'5a76da2320ea45f6ecc49c250d9723873b45df85168fcbf8be5a294c1fbdcae1',
    '56ca68423d3194fc0f4fd3a2a217673494a589f038a6125a70a2c05186c637c4':'51c5703ce0f8a53e312d796f025638525c031d7ac351d20538b4788ad7c90209',
    'reviewed_windows_dfine_V9_completed_DEV175_v3':'reviewed_windows_dfine_V12_completed_DEV175_v4',
    'qa-output/dfine-windows-training-v9':'qa-output/dfine-windows-training-v12'}
_seen=set()
class _Bindings(_ast.NodeTransformer):
    def visit_Constant(self,node):
        if type(node.value) is str and node.value in _changes:
            _seen.add(node.value);return _ast.copy_location(_ast.Constant(_changes[node.value]),node)
        return node
_tree=_Bindings().visit(_ast.parse(_raw));_ast.fix_missing_locations(_tree)
if _seen!=set(_changes):raise ValueError('dfine_windows_dev_fixed_V3_binding_shape_changed')
exec(compile(_tree,str(_base),'exec'),globals())
RUNTIME_SOURCE_SHA='1955ffa06c1f727d8a4494b88d29fe9c0efb9d394de7a1472ff5346bab4a0ba5'
LIMITS['job_memory_max_bytes']=16*1024**3
DEPENDENCIES.update(parent_guard='profiles/dfine-windows-training-v11/mnc_harness/dfine_windows_parent_guard.py',
    runtime_profile='profiles/dfine-windows-training-v10/mnc_harness/dfine_windows_runtime.py')
FIXED_DEPENDENCIES.update(parent_guard='350dd0f67785e784cbc1b3df685f6b2788fe11d8321e1172edd44797231f6983',
    runtime_profile=RUNTIME_SOURCE_SHA)
FIXED_CONTROL_SOURCES['parent_guard']=FIXED_DEPENDENCIES['parent_guard']
