"""One closed446 receipt triggers the exact matched downstream preparation."""
from pathlib import Path
import hashlib
import json
import os
import sys
import time

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from mnc_harness.reviewed_phase_handoff_v1 import pin
from mnc_harness.surface7b_expansion446_followup_v1 import prepare
from mnc_harness.surface7b_expansion446_v1 import canonical


def main():
    out=ROOT/'qa-output/surface7b-expanded-lastnorm446-v1'
    claim=out/'matched-downstream-preparation-once-claim-v1.json'
    implementation=pin(ROOT/'mnc_harness/surface7b_expansion446_followup_v1.py')
    with claim.open('xb')as h:h.write(canonical({'pid':os.getpid(),'state':'one_exact_receipt_waiter_no_ML',
        'implementation':implementation,'no_GPU_context':True,'side_agent_calls':0}))
    terminal=out/'preworker-reentry-completion-v1.json'
    while not terminal.exists():
        if (out/'STOP').exists():
            result={'state':'STOP_before_matched_preparation','new_ML':0};break
        time.sleep(1)
    else:
        if pin(implementation['path'])!=implementation:raise ValueError('followup_source_changed')
        closed=json.loads(terminal.read_bytes())
        if closed.get('cleanup',{}).get('cleanup_verified') is not True or not closed.get('actual_receipt'):
            result={'state':'incomplete_parent_preserved_no_next_ML','terminal':pin(terminal)}
        else:
            actual=json.loads(Path(closed['actual_receipt']['path']).read_bytes())
            if actual.get('state')=='complete_trained_final446_unscored':
                result={'state':'actual_closed446_automatically_prepared_next_matched_inputs',
                    'actual_closed_parent':closed['actual_receipt'],'preparation':prepare(ROOT,closed['actual_receipt'])}
            else:
                result={'state':'actual_incomplete446_preserved_no_blind_retry_or_performance_zero',
                    'actual_receipt':closed['actual_receipt'],'next_ML_started':False}
    with (out/'matched-downstream-preparation-transition-v1.json').open('xb')as h:h.write(canonical(result))
    print(json.dumps(result));return 0


if __name__=='__main__':
    raise SystemExit(main())
