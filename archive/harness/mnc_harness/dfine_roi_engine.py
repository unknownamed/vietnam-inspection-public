"""Concrete crop-only D-FINE port on the existing native Job/audit lifecycle.

Default closed. Final TRAIN, same-payload fixed DEV and native-compatible
publication are independent prerequisites; a model name or JSON success flag
cannot register this engine. Qualification is replayed once per immutable
bundle, not for every readiness check or operator image.
"""
from __future__ import annotations
import ast
from copy import deepcopy
import hashlib
import io
import json
from pathlib import Path
from threading import RLock
import time
from types import FunctionType
from uuid import uuid4

from .roi_inspection_provider import (OwnedROICropEngine,VerifiedROIAdmission,
    VerifiedROIExecution,ROIProviderUnavailable,ImmutableROICrop,ROLE)
from .manual_roi import ModelBinding,digest as request_digest,canonical as request_json
from .adapters import dfine_roi_worker as worker

PROJECT=Path(__file__).resolve().parents[1]
ROOT=PROJECT/'runtime/dfine-roi-operator-v1'
QA=PROJECT/'qa-output/dfine-roi-operator-v1'
REGISTRATION=PROJECT/'configs/dfine-roi-operator-v1.json'
SMOKE_REGISTRATION=PROJECT/'configs/dfine-roi-smoke-v1.json'
EXPORT_REGISTRATION=PROJECT/'configs/dfine-roi-export-v1.json'
REGISTRATION_SHA=None
TRAIN_PARENT=('tools/run-lab-dfine-train-return-v2.py','d3e63c2ea1b0b24dba401e103b50f1d7b75c7a04fc1c856a88c0e2e982e88c9d')
DEV_PARENT=('tools/run-lab-dfine-dev-v6.py',None)
NATIVE_PARENT=('tools/run-dfine-windows-dev-v2.py','61b9f81ad9ac90d589edc1f4b9e1377a7647aacbbe3676d057676d26214fb54e')
SCORER=('mnc_harness/dfine_evaluation.py','c1b60547184fffd560e5adba2d0c5466f832b0bcf99aa442b982a6425a8180f2')


def require(ok,code):
    if ok is not True:raise ROIProviderUnavailable('dfine_roi_'+code)


def pin(path,c):
    path=Path(path).absolute();raw=c.read(path,limit=8*1024**2)
    return {'path':str(path),'sha256':c.digest(raw)}


def projection(raw,wire_request,crop_rows,wire,c):
    """Same c1 score/NMS arithmetic, explicit ROI validator and pixel output."""
    scorer=c.load(PROJECT/SCORER[0],SCORER[1],'mnc_harness._roi_frozen_native_score_projection')
    namespace=dict(scorer.__dict__);namespace['validate_inference_request']=wire.validate_request
    original=scorer.predictions_from_dfine_result
    score=FunctionType(original.__code__,namespace,original.__name__,original.__defaults__,original.__closure__)
    score.__kwdefaults__=original.__kwdefaults__
    require(score.__code__ is original.__code__,'native_projection_code_changed')
    policy=c.parse(c.read(PROJECT/c.POLICY_PATH,c.POLICY_SHA))
    value=c.scoring_projection(raw,wire_request['model_binding']['model_sha256'])
    predictions=score(value,wire_request,policy)
    rows=[];count=0
    for sample,row in zip(wire_request['samples'],crop_rows):
        selected=predictions[sample['sample_id']];detections=[]
        for box in selected.boxes:
            detections.append({'xyxy':[box.x*sample['width'],box.y*sample['height'],
                (box.x+box.width)*sample['width'],(box.y+box.height)*sample['height']],
                'defect_type':'surface_defect_suspected'})
        count+=len(detections)
        rows.append({'roi_id':row['roi_id'],'region':row['region'],'crop_pixel_sha256':sample['decoded_pixel_sha256'],
            'input_width':sample['width'],'input_height':sample['height'],
            'resize_policy':'affine_resize_without_padding_clip_to_ROI_v1','detections':detections})
    require(count<=200,'finding_limit_requires_review')
    return {'role':'OPERATOR_ROI_CROP_PREDICTIONS','request_sha256':wire_request['operator_request_sha256'],'crops':rows}


def crop_documents(request,crops,job,wire):
    """Validate actual RGB bytes and geometry; no original image path exists here."""
    from PIL import Image
    require(type(crops) is tuple and 1<=len(crops)<=32 and all(type(v) is ImmutableROICrop for v in crops),'immutable_crops_required')
    require(all(type(v.width) is int and type(v.height) is int and 0<v.width<=8192 and 0<v.height<=8192
        and wire.sha(v.encoded_sha256) and wire.sha(v.pixel_sha256) for v in crops)
        and sum(v.width*v.height for v in crops)<=20_000_000,'bounded_crop_pixels_required')
    require(request.get('role')==ROLE and request.get('confidence') is None
        and request.get('inspection_ROIs_are_defect_GT') is False,'operator_ROIs_are_not_DEV_or_GT')
    regions=request.get('regions');require(type(regions) is list and len(regions)==len(crops),'all_saved_ROIs_required')
    by_id={v['id']:v for v in regions};require(len(by_id)==len(regions),'duplicate_ROI')
    samples=[];rows=[];blobs={};seen=set();total=0
    for crop in crops:
        region=by_id.get(crop.roi_id);require(region is not None and crop.roi_id not in seen
            and request_json(region)==crop.region_json,'crop_region_changed')
        seen.add(crop.roi_id);raw=crop.encoded_png;total+=len(raw)
        require(type(raw) is bytes and 0<len(raw)<=64*1024**2 and total<=64*1024**2
            and hashlib.sha256(raw).hexdigest()==crop.encoded_sha256,'crop_encoded_bytes_changed')
        with Image.open(io.BytesIO(raw)) as photo:
            require(photo.format=='PNG' and photo.mode=='RGB' and getattr(photo,'n_frames',1)==1
                and photo.size==(crop.width,crop.height)==(region['width'],region['height']),'actual_RGB_crop_geometry_required')
            photo.load();pixels=hashlib.sha256(('RGB:%dx%d:'%photo.size).encode()+photo.tobytes()).hexdigest()
        require(pixels==crop.pixel_sha256,'crop_pixels_changed')
        identity=hashlib.sha256(wire.canonical({'request':request_digest(request),'roi_id':crop.roi_id,
            'encoded_sha256':crop.encoded_sha256,'pixel_sha256':pixels})).hexdigest()
        samples.append({'sample_id':identity,'image_path':str(ROOT/job/'input'/(identity+'.image')),
            'image_sha256':crop.encoded_sha256,'decoded_pixel_sha256':pixels,'width':crop.width,'height':crop.height})
        blobs[identity]=raw;rows.append({'roi_id':crop.roi_id,'region':deepcopy(region)})
    wire_request={'schema_version':1,'role':'OPERATOR_ROI_CROP_INPUTS_ONLY','job_id':job,
        'operator_request_sha256':request_digest(request),'model_binding':deepcopy(request['model_binding']),'samples':samples}
    return wire.validate_request(wire_request),rows,blobs


