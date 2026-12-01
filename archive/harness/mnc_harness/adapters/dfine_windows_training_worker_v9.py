"""Fixed V8 native training body with LAB800 publication bootstrap only."""
from __future__ import annotations
import ast,hashlib,sys
from pathlib import Path

PROJECT=Path(__file__).resolve().parents[2]
BASE=PROJECT/'mnc_harness/adapters/dfine_windows_training_worker_v8.py'
BASE_SHA='466c780132286084c1141364c72e5e4f15ad4fec5b208d0c364968c49ba30b88'

def build_worker():
    raw=BASE.read_bytes()
    if len(raw)>512*1024 or hashlib.sha256(raw).hexdigest()!=BASE_SHA:raise ValueError('dfine_windows_train_fixed_worker_changed')
    tree=ast.parse(raw);counts={'contract':0,'publisher':0}
    class Bootstrap(ast.NodeTransformer):
        def visit_Constant(self,node):
            if node.value=='mnc_harness/dfine_windows_training_contract_v8.py':
                counts['contract']+=1
                return ast.copy_location(ast.Constant('mnc_harness/dfine_windows_training_contract_v9.py'),node)
            return node
        def visit_keyword(self,node):
            if node.arg=='registered_publishers' and ast.unparse(node.value)=="{io_pin['sha256'], contract.MIGRATION['worker'][1]}":
                counts['publisher']+=1
                node.value=ast.parse("{io_pin['sha256'], registration['native_migration_worker_sha256']}",mode='eval').body
                return node
            return self.generic_visit(node)
    tree=Bootstrap().visit(tree);ast.fix_missing_locations(tree)
    if counts!={'contract':2,'publisher':1}:raise ValueError('dfine_windows_train_fixed_bootstrap_shape_changed')
    namespace={'__file__':str(Path(__file__).resolve()),'__name__':'_fixed_v9_native_worker'}
    exec(compile(tree,str(BASE),'exec'),namespace)
    original=namespace['run']
    def run(path,pin):
        # The model-only change is never selected: native TRAIN keeps full state.
        # Registration supplies the exact reviewed CPU migration publisher.
        return original(path,pin)
    namespace['run']=run
    return namespace

def main(argv=None):return build_worker()['main'](argv)

if __name__=='__main__':raise SystemExit(main())
