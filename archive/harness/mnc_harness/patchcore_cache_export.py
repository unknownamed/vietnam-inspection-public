"""Exact role-separated TRAIN43 feature export/cache origin contract.

Standard library at import. No weights, GPU, process, API or model imports.
Research integrity is distinct from the public operator95/2 target gate.
"""
from __future__ import annotations
import hashlib
import json
import math
from pathlib import Path
import re
import struct
from uuid import UUID

ROLE='DEVELOPMENT_TRAIN_CACHE_ONLY'
PURPOSE='fixed512_TRAIN43_frozen_full_bank_raw_export_v1'
PROJECT=Path(__file__).resolve().parent.parent
ROOT=PROJECT/'runtime/patchcore-train-cache-v1'
OPERATOR_RUNTIME_SHA='d290ac881cb32a28538c6f68fb99e15a330089904acc5b7931fc89d264e63400'
DATASET_SHA='79b8f52b6d774cf23a0320b8b526ce67e0b4a9bee23f55b0fa8bb9c7b04f5ac6'
RUNTIME_SHA='895faa7e3e340b936847362658f9bd1ab46c80631108d884a3ff385397279f2a'
SOURCE_PINS={
    'tools/run-patchcore-local-train-cache.py':'5845342c92147074655e72692c45be75c1de397b205bfa297ec70a2927a3161d',
    'tools/patchcore-local-train-cache-worker.py':'fb3cb46e91a17c6db02fd9fa63d7d979decf3efa50db60954ef9ead5109bf869',
    'mnc_harness/local_patchcore_operator.py':OPERATOR_RUNTIME_SHA,
}
BINDING_FIELDS={'development_report_sha256','model_sha256','inference_policy_sha256','bank_sha256','recipe_sha256','dataset_manifest_sha256'}

def canonical(value):return json.dumps(value,sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False).encode()
def digest(value):return hashlib.sha256(canonical(value)).hexdigest()
def sha(value):return type(value) is str and re.fullmatch('[0-9a-f]{64}',value) is not None

def validate_export_request(value):
    fields={'sample_id','image_path','image_sha256','decoded_pixel_sha256','width','height'}
    if (type(value) is not dict or set(value)!={'schema_version','role','samples','model_binding'}
            or type(value['schema_version']) is not int or value['schema_version']!=1 or value['role']!=ROLE
            or type(value['model_binding']) is not dict or set(value['model_binding'])!=BINDING_FIELDS
            or any(not sha(v) for v in value['model_binding'].values())
            or value['model_binding']['dataset_manifest_sha256']!=DATASET_SHA
            or type(value['samples']) is not list or len(value['samples'])!=43):
        raise ValueError('patchcore_cache_fixed_TRAIN43_request_required')
    ids=[];jobs=set()
    for row in value['samples']:
        if (type(row) is not dict or set(row)!=fields or any(not sha(row[k]) for k in ('sample_id','image_sha256','decoded_pixel_sha256'))
                or type(row['width']) is not int or type(row['height']) is not int or (row['width'],row['height'])!=(2448,2048)
                or type(row['image_path']) is not str):raise ValueError('patchcore_cache_label_free_native_photo_required')
        p=Path(row['image_path'])
        if not p.is_absolute() or p.name!=row['sample_id']+'.image' or p.parent.name!='input':
            raise ValueError('patchcore_cache_owned_opaque_photo_required')
        try:
            if str(UUID(p.parent.parent.name))!=p.parent.parent.name:raise ValueError()
        except (ValueError,AttributeError):raise ValueError('patchcore_cache_owned_UUID_required') from None
        ids.append(row['sample_id']);jobs.add(str(p.parent.parent))
    if ids!=sorted(set(ids)) or len(jobs)!=1:raise ValueError('patchcore_cache_unique_sorted_membership_required')
    return value

def verify_research_model(report_pin):
    """Actual completed512 integrity only, deliberately no operator target gate."""
    from . import local_patchcore_operator as op
    if op.file_sha(op.__file__)!=OPERATOR_RUNTIME_SHA:raise ValueError('patchcore_cache_frozen_integrity_verifier_changed')
    proof=op.verify_complete_development(report_pin)
    from .evaluation import FilePin
    return {**proof,'_research_report_pin':FilePin.model_validate(report_pin).model_dump(mode='json')}

def fixed_train43():
    from .patchcore import load_cohort,opaque
    from .evaluation import FilePin
    manifest,records=load_cohort(FilePin(path=PROJECT/'configs/data/solidair-surface-v1.manifest.json',sha256=DATASET_SHA))
    rows=sorted((r for r in records if r.effective_role=='TRAIN' and r.is_defect is True),key=lambda r:opaque(manifest,r))
    if len(rows)!=43:raise ValueError('patchcore_cache_original_TRAIN43_changed')
    return manifest,[(row,opaque(manifest,row)) for row in rows]