def validate_mapping(request,wire_request,rows,wire):
    wire.validate_request(wire_request)
    require(wire_request['operator_request_sha256']==request_digest(request)
        and wire_request['model_binding']==request['model_binding'] and type(rows) is list
        and len(rows)==len(wire_request['samples'])==len(request['regions']),'exact_operator_crop_request_required')
    regions={v['id']:v for v in request['regions']};seen=set()
    for sample,row in zip(wire_request['samples'],rows):
        require(type(row) is dict and set(row)=={'roi_id','region'} and row['roi_id'] in regions
            and row['roi_id'] not in seen and row['region']==regions[row['roi_id']]
            and (sample['width'],sample['height'])==(row['region']['width'],row['region']['height']),
            'exact_saved_ROI_mapping_required')
        identity=hashlib.sha256(wire.canonical({'request':request_digest(request),'roi_id':row['roi_id'],
            'encoded_sha256':sample['image_sha256'],'pixel_sha256':sample['decoded_pixel_sha256']})).hexdigest()
        require(sample['sample_id']==identity,'opaque_crop_identity_changed')
        seen.add(row['roi_id'])
    require(seen==set(regions),'all_saved_ROIs_required')


def stage_crop_inputs(cwd,context,manifest,gpu):
    if not gpu:return
    directory=cwd/'input';directory.mkdir()
    for sample in manifest['request']['samples']:
        raw=context['crop_bytes'][sample['sample_id']]
        require(str(directory/(sample['sample_id']+'.image'))==sample['image_path']
            and hashlib.sha256(raw).hexdigest()==sample['image_sha256'],'owned_crop_changed')
        with (directory/(sample['sample_id']+'.image')).open('xb') as stream:stream.write(raw)


def protected_parent(context,unchanged):
    """Reuse exact native lifecycle, inserting only opaque crop staging."""
    c=context['native'];base=c.load(PROJECT/NATIVE_PARENT[0],NATIVE_PARENT[1],'_roi_fixed_native_stage_parent')
    namespace=dict(base.__dict__);namespace.update(c=c,ROOT=ROOT,QA=QA,unchanged=unchanged,stage_crop_inputs=stage_crop_inputs)
    for name in ('write','publication_evidence','parent_error_diagnostic','parent_kernel_job_memory'):
        original=namespace[name]
        copied=FunctionType(original.__code__,namespace,name,original.__defaults__,original.__closure__)
        copied.__kwdefaults__=original.__kwdefaults__;namespace[name]=copied
    node=next(n for n in ast.parse((PROJECT/NATIVE_PARENT[0]).read_bytes()).body
        if isinstance(n,ast.FunctionDef) and n.name=='protected_stage')
    source=ast.unparse(node);target="for name, raw in [('train-manifest.json', context['train_raw'])"
    require(source.count(target)==1,'native_crop_staging_shape_changed')
    source=source.replace(target,'stage_crop_inputs(cwd, context, manifest, gpu)\n        '+target,1)
    exec(compile(source,str(PROJECT/NATIVE_PARENT[0]),'exec'),namespace)
    return namespace['protected_stage']


def stage_publication(stage,profile,c):
    c.validate_publication(stage.get('control_publication'))
    require(stage.get('publication_snapshot_excludes_current_report_call') is True,'publication_scope_required')
    location=ROOT/stage['job_id']/'control-publication-receipt.json'
    value=c.parse(c.read(location,limit=65536));before=stage['control_publication'];after=value.get('control_publication')
    require(value.get('purpose')=='completed_windows_control_report_publication_v1' and type(value.get('schema_version')) is int
        and value['schema_version']==1 and value.get('job_id')==stage['job_id'] and value.get('report_sha256')==c.fingerprint(stage)
        and value.get('parent_source_sha256')==profile['sources']['parent']['sha256']
        and value.get('registration_sha256')==c.fingerprint(profile) and value.get('cleanup_verified') is True
        and type(value.get('remaining_processes')) is int and value['remaining_processes']==0,'completed_native_control_publication_required')
    c.validate_publication(after)
    require(after['completed_calls']==before['completed_calls']+1 and after['last_by_kind']['heartbeat']==before['last_by_kind']['heartbeat']
        and after['total_retries']>=before['total_retries'],'final_publication_counter_changed')


def verify_native(report,context):
    c=context['native'];profile=context['native_profile'];namespace=dict(c.__dict__)
    namespace.update(registration=lambda v:worker.validate_profile(v,c),
        validate_stage_publication=lambda stage,reg:stage_publication(stage,reg,c))
    node=next(n for n in ast.parse((PROJECT/worker.BASE_CONTRACT[0]).read_bytes()).body
        if isinstance(n,ast.FunctionDef) and n.name=='verify_batch')
    source=ast.unparse(node)
    edits={"'windows_a5_fixed_dev_predictions_completed'":"'windows_a5_ROI_crop_predictions_completed'",
        "'post_gpu_exit_dev_runtime_inputs_payload_verified'":"'post_gpu_exit_ROI_runtime_inputs_payload_verified'",
        "after['inputs'].get('sample_count') == 25":"after['inputs'].get('sample_count') == len(request['samples'])"}
    for before,after in edits.items():
        require(source.count(before)==1,'native_ROI_verification_shape_changed');source=source.replace(before,after,1)
    original="before.get('predict_code_unchanged') is True"
    replacement="(before.get('predict_code_unchanged') is True if not model_only_loading else (before.get('predict_code_unchanged') is False and before.get('predict_math_unchanged') is True and before.get('checkpoint_loading_only_changed') is True and before.get('inference_artifact_format') == 'dfine_model_only_inference_v1'))"
    require(source.count(original)==1,'loading_only_receipt_shape_changed');source=source.replace(original,replacement,1)
    namespace['model_only_loading']=context.get('inference_artifact',{}).get('format')=='dfine_model_only_inference_v1'
    exec(compile(source,str(PROJECT/worker.BASE_CONTRACT[0]),'exec'),namespace)
    proof=namespace['verify_batch'](report,request=report['wire_request'],checkpoint=context['checkpoint'],registration_value=profile)
    require(report['gpu_stage'].get('gpu_used') is True and report['gpu_stage']['result.json']['value'].get('gpu_used') is True,
        'actual_GPU_prediction_required')
    return proof


