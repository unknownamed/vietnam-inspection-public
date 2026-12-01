"""One-image operator front for frozen A5 predict, no DEV-role conversion.

Import/default invocation is inert. The fixed guardian pins this front, its
contract, A5 and geometry separately. No model math or checkpoint binding is
changed. Actual model imports happen only inside the original predict function.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import sys
from types import ModuleType
from uuid import UUID

ROOT='/tmp/mnc-harness-1015'
ASSETS_PATH=ROOT+'/assets/dfine-transaction-v6/assets.v6.json'
WORKER_SOURCE=Path(ROOT+'/assets/dfine-transaction-v6/code/mnc_harness/adapters/dfine_worker.py')
WORKER_SHA='a5f6371291b8fd2758e13ffa64b8a3aa06252fc531915bd6c344c5578bf7ba9e'
GEOMETRY_SOURCE=Path(ROOT+'/assets/dfine-transaction-v6/code/mnc_harness/dfine_training.py')
GEOMETRY_SHA='410f24573e136361edd9d264e4addbd09df9cd3a4198918f5454d3a15952eef2'
CONTRACT_SHA='81bf59d4bd7b48709ebccc1bcb4d17ff2adec46ab41f5d85e54a607ca45cfe59'


def pinned_bytes(path,expected,limit=256*1024):
    path=Path(path).absolute()
    for node in (path,*path.parents):
        if node.is_symlink():raise ValueError('dfine_operator_front_source_alias')
    before=path.lstat()
    if not path.is_file() or before.st_nlink!=1 or not 0<before.st_size<=limit:
        raise ValueError('dfine_operator_front_source_invalid')
    raw=path.read_bytes();after=path.lstat()
    key=lambda s:(s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns)
    if type(expected) is not str or key(before)!=key(after) or hashlib.sha256(raw).hexdigest()!=expected:
        raise ValueError('dfine_operator_front_source_changed')
    return raw


def prepare_worker(contract_path):
    contract_raw=pinned_bytes(contract_path,CONTRACT_SHA)
    geometry_raw=pinned_bytes(GEOMETRY_SOURCE,GEOMETRY_SHA)
    worker_raw=pinned_bytes(WORKER_SOURCE,WORKER_SHA)
    contract=ModuleType('_fixed_operator_wire_contract');contract.__file__=str(contract_path)
    exec(compile(contract_raw,str(contract_path),'exec'),contract.__dict__)
    # A5 imports only this geometry module. Avoid executing any package
    # initializer or accepting a cached, mutable replacement implementation.
    package=ModuleType('mnc_harness');package.__path__=[str(GEOMETRY_SOURCE.parent)]
    adapters=ModuleType('mnc_harness.adapters');adapters.__path__=[str(WORKER_SOURCE.parent)]
    sys.modules['mnc_harness']=package;sys.modules['mnc_harness.adapters']=adapters
    geometry=ModuleType('mnc_harness.dfine_training');geometry.__file__=str(GEOMETRY_SOURCE)
    geometry.__package__='mnc_harness';sys.modules[geometry.__name__]=geometry
    exec(compile(geometry_raw,str(GEOMETRY_SOURCE),'exec'),geometry.__dict__)
    worker=ModuleType('_fixed_operator_a5_predict');worker.__file__=str(WORKER_SOURCE)
    worker.__package__='mnc_harness.adapters';sys.modules[worker.__name__]=worker
    exec(compile(worker_raw,str(WORKER_SOURCE),'exec'),worker.__dict__)
    worker.validate_inference_request=contract.validate_operator_request
    return worker,contract


def atomic_new(path,value):
    if path.exists():raise ValueError('dfine_operator_front_output_exists')
    temporary=path.with_suffix('.tmp')
    with temporary.open('xb') as stream:
        stream.write(json.dumps(value,sort_keys=True,separators=(',',':'),allow_nan=False).encode());stream.flush();os.fsync(stream.fileno())
    temporary.replace(path)


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__);sub=parser.add_subparsers(dest='mode')
    mode=sub.add_parser('predict')
    for name in ('assets','request','checkpoint','output'):mode.add_argument('--'+name,required=True,type=Path)
    mode.add_argument('--checkpoint-sha256',required=True);mode.add_argument('--device',choices=('cuda',),required=True)
    args=parser.parse_args(argv)
    if args.mode is None:
        print(json.dumps({'state':'not_executed','model_imported':False,'gpu_used':False}));return 0
    cwd=Path.cwd().absolute()
    if (str(cwd.parent)!=ROOT or str(UUID(cwd.name))!=cwd.name or args.request!=cwd/'request.json'
            or args.output!=cwd/'predictions.json' or str(args.assets)!=ASSETS_PATH):
        raise ValueError('dfine_operator_front_owned_fixed_paths_required')
    worker,contract=prepare_worker(cwd/'dfine_operator_contract.py')
    with (cwd/'request.json').open('rb') as stream:request_raw=stream.read(32769)
    if len(request_raw)>32768:raise ValueError('dfine_operator_front_request_limit')
    request=contract.validate_operator_request(json.loads(request_raw))
    if request['operator_context']['job_id']!=cwd.name or args.checkpoint_sha256!=request['operator_context']['checkpoint_sha256']:
        raise ValueError('dfine_operator_front_request_model_changed')
    result=worker.predict(args)
    if type(result) is not int or result!=0:raise ValueError('dfine_operator_front_predict_failed')
    raw=args.output.read_bytes()
    if len(raw)>16*1024**2:raise ValueError('dfine_operator_front_result_limit')
    atomic_new(cwd/'operator-worker-receipt.json',{'schema_version':1,'purpose':'dfine_operator_worker_scope_v1',
        'role':contract.ROLE,'job_id':cwd.name,'operator_context':request['operator_context'],
        'request_sha256':hashlib.sha256(request_raw).hexdigest(),'result_sha256':hashlib.sha256(raw).hexdigest(),
        'frontend_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),'contract_sha256':CONTRACT_SHA,
        'worker_sha256':WORKER_SHA,'geometry_sha256':GEOMETRY_SHA,'request_role_translated':False,
        'cleanup_owner':'external_guardian_and_parent','cleanup_verified':None,'factory_qualified':False,'confidence':None})
    return 0


if __name__=='__main__':raise SystemExit(main())