def validate_export_result(value,request,cwd):
    validate_export_request(request)
    if (type(value) is not dict or set(value)!={'schema_version','purpose','role','request_sha256','model_binding','count','batches',
            'precision','allocator_fraction','peak_allocated_bytes','peak_reserved_bytes','elapsed_compute_seconds',
            'runtime_prepost','confidence','factory_qualified'} or type(value['schema_version']) is not int or value['schema_version']!=1
            or value['purpose']!=PURPOSE or value['role']!=ROLE or value['request_sha256']!=digest(request)
            or value['model_binding']!=request['model_binding'] or type(value['count']) is not int or value['count']!=43
            or value['precision']!='FP32_no_autocast_no_TF32' or type(value['allocator_fraction']) is not float or value['allocator_fraction']!=.30
            or value['confidence'] is not None or value['factory_qualified'] is not False
            or type(value['batches']) is not list or len(value['batches'])!=7):
        raise ValueError('patchcore_cache_complete43_result_required')
    facts={'manifest_sha256':RUNTIME_SHA,'file_count':17158,'bytes':4743630554,'actual_all_file_sha256_verified':True}
    if value['runtime_prepost']!={'before':facts,'after':facts}:raise ValueError('patchcore_cache_actual_runtime_required')
    for k in ('peak_allocated_bytes','peak_reserved_bytes'):
        if type(value[k]) is not int or not 0<value[k]<=4*1024**3:raise ValueError('patchcore_cache_peak_invalid')
    if value['peak_allocated_bytes']>value['peak_reserved_bytes']:raise ValueError('patchcore_cache_peak_invalid')
    seconds=value['elapsed_compute_seconds']
    if type(seconds) not in (int,float) or not math.isfinite(seconds) or not 0<=seconds<=900:
        raise ValueError('patchcore_cache_elapsed_invalid')
    for index,pin in enumerate(value['batches']):
        rows=request['samples'][index*7:(index+1)*7]
        if (type(pin) is not dict or set(pin)!={'path','sha256','sample_ids'}
                or Path(pin['path'])!=Path(cwd)/'raw'/('batch-%02d.json'%index) or not sha(pin['sha256'])
                or pin['sample_ids']!=[r['sample_id'] for r in rows]):
            raise ValueError('patchcore_cache_batch_owned_binding_changed')
    return value

def validate_export_batch(value,rows,binding):
    from .patchcore import SCORE_KIND
    fields={'schema_version','recipe_sha256','bank_sha256','source_labels_supplied_to_model','score_kind','normalization','samples'}
    if (type(value) is not dict or set(value)!=fields or type(value['schema_version']) is not int or value['schema_version']!=1
            or value['recipe_sha256']!=binding['recipe_sha256'] or value['bank_sha256']!=binding['bank_sha256']
            or value['source_labels_supplied_to_model'] is not False or value['score_kind']!=SCORE_KIND or value['normalization']!='none'
            or type(value['samples']) is not dict or set(value['samples'])!={r['sample_id'] for r in rows}):
        raise ValueError('patchcore_cache_frozen_raw_batch_changed')
    expected={r['sample_id']:r for r in rows}
    for identity,row in value['samples'].items():
        if (type(row) is not dict or set(row)!={'image_sha256','image_score','tile_scores','score_grid'}
                or row['image_sha256']!=expected[identity]['image_sha256'] or type(row['tile_scores']) is not list or len(row['tile_scores'])!=63
                or any(type(v) not in (int,float) or not math.isfinite(v) or v<0 for v in row['tile_scores'])
                or type(row['image_score']) not in (int,float) or row['image_score']!=max(row['tile_scores'])
                or type(row['score_grid']) is not list or len(row['score_grid'])!=256
                or any(type(line) is not list or len(line)!=306 for line in row['score_grid'])
                or any(type(v) not in (int,float) or not math.isfinite(v) or v<0 for line in row['score_grid'] for v in line)):
            raise ValueError('patchcore_cache_raw_cell8_values_changed')
    return value