def validate_final_evidence(trained,developed,binding,c):
    checkpoint=trained.get('durable_checkpoint') or {}
    require(trained.get('training_completed') is True and checkpoint.get('updates')==2520
        and type(checkpoint.get('updates')) is int and checkpoint.get('committed_exposures')==39920
        and type(checkpoint.get('committed_exposures')) is int and checkpoint.get('cursor')=={'epoch':40,'index':0}
        and type(checkpoint['cursor'].get('epoch')) is int and type(checkpoint['cursor'].get('index')) is int,
        'actual_completed_2520_TRAIN_required')
    require(developed.get('complete_full175') is True and developed.get('complete_clean157') is True
        and developed.get('cleanup_verified') is True and developed.get('scorer_sha256')==SCORER[1]
        and developed.get('checkpoint_sha256')==checkpoint['sha256']
        and developed.get('gt_manifest_sha256')==c.DATASET_SHA and developed.get('common_clean_cohort_sha256')==c.CLEAN_SHA
        and developed.get('inference_policy_sha256')==c.POLICY_SHA,'same_final_payload_fixed_DEV_required')
    return checkpoint


def artifact_pair(value,origin,binding,c):
    """Separate the scored origin from an explicitly different inference file.

    This is syntax/binding only. A model-only export additionally needs a
    concrete protected tensor-identity verifier and a model-only loader.
    It is never called a resumable TRAIN checkpoint.
    """
    require(value['scored_origin']=={k:origin[k] for k in ('path','sha256')},'scored_origin_pin_changed')
    artifact=value['inference_artifact'];require(type(artifact) is dict,'explicit_inference_artifact_required')
    if artifact.get('format')=='dfine_training_checkpoint_v1':
        require(set(artifact)=={'format','checkpoint'} and value['tensor_identity_receipt'] is None,
            'byte_identical_training_artifact_shape_required')
        checkpoint=artifact['checkpoint']
        require(checkpoint['sha256']==origin['sha256']==binding.model_sha256 and checkpoint['binding']==origin['binding'],
            'byte_identical_native_checkpoint_required')
        return {'format':artifact['format'],'checkpoint':checkpoint,'needs_model_only_export_loader':False}
    require(artifact.get('format')=='dfine_model_only_inference_v1' and set(artifact)=={'format','payload','metadata'},
        'explicit_model_only_artifact_format_required')
    for row in (artifact['payload'],artifact['metadata'],value['tensor_identity_receipt']):
        require(type(row) is dict and set(row)=={'path','sha256'} and type(row['path']) is str
            and Path(row['path']).is_absolute() and c.sha(row['sha256']),'model_only_artifact_and_identity_pins_required')
    require(artifact['payload']['sha256']==binding.model_sha256 and artifact['payload']['sha256']!=origin['sha256'],
        'distinct_native_inference_artifact_required')
    return {'format':artifact['format'],'scored_origin':value['scored_origin'],'inference_artifact':artifact,
        'tensor_identity_receipt':value['tensor_identity_receipt'],'needs_model_only_export_loader':True,
        'training_resume_authorized':False,'export_receipt_syntax_is_execution_authority':False}


def final_source(value,c):
    """Pinned concrete verifiers; called once when a bundle/export is opened."""
    require(type(TRAIN_PARENT[1]) is str and type(DEV_PARENT[1]) is str,'final_TRAIN_and_DEV_verifiers_not_registered')
    train=c.load(PROJECT/TRAIN_PARENT[0],TRAIN_PARENT[1],'_roi_final_TRAIN_validator');train_context=train.prepare()
    train_raw=c.read(PROJECT/value['training_report']['path'],value['training_report']['sha256'])
    trained=train.validate_success(c.parse(train_raw),context=train_context)
    dev=c.load(PROJECT/DEV_PARENT[0],DEV_PARENT[1],'_roi_final_fixed_DEV_validator');dev_context=dev.prepare()
    dev_raw=c.read(PROJECT/value['development_report']['path'],value['development_report']['sha256'])
    developed=dev.operator_admission_evidence(c.parse(dev_raw),context=dev_context)
    checkpoint=validate_final_evidence(trained,developed,None,c)
    return {'train':train,'train_context':train_context,'origin':checkpoint,'qualified_metrics':developed['metrics'],
        'training_report':value['training_report'],'development_report':value['development_report']}


def native_base(c):
    activation=c.load(PROJECT/c.DEPENDENCIES['train_activation'],c.FIXED_DEPENDENCIES['train_activation'],'_roi_native_bootstrap_only')
    base=activation.prepare();helper=c.load(PROJECT/c.DEPENDENCIES['train_worker'],c.FIXED_DEPENDENCIES['train_worker'],'_roi_native_assets_gate')
    helper.verified_assets_code(base['mc'],PROJECT/'runtime/dfine-windows-assets-v1',base['assets_code_pins'])
    geometry=c.load(PROJECT/'mnc_harness/dfine_training.py',c.GEOMETRY_SHA,'_roi_original_geometry')
    a5=c.load(PROJECT/'runtime/dfine-windows-assets-v1/code/mnc_harness/adapters/dfine_worker.py',c.A5_SHA,'_roi_original_A5_assets')
    binding=a5._binding(a5._verify_assets(PROJECT/'runtime/dfine-windows-assets-v1/assets.json'),
        geometry.validate_original_training_manifest(c.parse(base['train_raw'])),geometry.TrainSettings(**c.parse(base['settings_raw'])))
    return base,binding


