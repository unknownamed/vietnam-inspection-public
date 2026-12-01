"""Same normal TRAIN from separately qualified1000; shared resnapshot guard."""
from __future__ import annotations
import hashlib,re
from pathlib import Path
_path=Path(__file__).with_name('dfine_windows_training_contract_v12.py');_raw=_path.read_bytes()
if hashlib.sha256(_raw).hexdigest()!='51c5703ce0f8a53e312d796f025638525c031d7ac351d20538b4788ad7c90209':
    raise ValueError('dfine_windows_train_fixed_V12_contract_changed')
exec(compile(_raw,str(_path),'exec'),globals())
_fixed.STAGE_ROOT='runtime/dfine-windows-training-v13'
_fixed.PURPOSE='reviewed_same_run_qualified1000_normal_continuation_v13'
_fixed.SOURCES.update(contract='mnc_harness/dfine_windows_training_contract_v13.py',
    worker='mnc_harness/adapters/dfine_windows_training_worker_v13.py',parent='tools/run-dfine-windows-training-v13.py',
    parent_guard='profiles/dfine-windows-training-v13/mnc_harness/dfine_windows_parent_guard.py',
    frozen_v12_contract='mnc_harness/dfine_windows_training_contract_v12.py',
    frozen_v12_worker='mnc_harness/adapters/dfine_windows_training_worker_v12.py',
    stopped1000_auditor='tools/audit-dfine-windows-stopped1000.py')
_fixed.FIXED_CONTROL_SOURCES.update(parent_guard='b4b911dffde809130b880266237f54952c2a1ca3d3fea5ff6a2b1908e9c9ce37',
    frozen_v12_contract='51c5703ce0f8a53e312d796f025638525c031d7ac351d20538b4788ad7c90209',
    frozen_v12_worker='6fc803b9444299341df6e904dfbfe624896f57b3b6cec73e74c1421d9024acc6',
    stopped1000_auditor='c71bf86578d033200760e309ea059e72004c3b4581ca9da01ab58ab1a492405f')
_old_registration=_fixed.registration


def registration(value):
    require(type(value) is dict and 'qualified1000_report' in value,'actual_qualified1000_registration_required')
    pin=value['qualified1000_report'];previous.evidence_pin(pin)
    require(Path(pin['path']).parent==Path('qa-output/dfine-windows-stopped1000-audit-v1')
        and re.fullmatch(r'[0-9a-f-]{36}\.json',Path(pin['path']).name) is not None,'fixed_qualified1000_report_path_required')
    _old_registration({k:v for k,v in value.items() if k!='qualified1000_report'});return value


_fixed.registration=registration
_fixed._validators=_fixed.build_validators()
for _name in ('native','snapshot','checkpoint_memory_lifecycle','validate_stage_parent_guard','validate_publication',
    'validate_stage_publication','validate_normal_measurements','classify'):
    setattr(_fixed,_name,_fixed._validators[_name])
for _name,_value in vars(_fixed).copy().items():
    if not _name.startswith('__') and _name not in ('PROJECT','_fixed'):globals()[_name]=_value
