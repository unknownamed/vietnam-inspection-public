"""Fixed read-only PatchCore artifact replay; --execute publishes NEW proof only.

No model, GPU, subprocess, original artifact mutation or arbitrary path CLI.
"""
from __future__ import annotations
import argparse
import hashlib
import json
from pathlib import Path
import re
import sys
from types import ModuleType

PROJECT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(PROJECT))
MODULE=PROJECT/'mnc_harness/patchcore_serialization_recovery.py'
MODULE_SHA='f7d84e223a9a421acda44674b5c1e37f4fc8117e0edd1e1280a64813dca11158'


def implementation():
    raw=MODULE.read_bytes()
    if type(MODULE_SHA) is not str or hashlib.sha256(raw).hexdigest()!=MODULE_SHA:
        raise ValueError('patchcore_recovery_source_unregistered_or_changed')
    value=ModuleType('mnc_harness._reviewed_patchcore_recovery');value.__file__=str(MODULE);value.__package__='mnc_harness'
    exec(compile(raw,str(MODULE),'exec'),value.__dict__);return value


def main():
    parser=argparse.ArgumentParser(description=__doc__);group=parser.add_mutually_exclusive_group()
    group.add_argument('--execute',action='store_true');group.add_argument('--verify-published',action='store_true');args=parser.parse_args()
    if not args.execute and not args.verify_published:parser.print_help();return
    try:
        module=implementation();metrics,proof=module.replay()
        value=module.publish_new(metrics,proof) if args.execute else module.verify_published(metrics,proof)
        print(json.dumps(value,ensure_ascii=False,allow_nan=False))
    except BaseException as error:
        code=str(error) if re.fullmatch(r'(?:patchcore_recovery|patchcore_pipeline|local_smoke|patchcore)_[a-z_]{1,140}',str(error)) else None
        print(json.dumps({'state':'recovery_failed_no_model_execution','error_type':type(error).__name__,'error_code':code,
                          'original_failure_modified':False,'confidence':None,'factory_qualified':False}))
        raise SystemExit(130 if isinstance(error,KeyboardInterrupt) else 1)


if __name__=='__main__':main()
