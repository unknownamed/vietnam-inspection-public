"""Prepare fixed metadata only; never reads photos or imports/runs ML."""
from __future__ import annotations
import argparse
from dataclasses import asdict
import hashlib
import json
from pathlib import Path
import sys

PROJECT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT))
from mnc_harness.dfine_training import canonical, digest
from mnc_harness.evaluation import FilePin
from mnc_harness.patchcore import (DATASET_SHA256, CLEAN_SHA256, WEIGHT_SHA256, WEIGHT_BYTES,
    UPSTREAM_COMMIT, PatchcoreRecipe, load_cohort, membership, storage_plan)


def prepare(output):
    output = Path(output).resolve()
    allowed = (PROJECT / 'runtime/patchcore-development').resolve()
    if not output.is_relative_to(allowed) or output == allowed or output.exists():
        raise ValueError('patchcore_new_versioned_preparation_directory_required')
    manifest_pin = FilePin(path=PROJECT/'configs/data/solidair-surface-v1.manifest.json',sha256=DATASET_SHA256)
    manifest, records = load_cohort(manifest_pin); members = membership(manifest,records)
    recipe=PatchcoreRecipe(); output.mkdir(parents=True)
    files={}
    values={'recipe.json':asdict(recipe),'members.json':members,
        'trusted-original-paths.json':{hashlib.sha256((manifest.dataset_id+'\0'+row.sample_id).encode()).hexdigest():
            str(manifest.image_root/row.image_path) for row in records if row.effective_role=='DEV' or row.effective_role=='TRAIN' and not row.is_defect}}
    for filename,value in values.items():
        raw=canonical(value).encode(); (output/filename).write_bytes(raw); files[filename]={'path':str(output/filename),'sha256':hashlib.sha256(raw).hexdigest(),'bytes':len(raw)}
    sources={str(path.relative_to(PROJECT)):hashlib.sha256(path.read_bytes()).hexdigest() for path in (
        PROJECT/'mnc_harness/patchcore.py',PROJECT/'mnc_harness/patchcore_evaluation.py',PROJECT/'mnc_harness/adapters/patchcore_worker.py')}
    report={'schema_version':1,'state':'source_metadata_prepared_not_executed','files':files,'sources':sources,
        'dataset_manifest_sha256':DATASET_SHA256,'common_clean_sha256':CLEAN_SHA256,
        'upstream_commit':UPSTREAM_COMMIT,'backbone':{'path':str(PROJECT.parent/'하네스 베트남/runtime-models/public-anomaly/wide_resnet50_2-9ba9bcbe.pth'),
        'sha256':WEIGHT_SHA256,'bytes':WEIGHT_BYTES,'variant':'IMAGENET1K_V2','weight_bytes_read_by_preparation':False},
        'normal_membership_sha256':members['normal_membership_sha256'],'dev_membership_sha256':members['dev_membership_sha256'],
        'recipe_sha256':recipe.fingerprint,'storage_plan':storage_plan(members),'fit_samples':499,'dev_samples':175,
        'runtime_registration':None,'executor_registration':None,'threshold_policy':None,'confidence':None,
        'model_imported':False,'model_called':False,'photos_read':False,'existing_bank_read':False,
        'test_read':False,'calibration_qualified':False,'factory_qualified':False}
    raw=canonical(report).encode();(output/'preparation.json').write_bytes(raw)
    return {'path':str(output/'preparation.json'),'sha256':hashlib.sha256(raw).hexdigest(),'state':report['state']}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--prepare-source',action='store_true')
    parser.add_argument('--output',type=Path)
    args=parser.parse_args()
    if not args.prepare_source:parser.print_help();return
    if args.output is None:parser.error('--output required')
    print(json.dumps(prepare(args.output)))


if __name__=='__main__':main()