def stage_context(q,blobs=None):
    c=q['native'];base=q['native_base'];profile=q['native_profile']
    return {'native':c,'registration':profile,'runtime':base['runtime'],'support':base['support'],'mc':base['mc'],
        'binding':q['native_binding'],'train_raw':base['train_raw'],'settings_raw':base['settings_raw'],
        'fit_receipt_raw':base['fit_receipt_raw'],'assets_code_pins':base['assets_code_pins'],'crop_bytes':blobs or {},
        'parent_guard':c.load(PROJECT/c.DEPENDENCIES['parent_guard'],c.FIXED_CONTROL_SOURCES['parent_guard'],'_roi_parent_sampler'),
        'control_publisher':c.load(PROJECT/c.DEPENDENCIES['control_publisher'],c.FIXED_CONTROL_SOURCES['control_publisher'],'_roi_CONTROL_publisher')}


def critical_unchanged(context):
    c=context['native']
    for path,expected in context['critical_pins'].items():c.read(path,expected)


def require_final_idle_tip(context):
    returned=context['train_context']['return_context'];owner=returned['backend_owner'];c=context['origin']
    access={'expected_sid':returned['registry_expected_sid'],'sid_reader':returned['registry_sid_reader']}
    tip,_=owner.read(PROJECT,**access)
    require(tip['active'] is None and tip['latest']['source_report']['sha256']==context['training_report']['sha256']
        and tip['latest']['payload_sha256']==c['sha256']
        and all(tip['latest'][k]==c[k] for k in ('updates','committed_exposures','cursor')),'final_current_tip_or_owner_changed')


def reserve_native_owner(context,attempt):
    """Caller holds both original locks; model-only export never moves TRAIN tip."""
    returned=context['train_context']['return_context'];owner=returned['backend_owner'];origin=context['origin']
    access={'expected_sid':returned['registry_expected_sid'],'sid_reader':returned['registry_sid_reader']}
    current,pin=owner.require_latest(PROJECT,expected_source_report_sha256=context['training_report']['sha256'],
        expected_payload_sha256=origin['sha256'],progress={k:origin[k] for k in ('updates','committed_exposures','cursor')},
        requested_backend='windows_cuda',**access)
    require(current['selected_backend']=='windows_cuda','Root_native_backend_selection_required')
    active={'backend':'windows_cuda','attempt_id':attempt,'parent_source_sha256':context['native_profile']['sources']['parent']['sha256'],
        'registration_sha256':context['native'].fingerprint(context['native_profile'])}
    updated={**deepcopy(current),'revision':current['revision']+1,'previous_sha256':pin,'active':active}
    owner.compare_exchange(PROJECT,pin,updated,locks_held=True,**access)
    return active


def release_native_owner(context,active,stages,*,expected_stages):
    """Unknown/missing cleanup retains active owner across requests and backends."""
    if not stages or len(stages)!=expected_stages:return False
    c=context['native']
    for value,gpu in stages:
        c.native_cleanup(value,gpu=gpu);stage_publication(value,context['native_profile'],c)
    returned=context['train_context']['return_context'];owner=returned['backend_owner']
    access={'expected_sid':returned['registry_expected_sid'],'sid_reader':returned['registry_sid_reader']}
    current,pin=owner.read(PROJECT,**access)
    require(current['active']==active,'native_owner_changed_during_cleanup')
    updated={**deepcopy(current),'revision':current['revision']+1,'previous_sha256':pin,'active':None}
    owner.compare_exchange(PROJECT,pin,updated,locks_held=True,cleanup_verified=True,**access)
    return True


def prepare_export(export_plan_sha256,*,qualified_source=None,native=None):
    c=worker.native_contract();require(c.sha(export_plan_sha256),'export_plan_not_registered')
    value=c.parse(c.read(EXPORT_REGISTRATION,export_plan_sha256,65536))
    require(type(value) is dict and set(value)=={'schema_version','purpose','native_profile','training_report','development_report',
        'scored_origin','source_copy'} and type(value['schema_version']) is int and value['schema_version']==1
        and value['purpose']=='reviewed_final_model_only_CPU_export_v1','fixed_export_plan_required')
    profile=worker.validate_profile(value['native_profile'],c);worker.sources_unchanged(profile,c)
    source=qualified_source or final_source(value,c)
    require(source['training_report']==value['training_report'] and source['development_report']==value['development_report']
        and value['scored_origin']=={k:source['origin'][k] for k in ('path','sha256')},'exact_scored_final_origin_required')
    copy=value['source_copy'];require(type(copy) is dict and set(copy)=={'path','sha256'}
        and copy['path']==str(PROJECT/'runtime/dfine-roi-origin-v1/source-checkpoint.pth')
        and copy['sha256']==source['origin']['sha256'],'fixed_readonly_origin_copy_required')
    base,binding=native or native_base(c)
    require({k:v for k,v in binding.items() if k!='runtime_pins_fingerprint'}==
        {k:v for k,v in source['origin']['binding'].items() if k!='runtime_pins_fingerprint'},'same_model_recipe_required')
    critical={str(EXPORT_REGISTRATION):export_plan_sha256,str(PROJECT/TRAIN_PARENT[0]):TRAIN_PARENT[1],str(PROJECT/DEV_PARENT[0]):DEV_PARENT[1]}
    for group in ('sources','dependencies'):
        critical.update({str(PROJECT/p['path']):p['sha256'] for p in profile[group].values()})
    for key in ('training_report','development_report'):critical[str(PROJECT/value[key]['path'])]=value[key]['sha256']
    return {'native':c,'native_profile':profile,'native_base':base,'native_binding':binding,'source_copy':copy,
        'export_registration':{'path':str(EXPORT_REGISTRATION),'sha256':export_plan_sha256},'critical_pins':critical,**source}