def cache_execution_document(full512_report_pin,train43_report_pin,phases_metadata):
    """Exact proof body, no writes and no circular self hash. Caller publishes new bytes."""
    from .local_patchcore_operator import read_pin
    from .evaluation import FilePin
    model=verify_research_model(full512_report_pin)
    parent=_export_parent();export=parent.verify_export_report(train43_report_pin,model)
    threshold=read_pin(model['threshold'])
    lineage={'model_bundle':model['metrics']['model_bundle'],'inference_policy':model['metrics']['inference_policy'],
        'development_report_sha256':FilePin.model_validate(full512_report_pin).sha256,
        'TRAIN43_export_report_sha256':FilePin.model_validate(train43_report_pin).sha256,
        'normal_grid_spool_sha256':threshold['normal_grid_spool_sha256'],'dataset_manifest_sha256':DATASET_SHA}
    return {'schema_version':1,'purpose':'patchcore512_phase_cache_execution_v1','lineage':lineage,
        'lineage_sha256':digest(lineage),'development_report':FilePin.model_validate(full512_report_pin).model_dump(mode='json'),
        'export_report':FilePin.model_validate(train43_report_pin).model_dump(mode='json'),
        'phases':phases_metadata,'source_pins':SOURCE_PINS}

def _export_parent():
    if SOURCE_PINS is None:raise ValueError('patchcore_cache_execution_profile_unregistered')
    from . import local_patchcore_operator as op
    parent_path=PROJECT/'tools/run-patchcore-local-train-cache.py'
    for relative,expected in SOURCE_PINS.items():
        if op.file_sha(PROJECT/relative)!=expected:raise ValueError('patchcore_cache_reviewed_source_changed')
    source=parent_path.read_bytes();name='_reviewed_patchcore_cache_export_parent'
    module=__import__('types').ModuleType(name);module.__file__=str(parent_path)
    __import__('sys').modules[name]=module;exec(compile(source,str(parent_path),'exec'),module.__dict__)
    return module

def validate_cache_execution(raw,cache_metadata):
    """Final phase-pack validator; actual receipts, not a confidence/goal claim.

    CPU packaging and the fixed export parent publish this proof after verifying
    every raw/spool byte. The metadata points at its raw bytes externally, so
    neither proof nor phase-lineage requires a circular self hash.
    """
    if SOURCE_PINS is None:raise ValueError('patchcore_cache_execution_profile_unregistered')
    # Filled by the reviewed concrete packer/parent once their sources are pinned.
    return _validate_cache_execution(raw,cache_metadata)

def _validate_cache_execution(raw,cache_metadata):
    from . import local_patchcore_operator as op
    from .comparison_cache import POLICY
    if type(raw) is not bytes or len(raw)>4*1024**2:raise ValueError('patchcore_cache_bounded_origin_proof_required')
    def unique(rows):
        value={}
        for key,item in rows:
            if key in value:raise ValueError('patchcore_cache_duplicate_JSON_key')
            value[key]=item
        return value
    value=json.loads(raw,object_pairs_hook=unique,
        parse_constant=lambda _:(_ for _ in ()).throw(ValueError('patchcore_cache_nonfinite_JSON')))
    fields={'schema_version','purpose','lineage','lineage_sha256','development_report','export_report','phases','source_pins'}
    if (type(value) is not dict or set(value)!=fields or type(value['schema_version']) is not int or value['schema_version']!=1
            or value['purpose']!='patchcore512_phase_cache_execution_v1' or value['source_pins']!=SOURCE_PINS
            or digest(value['lineage'])!=value['lineage_sha256']
            or type(cache_metadata) is not dict or set(cache_metadata)!={'schema_version','purpose','lineage_sha256','policy','execution_proof','phases'}
            or type(cache_metadata['schema_version']) is not int or cache_metadata['schema_version']!=1
            or cache_metadata['purpose']!='registered_phase_scoped_patchcore512_postprocess_v1'
            or cache_metadata.get('lineage_sha256')!=value['lineage_sha256'] or cache_metadata.get('policy')!=POLICY
            or cache_metadata.get('phases')!=value['phases']
            or type(value['phases']) is not dict or set(value['phases'])!={'TRAIN','DEV'}
            or cache_metadata.get('execution_proof',{}).get('sha256')!=hashlib.sha256(raw).hexdigest()):
        raise ValueError('patchcore_cache_execution_origin_changed')
    for path,expected in SOURCE_PINS.items():
        if op.file_sha(PROJECT/path)!=expected:raise ValueError('patchcore_cache_reviewed_source_changed')
    model=verify_research_model(value['development_report'])
    module=_export_parent()
    export=module.verify_export_report(value['export_report'],model)
    return verify_phase_derivation(value,cache_metadata,model,export)

