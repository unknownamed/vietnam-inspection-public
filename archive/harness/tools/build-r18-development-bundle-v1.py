"""Build the explicit R18 development source/UI/model-only allowlist.

No checkpoint deserialization, inference, environment installation or download.
The destination is new and receives no data, old stores or qualification records.
"""
from __future__ import annotations
import argparse,hashlib,json,shutil
from pathlib import Path

PROJECT=Path(__file__).resolve().parents[1]
PLAN=PROJECT/'configs/distribution/r18-development-bundle-v2.plan.json'
PROFILE='r18-portable-development-v1'
PAYLOAD_FILES=('assets/model/checkpoint.pt','assets/model/checkpoint-metadata.json',
    'assets/model/review-policy.json','configs/models/rtdetr_r18_focus1000_portable_v1.json')
ORIGINAL_CP_SHA='35bdcda122e0d332d4cf641239d3c3c43e13c48fc01a413734238f3fdc444f42'

def require(value,code):
    if not value:raise ValueError('r18_bundle_'+code)

def safe_path(root,relative):
    relative=Path(relative);require(not relative.is_absolute() and '..' not in relative.parts,'relative_path_required')
    path=root/relative;require(path.resolve().is_relative_to(root.resolve()),'path_escape')
    for parent in (path,*path.parents):
        if parent==root.parent:break
        if parent.exists():require(not parent.is_symlink() and not getattr(parent.lstat(),'st_file_attributes',0)&0x400,'reparse_path')
    return path

def file_pin(path):
    before=path.lstat();require(path.is_file() and before.st_nlink==1 and before.st_size>0,'plain_nonempty_file')
    digest=hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda:stream.read(1024**2),b''):digest.update(block)
    after=path.lstat();require((before.st_ino,before.st_size,before.st_mtime_ns,before.st_ctime_ns)==
        (after.st_ino,after.st_size,after.st_mtime_ns,after.st_ctime_ns),'file_changed')
    return {'bytes':after.st_size,'sha256':digest.hexdigest()}

def load_plan():
    raw=PLAN.read_bytes();plan=json.loads(raw)
    require(plan['schema_version']==2 and plan['profile']==PROFILE and plan['self_contained_python'] is False,'plan_profile')
    require(set(plan['source_roots'])=={'project','original_project','official_source'},'source_roots')
    roots={k:(PROJECT/v).resolve(strict=True) for k,v in plan['source_roots'].items()}
    require(roots['project']==PROJECT and roots['original_project']==PROJECT.parent/'하네스 베트남'
        and roots['official_source']==roots['original_project']/'runtime-models/rtdetr-v2-r18-candidate-2026-10-14/official-source','fixed_source_roots')
    names=set()
    for row in plan['files']:
        require(set(row)=={'source_root','source','bundle','source_bytes','source_sha256','role'},'exact_allowlist_row')
        require(row['source_root'] in roots and row['bundle'] not in names,'unique_allowlisted_destination');names.add(row['bundle'])
        safe_path(roots[row['source_root']],row['source']);safe_path(PROJECT,row['bundle'])
        require(not row['bundle'].startswith(('var/','qa-output/','runtime/','.git/','datasets/')),'development_artifact_not_shipped')
    require(not names.intersection(PAYLOAD_FILES),'payload_source_overlap')
    return plan,roots,hashlib.sha256(raw).hexdigest()

