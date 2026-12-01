"""New phase2 recipe contracts only; no Torch, pictures or old validation."""
import ast
from collections import Counter
from pathlib import Path
import unittest

SOURCE=Path(__file__).resolve().parents[1]/'tools/rtdetr-r18-focus-phase2-worker-v1.py'
TREE=ast.parse(SOURCE.read_text('utf-8'))
RUN=next(n for n in TREE.body if isinstance(n,ast.FunctionDef) and n.name=='run')


class Phase2Contract(unittest.TestCase):
    def test_actual_sampling_offsets_and_counts(self):
        loop=next(n for n in ast.walk(RUN) if isinstance(n,ast.For) and ast.unparse(n.target)=='step'
                  and ast.unparse(n.iter)=='range(UPDATES)')
        nodes=[n for n in loop.body if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name)
               and t.id in ('kind','ordinal') for t in n.targets)]
        code=compile(ast.Module(body=nodes,type_ignores=[]),str(SOURCE),'exec')
        visits={kind:[] for kind in ('positive','hard_negative','uniform_normal')}
        for step in range(800):
            values={'step':step};exec(code,values);visits[values['kind']].append(values['ordinal'])
        self.assertEqual({k:len(v)for k,v in visits.items()},{'positive':200,'hard_negative':400,'uniform_normal':200})
        self.assertEqual(visits['positive'],list(range(200,400)))
        self.assertEqual(visits['uniform_normal'],list(range(200,400)))
        self.assertEqual(visits['hard_negative'],list(range(400)))
        coverage=Counter(x%56 for x in range(400))
        self.assertEqual((len(coverage),min(coverage.values()),max(coverage.values())),(56,7,8))

    def test_full_grid_peak_is_one_tile_per_distinct_photo(self):
        nodes=[]
        for node in ast.walk(RUN):
            if isinstance(node,ast.Assign) and any(isinstance(t,ast.Name) and t.id in ('photo_peaks','hard') for t in node.targets):nodes.append(node)
            elif isinstance(node,ast.For) and ast.unparse(node.target)=='item' and ast.unparse(node.iter)=='mining':nodes.append(node)
        nodes.sort(key=lambda n:n.lineno)
        mining=[{'sample_id':f'{i:064x}','crop':[x,0,x+512,512],'score':.8 if x else .1}
                for i in range(499)for x in (0,410)]
        # The second tile is the true peak; a duplicate lower score must not
        # occupy another top250 slot, and equal peaks use lexicographic crop.
        mining.append({'sample_id':f'{0:064x}','crop':[820,0,1332,512],'score':.8})
        values={'mining':mining};exec(compile(ast.Module(body=nodes,type_ignores=[]),str(SOURCE),'exec'),values)
        self.assertEqual(len(values['photo_peaks']),499)
        self.assertEqual(len(values['hard']),250)
        self.assertEqual(len({x['sample_id']for x in values['hard']}),250)
        self.assertTrue(all(x['crop']==[410,0,922,512]for x in values['hard']))

    def test_resume_precedes_mining_and_checkpoint_boundaries_are_absolute(self):
        calls=[n for n in ast.walk(RUN) if isinstance(n,ast.Call)]
        line=lambda name:min(n.lineno for n in calls if ast.unparse(n.func)==name)
        self.assertLess(line('backend.make_model'),line('optimizer.load_state_dict'))
        self.assertLess(line('optimizer.load_state_dict'),line('torch.set_rng_state'))
        self.assertLess(line('torch.cuda.set_rng_state_all'),line('model.eval'))
        self.assertEqual(sum(ast.unparse(n.func)=='photo' for n in calls),1+1) # one mining photo and training tensor helper
        self.assertTrue(any(isinstance(n,ast.Tuple) and [ast.literal_eval(x)for x in n.elts]==[800,1000,1400]
                            for n in ast.walk(RUN) if isinstance(n,ast.Tuple) and all(isinstance(x,ast.Constant)for x in n.elts)))


if __name__=='__main__':unittest.main()
