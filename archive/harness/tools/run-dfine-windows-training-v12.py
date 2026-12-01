"""V10 same950 continuation with the four-field host heartbeat contract.

Default closed; original failed V10 claim/cost and all earlier950 provenance
remain immutable. Root owns actual native calls and the one-time registration.
"""
from __future__ import annotations
import ast,hashlib
from pathlib import Path
PROJECT=Path(__file__).resolve().parents[1]
BASE=PROJECT/'tools/run-dfine-windows-training-v10.py'
BASE_SHA='d91ef7d75a3f581a1cb0fe7ed7446006bdd33ec08668a72b3362e402dc275c0b'
REGISTRATION_SHA='e8aba1a6b2965c3522365cac9edf390a68948b644eef7fa805fa9f5fb161976a'


def build_parent():
    raw=BASE.read_bytes()
    if hashlib.sha256(raw).hexdigest()!=BASE_SHA:raise ValueError('dfine_windows_train_fixed_V10_parent_changed')
    tree=ast.parse(raw);counts={'contract':0,'config':0,'QA':0,'binding':0}
    for node in ast.walk(tree):
        if isinstance(node,ast.ImportFrom) and node.module=='mnc_harness':
            for name in node.names:
                if name.name=='dfine_windows_training_contract_v10':name.name='dfine_windows_training_contract_v12';counts['contract']+=1
        if isinstance(node,ast.Constant) and node.value=='configs/dfine-windows-training-v10.json':node.value='configs/dfine-windows-training-v12.json';counts['config']+=1
        if isinstance(node,ast.Constant) and node.value=='qa-output/dfine-windows-training-v10':node.value='qa-output/dfine-windows-training-v12';counts['QA']+=1
        if isinstance(node,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='REGISTRATION_SHA' for t in node.targets):
            node.value=ast.Name('_BOUND_CONFIG_SHA',ast.Load());counts['binding']+=1
    if counts!={'contract':1,'config':1,'QA':1,'binding':1}:raise ValueError('dfine_windows_train_fixed_V10_parent_shape_changed')
    ast.fix_missing_locations(tree)
    ns={'__file__':str(Path(__file__).resolve()),'__name__':'_fixed_v12_parent','_BOUND_CONFIG_SHA':REGISTRATION_SHA}
    exec(compile(tree,str(BASE),'exec'),ns);original=ns['prepare']
    def prepare():
        context=ns['c'].preserve_failed_bootstraps(original());ns['unchanged'](context);return context
    ns['prepare']=prepare;ns['_parent']['prepare']=prepare
    return ns


_parent=build_parent()
for _name in ('main','prepare','execute','registration_template','native_parent','REGISTRATION','c','ROOT','QA'):
    globals()[_name]=_parent[_name]
if __name__=='__main__':raise SystemExit(main())
