"""Root reviewed-source binding for the one currently active400 evaluation."""
from pathlib import Path
import argparse
import hashlib
import json
import os
import sys
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from mnc_harness.surface7b_continued400_transition_v1 import HERE,EVAL,checked,pin,require,save,source_check,process_identity,verify_closed


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--prepare',action='store_true')
    p.add_argument('--Root-reviewed',action='store_true');p.add_argument('--parent-pid',type=int)
    p.add_argument('--source-inventory-sha256');a=p.parse_args()
    if not a.prepare:return 0
    require(bool(a.Root_reviewed and a.parent_pid and a.source_inventory_sha256),'Root_reviewed_metadata_optin')
    inventory_path=HERE/'source-ready-inventory-v3.json';iref=pin(inventory_path)
    require(iref['sha256']==a.source_inventory_sha256,'reviewed_inventory_SHA');inventory=checked(iref)
    witness_ref=pin(HERE/'existing-parent-readonly-witness-v1.json')
    require(witness_ref['sha256']=='8654a1eed38eb3af3449fff056e72c2098416434c6860cd49a2425714cdfda8d','original_active_parent_witness')
    witness=checked(witness_ref);identity=witness['identity'];own=process_identity(os.getpid())
    require(witness['active_at_observation'] is True and identity['pid']==a.parent_pid
            and identity['owner_sid']==own['owner_sid'],'observed_sameowner_existing_parent')
    parent=process_identity(a.parent_pid)
    if parent is not None:
        require(all(parent[k]==identity[k] for k in identity),'same_parent_start_not_PIDreuse')
    freeze_ref=pin(EVAL/'Root-source-freeze-v1.json')
    require(freeze_ref['sha256']=='a49d061cee0c6670555af3000376d3dc4e84c313a8cdf880329d90186850bd13','actual400_execution_freeze')
    prepared_path=ROOT/'runtime/surface7b-residual32-continued400-eval864-v1/prepared.json'
    prepared_ref=pin(prepared_path);require(prepared_ref['sha256']=='b275098bcd503b3bf2b2b72fe741fbe83984476973050a72b8daf615a6a97be1','actual_existing_prepared_receipt')
    prepared=checked(prepared_ref);job='00000000-0000-4000-8000-66f16e08fc33'
    require(prepared['job_id']==prepared['spec']['job_id']==job and prepared['freeze']['sha256']==freeze_ref['sha256'],'same_existing_job')
    # Root independently checked this observed PID's exact runner --execute argv;
    # capture its immutable SID/start here, never discover or stop other workers.
    sources=inventory['source_pins']+inventory['reused_source_pins']+[iref]
    binding={'schema_version':1,'purpose':'finite_existing400_eval_to_score_to_preparation_v1',
        'review_state':'Root_reviewed_frozen','source_pins':sources,'evaluation_job_id':job,
        'evaluation_report_path':str(EVAL/(job+'.json')),'evaluation_source_freeze':freeze_ref,
        'head_binding_sha256':'6fec317138ad5dad3abce4193e53efbaa66d610293f8e44887f84c99c3fe12a4',
        'existing_parent_identity':identity,'original_parent_witness':witness_ref,
        'existing_prepared_receipt':prepared_ref,'planning_transport':{'execution_enabled':False,
            'reason':'First necessary nextjob is deterministic actualsavedscore erroranalysis; no paidAI needed to partition errors. Existing transport optin is implemented for separatelyfrozen planning configuration.'},
        'only_existing_frozen_commands':True,'full_independent_development_cycle_complete':False}
    if parent is None or parent['active'] is False:
        if parent is not None:require(parent['exit_code']==0,'existing_parent_natural_exit')
        # Same one-shot consumer works after natural closure as well; never rerun
        # existing ML merely to demonstrate a transition.
        report=checked(pin(EVAL/(job+'.json')));verify_closed(report,binding)
    source_check(binding);HERE.mkdir(exist_ok=True);ref=save(HERE/'Root-transition-binding-v1.json',binding)
    print(json.dumps({'state':'Root_reviewed_transition_binding_prepared_no_execution','binding':ref,
        'execute_argv':[sys.executable,str(ROOT/'tools/run-owned-surface7b-continued400-transition-v1.py'),'--execute','--binding',ref['path'],'--binding-sha256',ref['sha256']]}))


if __name__=='__main__':main()
