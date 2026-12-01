"""Frozen V10 worker with a stdlib-only contract and exact bootstrap-only probe."""
from __future__ import annotations
import ast,hashlib,json,sys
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
            node.value='mnc_harness/dfine_windows_training_contract_v12.py';count+=1
    if count!=1:raise ValueError('dfine_windows_train_fixed_V10_contract_path_shape_changed')
    ns={'__file__':str(Path(__file__).resolve()),'__name__':'_fixed_v12_worker'}
    ast.fix_missing_locations(tree);exec(compile(tree,str(BASE),'exec'),ns)
    return ns['build_worker']()


def verify_registered_bootstrap(manifest_path,contract_sha):
    """Execute the actual isolated prefix; stop before its first native query.

    This mode cannot execute TRAIN: a mandatory trace boundary stops the exact
    original function before owner-context/native_environment/model code.
    Root still launches this inert stdlib probe in an owned private Windows Job.
    """
    ns=build_worker();run=ns['run'];observed={}
    class BootstrapComplete(BaseException):pass
    def trace(frame,event,arg):
        if frame.f_code is run.__code__ and event=='line' and frame.f_globals.get('_PHASE')=='actual_owned_native_context':
            observed.update(phase='registered_contract_and_manifest_assets_runtime_geometry_verified',
                isolated=bool(sys.flags.isolated),no_site=bool(sys.flags.no_site),dont_write_bytecode=bool(sys.flags.dont_write_bytecode),
                actual_original_bootstrap_prefix_executed=True,registered_sources_checked=True,assets_code_checked=True,
                runtime_source_checked=True,geometry_source_checked=True,first_native_context_query_reached=False,
                model_imported=any(name in sys.modules for name in ('torch','torchvision')),gpu_queried=False)
            raise BootstrapComplete()
        return trace
    if sys.gettrace() is not None:raise ValueError('dfine_windows_train_probe_existing_trace_refused')
    sys.settrace(trace)
    try:run(manifest_path,contract_sha)
    except BootstrapComplete:pass
    finally:sys.settrace(None)
    if not observed or observed['model_imported']:raise ValueError('dfine_windows_train_probe_boundary_not_verified')
    return observed


def main(argv=None):
    args=sys.argv[1:] if argv is None else argv
    if '--verify-registered-bootstrap-only' not in args:return build_worker()['main'](args)
    import argparse
    parser=argparse.ArgumentParser();parser.add_argument('--verify-registered-bootstrap-only',action='store_true')
    parser.add_argument('--manifest',type=Path,required=True);parser.add_argument('--contract-sha256',required=True)
    value=parser.parse_args(args)
    try:proof=verify_registered_bootstrap(value.manifest,value.contract_sha256)
    except BaseException as error:print(json.dumps({'state':'bootstrap_probe_failed','error_type':type(error).__name__}));return 1
    print(json.dumps({'state':'registered_bootstrap_probe_passed',**proof},sort_keys=True));return 0


if __name__=='__main__':raise SystemExit(main())
