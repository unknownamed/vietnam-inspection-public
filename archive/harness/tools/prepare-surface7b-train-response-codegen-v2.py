"""Root-reviewed one-file diagnostic coding binding; no AI or model execution."""
from pathlib import Path
import argparse
import json
import sys
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from mnc_harness.surface7b_train_response_codegen_v2 import HERE,pin,checked,save,require,source_check


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--prepare',action='store_true')
    p.add_argument('--Root-reviewed',action='store_true');p.add_argument('--source-inventory-sha256');a=p.parse_args()
    if not a.prepare:return 0
    require(bool(a.Root_reviewed and a.source_inventory_sha256),'explicit_Root_reviewed_codegen')
    ip=pin(HERE/'source-ready-inventory-v1.json');require(ip['sha256']==a.source_inventory_sha256,'reviewed_codegen_inventory')
    inventory=checked(ip)
    prior=checked(pin(ROOT/'qa-output/surface7b-TRAIN56-planning-once-v1/Root-planning-binding-v1.json'))
    registration=checked(pin(HERE/'seed-registration-v1.json'))
    sources=inventory['source_pins']+inventory['reused_source_pins']+[ip]
    require(len({r['path'] for r in sources})==len(sources),'unique_codegen_sources')
    binding={**prior,'purpose':'one_originalTRAIN_paired_response_diagnostic_codegen_data_only_v1',
        'review_state':'Root_reviewed_frozen','source_pins':sources,
        'accepted_planner_proposal':registration['accepted_original_proposal'],
        'reviewed_coding_method':registration['reviewed_coding_method'],
        'diagnostic_contract':registration['diagnostic_contract'],
        'scientific_review':pin(ROOT/'qa-output/surface7b-TRAIN56-planning-once-v1/Root-scientific-review-next-diagnostic-v1.json'),
        'seed':{k:registration[k] for k in ('root','allowed_files','expected_fingerprint')},
        'reasoning_effort':'medium','provider_calls_exact':0,'coding_calls':1,'coding_request_limit':1,
        'proposal_execution_authority':False,'candidate_execution_authority':False}
    source_check(binding);require(not (HERE/'STOP').exists(),'STOP_before_codegen_binding')
    ref=save(HERE/'Root-codegen-binding-v1.json',binding)
    print(json.dumps({'state':'Root_codegen_binding_prepared_AI_model_calls0','binding':ref,
        'execute_argv':[sys.executable,str(ROOT/'tools/run-owned-surface7b-train-response-codegen-v2.py'),
                        '--execute','--binding',ref['path'],'--binding-sha256',ref['sha256']]}))


if __name__=='__main__':main()
