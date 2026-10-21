# ARCHIVAL TEMPLATE: host values redacted in package copy; not an executable installation. Original pinned source remains unchanged.
"""QUERY1의 이미 종료된 서버 소유 결과만 검증한다. 모델·SSH를 호출하지 않는다."""
from __future__ import annotations
from copy import deepcopy
import hashlib,io,math
from pathlib import Path
from uuid import UUID
from array import array
import sys
from PIL import Image
from .manual_roi import digest
from .casting_head512_cal128_profile_v1 import ROOT,SCOPE,FEATURE_RECIPE,require,read,doc,sha
from .adapters.casting_head512_cal128_v1 import OwnedCastingMeanQueryVerifier,VerifiedCastingMeanQuery
from .adapters.dino_normal_query_v1 import _canonical_input

PURPOSE='dino7b_casting_A512_fixedhead_query1_mean_v1'
GPU='GPU-<HOST_EXECUTION_ID>'
SOURCE_PINS={
 'tools/lab-dinov3-7b-casting-A512-mean-query1-v1.py':'8294721cf4c9777d591f1bcc5958597c0a70d884f0c70f936346f08dd3f203fb',
 'tools/run-lab-dinov3-7b-casting-A512-mean-query1-v1.py':'21bd6dfe517765aa65af12619cb0186f97e0a9523917f1879698445cef3a3359',
 'mnc_harness/dinov3_7b_casting_A512_mean_query1_guard_v1.py':'4a72fabc2d183bc2cf83e769f52968c07527dd51827b368df412775d93e911d6'}
BASELINE=('qa-output/dino-7B-casting-additional-cal64-feature-v2/<HOST_EXECUTION_ID>.json','ad7197a6d4f7a18ad718703c1255a219a376ebd473bf768d4e1cea630fe783f9')

def pin(path):
    p=Path(path).resolve();return {'path':str(p),'sha256':sha(read(p))}
def plain_pin(value):return type(value) is dict and set(value)=={'path','sha256'}
def source_map(freeze):
    rows=freeze['source_pins'];require(type(rows) is list and len(rows)==len({str(Path(x['path']).resolve() if Path(x['path']).is_absolute() else (ROOT/x['path']).resolve()) for x in rows}),'unique_source_pins')
    return {str((Path(x['path']) if Path(x['path']).is_absolute() else ROOT/x['path']).resolve()):x for x in rows}

