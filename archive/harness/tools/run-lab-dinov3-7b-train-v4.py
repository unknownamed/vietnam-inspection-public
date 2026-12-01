"""7B direct TRAIN v4 consumes only the guarded new-ACK snapshot ordering fix.
All V3 exact no-start lineage, failed cost, firstactual1, worker and recipe stay
fixed. No GPU, source preparation, owner or ledger write occurs by default.
"""
from __future__ import annotations
import hashlib,json,sys
from pathlib import Path
from types import ModuleType

ROOT=Path(__file__).resolve().parents[1]
BASE=('tools/run-lab-dinov3-7b-train-v3.py','27c465eb50b25de1dd589b08bbcbc24e2334add59c88521a0302e4e1f80d389a')
GUARD=('mnc_harness/dinov3_7b_train_guard_v4.py','9912639fab02cc965500873dcca2cc9988fb1f0af1faf7b94e210f367759884f')

def namespace():
    path=ROOT/BASE[0];raw=path.read_bytes()
    if hashlib.sha256(raw).hexdigest()!=BASE[1]:raise ValueError('direct_7B_v4_fixed_parent_changed')
    parent=ModuleType('_fixed_7B_v3_body_for_v4');parent.__file__=str(path);sys.modules[parent.__name__]=parent
    exec(compile(raw,str(path),'exec'),parent.__dict__)
    parent.GUARD=GUARD;parent.__file__=str(Path(__file__).resolve())
    base=parent.namespace();original_prepare=base.prepare
    def prepare():
        c=original_prepare()
        c['sources'][str(ROOT/BASE[0])]=BASE[1]
        c['sources'][str(Path(__file__).resolve())]=hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
        return c
    base.prepare=prepare
    return base

def main(argv=None):
    args=sys.argv[1:] if argv is None else argv
    if not args:
        print(json.dumps({'state':'not_executed','TRAIN_model_or_GPU_started':False}));return 0
    return namespace().main(args)

if __name__=='__main__':raise SystemExit(main())
