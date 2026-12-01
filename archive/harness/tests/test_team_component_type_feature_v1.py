"""Source-ready bounded fake/AST fixture. No geometry/model/application imports.

Root must run the exact pinned fixture raw in an owned OS Job. These checks do
not qualify CUDA reduction, native geometry ABI or actual product type quality.
"""
import ast
import hashlib
import json
from pathlib import Path
import unittest

ROOT=Path(__file__).resolve().parents[1]
PINS={
 'helper':('mnc_harness/team_component_type_feature_v1.py','c90001b6a852181bc4cef78a2135d1d6b16d0b8b24051aee5a79dec73c2c9e59',19292),
 'worker':('tools/team-amf-anmf-warm-worker-v8.py','f23bc3dc5226249f6b64bc3fc7ffbe12b94ab5a79d207b3bd505199cfa85b157',21407),
 'worker7':('tools/team-amf-anmf-warm-worker-v7.py','cb7f5470667d8faa5fe7625ba73b147f44b8a174f637ac8edcc2aba7d51d2dc0',18887),
 'notebook':('runtime/team-reference-fallback-v1/code/github/0236cdbe858198c932163088921d3859c531c73e/notebooks/06_engine_and_app.ipynb','323b3ef56eeaaf487e83f2d2bfd153fef829185a652fe2c2347ef9ff05772973',33056),
}


def checked(name):
    relative,sha,size=PINS[name];p=ROOT/relative;before=p.stat()
    with p.open('rb')as stream:raw=stream.read(size+1)
    after=p.stat()
    assert (before.st_dev,before.st_ino,before.st_size,before.st_mtime_ns)==(after.st_dev,after.st_ino,after.st_size,after.st_mtime_ns)
    assert len(raw)==size and hashlib.sha256(raw).hexdigest()==sha
    return raw


def tree(name):
    return ast.parse(checked(name),filename=str(ROOT/PINS[name][0]))


def function(parsed,name):
    rows=[n for n in ast.walk(parsed)if isinstance(n,(ast.FunctionDef,ast.AsyncFunctionDef))and n.name==name]
    assert len(rows)==1
    return rows[0]


def original_detect_tree():
    value=json.loads(checked('notebook'));cell=ast.parse(''.join(value['cells'][2]['source']))
    source=[n.value for n in cell.body if isinstance(n,ast.Assign)and any(isinstance(t,ast.Name)and t.id=='DETECT_SRC'for t in n.targets)]
    assert len(source)==1
    return ast.parse(ast.literal_eval(source[0]))


def closed_functions(*names):
    parsed=tree('helper');nodes=[function(parsed,name)for name in names]
    assert not any(isinstance(n,(ast.Import,ast.ImportFrom,ast.Global,ast.Nonlocal))for node in nodes for n in ast.walk(node))
    namespace={}
    # Compile the selected nodes from the SAME raw bytes checked above. No file
    # reopening, importloader, constructor, numerical package or model operation.
    exec(compile(ast.fix_missing_locations(ast.Module(body=nodes,type_ignores=[])),str(ROOT/PINS['helper'][0]),'exec'),namespace)
    return namespace


class Vector:
    def __init__(self,values):self.values=values
    def max(self):return max(self.values)


class Mask:
    def __init__(self,values):self.values=values;self.shape=(len(values),len(values[0])if values else 0)
    def __getitem__(self,key):return self.values[key]


class Labels:
    def __init__(self,values):self.values=values
    def __eq__(self,value):return Mask([[v==value for v in row]for row in self.values])


class Grid:
    def __init__(self,values):self.values=values
    def __gt__(self,cut):return Mask([[v>cut for v in row]for row in self.values])
    def __getitem__(self,mask):return Vector([v for row,mrow in zip(self.values,mask.values)for v,m in zip(row,mrow)if m])


class FakeNP:
    @staticmethod
    def ones(shape):return [[1]*shape[1]for _ in range(shape[0])]
    @staticmethod
    def flatnonzero(row):return [i for i,v in enumerate(row)if v]


class FakeLabel:
    def __init__(self):self.structure=None
    def label(self,mask,structure):
        assert structure==[[1,1,1],[1,1,1],[1,1,1]];self.structure=structure
        h,w=mask.shape;labels=[[0]*w for _ in range(h)];count=0
        for y in range(h):
            for x in range(w):
                if mask.values[y][x]and not labels[y][x]:
                    count+=1;labels[y][x]=count;todo=[(y,x)]
                    while todo:
                        yy,xx=todo.pop()
                        for dy in(-1,0,1):
                            for dx in(-1,0,1):
                                ny,nx=yy+dy,xx+dx
                                if 0<=ny<h and 0<=nx<w and mask.values[ny][nx]and not labels[ny][nx]:
                                    labels[ny][nx]=count;todo.append((ny,nx))
        return Labels(labels),count


class NormalizeOriginal(ast.NodeTransformer):
    def visit_Name(self,node):
        if node.id=='P':return ast.copy_location(ast.Constant(14),node)
        if node.id=='shape_function':return ast.copy_location(ast.Name('shape_feats',node.ctx),node)
        return node


