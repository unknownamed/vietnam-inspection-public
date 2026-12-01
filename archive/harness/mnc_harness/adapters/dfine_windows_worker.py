"""Fixed fresh-COCO Windows fit frontend. No TRAIN/resume/DEV CLI.

The complete pinned A5 worker is compiled unchanged. Exactly two runtime globals
are rebound: Windows ownership checks and allocator bootstrap around imports.
All model/loss/optimizer/FP32/geometry/publication function ASTs stay original.
"""
from __future__ import annotations
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import sys
from types import ModuleType,SimpleNamespace

A5_SHA='a5f6371291b8fd2758e13ffa64b8a3aa06252fc531915bd6c344c5578bf7ba9e'
GEOMETRY_SHA='410f24573e136361edd9d264e4addbd09df9cd3a4198918f5454d3a15952eef2'
_A5=None


def canonical(v):return json.dumps(v,sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False).encode()
def sha(raw):return hashlib.sha256(raw).hexdigest()
def write(path,value):
    temporary=path.with_suffix('.tmp')
    with temporary.open('xb') as stream:stream.write(canonical(value));stream.flush();os.fsync(stream.fileno())
    temporary.replace(path)


def load_a5(path,*,runtime,owner,site):
    global _A5
    raw=runtime.plain(path).read_bytes()
    if sha(raw)!=A5_SHA:raise ValueError('dfine_windows_pinned_a5_source_required')
    value=ModuleType('_fixed_windows_a5');value.__file__=str(path);sys.modules[value.__name__]=value
    exec(compile(raw,str(path),'exec'),value.__dict__)
    original=value._import_runtime
    def environment(device):
        if device!='cuda':raise ValueError('dfine_windows_explicit_cuda_required')
        return runtime.native_environment(owner)
    def imports(assets):
        torch,vision,classes=original(assets)
        value._windows_allocator_evidence=runtime.configure_allocator(torch,vision,site)
        return torch,vision,classes
    value._runtime_environment=environment;value._import_runtime=imports;_A5=value
    return value


def run(manifest_path):
    cwd=Path.cwd().resolve()
    if (not sys.flags.isolated or not sys.flags.no_site or not sys.flags.dont_write_bytecode
            or manifest_path!=cwd/'manifest.json' or os.name!='nt'):
        raise ValueError('dfine_windows_private_no_site_startup_required')
    # The owner controls this fixed manifest. Its source hashes precede imports.
    manifest=json.loads(manifest_path.read_bytes());pins=manifest['source_pins'];assets_root=Path(__file__).resolve().parents[3]
    if assets_root.name!='dfine-windows-assets-v1' or Path(manifest['source_root']).resolve()!=assets_root:
        raise ValueError('dfine_windows_fixed_assets_root_required')
    for relative,pin in pins.items():
        path=assets_root/relative
        if not path.resolve().is_relative_to(assets_root) or sha(path.read_bytes())!=pin:raise ValueError('dfine_windows_source_pin_changed')
    sys.pycache_prefix=str(cwd/'cache'/'python-bytecode')
    sys.path.insert(0,str(assets_root/'code'))
    from mnc_harness import dfine_windows_runtime as runtime
    from mnc_harness import dfine_training as geometry
    if sha(Path(geometry.__file__).read_bytes())!=GEOMETRY_SHA:raise ValueError('dfine_windows_geometry_changed')
    owner=json.loads((cwd/'owner-context.json').read_bytes());native_before=runtime.native_environment(owner)
    if runtime.file_hash(sys.executable)!=manifest['python_sha256']:raise ValueError('dfine_windows_interpreter_changed')
    env=Path(manifest['environment']);site=env/'Lib/site-packages'
    before=runtime.verify_runtime(manifest['runtime_manifest'],manifest['runtime_manifest_sha256'],env)
    sys.path.insert(0,str(site))  # No site/addsitedir/.pth evaluation.
    worker=load_a5(assets_root/'code/mnc_harness/adapters/dfine_worker.py',runtime=runtime,owner=owner,site=site)
    args=SimpleNamespace(mode='fit-probe',assets=assets_root/'assets.json',output=cwd/'fit-probe',device='cuda',
        train_manifest=cwd/'train-manifest.json',settings=cwd/'settings.json',resume=None,resume_sha256=None)
    assets=worker._verify_assets(args.assets);data=geometry.validate_original_training_manifest(worker._read_json(args.train_manifest))
    settings=geometry.TrainSettings(**worker._read_json(args.settings));binding=worker._binding(assets,data,settings)
    if binding!=manifest['binding']:raise ValueError('dfine_windows_expected_fit_binding_changed')
    code=worker.train(args,probe=True)
    if code!=0:raise ValueError('dfine_windows_fresh_fit_not_completed')
    fit=json.loads((args.output/'fit-probe-receipt.json').read_bytes());numeric=json.loads((args.output/'numeric-diagnostics.json').read_bytes())
    facts=runtime.validate_fit_records(fit,numeric,binding=binding,geometry=geometry)
    checkpoint=args.output/'probe-roundtrip.pth';side=checkpoint.with_suffix('.receipt.json')
    if (runtime.file_hash(checkpoint)!=fit['checkpoint_sha256'] or json.loads(side.read_bytes()).get('purpose')!='fit_probe_discarded'):
        raise ValueError('dfine_windows_probe_checkpoint_sha_or_purpose_changed')
    for relative,pin in pins.items():
        if runtime.file_hash(assets_root/relative)!=pin:raise ValueError('dfine_windows_source_changed_after')
    after=runtime.verify_runtime(manifest['runtime_manifest'],manifest['runtime_manifest_sha256'],env)
    if before!=after:raise ValueError('dfine_windows_runtime_prepost_changed')
    native_after=runtime.native_environment(owner)
    if native_before!=native_after:raise ValueError('dfine_windows_native_controls_changed_after')
    write(cwd/'result.json',{'schema_version':1,'state':'fresh_coco_fit_completed_runtime_reverified','binding':binding,
        'runtime_prepost':{'before':before,'after':after},'fit_sha256':runtime.file_hash(args.output/'fit-probe-receipt.json'),
        'numeric_sha256':runtime.file_hash(args.output/'numeric-diagnostics.json'),'checkpoint_sha256':runtime.file_hash(checkpoint),
        'checkpoint_receipt_sha256':runtime.file_hash(side),'checkpoint_bytes':checkpoint.stat().st_size,
        'native_controls_before':native_before,'native_controls_after':native_after,'allocator':worker._windows_allocator_evidence,
        'source_pins':pins,'model_imported':True,'gpu_used':True,'resume_attempted':False,**facts})


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--manifest',type=Path,required=True);a=parser.parse_args(argv)
    try:run(a.manifest.resolve());return 0
    except BaseException as error:
        code=str(error) if type(error) is ValueError and re.fullmatch(r'dfine_[a-z0-9_]{1,120}',str(error)) else None
        write(Path.cwd()/'failure.json',{'state':'fresh_coco_fit_failed','error_type':type(error).__name__,'error_code':code,
            'phase':None if _A5 is None else _A5._CURRENT_PHASE,
            'diagnostic':None if _A5 is None else _A5.exception_diagnostic(error),
            'fit_probe_verified':False,'training_qualified':False,'performance_qualified':False})
        return 1


if __name__=='__main__':raise SystemExit(main())
