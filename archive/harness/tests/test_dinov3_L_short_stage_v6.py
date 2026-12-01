"""New single-use L483 stage gates only; no model, SSH or old-suite reruns."""
from copy import deepcopy
import ast,hashlib,importlib.util,sys,unittest
from pathlib import Path
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[1]
PATH=ROOT/'tools/run-lab-dinov3-L-short-stage-v6.py'
spec=importlib.util.spec_from_file_location('_test_L_short6',PATH)
m=importlib.util.module_from_spec(spec);sys.modules[spec.name]=m;spec.loader.exec_module(m)

class OneStageGateTests(unittest.TestCase):
    def setUp(self):
        predecessor={'folder':'/tmp/exact-original-final','pointer_sha256':'a'*64,'payload_sha256':m.PAYLOAD}
        self.c={'recovery483':{'predecessor':predecessor}}
        row={'attempt_id':m.FAILED,'outcome':'failed','status':'finished','cleanup_verified':True,'elapsed_wall_seconds':91.09400000001187,
             'report_sha256':m.OUTER[1],'progress':None,'checkpoint_sha256':None,'predecessor_progress':deepcopy(m.PROGRESS),'predecessor_sha256':m.PAYLOAD}
        self.ledger={'active':None,'run_id':m.RUN,'attempts':[{'preserved_row':i} for i in range(6)]+[row],
                     'elapsed_wall_seconds':3777.5780000000377,'tips':{'final':{'progress':deepcopy(m.PROGRESS),'checkpoint_sha256':m.PAYLOAD}}}
        self.registration={'run_id':m.RUN,'unchanged_original_registration':True}
        self.tips={'final':{'predecessor':predecessor,'final_head':None}}
        self.pins={'LEDGER_SHA':m.sha(m.canonical(self.ledger)),'REGISTRATION_SHA':m.sha(m.canonical(self.registration)),'TIPS_SHA':m.sha(m.canonical(self.tips))}
    def allowed(self,*,refresh_pins=False):
        pins=deepcopy(self.pins)
        if refresh_pins:pins.update(LEDGER_SHA=m.sha(m.canonical(self.ledger)),REGISTRATION_SHA=m.sha(m.canonical(self.registration)),TIPS_SHA=m.sha(m.canonical(self.tips)))
        with patch.multiple(m,**pins):return m.stage_allowed(self.c,self.ledger,self.registration,self.tips)
    def test_exact_single_use_prefix_allowed(self):self.assertTrue(self.allowed())
    def test_changed_historic_row_rejected_by_full_prefix(self):
        self.ledger['attempts'][0]['preserved_row']=99;self.assertFalse(self.allowed())
    def test_second_invocation_after_reservation_rejected(self):
        self.ledger['attempts'].append({'status':'reserved'});self.ledger['active']={'new_attempt':True};self.assertFalse(self.allowed())
    def test_second_invocation_after_clean_paused_chunk_rejected(self):
        self.ledger['attempts'][-1]['outcome']='paused';self.assertFalse(self.allowed(refresh_pins=True))
    def test_failed_cost_not_zeroed(self):
        self.ledger['attempts'][-1]['elapsed_wall_seconds']=0;self.assertFalse(self.allowed(refresh_pins=True))
    def test_cumulative_cost_not_reset(self):
        self.ledger['elapsed_wall_seconds']=91.09400000001187;self.assertFalse(self.allowed(refresh_pins=True))
    def test_unknown_cleanup_rejected(self):
        self.ledger['attempts'][-1]['cleanup_verified']=None;self.assertFalse(self.allowed(refresh_pins=True))
    def test_failed_row_cannot_claim_new_progress(self):
        self.ledger['attempts'][-1]['progress']=deepcopy(m.PROGRESS);self.assertFalse(self.allowed(refresh_pins=True))
    def test_previous_payload_not_rewound(self):
        self.ledger['attempts'][-1]['predecessor_sha256']='b'*64;self.assertFalse(self.allowed(refresh_pins=True))
    def test_previous_cursor_not_rewound(self):
        self.ledger['attempts'][-1]['predecessor_progress']['optimizer_steps']=426;self.assertFalse(self.allowed(refresh_pins=True))
    def test_wrong_report_not_accepted(self):
        self.ledger['attempts'][-1]['report_sha256']='c'*64;self.assertFalse(self.allowed(refresh_pins=True))
    def test_other_run_rejected(self):
        self.registration['run_id']='other';self.assertFalse(self.allowed(refresh_pins=True))
    def test_wrong_tip_payload_rejected(self):
        self.ledger['tips']['final']['checkpoint_sha256']='d'*64;self.assertFalse(self.allowed(refresh_pins=True))
    def test_partial_head_not_promoted_to_final_head(self):
        self.tips['final']['final_head']={'false_complete':True};self.assertFalse(self.allowed(refresh_pins=True))
    def test_no_automatic_loop_or_generic_execute_flag(self):
        tree=ast.parse(PATH.read_bytes());main=next(v for v in tree.body if isinstance(v,ast.FunctionDef) and v.name=='main')
        self.assertFalse(any(isinstance(v,(ast.For,ast.While)) for v in ast.walk(main)))
        constants={v.value for v in ast.walk(main) if isinstance(v,ast.Constant) and isinstance(v.value,str)}
        self.assertIn('--execute-one-chunk',constants);self.assertNotIn('--execute',constants)
    def test_locked_gate_is_replaced_with_strict_single_prefix(self):
        tree=ast.parse(PATH.read_bytes());prepare=next(v for v in tree.body if isinstance(v,ast.FunctionDef) and v.name=='prepare')
        strings=[v.value for v in ast.walk(prepare) if isinstance(v,ast.Constant) and isinstance(v.value,str)]
        self.assertIn('stage_allowed(c,ledger,registration,tips)',strings)
        self.assertIn('prior_failure_or_owner_requires_reviewed_recovery',strings)
        self.assertEqual(hashlib.sha256((ROOT/'tools/lab-dinov3-L-train-v2.py').read_bytes()).hexdigest(),'26143050faf33f2e89703edb52503f5714ce84860e40f0175e384ec671697417')

if __name__=='__main__':unittest.main()
