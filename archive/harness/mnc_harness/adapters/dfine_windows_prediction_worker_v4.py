"""Exact fixed V3 prediction worker with only the V4 contract path changed."""
from __future__ import annotations
import ast,hashlib
from pathlib import Path
BASE=Path(__file__).with_name('dfine_windows_prediction_worker_v3.py')
BASE_SHA='8dd67b3cc6ac4a4de29074af3a3a66c5eb9666b8d2384734aa9818f76c4e5916'


def build_worker():
    raw=BASE.read_bytes()
    if hashlib.sha256(raw).hexdigest()!=BASE_SHA:raise ValueError('dfine_windows_dev_fixed_V3_prediction_changed')
    tree=ast.parse(raw);count=0
    for node in ast.walk(tree):
        if isinstance(node,ast.Constant) and node.value=='mnc_harness/dfine_windows_evaluation_v3.py':
            node.value='mnc_harness/dfine_windows_evaluation_v4.py';count+=1
    if count!=1:raise ValueError('dfine_windows_dev_fixed_V3_contract_shape_changed')
    ast.fix_missing_locations(tree);ns={'__file__':str(Path(__file__).resolve()),'__name__':'_fixed_V4_DEV_worker'}
    exec(compile(tree,str(BASE),'exec'),ns);return ns['build_worker']()


def main(argv=None):return build_worker()['main'](argv)
if __name__=='__main__':raise SystemExit(main())