class ProducerSourceTests(unittest.TestCase):
    def test_shape8_body_is_original_without_geometry_approximation(self):
        expected=function(original_detect_tree(),'shape_feats')
        actual=function(tree('helper'),'shape_feats')
        self.assertEqual(ast.dump(ast.Module(body=expected.body,type_ignores=[]),include_attributes=False),
            ast.dump(ast.Module(body=actual.body,type_ignores=[]),include_attributes=False))

    def test_region_vector_body_preserves_original_GPU_mean_order(self):
        expected=function(original_detect_tree(),'region_vec');actual=function(tree('helper'),'_region_vec')
        left=NormalizeOriginal().visit(ast.Module(body=expected.body,type_ignores=[]))
        right=NormalizeOriginal().visit(ast.Module(body=actual.body,type_ignores=[]))
        self.assertEqual(ast.dump(left,include_attributes=False),ast.dump(right,include_attributes=False))

    def test_exactly_one_worker_backbone_forward_passes_its_features(self):
        parsed=tree('worker')
        forwards=[n for n in ast.walk(parsed)if isinstance(n,ast.Call)and isinstance(n.func,ast.Attribute)and n.func.attr=='forward_features']
        self.assertEqual(len(forwards),1)
        calls=[n for n in ast.walk(parsed)if isinstance(n,ast.Call)and isinstance(n.func,ast.Attribute)and n.func.attr=='produce']
        self.assertEqual(len(calls),1)
        self.assertEqual([a.id for a in calls[0].args[:4]],['features','grid','g','cut'])
        old=function(tree('worker7'),'query');new=function(parsed,'query')
        def semantic_assignment(node):
            return [n for n in node.body if isinstance(n,ast.Assign)and any(isinstance(t,ast.Name)and t.id=='mask'for t in n.targets)]
        self.assertEqual(ast.dump(semantic_assignment(old)[0],include_attributes=False),ast.dump(semantic_assignment(new)[0],include_attributes=False))

    def test_fake_diagonal_connectivity_strict_cut_and_peak_top5(self):
        candidates=closed_functions('_candidates')['_candidates'];label=FakeLabel()
        # The first two positive diagonal cells are one8-connected component.
        grid=Grid([[.9,0,0,0,.8,0,.8,0,.7,0,.6,0,.55],[0,.85,0,0,0,0,0,0,0,0,0,0,0]])
        _,count,selected=candidates(grid,.5,FakeNP,label)
        self.assertEqual(count,6);self.assertEqual(selected,[1,2,3,4,5])
        _,count,_=candidates(Grid([[.5,.49]]),.5,FakeNP,FakeLabel());self.assertEqual(count,0)

    def test_no_positive_component_means_no_selected_type_call(self):
        candidates=closed_functions('_candidates')['_candidates']
        _,count,selected=candidates(Grid([[0,0],[0,0]]),.5,FakeNP,FakeLabel())
        self.assertEqual((count,selected),(0,[]))

    def test_component_RLE_preserves_holes_and_disjoint_runs(self):
        encode=closed_functions('_rle')['_rle'];mask=Mask([[True,True,False,True],[False,False,False,False],[True,False,True,True]])
        actual=encode(mask,FakeNP)
        self.assertEqual(actual,[[0,0,2],[0,3,4],[2,0,1],[2,2,4]])
        restored=[[False]*4 for _ in range(3)]
        for y,start,end in actual:
            for x in range(start,end):restored[y][x]=True
        self.assertEqual(restored,mask.values)

    def test_both_candidate_loaders_compile_retained_raw_bytes(self):
        helper=tree('helper');worker=tree('worker')
        for parsed,variable in((helper,'raw'),(worker,'helper_raw')):
            rows=[n for n in ast.walk(parsed)if isinstance(n,ast.Call)and isinstance(n.func,ast.Name)and n.func.id=='compile'
                and isinstance(n.args[0],ast.Name)and n.args[0].id==variable]
            self.assertEqual(len(rows),1)
        self.assertFalse(any(isinstance(n,ast.Import)and any(a.name in('joblib','pickle','sklearn')for a in n.names)for n in ast.walk(helper)))

    def test_overlay_literal_and_no_public_probability_or_GT_policy(self):
        parsed=tree('helper');policy=next(n.value for n in parsed.body if isinstance(n,ast.Assign)and any(isinstance(t,ast.Name)and t.id=='POLICY'for t in n.targets))
        values={ast.literal_eval(k):v for k,v in zip(policy.keys,policy.values)}
        for key in('GT_input','public_probability','cause_inference'):self.assertIs(ast.literal_eval(values[key]),False)
        self.assertEqual(ast.literal_eval(values['extra_backbone_forwards']),0)
        self.assertIsNone(ast.literal_eval(values['type_qualification']))
        self.assertIn('runtime/team-type-geometry-runtime-v1/site',checked('helper').decode('utf-8'))


if __name__=='__main__':unittest.main()