def build(payload,destination):
    plan,roots,plan_sha=load_plan();payload=Path(payload).resolve(strict=True);destination=Path(destination).resolve()
    require(not destination.exists(),'new_destination_required')
    require(not destination.is_relative_to(payload) and not payload.is_relative_to(destination),'payload_destination_independent')
    actual={p.relative_to(payload).as_posix() for p in payload.rglob('*') if p.is_file()}
    require(actual==set(PAYLOAD_FILES)|{'model-export-receipt.json'},'exact_exported_payload_required')
    manifest=json.loads(safe_path(payload,PAYLOAD_FILES[-1]).read_bytes())
    metadata=json.loads(safe_path(payload,PAYLOAD_FILES[1]).read_bytes())
    require(metadata.get('role')=='r18_focus1000_model_only_inference'
        and metadata.get('source_checkpoint_sha256')==ORIGINAL_CP_SHA,'qualified_model_only_source')
    payload_pins={name:file_pin(safe_path(payload,name)) for name in PAYLOAD_FILES}
    export_receipt=json.loads(safe_path(payload,'model-export-receipt.json').read_bytes())
    require(export_receipt.get('state')=='MODEL_ONLY_EXPORT_COMPLETE_NOT_PORTABLE_QUALIFIED'
        and export_receipt.get('source_checkpoint')=={'sha256':ORIGINAL_CP_SHA,'bytes':221135059}
        and export_receipt.get('model_only_checkpoint')==payload_pins[PAYLOAD_FILES[0]]
        and export_receipt.get('manifest')==payload_pins[PAYLOAD_FILES[-1]]
        and all(export_receipt.get(k) is False for k in ('optimizer_exported','RNG_exported','training_exposures_exported','source_checkpoint_rewritten')),
        'model_only_export_receipt')
    require(manifest['artifacts']['checkpoint']['path']==PAYLOAD_FILES[0]
        and {k:manifest['artifacts']['checkpoint'][k] for k in ('bytes','sha256')}==payload_pins[PAYLOAD_FILES[0]],'model_payload_pin')
    source_rows=[]
    for row in plan['files']:
        source=safe_path(roots[row['source_root']],row['source']);observed=file_pin(source)
        require(observed=={'bytes':row['source_bytes'],'sha256':row['source_sha256']},'source_pin_changed')
        source_rows.append((row,source,observed))
    destination.mkdir(parents=True,exist_ok=False);inventory={}
    for row,source,expected in source_rows:
        relative=row['bundle'];target=safe_path(destination,relative);target.parent.mkdir(parents=True,exist_ok=True)
        with source.open('rb') as src,target.open('xb') as out:shutil.copyfileobj(src,out,length=1024**2)
        require(file_pin(target)==expected,'copied_source_changed');inventory[relative]=expected
    for relative,expected in payload_pins.items():
        source=safe_path(payload,relative);target=safe_path(destination,relative);target.parent.mkdir(parents=True,exist_ok=True)
        with source.open('rb') as src,target.open('xb') as out:shutil.copyfileobj(src,out,length=1024**2)
        require(file_pin(target)==expected,'copied_payload_changed');inventory[relative]=expected
    bundle={'schema_version':1,'profile':PROFILE,'files':dict(sorted(inventory.items())),
        'source_plan_sha256':plan_sha,'entrypoint':'tools/run-r18-portable-development-v1.py',
        'model_source_checkpoint_sha256':ORIGINAL_CP_SHA,'model_only':True,'model_development_GPU_updates':1000,
        'self_contained_python':False,'runtime_installation_performed':False,'factory_qualified':False,
        'platform_support_verified':False,'portable_execution_verified':False,'probability_calibration':None,
        'new_relocated_crop_pilot_required':True,'old_qualification_receipts_shipped':False,
        'upstream_license':'assets/upstream/source/LICENSE','training_data_attribution':'SoliDAIR; CC-BY-SA-4.0; data not included',
        'project_distribution_license':'No additional license grant asserted; internal development bundle.',
        'development_metrics_reference_only':{'cohort':'exposed_clean157','score_sha256':'2041fe52fda5d5565f6b26339c3b3a5feb3c7808bdbe24eef8cd36251665ee27',
            'TP':35,'FN':0,'FP':23,'TN':99,'matched_original_boxes':41,'original_GT_boxes':59,'normal_FPR_target_met':False}}
    with (destination/'BUNDLE.json').open('xb') as stream:stream.write((json.dumps(bundle,ensure_ascii=False,indent=2)+'\n').encode())
    return {'state':'development_bundle_built_not_execution_qualified','output':str(destination),'file_count':len(inventory),
        'bundle_manifest':file_pin(destination/'BUNDLE.json'),'model_executed':False,'listener_started':False,'self_contained_python':False}

def verify(destination):
    destination=Path(destination).resolve(strict=True);bundle=json.loads((destination/'BUNDLE.json').read_bytes())
    require(bundle.get('profile')==PROFILE and bundle.get('factory_qualified') is False
        and bundle.get('self_contained_python') is False and bundle.get('model_only') is True,'bundle_profile')
    allowed=set(bundle['files'])|{'BUNDLE.json'}
    actual={p.relative_to(destination).as_posix() for p in destination.rglob('*') if p.is_file()
        and not p.relative_to(destination).as_posix().startswith('var/')}
    require(actual==allowed,'bundle_inventory_changed')
    for relative,expected in bundle['files'].items():require(file_pin(safe_path(destination,relative))==expected,'bundle_file_changed')
    return {'state':'development_bundle_bytes_verified_no_inference','file_count':len(bundle['files']),
        'model_executed':False,'listener_started':False,'self_contained_python':False,'factory_qualified':False}

def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__);mode=parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--output',type=Path);mode.add_argument('--verify',type=Path);parser.add_argument('--payload',type=Path)
    args=parser.parse_args(argv)
    if args.output and not args.payload:parser.error('--output requires --payload from the reviewed model-only exporter')
    print(json.dumps(build(args.payload,args.output) if args.output else verify(args.verify),ensure_ascii=False))

if __name__=='__main__':main()
