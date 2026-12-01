"""Changed phase2 checkpoint contracts only; no ML or old test execution."""
import ast
from collections import Counter
import importlib.util
import math
from pathlib import Path
import random
import unittest

ROOT=Path(__file__).resolve().parents[1]
definition=importlib.util.spec_from_file_location('r18_eval_pure_fixture',ROOT/'tests/test_rtdetr_focus_eval_contract_v1.py')
fixture_module=importlib.util.module_from_spec(definition);definition.loader.exec_module(fixture_module)
source=ROOT/'tools/rtdetr-r18-focus-phase2-eval-worker-v1.py'
tree=ast.parse(source.read_text('utf-8'))
nodes=[n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name in ('require','checkpoint_state')]
namespace={'Counter':Counter,'math':math,'random':random}
exec(compile(ast.Module(body=nodes,type_ignores=[]),str(source),'exec'),namespace)
PLAN={'initialization':{'checkpoint':{'sha256':'CP600'},'prior_worker':{'sha256':'worker600'},
                        'prior_plan':{'sha256':'plan600'}}}


def phase2_fixture():
    torch,np,value,result,model=fixture_module.fixture()
    value.update(completed_updates=1400,next_cursor=1400,phase_cursor=800,optimizer_RNG_inherited=True,
                 inherited_GPU_updates=600,optimizer_RNG_restore_verified_before_mining=True,
                 prior_checkpoint={'sha256':'CP600'},prior_phase_metadata={'worker_sha256':'worker600',
                 'plan_sha256':'plan600','run_id':'trajectory'},training_trajectory_id='trajectory')
    value['optimizer']['encoder.weight']['step']=fixture_module.Tensor(1400,())
    value['optimizer']['decoder.denoising_class_embed.weight']['step']=fixture_module.Tensor(400,())
    phase=[]
    for index in range(800):
        kind=('positive','hard_negative','uniform_normal','hard_negative')[index%4]
        phase.append({'step':601+index,'phase_step':index+1,'kind':kind,'sample_id':f'{index:064x}',
                      'crop':[0,0,512,512],'target_id':'target-'+str((200+index//4)%56) if kind=='positive' else None})
    value['exposures']+=phase;value['phase_exposures']=phase
    value['prior_mining']=value['mining']
    value['mining']=[{'sample_id':f'{photo:064x}','score':.1,'crop':[tile*16,0,tile*16+512,512]}
                     for photo in range(499)for tile in range(30)]
    return torch,np,value,result,model


class Phase2EvalContract(unittest.TestCase):
    def test_qualified_absolute1400_and_distinct_all_grid_mining(self):
        torch,np,value,result,model=phase2_fixture()
        proof=namespace['checkpoint_state'](torch,np,value,result,PLAN,model)
        self.assertEqual((proof['completed_updates'],proof['phase_exposures'],proof['prior_exposures']), (1400,800,600))
        self.assertEqual((proof['mining'],proof['prior_mining']), (14970,499))
        self.assertEqual(proof['AdamW_step_distribution'],{400:1,1400:1})
        self.assertTrue(proof['prior600_preserved_by_training_lineage'])
        self.assertFalse(proof['prior600_independent_byte_equality_measured'])
        value['mining'][1]['crop']=value['mining'][0]['crop']
        with self.assertRaisesRegex(ValueError,'TRAIN_exposure_counts_invalid'):
            namespace['checkpoint_state'](torch,np,value,result,PLAN,model)

    def test_phase_cursor_and_inherited_state_cannot_be_phase1(self):
        for field,bad in [('phase_cursor',799),('optimizer_RNG_inherited',False),('completed_updates',600)]:
            with self.subTest(field=field):
                torch,np,value,result,model=phase2_fixture();value[field]=bad
                with self.assertRaisesRegex(ValueError,'complete_training_state_required'):
                    namespace['checkpoint_state'](torch,np,value,result,PLAN,model)


if __name__=='__main__':unittest.main()