def validate_export_report(receipt_pin,*,context):
    q=context;c=q['native'];critical_unchanged(q);path=Path(receipt_pin['path'])
    require(path.parent==QA and path.name.endswith('-export.json'),'owned_export_receipt_required')
    report=c.parse(c.read(path,receipt_pin['sha256'],4*1024**2));stage=report['stage'];stage_pin=report['stage_pin']
    require(report.get('purpose')=='owned_final_model_only_export_v1' and report.get('export_registration')==q['export_registration']
        and report.get('native_owner_release_error_type') is None
        and report.get('source_copy')==q['source_copy'] and report.get('scored_origin')=={k:q['origin'][k] for k in ('path','sha256')}
        and report.get('source_profile_sha256')==c.fingerprint(q['native_profile'])
        and Path(stage_pin['path'])==QA/(stage['job_id']+'.json')
        and c.parse(c.read(stage_pin['path'],stage_pin['sha256']))==stage,'actual_export_source_and_stage_required')
    claim=ROOT/'export-claims'/(q['export_registration']['sha256']+'.json')
    require(c.parse(c.read(claim,limit=65536))=={'job_id':stage['job_id'],'export_registration':q['export_registration'],
        'scored_origin':report['scored_origin'],'state':'reserved_never_reset'},'actual_single_export_claim_required')
    c.native_stage(stage,gpu=False);body=stage['result.json']['value']
    require(stage.get('role')=='export_model_cpu' and stage.get('source_registration_sha256')==c.fingerprint(q['native_profile'])
        and c.fingerprint(body)==stage['result.json']['sha256'],'actual_export_worker_result_required')
    c.validate_stage_parent_guard(stage,body,q['native_profile']);c.validate_stage_kernel_memory(stage);stage_publication(stage,q['native_profile'],c)
    require(body.get('state')=='native_model_only_export_and_reload_verified' and body.get('gpu_used') is False
        and body.get('gpu_queried') is False and body.get('rng_restored') is False and body.get('training_resume_authorized') is False
        and body.get('source_sha256_before')==body.get('source_sha256_after')==q['origin']['sha256']
        and body.get('runtime_before')==body.get('runtime_after') and body['runtime_after'].get('manifest_sha256')==c.RUNTIME_SHA
        and body['runtime_after'].get('actual_all_file_sha256_verified') is True
        and body.get('source_pins_unchanged') is True and body.get('torch_cpu_imported') is True
        and body.get('model_constructed') is False and body.get('optimizer_constructed') is False
        and body.get('original_files_modified') is False,'actual_CPU_export_and_runtime_required')
    inputs=body.get('inputs_before')
    require(type(inputs) is dict and inputs==body.get('inputs_after') and inputs.get('native_binding')==q['native_binding']
        and inputs.get('train_manifest_sha256')==c.digest(q['native_base']['train_raw'])
        and inputs.get('settings_sha256')==c.digest(q['native_base']['settings_raw']),'actual_CPU_export_input_recheck_required')
    native=body.get('native_before')
    require(type(native) is dict and native==body.get('native_after')
        and all(native.get(k)==stage[k] for k in ('pid','owner_sid','process_created_filetime'))
        and native.get('gpu_uuid','missing') is None and native.get('job_memory_max_bytes')==c.LIMITS['job_memory_max_bytes']
        and native.get('cpu_count')==4 and native.get('cpu_affinity_mask')==stage['controls']['cpu_affinity_mask']
        and native.get('priority_class')=='BELOW_NORMAL','actual_CPU_export_native_controls_required')
    require(c.finite(report.get('elapsed_wall_seconds')) and report['elapsed_wall_seconds']>0,'actual_export_cost_required')
    identity=body.get('model_tensor_identity') or {}
    require(identity.get('all_equal') is True and identity.get('source')==identity.get('before_serialization')==identity.get('after_reload')
        and checked_model_fingerprint(identity.get('source'),c),'exact_model_tensor_identity_required')
    artifact=body['artifact'];metadata=body['metadata'];meta=c.parse(c.read(metadata['path'],metadata['sha256'],1024**2))
    require(meta==metadata['value'] and type(meta.get('schema_version')) is int and meta['schema_version']==1
        and meta.get('purpose')=='dfine_model_only_inference_metadata_v1'
        and meta.get('origin_checkpoint')=={k:q['origin'][k] for k in ('path','sha256')}
        and meta.get('payload')==artifact and meta.get('model_tensor_fingerprint')==identity['source']
        and meta.get('native_binding')==q['native_binding'] and meta.get('training_resume_authorized') is False
        and meta.get('original_a5_sha256')==c.A5_SHA and meta.get('geometry_sha256')==c.GEOMETRY_SHA
        and meta.get('source_runtime_manifest_sha256')==c.RUNTIME_SHA and meta.get('scores_are_calibrated_probabilities') is False,
        'actual_model_only_artifact_metadata_required')
    require(Path(artifact['path']).parent==ROOT/stage['job_id']/'inference'
        and Path(metadata['path']).parent==Path(artifact['path']).parent and type(artifact.get('bytes')) is int
        and 0<artifact['bytes']<=2*1024**3,'own_bounded_model_only_artifact_required')
    return {'inference_artifact':{'format':'dfine_model_only_inference_v1',
        'payload':{k:artifact[k] for k in ('path','sha256')},'metadata':{k:metadata[k] for k in ('path','sha256')}},
        'native_binding':q['native_binding'],'model_tensor_fingerprint':identity['source'],
        'scored_origin':report['scored_origin'],'training_resume_authorized':False,'native_metric_parity_claimed':False}


def checked_model_fingerprint(value,c):
    return (type(value) is dict and set(value)=={'algorithm','sha256','tensor_count','tensor_bytes','container_count','scalar_count'}
        and value['algorithm']=='typed_containers_and_exact_cpu_tensor_bytes_sha256_v1' and c.sha(value['sha256'])
        and type(value['tensor_count']) is int and 0<value['tensor_count']<=20000
        and type(value['tensor_bytes']) is int and 0<value['tensor_bytes']<=2*1024**3
        and type(value['container_count']) is int and value['container_count']==1
        and type(value['scalar_count']) is int and value['scalar_count']==0)