def verify_closed_owned(report):
    """기존 closed CAL64 소유 검증과 같은 조건이며 QUERY1만 고정한다."""
    require(report.get('purpose')==PURPOSE and report.get('state')=='complete_unscored' and report.get('exit_code')==0 and report.get('execution_attempted') is True,'one_QUERY_completed_parent')
    require(all(report.get(k) is True for k in ('cleanup_verified','source_post_verified','ssh_connection_closed')),'owned_source_SSH_not_closed')
    require(type(report.get('new_model_forwards')) is int and report['new_model_forwards']==1 and type(report.get('new_optimizer_updates')) is int and report['new_optimizer_updates']==0
        and type(report.get('REF_CAL_forwards')) is int and report['REF_CAL_forwards']==0 and report.get('CLS_exported') is False and report.get('feature_recipe')==FEATURE_RECIPE,'one_mean_no_REF_CAL_or_optimizer')
    spec=report['spec'];job=report['job_id'];require(str(UUID(job))==job,'canonical_job_id');unit='mnc-harness-'+job+'.service';cwd='/tmp/mnc-harness-1015/'+job
    require(spec['own_uid']==1015 and spec['gpu_uuid']==GPU and spec['cwd']==cwd and spec['command']['training_scope']==SCOPE
        and spec['guardian_sha256']==SOURCE_PINS['mnc_harness/dinov3_7b_casting_A512_mean_query1_guard_v1.py']
        and spec['command']['entrypoint_sha256']==SOURCE_PINS['tools/lab-dinov3-7b-casting-A512-mean-query1-v1.py'],'exact_owned_worker_guard_scope')
    audits=report['audits'];require(len(audits)==2,'two_exit_observations_required');previous=None
    for audit in audits:
        receipt=audit['receipt']
        require(all(audit.get(k) is True for k in ('unit_inactive','guardian_identity_absent','proc_scan_complete','source_pins_unchanged')) and audit['cgroup_members']==audit['owned_cwd_processes']==[],'owned_exit_observation_incomplete')
        require(receipt['job_id']==job and receipt['unit']==unit and receipt['gpu_uuid']==GPU and receipt['guardian_sha256']==spec['guardian_sha256'] and receipt['training_scope']==SCOPE
            and receipt['state']=='worker_succeeded' and receipt['worker_exit_code']==0 and receipt['worker_cleanup_verified'] is True and receipt['training_runtime_postexit_verified'] is True
            and receipt['remaining_worker_processes']==receipt['remaining_owned_gpu_processes']==0,'exact_exit_evidence')
        keys={tuple(v) for v in receipt['owned_identity_keys']}
        for name in ('guardian','worker'):
            identity=receipt[name]
            require((identity['pid'],identity['uid'],identity['start_ticks']) in keys and identity['uid']==1015 and identity['cwd']==cwd and identity['pid']==identity['pgid']
                and all(type(identity[k]) is int and identity[k]>0 for k in ('pid','pgid','start_ticks')) and identity['cgroup'].endswith('/'+unit),'UID_start_cwd_PGID_cgroup_changed')
        require(receipt['guardian']['cgroup']==receipt['worker']['cgroup'] and receipt['guardian']['pid']!=receipt['worker']['pid'],'distinct_owned_parent_worker')
        snapshot=audit['snapshot'];require(snapshot['gpu_telemetry_complete'] is True and any(v['uuid']==GPU for v in snapshot['gpus']) and not any((v['pid'],v['uid'],v['start_ticks']) in keys for v in snapshot['gpu_processes']),'remaining_owned_GPU_unknown')
        observed=audit['observed_monotonic'];require(type(observed) in (int,float) and math.isfinite(observed) and (previous is None or observed>previous),'ordered_exit_observations');previous=observed

