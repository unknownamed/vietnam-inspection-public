"""Completed V12 epoch40 only -> original DEV175/clean157 comparison.

No final report/config binding exists before actual2520/39920/cursor40,0 and
owned GPU+CPU cleanup qualify. No model/evaluation runs by default.
"""
from __future__ import annotations
import ast,hashlib
from pathlib import Path
from types import SimpleNamespace
PROJECT=Path(__file__).resolve().parents[1]
BASE=PROJECT/'tools/run-dfine-windows-dev-v3.py'
BASE_SHA='82f25b68581d70b1be57c82d5fb64dbbd529c26050870b351e8a6e64275fc8bb'


def training_api(train):
    """The fixed V12 outer entry retains its validated methods in _parent."""
    ns=train._parent
    if any(not callable(ns.get(name)) for name in ('ledger','validate_success','unchanged')):
        raise ValueError('dfine_windows_dev_fixed_V12_training_API_required')
    return SimpleNamespace(prepare=train.prepare,c=train.c,__file__=train.__file__,
        ledger=ns['ledger'],validate_success=ns['validate_success'],unchanged=ns['unchanged'])


def build_parent():
    raw=BASE.read_bytes()
    if hashlib.sha256(raw).hexdigest()!=BASE_SHA:raise ValueError('dfine_windows_dev_fixed_V3_parent_changed')
    replacements={
        'configs/dfine-windows-dev-v3.json':'configs/dfine-windows-dev-v4.json',
        'runtime/dfine-windows-dev-v3':'runtime/dfine-windows-dev-v4',
        'qa-output/dfine-windows-dev-v3':'qa-output/dfine-windows-dev-v4',
        'reviewed_windows_dfine_V9_completed_DEV175_v3':'reviewed_windows_dfine_V12_completed_DEV175_v4',
        'waiting_for_completed_V9_training':'waiting_for_completed_V12_training',
        'completed_V9_ready_for_same_DEV':'completed_V12_ready_for_same_DEV',
        'repository:fixed_V9_complete_to_same_DEV175_then_clean157_native_admission':'repository:fixed_V12_complete_to_same_DEV175_then_clean157_native_admission'}
    seen=set();counts={'contract':0,'API':0,'Job':0}
    class Bindings(ast.NodeTransformer):
        def visit_ImportFrom(self,node):
            if node.module=='mnc_harness':
                for name in node.names:
                    if name.name=='dfine_windows_evaluation_v3':name.name='dfine_windows_evaluation_v4';counts['contract']+=1
            return node
        def visit_Constant(self,node):
            if type(node.value) is str and node.value in replacements:
                seen.add(node.value);return ast.copy_location(ast.Constant(replacements[node.value]),node)
            return node
        def visit_Assign(self,node):
            if isinstance(node.value,ast.Call) and ast.unparse(node.value.func)=='c.load' and any(isinstance(t,ast.Name) and t.id=='train' for t in node.targets):
                counts['API']+=1;return [node,*ast.parse('train=training_api(train)').body]
            if any(isinstance(t,ast.Name) and t.id=='assembled' for t in node.targets):
                counts['Job']+=1
                return [*ast.parse("""
memory_changes=0
for call in ast.walk(stage):
    if isinstance(call,ast.Call) and ast.unparse(call.func)=='child.start':
        c.require(len(call.args)==4 and isinstance(call.args[3],ast.Constant) and call.args[3].value==12288,'fixed_DEV_Job_start_shape_changed')
        call.args[3]=ast.Constant(16384);memory_changes+=1
c.require(memory_changes==1,'single_DEV_owned_Job_required')
""").body,node]
            return self.generic_visit(node)
    tree=Bindings().visit(ast.parse(raw));ast.fix_missing_locations(tree)
    if seen!=set(replacements) or counts!={'contract':1,'API':2,'Job':1}:
        raise ValueError('dfine_windows_dev_fixed_V3_parent_binding_shape_changed')
    ns={'__file__':str(Path(__file__).resolve()),'__name__':'_fixed_V4_DEV_parent','training_api':training_api}
    exec(compile(tree,str(BASE),'exec'),ns);return ns


_parent=build_parent()
for _name in ('main','prepare','unchanged','completed_train_registration','execute','protected_stage','c','REGISTRATION','REGISTRATION_SHA','ROOT','QA'):
    globals()[_name]=_parent[_name]
if __name__=='__main__':raise SystemExit(main())
