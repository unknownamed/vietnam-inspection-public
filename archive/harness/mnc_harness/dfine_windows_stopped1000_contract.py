"""Fixed V12 native validators with bounded same-Job membership resnapshot."""
from __future__ import annotations
import ast,hashlib
from pathlib import Path
_path=Path(__file__).with_name('dfine_windows_training_contract_v12.py');_raw=_path.read_bytes()
if hashlib.sha256(_raw).hexdigest()!='51c5703ce0f8a53e312d796f025638525c031d7ac351d20538b4788ad7c90209':
    raise ValueError('dfine_windows_train_fixed_V12_contract_changed')
exec(compile(_raw,str(_path),'exec'),globals())
_fixed.STAGE_ROOT='runtime/dfine-windows-stopped1000-audit-v1'
_fixed.PURPOSE='reviewed_stopped1000_CPU_only_audit_after_owned_membership_race'
_fixed.SOURCES.update(contract='mnc_harness/dfine_windows_stopped1000_contract.py',
    worker='mnc_harness/adapters/dfine_windows_stopped1000_worker.py',parent='tools/audit-dfine-windows-stopped1000.py',
    parent_guard='profiles/dfine-windows-training-v13/mnc_harness/dfine_windows_parent_guard.py',
    frozen_v12_contract='mnc_harness/dfine_windows_training_contract_v12.py',
    frozen_v12_worker='mnc_harness/adapters/dfine_windows_training_worker_v12.py')
_fixed.FIXED_CONTROL_SOURCES.update(parent_guard='b4b911dffde809130b880266237f54952c2a1ca3d3fea5ff6a2b1908e9c9ce37',
    frozen_v12_contract='51c5703ce0f8a53e312d796f025638525c031d7ac351d20538b4788ad7c90209',
    frozen_v12_worker='6fc803b9444299341df6e904dfbfe624896f57b3b6cec73e74c1421d9024acc6')
_fixed._validators=_fixed.build_validators()
for _name in ('native','snapshot','checkpoint_memory_lifecycle','validate_stage_parent_guard','validate_publication',
    'validate_stage_publication','validate_normal_measurements','classify'):
    setattr(_fixed,_name,_fixed._validators[_name])
for _name,_value in vars(_fixed).copy().items():
    if not _name.startswith('__') and _name not in ('PROJECT','_fixed'):globals()[_name]=_value
