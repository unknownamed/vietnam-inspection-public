"""Actual completed V13 admission; original DEV175/clean157 math and policy."""
from __future__ import annotations
import ast as _ast
import hashlib as _hashlib
from pathlib import Path as _Path

_source=_Path(__file__).with_name('dfine_windows_evaluation_v4.py')
_source_raw=_source.read_bytes()
if _hashlib.sha256(_source_raw).hexdigest()!='83ad241541b47e6e305f1c794a0175406485a62c933ac920ffca3a3d02b03da5':
    raise ValueError('dfine_windows_dev_fixed_V4_contract_changed')
_retarget={
    'runtime/dfine-windows-dev-v4':'runtime/dfine-windows-dev-v5',
    'mnc_harness/dfine_windows_evaluation_v4.py':'mnc_harness/dfine_windows_evaluation_v5.py',
    'mnc_harness/adapters/dfine_windows_prediction_worker_v4.py':'mnc_harness/adapters/dfine_windows_prediction_worker_v5.py',
    'tools/run-dfine-windows-dev-v4.py':'tools/run-dfine-windows-dev-v5.py',
    'tools/run-dfine-windows-training-v12.py':'tools/run-dfine-windows-training-v13.py',
    'mnc_harness/dfine_windows_training_contract_v12.py':'mnc_harness/dfine_windows_training_contract_v13.py',
    '5a76da2320ea45f6ecc49c250d9723873b45df85168fcbf8be5a294c1fbdcae1':'e6e02251b46a434e5270482a8d029fde7703b99835f025089f36e12bba2e0d0b',
    '51c5703ce0f8a53e312d796f025638525c031d7ac351d20538b4788ad7c90209':'20af1460458a5ae206935a937295c89b01e805c69a05a3b20060eaf5f828578e',
    'reviewed_windows_dfine_V12_completed_DEV175_v4':'reviewed_windows_dfine_V13_completed_DEV175_v5',
    'qa-output/dfine-windows-training-v12':'qa-output/dfine-windows-training-v13',
    'profiles/dfine-windows-training-v11/mnc_harness/dfine_windows_parent_guard.py':'profiles/dfine-windows-training-v13/mnc_harness/dfine_windows_parent_guard.py',
    '350dd0f67785e784cbc1b3df685f6b2788fe11d8321e1172edd44797231f6983':'b4b911dffde809130b880266237f54952c2a1ca3d3fea5ff6a2b1908e9c9ce37'}
_retarget_seen=set()
class _Retarget(_ast.NodeTransformer):
    def visit_Constant(self,node):
        if type(node.value) is str and node.value in _retarget:
            _retarget_seen.add(node.value)
            return _ast.copy_location(_ast.Constant(_retarget[node.value]),node)
        return node
_source_tree=_Retarget().visit(_ast.parse(_source_raw));_ast.fix_missing_locations(_source_tree)
if _retarget_seen!=set(_retarget):raise ValueError('dfine_windows_dev_fixed_V4_contract_shape_changed')
exec(compile(_source_tree,str(_source),'exec'),globals())
