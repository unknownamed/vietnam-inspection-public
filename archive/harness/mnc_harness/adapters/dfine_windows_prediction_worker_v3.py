"""Exact reviewed V2 A5 prediction body with the V9 admission contract path."""
from __future__ import annotations
import ast,hashlib
from pathlib import Path

BASE=Path(__file__).with_name('dfine_windows_prediction_worker_v2.py')
BASE_SHA='ad4fd757017b38d59446d27caeb786b2265b030b58278277a6adca860f491191'


def build_worker():
    raw=BASE.read_bytes()
    if hashlib.sha256(raw).hexdigest()!=BASE_SHA:raise ValueError('dfine_windows_dev_fixed_prediction_body_changed')
    tree=ast.parse(raw);count=0
    class Contract(ast.NodeTransformer):
        def visit_Constant(self,node):
            nonlocal count
            if node.value=='mnc_harness/dfine_windows_evaluation_v2.py':
                count+=1;return ast.copy_location(ast.Constant('mnc_harness/dfine_windows_evaluation_v3.py'),node)
            return node
    tree=Contract().visit(tree);ast.fix_missing_locations(tree)
    if count!=1:raise ValueError('dfine_windows_dev_fixed_contract_shape_changed')
    namespace={'__file__':str(Path(__file__).resolve()),'__name__':'_fixed_V3_DEV_worker'}
    exec(compile(tree,str(BASE),'exec'),namespace);return namespace


def main(argv=None):return build_worker()['main'](argv)


if __name__=='__main__':raise SystemExit(main())