def verify_phase_derivation(value,cache_metadata,model,export):
    from . import local_patchcore_operator as op
    from .comparison_cache import validate_index
    from .comparison_cache_packaging import from_raw_result
    from .patchcore import load_cohort,membership
    from .evaluation import FilePin
    manifest,records=load_cohort(FilePin(path=PROJECT/'configs/data/solidair-surface-v1.manifest.json',sha256=DATASET_SHA));members=membership(manifest,records)
    # Normal499 order is the original threshold input order, not sorted cache order.
    report=model['report'];cwd=Path(report['cwd']);threshold=op.read_pin(model['threshold'])
    all_train={r['sample_id']:r for r in members['fit']}
    train43=export['request']['samples'];all_train.update({r['sample_id']:r for r in train43})
    dev={r['sample_id']:r for r in members['dev']}
    lineage={'model_bundle':model['metrics']['model_bundle'],'inference_policy':model['metrics']['inference_policy'],
        'development_report_sha256':FilePin.model_validate(value['development_report']).sha256,
        'TRAIN43_export_report_sha256':FilePin.model_validate(value['export_report']).sha256,
        'normal_grid_spool_sha256':threshold['normal_grid_spool_sha256'],'dataset_manifest_sha256':DATASET_SHA}
    if value['lineage']!=lineage:raise ValueError('patchcore_cache_lineage_changed')
    expected={}
    normal_spool=cwd/'bank/normal-score-grid.f32'
    normal_before=op._stat_key(normal_spool);normal_hash=hashlib.sha256()
    with normal_spool.open('rb') as stream:
        for row in members['fit']:
            stride=((row['height']+7)//8)*((row['width']+7)//8)*4
            raw=stream.read(stride);normal_hash.update(raw)
            if len(raw)!=stride:raise ValueError('patchcore_cache_normal_spool_partial')
            expected[row['sample_id']]=(hashlib.sha256(raw).hexdigest(),'own_support_excluded')
        if stream.read(1):raise ValueError('patchcore_cache_normal_spool_trailing_bytes')
    if normal_before!=op._stat_key(normal_spool) or normal_hash.hexdigest()!=threshold['normal_grid_spool_sha256']:
        raise ValueError('patchcore_cache_normal_spool_changed')
    sources=[(pin,train43,'TRAIN') for pin in export['result']['batches']]
    sources += [(pin,None,'DEV') for pin in report['result']['value']['batches']]
    for pin,rows,role in sources:
        payload=op.read_pin(op.reference(pin),32*1024**2);ids=set(pin['sample_ids']) if role=='TRAIN' else set(payload['samples'])
        descriptors={identity:(all_train if role=='TRAIN' else dev)[identity] for identity in ids}
        for identity,raw_grid in from_raw_result(payload,descriptors):
            if identity in expected:raise ValueError('patchcore_cache_duplicate_raw_source')
            expected[identity]=(hashlib.sha256(raw_grid).hexdigest(),'frozen_full_bank')
    for role,descriptors in (('TRAIN',all_train),('DEV',dev)):
        pins=value['phases'][role];data_path=Path(pins['data']['path']);data_sha=op.file_sha(data_path)
        if data_sha!=pins['data']['sha256']:raise ValueError('patchcore_cache_pack_payload_changed')
        index_path=Path(pins['index']['path']);index_raw=index_path.read_bytes()
        if hashlib.sha256(index_raw).hexdigest()!=pins['index']['sha256'] or op.file_sha(index_path)!=pins['index']['sha256']:
            raise ValueError('patchcore_cache_pack_index_changed')
        index=validate_index(index_raw,role=role,data_sha256=data_sha,data_bytes=data_path.stat().st_size,
            expected_samples=descriptors,lineage_sha256=value['lineage_sha256'])
        with data_path.open('rb') as stream:
            for identity,row in sorted(index['samples'].items(),key=lambda v:v[1]['offset']):
                raw_grid=stream.read(row['bytes']);actual=hashlib.sha256(raw_grid).hexdigest()
                if (actual,row['bank_scope'])!=expected[identity] or actual!=row['sha256']:
                    raise ValueError('patchcore_cache_pack_not_derived_from_actual_model_grid')
            if stream.read(1):raise ValueError('patchcore_cache_pack_extra_bytes')
    if len(expected)!=717:raise ValueError('patchcore_cache_complete717_origin_required')
    return {'cache_lineage_sha256':value['lineage_sha256'],'model_execution_and_cleanup_verified':True,
        'DEV_labels_in_exporter':False,'confidence':None,'factory_qualified':False,
        'TRAIN_normal_support_exclusion':'same_original_support_excluded_global_selection_not_independent_LOO',
        'development_report':value['development_report'],
        'baseline_metrics':{key:model['metrics'][key] for key in
            ('native_policy','common_clean_dev','scoring_proof_sha256','binding')}}
