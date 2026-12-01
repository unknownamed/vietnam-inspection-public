"""Frozen V10 contract with the runtime's four-field host heartbeat schema.

The failed suspended V10 attempt remains failed and immutable. No resource,
model, RNG, input, update target or scoring policy changes in this adapter.
"""
from __future__ import annotations
from pathlib import Path
from mnc_harness import dfine_windows_training_contract_v9 as pinned
PROJECT=Path(__file__).resolve().parents[1]
BASE=('mnc_harness/dfine_windows_training_contract_v10.py','c1f9b0eda49b2bbd5925811f6b125938bc5e2b438da67459ff8e592e3274372c')
_fixed=pinned.verified_module(*BASE,'_v11_frozen_V10_contract')
_fixed.STAGE_ROOT='runtime/dfine-windows-training-v11'
_fixed.PURPOSE='reviewed_same_run_stopped950_host_schema_continuation_v11'
_fixed.SOURCES.update(contract='mnc_harness/dfine_windows_training_contract_v11.py',
    worker='mnc_harness/adapters/dfine_windows_training_worker_v11.py',parent='tools/run-dfine-windows-training-v11.py',
    parent_guard='profiles/dfine-windows-training-v11/mnc_harness/dfine_windows_parent_guard.py',
    frozen_v10_contract=BASE[0],frozen_v10_worker='mnc_harness/adapters/dfine_windows_training_worker_v10.py',
    frozen_v10_parent='tools/run-dfine-windows-training-v10.py')
_fixed.FIXED_CONTROL_SOURCES.update(parent_guard='350dd0f67785e784cbc1b3df685f6b2788fe11d8321e1172edd44797231f6983',
    frozen_v10_contract=BASE[1],frozen_v10_worker='9153aebcb1eb13129fa9b7d5adfa2ce7d8ca7b5005a99b13cb6aa4ec3013b7c0',
    frozen_v10_parent='d91ef7d75a3f581a1cb0fe7ed7446006bdd33ec08668a72b3362e402dc275c0b')
_fixed._validators=_fixed.build_validators()
for _name in ('native','snapshot','checkpoint_memory_lifecycle','validate_stage_parent_guard','validate_publication',
    'validate_stage_publication','validate_normal_measurements','classify'):
    setattr(_fixed,_name,_fixed._validators[_name])
for _name,_value in vars(_fixed).copy().items():
    if not _name.startswith('__') and _name not in ('BASE','PROJECT','_fixed'):globals()[_name]=_value

FAILED_V10={
    'attempt':{'path':'qa-output/dfine-windows-training-v10/00000000-0000-4000-8000-2e3cca4a6bcd-attempt.json',
        'sha256':'683b4f48fd700db8aac274d69e54af3985e27f5b4b4de00ee6cb8d20790381f0'},
    'stage':{'path':'qa-output/dfine-windows-training-v10/00000000-0000-4000-8000-7df420770187.json',
        'sha256':'384888e5cd6ca25478187f01479faef5e946d899bf484daacaacaadb7c2c53bd'},
    'ledger':{'path':'runtime/dfine-windows-training-v10/run.json',
        'sha256':'e3743ff18965a23112d53b2ef05bbc7a89dcf095fb2f0afc18b027d8c1dad245'}}


def preserve_failed_v10(context):
    records={role:context['mc'].parse(context['mc'].bounded_raw(PROJECT/pin['path'],pin['sha256'],4*1024**2))
        for role,pin in FAILED_V10.items()}
    stage=records['stage'];attempt=records['attempt'];ledger=records['ledger']
    require(stage.get('execution_attempted') is False and stage.get('gpu_queried') is False
        and stage.get('gpu_used') is None and stage.get('cleanup_verified') is True
        and stage.get('gpu_cleanup_verified') is True and stage.get('post_gpu_all_owned_members_absent') is True
        and type(stage.get('remaining_processes')) is int and stage['remaining_processes']==0
        and stage.get('elapsed_wall_seconds')==0.8900000000139698
        and ledger.get('state')=='blocked' and ledger['attempts'][-1]['report']['sha256']==FAILED_V10['attempt']['sha256']
        and attempt.get('state')=='not_qualified' and attempt.get('gpu_report',{}).get('sha256')==FAILED_V10['stage']['sha256'],
        'original_suspended_V10_failure_cost_and_cleanup_required')
    for pin in FAILED_V10.values():context['source_pins'][str(PROJECT/pin['path'])]=pin['sha256']
    context['history_anchor']['original_V10_suspended_host_schema_failure']={
        'reports':FAILED_V10,'original_elapsed_wall_seconds':attempt['elapsed_wall_seconds'],
        'stage_elapsed_wall_seconds_included':stage['elapsed_wall_seconds'],'stage_cost_not_counted_twice':True,
        'resumed_or_model_execution':False,'original_failed_state_rewritten':False,
        'cause':'runtime_available_commit_field_missing_from_exact_guard_host_schema',
        'actual_heartbeat_values_not_retained_before_validation_failure':True}
    return context
