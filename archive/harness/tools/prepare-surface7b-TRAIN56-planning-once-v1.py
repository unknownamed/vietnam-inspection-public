"""Root-only inert binding prep; exact already-closed audit, one future AI call."""
from pathlib import Path
import argparse
import json
import sys
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from mnc_harness.surface7b_train56_planning_once_v1 import HERE,AUDIT,pin,checked,save,require,source_check,qualify_audit


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--prepare',action='store_true')
    p.add_argument('--Root-reviewed',action='store_true');p.add_argument('--source-inventory-sha256');a=p.parse_args()
    if not a.prepare:return 0
    require(bool(a.Root_reviewed and a.source_inventory_sha256),'explicit_Root_review')
    ref=pin(HERE/'source-ready-inventory-v1.json');require(ref['sha256']==a.source_inventory_sha256,'exact_inventory')
    inventory=checked(ref);freeze=pin(AUDIT/'Root-source-freeze-v1.json')
    require(freeze['sha256']=='25900a3de3ce2dc25dd47a6c677456ea06184ae8b26f36d235ddf8c7baa30577','actual_audit_Rootfreeze')
    result_ref=pin(AUDIT/'audit-result-v1.json');completion_ref=pin(AUDIT/'owned-audit-completion-v1.json')
    require(result_ref['sha256']=='4fc2091e117d468f7d9fab649832f4ee83d7bbed0c9a6f3fcf0ff149cabbea34'
        and completion_ref['sha256']=='3453ff64a54b4171f2af75438aa6f4f18ef0a4d93f833470b0ab1aed44e007fa','actual_closed_audit_pins')
    analysis=pin(ROOT/'qa-output/surface7b-continued400-transition-v1/actual400-error-analysis-v1.json')
    score=pin(ROOT/'qa-output/surface7b-residual32-continued400-eval864-v1/Root-score-v1.json')
    require(analysis['sha256']=='cad2404f1311500106f15dd49997f720669eaeb9d124b6cc884c03641fd2ba88'
        and score['sha256']=='9218d7ae1b3d2069248db2cf0bc8e414aefbe26e51e6e4c682e870e2acf70860','actual_sameGT_and_geometry')
    binding={'schema_version':1,'purpose':'originalTRAIN56_audit_to_one_readonly_planning_call_v1',
        'review_state':'Root_reviewed_frozen','source_pins':inventory['source_pins']+inventory['reused_source_pins']+[ref],
        'native_registration':pin(HERE/'native-registration-metadata-v1.json'),
        'audit_source_freeze':freeze,'closed_audit_result':result_ref,'closed_audit_completion':completion_ref,
        'error_analysis':analysis,'actual400_score':score,'provider_calls_exact':1,'requested_model':'gpt-6.1-sol',
        'reasoning_effort':'high','timeout_seconds':300,'private_memory_MiB':4096,'coding_calls':0,
        'proposal_execution_authority':False,'new_model_or_optimizer_budget':0}
    source_check(binding);qualify_audit(checked(completion_ref),checked(result_ref),binding)
    require(not (HERE/'STOP').exists(),'STOP_before_binding')
    bp=save(HERE/'Root-planning-binding-v1.json',binding)
    print(json.dumps({'state':'Root_binding_prepared_no_provider_call','binding':bp,
        'execute_argv':[sys.executable,str(ROOT/'tools/run-owned-surface7b-TRAIN56-planning-once-v1.py'),
                        '--execute','--binding',bp['path'],'--binding-sha256',bp['sha256']]}))


if __name__=='__main__':main()
