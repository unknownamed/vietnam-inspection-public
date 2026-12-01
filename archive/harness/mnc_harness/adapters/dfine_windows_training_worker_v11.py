"""Exact frozen V10 worker; only its registered contract path changes."""
from __future__ import annotations
import ast,hashlib
from pathlib import Path
PROJECT=Path(__file__).resolve().parents[2]
BASE=PROJECT/'mnc_harness/adapters/dfine_windows_training_worker_v10.py'
BASE_SHA='9153aebcb1eb13129fa9b7d5adfa2ce7d8ca7b5005a99b13cb6aa4ec3013b7c0'


def build_worker():
    raw=BASE.read_bytes()
    if hashlib.sha256(raw).hexdigest()!=BASE_SHA:raise ValueError('dfine_windows_train_fixed_V10_worker_changed')
    tree=ast.parse(raw);count=0
    for node in ast.walk(tree):
        if isinstance(node,ast.Constant) and node.value=='mnc_harness/dfine_windows_training_contract_v10.py':
            node.value='mnc_harness/dfine_windows_training_contract_v11.py';count+=1
    if count!=1:raise ValueError('dfine_windows_train_fixed_V10_contract_path_shape_changed')
    ns={'__file__':str(Path(__file__).resolve()),'__name__':'_fixed_v11_worker'}
    ast.fix_missing_locations(tree);exec(compile(tree,str(BASE),'exec'),ns)
    return ns['build_worker']()


def main(argv=None):return build_worker()['main'](argv)
if __name__=='__main__':raise SystemExit(main())
