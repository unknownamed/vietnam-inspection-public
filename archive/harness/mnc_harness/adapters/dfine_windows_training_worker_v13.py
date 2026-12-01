"""Unchanged V12 TRAIN body with the normal1000 continuation contract."""
from __future__ import annotations
import ast,hashlib
from pathlib import Path
BASE=Path(__file__).with_name('dfine_windows_training_worker_v12.py')
BASE_SHA='6fc803b9444299341df6e904dfbfe624896f57b3b6cec73e74c1421d9024acc6'


def build_worker():
    raw=BASE.read_bytes()
    if hashlib.sha256(raw).hexdigest()!=BASE_SHA:raise ValueError('dfine_windows_train_fixed_V12_worker_changed')
    tree=ast.parse(raw);count=0
    for node in ast.walk(tree):
        if isinstance(node,ast.Constant) and node.value=='mnc_harness/dfine_windows_training_contract_v12.py':
            node.value='mnc_harness/dfine_windows_training_contract_v13.py';count+=1
    if count!=1:raise ValueError('dfine_windows_train_fixed_V12_contract_shape_changed')
    ns={'__file__':str(Path(__file__).resolve()),'__name__':'_fixed_v13_worker'}
    ast.fix_missing_locations(tree);exec(compile(tree,str(BASE),'exec'),ns);return ns['build_worker']()


def main(argv=None):return build_worker()['main'](argv)
if __name__=='__main__':raise SystemExit(main())