def export_model(export_plan_sha256):
    started=time.monotonic();q=prepare_export(export_plan_sha256);base=q['train_context']['return_context']['windows_context'];c=q['native']
    with base['migration'].same_lab_run_lock(),base['support'].execution_lock():
        critical_unchanged(q);require_final_idle_tip(q)
        ROOT.mkdir(parents=True,exist_ok=True);QA.mkdir(parents=True,exist_ok=True);job=str(uuid4());runtime=stage_context(q)
        runtime['runtime'].check_host(runtime['runtime'].host_resources(ROOT),admission=True)
        claims=ROOT/'export-claims';claims.mkdir(exist_ok=True)
        claim={'job_id':job,'export_registration':q['export_registration'],'scored_origin':{k:q['origin'][k] for k in ('path','sha256')},
            'state':'reserved_never_reset'}
        with (claims/(export_plan_sha256+'.json')).open('xb') as stream:stream.write(c.canonical(claim))
        stage=protected_parent(runtime,lambda _:critical_unchanged(q))
        active=reserve_native_owner(q,job);ended=[];release_error=None
        try:
            value,stage_pin=stage(runtime,{'role':'export_model_cpu','source_copy':q['source_copy'],'source_checkpoint':q['origin'],
                'native_binding':q['native_binding']},gpu=False,job_id=job)
            ended.append((value,False))
        finally:
            # Retain the owner if cleanup evidence itself is unknown. Preserve
            # an already-active original exception from the stage.
            import sys
            original=sys.exc_info()[1]
            try:release_native_owner(q,active,ended,expected_stages=1)
            except BaseException as error:
                if original is None:release_error=error
        report={'purpose':'owned_final_model_only_export_v1','scored_origin':{k:q['origin'][k] for k in ('path','sha256')},
            'source_copy':q['source_copy'],'source_profile_sha256':c.fingerprint(q['native_profile']),
            'export_registration':q['export_registration'],'stage':value,'stage_pin':stage_pin,
            'elapsed_wall_seconds':time.monotonic()-started,'training_resume_authorized':False,
            'native_owner_release_error_type':None if release_error is None else type(release_error).__name__[:80]}
        path=QA/(job+'-export.json');raw=c.canonical(report)
        with path.open('xb') as stream:stream.write(raw)
        pin={'path':str(path),'sha256':c.digest(raw)}
        if release_error is not None:raise release_error
        validate_export_report(pin,context=q);return pin


def validate_native_smoke(receipt_pin,*,context):
    c=context['native'];path=Path(receipt_pin['path'])
    require(path.parent==QA and path.name.endswith('-execution.json'),'actual_native_smoke_receipt_required')
    report=c.parse(c.read(path,receipt_pin['sha256'],4*1024**2))
    require(report.get('native_smoke_only') is True and report.get('native_metric_parity_claimed') is False
        and report.get('source_checkpoint_sha256')==context['origin_checkpoint']['sha256']
        and report.get('inference_artifact')==context['inference_artifact']
        and report['operator_request']['model_binding']==context['model_binding'].model_dump(),'same_artifact_native_smoke_required')
    validate_mapping(report['operator_request'],report['wire_request'],report['crop_rows'],context['wire'])
    verify_native(report,context)
    for key,pinkey in (('gpu_stage','gpu_stage_pin'),('audit_stage','audit_stage_pin')):
        stage=report[key];row=report[pinkey]
        require(Path(row['path'])==QA/(stage['job_id']+'.json') and c.parse(c.read(row['path'],row['sha256']))==stage,
            'native_smoke_retained_stage_changed')
    raw=c.read(Path(report['gpu_stage']['cwd'])/'predictions.json',report['gpu_stage']['result.json']['value']['prediction_sha256'],64*1024**2)
    require(projection(raw,report['wire_request'],report['crop_rows'],context['wire'],c)==report['predictions'],'native_smoke_projection_changed')
    return {'actual_native_ROI_smoke_verified':True,'native_metric_parity_claimed':False}


def verify_bundle(bundle_sha256=None,*,smoke_only=False):
    """One expensive final-proof replay, before a cached immutable admission."""
    selected=REGISTRATION_SHA if bundle_sha256 is None else bundle_sha256
    require(type(selected) is str and type(TRAIN_PARENT[1]) is str and type(DEV_PARENT[1]) is str,'final_bundle_not_registered')
    configuration=SMOKE_REGISTRATION if smoke_only else REGISTRATION
    c=worker.native_contract();raw=c.read(configuration,selected,65536);value=c.parse(raw)
    require(type(value) is dict and set(value)=={'schema_version','purpose','use_scope','native_profile','model_binding',
        'scored_origin','inference_artifact','tensor_identity_receipt','export_registration','native_roi_smoke',
        'training_report','development_report','evidence_scope','input_product_scope_qualified','input_product_families','views'} and type(value['schema_version']) is int
        and value['schema_version']==1 and value['purpose']=='qualified_final_dfine_ROI_development_review_bundle_v1'
        and value['use_scope']=='development_review','fixed_development_review_bundle_required')
    profile=worker.validate_profile(value['native_profile'],c);worker.sources_unchanged(profile,c)
    wire=worker.fixed(PROJECT/worker.CONTRACT,worker.CONTRACT_SHA,'_roi_registered_operator_wire')
    binding=ModelBinding.model_validate(value['model_binding']);require(binding.policy_sha256==wire.digest(wire.canonical(wire.ROI_POLICY)),
        'explicit_ROI_policy_required')
    source=final_source(value,c);checkpoint=source['origin']
    validate_input_scope(value)
    pair=artifact_pair(value,checkpoint,binding,c)
    base,native_binding=native_base(c)
    if pair['needs_model_only_export_loader']:
        export_pin=value['export_registration'];require(type(export_pin) is dict and export_pin.get('path')==str(EXPORT_REGISTRATION),
            'fixed_export_registration_required')
        export_context=prepare_export(export_pin['sha256'],qualified_source=source,native=(base,native_binding))
        exported=validate_export_report(value['tensor_identity_receipt'],context=export_context)
        require(exported['inference_artifact']==value['inference_artifact'] and exported['native_binding']==native_binding,
            'actual_protected_tensor_identity_export_required')
        local={'path':pair['inference_artifact']['payload']['path'],'sha256':binding.model_sha256,
            'binding':native_binding,'settings_sha256':native_binding['settings_sha256']}
    else:
        require(value['export_registration'] is None,'unexpected_export_registration')
        local=pair['checkpoint'];require(native_binding==local['binding'],'native_binding_changed')
    require(Path(local['path']).is_absolute() and Path(local['path']).exists(),'native_compatible_final_publication_required')
    critical={str(configuration):selected,str(PROJECT/DEV_PARENT[0]):DEV_PARENT[1],str(PROJECT/TRAIN_PARENT[0]):TRAIN_PARENT[1]}
    critical.update({str(PROJECT/v['path']):v['sha256'] for v in profile['sources'].values()})
    critical.update({str(PROJECT/v['path']):v['sha256'] for v in profile['dependencies'].values()})
    if pair['needs_model_only_export_loader']:
        for row in (value['inference_artifact']['metadata'],value['tensor_identity_receipt'],value['export_registration']):
            critical[row['path']]=row['sha256']
    else:
        for name in ('pointer','commit','receipt'):critical[local[name]['path']]=local[name]['sha256']
    for key in ('training_report','development_report'):critical[str(PROJECT/value[key]['path'])]=value[key]['sha256']
    context={'native':c,'wire':wire,'registration':value,'registration_sha256':selected,'smoke_only':smoke_only,
        'native_profile':profile,'native_binding':native_binding,'checkpoint':local,'origin_checkpoint':checkpoint,'inference_artifact':value['inference_artifact'],
        'critical_pins':critical,'native_base':base,**source,'model_binding':binding}
    if smoke_only:require(value['native_roi_smoke'] is None,'smoke_configuration_must_not_claim_prior_smoke')
    else:
        smoke=value['native_roi_smoke'];require(type(smoke) is dict,'actual_native_ROI_smoke_required')
        validate_native_smoke(smoke,context=context);critical[smoke['path']]=smoke['sha256']
    return context


