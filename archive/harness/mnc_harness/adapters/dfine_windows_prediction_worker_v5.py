"""Exact V4 prediction body, with only its V13-admission contract path changed."""
from __future__ import annotations
import ast,hashlib
from pathlib import Path
BASE=Path(__file__).with_name('dfine_windows_prediction_worker_v4.py')
BASE_SHA='5c991047e80d6b30073ef941cf01b64eccfb81f430792e26df3ad840dd2bdf11'


def build_worker():
    raw=BASE.read_bytes()
    if hashlib.sha256(raw).hexdigest()!=BASE_SHA:raise ValueError('dfine_windows_dev_fixed_V4_prediction_changed')
    tree=ast.parse(raw);count=0
    for node in ast.walk(tree):
        if isinstance(node,ast.Constant) and node.value=='mnc_harness/dfine_windows_evaluation_v4.py':
            node.value='mnc_harness/dfine_windows_evaluation_v5.py';count+=1
    if count!=1:raise ValueError('dfine_windows_dev_fixed_V4_contract_shape_changed')
    ast.fix_missing_locations(tree);ns={'__file__':str(Path(__file__).resolve()),'__name__':'_fixed_V5_DEV_worker'}
    exec(compile(tree,str(BASE),'exec'),ns);return ns['build_worker']()


def main(argv=None):return build_worker()['main'](argv)
if __name__=='__main__':raise SystemExit(main())