class ClosedCastingMeanQueryVerifier(OwnedCastingMeanQueryVerifier):
    """Root가 등록한 소스 freeze와 이미 저장된 단일 결과를 읽어 proof를 발급한다."""
    def __init__(self,static_source_freeze):
        self.static_pin=pin(static_source_freeze);self.static=doc(self.static_pin['path'],self.static_pin['sha256']);require(self.static.get('review_state')=='Root_reviewed_frozen','Root_static_source_registration')
        self.static_sources=source_map(self.static)
        for path,expected in SOURCE_PINS.items():
            row=self.static_sources.get(str((ROOT/path).resolve()));require(row is not None and row['sha256']==expected,'fixed_QUERY_source_pin_required')
        self._sources()
    def _sources(self):
        read(self.static_pin['path'],self.static_pin['sha256'])
        for row in self.static_sources.values():require(len(read(row['path'],row['sha256']))==row['bytes'],'static_source_size_changed')

    def verify(self,receipt_pin,feature_request):
        require(plain_pin(receipt_pin),'exact_parent_receipt_pin');self._sources();report=doc(receipt_pin['path'],receipt_pin['sha256']);verify_closed_owned(report)
        require(feature_request['scope']==SCOPE and feature_request['role']=='QUERY' and feature_request['width']==feature_request['height']==512 and feature_request['feature_recipe']==FEATURE_RECIPE,'fixed_feature_request')
        require(plain_pin(report['server_binding']) and plain_pin(report['server_cohort']) and plain_pin(report['original_operator_request']) and plain_pin(report['freeze']),'server_evidence_pins')
        binding=doc(report['server_binding']['path'],report['server_binding']['sha256']);session=binding['session_id'];require(str(UUID(session))==session,'canonical_server_session')
        data=Path(report['server_binding']['path']).resolve().parent
        require(data in [ROOT/'runtime/dino-7B-operator-crop-query-v2'/session,ROOT/'runtime/dino-7B-casting-A512-mean-query1-v1'/session]
            and Path(receipt_pin['path']).resolve()==ROOT/'qa-output/dino-7B-casting-A512-mean-query1-v1'/session/(report['job_id']+'.json'),'server_owned_session_paths')
        require(set(binding)=={'schema_version','purpose','session_id','inputs','cohort'} and binding['schema_version']==1 and binding['purpose']=='server_owned_native512_crop_query_v2'
            and Path(report['server_binding']['path']).resolve()==data/'binding.json' and report['server_cohort']==binding['cohort'],'server_binding_contract')
        require(plain_pin(binding['inputs']) and plain_pin(binding['cohort']) and Path(binding['inputs']['path']).resolve()==data/'inputs.json' and Path(binding['cohort']['path']).resolve()==data/'cohort.json','bound_private_cohort_inputs')
        inputs=doc(binding['inputs']['path'],binding['inputs']['sha256']);cohort=doc(binding['cohort']['path'],binding['cohort']['sha256'])
        require(set(inputs)=={'schema_version','cohort_sha256','samples'} and inputs['schema_version']==1 and inputs['cohort_sha256']==binding['cohort']['sha256']==report['cohort_sha256']
            and binding['inputs']['sha256']==report['input_manifest_sha256'] and len(inputs['samples'])==1,'same_QUERY_inputs_cohort')
        require(cohort['request']==report['original_operator_request'] and Path(cohort['request']['path']).resolve()==data/'operator-request.json','same_original_operator_request_pin')
        original=doc(cohort['request']['path'],cohort['request']['sha256']);require(digest(original)==cohort['request_sha256']==feature_request['operator_request_sha256'],'original_request_digest')
        row=inputs['samples'][0];region=original['regions'][0]
        require(set(row)=={'role','sample_id','image_path','image_sha256','decoded_pixel_sha256','width','height'} and row['role']=='QUERY' and row['sample_id']==feature_request['sample_id']==digest({'request':digest(original),'roi':region['id']})
            and row['width']==row['height']==512 and Path(row['image_path']).resolve()==data/'crop.png','one_canonical_QUERY_row')
        require(original['product_key']=='CASTING512-DEV' and original['product_family']=='other' and original['view']=='front' and original['role']=='OPERATOR_MANUAL_ROI_INPUTS_ONLY'
            and original['inspection_ROIs_are_defect_GT'] is False and original['confidence'] is None and len(original['regions'])==1 and region==feature_request['region']==cohort['region']
            and cohort['roi_id']==region['id'] and all(type(region[k]) is int and region[k]==v for k,v in {'x':0,'y':0,'width':512,'height':512}.items()),'same_native_fullframe_request')
        _path,_bytes,_before,pixel=_canonical_input(feature_request['image_path'],original['image'])
        require(original['image']['image_sha256']==feature_request['image_sha256'] and pixel==feature_request['decoded_pixel_sha256']==row['decoded_pixel_sha256']==cohort['raw_RGB_sha256'],'source_rawRGB_binding')
        crop=read(data/'crop.png',row['image_sha256'])
        with Image.open(io.BytesIO(crop)) as im:
            require(im.mode=='RGB' and im.format=='PNG' and im.size==(512,512) and getattr(im,'n_frames',1)==1,'canonical_RGB_crop');im.load();pixels=im.tobytes()
        require(sha(pixels)==pixel and sha(b'RGB:512x512:'+pixels)==cohort['crop_pixel_sha256']==original['image']['decoded_pixel_sha256']
            and sha(crop)==cohort['encoded_crop_sha256'],'actual_crop_matches_source_pixels')
        freeze=doc(report['freeze']['path'],report['freeze']['sha256']);require(freeze.get('review_state')=='Root_reviewed_frozen' and freeze.get('static_registration')==self.static_pin,'same_Root_static_registration')
        dynamic=source_map(freeze)
        for path,rowpin in self.static_sources.items():require(dynamic.get(path)==rowpin,'registered_static_source_not_in_session_freeze')
        for name in ('binding.json','inputs.json','cohort.json','operator-request.json','crop.png'):
            p=data/name;fp=dynamic.get(str(p.resolve()));require(fp is not None and len(read(p,fp['sha256']))==fp['bytes'],'server_payload_not_frozen')
        prepared_path=ROOT/'runtime/dino-7B-casting-A512-mean-query1-v1'/session/'prepared.json';prepared=doc(prepared_path)
        require(prepared['state']=='prepared_no_compute' and prepared['spec']==report['spec'] and prepared['freeze']==report['freeze'] and prepared['job_id']==report['job_id'],'same_prepared_owned_job')
        raw=doc(report['closed_worker_result']['path'],report['closed_worker_result']['sha256'])
        require(raw['job_id']==report['job_id'] and raw['purpose']==SCOPE and raw['state']=='complete' and raw['cohort_sha256']==binding['cohort']['sha256'] and raw['input_source_sha256']==binding['inputs']['sha256']
            and raw['source_pre_post_verified'] is raw['no_more_GPU_launches'] is True and raw['CLS_exported'] is raw['labels_loaded'] is raw['reference_bank_recomputed'] is raw['prior_detection_head_loaded'] is False
            and raw['new_optimizer_updates']==0 and raw['role_attempts']==raw['role_features_completed']==raw['role_model_forwards_completed']=={'QUERY':1},'one_closed_worker_mean')
        baseline=doc(*BASELINE);prior=doc(baseline['closed_worker_result']['path'],baseline['closed_worker_result']['sha256'])
        require(raw['official_loader_evidence']==prior['official_loader_evidence'] and raw['asset_FD_proof']==prior['asset_FD_proof'],'same_official_model_and_retained_asset_FDs')
        require(len(raw['images'])==len(report['closed_features'])==1 and report['samples']==[{'sample_id':row['sample_id'],'role':'QUERY'}],'one_saved_mean_row')
        worker=raw['images'][0];closed=report['closed_features'][0];aggregate=report['mean_features']
        require(all(worker[k]==row[k] for k in ('sample_id','role','image_sha256','decoded_pixel_sha256')) and worker['patch_shape']==[1024,4096] and worker['feature_recipe']==FEATURE_RECIPE and worker['CLS_exported'] is worker['CLS_used_by_current_head'] is False
            and closed['sample_id']==row['sample_id'] and closed['role']=='QUERY','worker_closed_image_identity')
        require(aggregate['shape']==[1,4096] and aggregate['bytes']==16384 and aggregate['dtype']=='float32' and aggregate['byte_order']=='little','single_FP32_mean_aggregate')
        folder=Path(receipt_pin['path']).resolve().parent/report['job_id']
        require(Path(aggregate['path']).resolve()==folder/'mean-features.f32' and Path(closed['mean_feature']['path']).resolve()==folder/'feature-000-mean.f32'
            and worker['mean_feature']['path']==report['spec']['cwd']+'/feature-000-mean.f32','mean_local_remote_paths')
        vector=read(aggregate['path'],aggregate['sha256']);local=read(closed['mean_feature']['path'],closed['mean_feature']['sha256'])
        require(len(vector)==len(local)==16384 and vector==local and worker['mean_feature']['sha256']==sha(vector) and worker['mean_feature']['bytes']==closed['mean_feature']['bytes']==16384
            and worker['mean_feature']['shape']==[4096] and worker['mean_feature']['dtype']=='float32' and worker['mean_feature']['byte_order']=='little','exact_mean_feature_SHA')
        values=array('f');values.frombytes(vector)
        if sys.byteorder!='little':values.byteswap()
        require(all(math.isfinite(x) for x in values) and abs(math.sqrt(math.fsum(x*x for x in values))-1)<=1e-4,'finite_unit_L2_mean')
        self._sources()
        return VerifiedCastingMeanQuery(digest(feature_request),original['image']['image_sha256'],pixel,vector,sha(vector),deepcopy(receipt_pin),deepcopy(report['freeze']))