def validate_input_scope(value):
    from .catalog import PRODUCT_FAMILIES
    allowed={v['id'] for v in PRODUCT_FAMILIES};families=value.get('input_product_families')
    require(value.get('evidence_scope')=='public_solidair_surface_DEV175_clean157'
        and value.get('input_product_scope_qualified') is False and type(families) is list and families
        and len(set(families))==len(families) and all(type(v) is str and v in allowed for v in families)
        and type(value.get('views')) is list and value['views'] and len(set(value['views']))==len(value['views'])
        and all(type(v) is str and 0<len(v)<=80 for v in value['views']),'explicit_unqualified_catalog_input_scope_required')
    return value


class DfineROICropEngine(OwnedROICropEngine):
    """Application-owned fixed backend. There is no HTTP-selected command/path."""
    def __init__(self,bundle_sha256=None,*,_reviewed_smoke=False):
        self.context=verify_bundle(bundle_sha256,smoke_only=_reviewed_smoke);self.lock=RLock();self.last_failure=None
        self.registration_sha=self.context['registration_sha256']
        c=self.context['native'];proof={'purpose':'verified_final_ROI_development_review_bundle_snapshot_v1',
            'registration_sha256':self.registration_sha,'critical_pins':self.context['critical_pins'],
            'scored_final_2520_origin_sha256':self.context['origin_checkpoint']['sha256'],
            'native_inference_artifact_sha256':self.context['checkpoint']['sha256'],
            'performance_metrics':self.context['qualified_metrics'],'use_scope':'development_review',
            'factory_qualified':False,'ROI_accuracy_qualified':False,'native_metric_parity_claimed':False,'confidence':None}
        root=ROOT/'bundles';root.mkdir(parents=True,exist_ok=True);path=root/(self.registration_sha+'.json');raw=c.canonical(proof)
        if path.exists():require(c.read(path)==raw,'bundle_snapshot_changed')
        else:
            with path.open('xb') as stream:stream.write(raw)
        self.bundle_receipt={'path':str(path),'sha256':c.digest(raw)}

    @classmethod
    def for_reviewed_native_smoke(cls,smoke_bundle_sha256):
        """Trusted local caller only; admission() stays blocked, no Store commit."""
        return cls(smoke_bundle_sha256,_reviewed_smoke=True)

    def unchanged(self):
        c=self.context['native']
        for path,expected in self.context['critical_pins'].items():c.read(path,expected)
        c.read(self.bundle_receipt['path'],self.bundle_receipt['sha256'])

    def admission(self):
        require(not self.context.get('smoke_only',False),'native_smoke_is_not_product_admission')
        self.unchanged();v=self.context['registration']
        return VerifiedROIAdmission(self.registration_sha,self.context['model_binding'],tuple(v['input_product_families']),tuple(v['views']),
            ('surface_defect_suspected',),deepcopy(self.bundle_receipt),'development_review')

    def runtime_context(self,blobs):
        return stage_context(self.context,blobs)

    def execute(self,request,crops):
        with self.lock:return self._execute_retaining_failure(request,crops)

    def _execute_retaining_failure(self,request,crops):
        self.last_failure=None
        try:return self._execute(request,crops)
        except BaseException as original:
            try:
                record=getattr(self,'_ended_stages',None)
                if record and record['operator_request_sha256']==request_digest(request):
                    c=self.context['native'];value={**record,'qualification_granted':False,
                        'error_type':type(original).__name__[:80],'registration_sha256':self.registration_sha}
                    path=QA/(record['stages'][0]['job_id']+'-failed-execution.json');raw=c.canonical(value)
                    with path.open('xb') as stream:stream.write(raw)
                    self.last_failure={'path':str(path),'sha256':c.digest(raw)}
            except BaseException:pass  # Failure evidence must not replace the original.
            raise

    def _execute(self,request,crops):
        with self.lock:
            self._ended_stages=None
            self.unchanged();require(request['model_binding']==self.context['model_binding'].model_dump()
                and request.get('provider_registration_sha256')==self.registration_sha,'operator_model_registration_changed')
            c=self.context['native'];wire=self.context['wire'];gpu_job=str(uuid4());cpu_job=str(uuid4())
            wire_request,rows,blobs=crop_documents(request,crops,gpu_job,wire);runtime=self.runtime_context(blobs)
            base=self.context['train_context']['return_context']['windows_context']
            with base['migration'].same_lab_run_lock(),base['support'].execution_lock():
                self.unchanged()
                # The final TRAIN owner/tip is checked freshly under the original
                # locks, independently of cached metrics and before any Job.
                returned=self.context['train_context']['return_context'];owner=returned['backend_owner']
                access={'expected_sid':returned['registry_expected_sid'],'sid_reader':returned['registry_sid_reader']}
                cp=self.context['checkpoint'];origin=self.context['origin_checkpoint'];tip,_=owner.read(PROJECT,**access)
                require(tip['active'] is None and tip['latest']['source_report']['sha256']==self.context['training_report']['sha256']
                    and tip['latest']['payload_sha256']==origin['sha256']
                    and all(tip['latest'][k]==origin[k] for k in ('updates','committed_exposures','cursor')),'final_current_tip_or_owner_changed')
                ROOT.mkdir(parents=True,exist_ok=True);QA.mkdir(parents=True,exist_ok=True)
                stage=protected_parent(runtime,lambda _:self.unchanged())
                report={'purpose':'owned_native_ROI_crop_execution_v1','operator_request':deepcopy(request),'wire_request':wire_request,
                    'crop_rows':rows,'source_registration_sha256':c.fingerprint(runtime['registration']),
                    'parent_source_sha256':runtime['registration']['sources']['parent']['sha256'],'source_pins_unchanged':False}
                common={'checkpoint':cp,'request':wire_request,'source_checkpoint':origin}
                if self.context['inference_artifact']['format']=='dfine_model_only_inference_v1':
                    common['inference_artifact']=self.context['inference_artifact']
                active=reserve_native_owner(self.context,gpu_job);ended=[];expected_stages=1
                try:
                    gpu,gpu_pin=stage(runtime,{'role':'predict_gpu',**common},gpu=True,job_id=gpu_job)
                    ended.append((gpu,True))
                    self._ended_stages={'operator_request_sha256':request_digest(request),
                        'stages':[{'job_id':gpu_job,'pin':gpu_pin,'gpu':True}]}
                    report.update(gpu_stage=gpu,gpu_stage_pin=gpu_pin)
                    c.native_stage(gpu,gpu=True)
                    leaf=gpu['result.json']['value']
                    expected_stages=2
                    cpu,cpu_pin=stage(runtime,{'role':'post_exit_cpu_audit',**common,'gpu_cwd':gpu['cwd'],
                        'gpu_stage_job_id':gpu_job,'gpu_stage_externally_cleaned':True,'prediction_sha256':leaf['prediction_sha256']},gpu=False,job_id=cpu_job)
                    ended.append((cpu,False))
                    self._ended_stages['stages'].append({'job_id':cpu_job,'pin':cpu_pin,'gpu':False})
                    report.update(audit_stage=cpu,audit_stage_pin=cpu_pin);self.unchanged();report['source_pins_unchanged']=True
                    verify_native(report,self.context)
                    prediction=c.read(Path(gpu['cwd'])/'predictions.json',leaf['prediction_sha256'],64*1024**2)
                    report['predictions']=projection(prediction,wire_request,rows,wire,c)
                    report.update(cleanup_verified=True,remaining_processes=0,registration_sha256=self.registration_sha,
                        raw_scores_kind='uncalibrated_model_scores',confidence=None,factory_qualified=False,
                        source_checkpoint_sha256=origin['sha256'],inference_artifact=self.context['inference_artifact'],
                        native_smoke_only=self.context.get('smoke_only',False),native_metric_parity_claimed=False)
                    path=QA/(gpu_job+'-execution.json');raw=c.canonical(report)
                    with path.open('xb') as stream:stream.write(raw)
                    return {'path':str(path),'sha256':c.digest(raw)}
                finally:
                    import sys
                    original=sys.exc_info()[1]
                    try:release_native_owner(self.context,active,ended,expected_stages=expected_stages)
                    except BaseException:
                        if original is None:raise

    def verify(self,receipt_pin,request):
        self.unchanged();c=self.context['native'];path=Path(receipt_pin['path'])
        require(path.parent==QA and path.name.endswith('-execution.json'),'owned_execution_receipt_required')
        report=c.parse(c.read(path,receipt_pin['sha256'],4*1024**2))
        require(report['operator_request']==request and report.get('registration_sha256')==self.registration_sha
            and report.get('source_checkpoint_sha256')==self.context['origin_checkpoint']['sha256']
            and report.get('inference_artifact')==self.context['inference_artifact']
            and report.get('native_smoke_only')==self.context.get('smoke_only',False)
            and report.get('native_metric_parity_claimed') is False,'retained_operator_request_changed')
        validate_mapping(request,report['wire_request'],report['crop_rows'],self.context['wire'])
        verify_native(report,self.context)
        for stage_name,pin_name in (('gpu_stage','gpu_stage_pin'),('audit_stage','audit_stage_pin')):
            stage=report[stage_name];stored=report[pin_name]
            require(Path(stored['path'])==QA/(stage['job_id']+'.json') and c.parse(c.read(stored['path'],stored['sha256']))==stage,'retained_stage_changed')
        leaf=report['gpu_stage']['result.json']['value'];raw=c.read(Path(report['gpu_stage']['cwd'])/'predictions.json',leaf['prediction_sha256'],64*1024**2)
        predictions=projection(raw,report['wire_request'],report['crop_rows'],self.context['wire'],c)
        require(predictions==report['predictions'] and report.get('confidence') is None,'retained_ROI_projection_changed')
        return VerifiedROIExecution(request_digest(request),self.registration_sha,predictions,deepcopy(receipt_pin),True,0)

    def verify_failure(self,request):
        if self.last_failure is None:return None
        self.unchanged();c=self.context['native'];value=c.parse(c.read(self.last_failure['path'],self.last_failure['sha256']))
        require(value.get('qualification_granted') is False and value.get('operator_request_sha256')==request_digest(request)
            and value.get('registration_sha256')==self.registration_sha and 1<=len(value['stages'])<=2,'own_failed_execution_receipt_required')
        for row in value['stages']:
            require(type(row['gpu']) is bool and Path(row['pin']['path'])==QA/(row['job_id']+'.json'),'own_ended_stage_required')
            stage=c.parse(c.read(row['pin']['path'],row['pin']['sha256']))
            require(stage['job_id']==row['job_id'],'own_ended_stage_changed')
            c.native_cleanup(stage,gpu=row['gpu']);stage_publication(stage,self.context['native_profile'],c)
        return VerifiedROIExecution(request_digest(request),self.registration_sha,{},deepcopy(self.last_failure),True,0)
