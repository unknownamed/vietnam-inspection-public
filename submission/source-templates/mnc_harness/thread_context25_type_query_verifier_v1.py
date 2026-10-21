# ARCHIVAL TEMPLATE: host values redacted in package copy; not an executable installation. Original pinned source remains unchanged.
"""Read only a naturally closed Thread QUERY1, exact source/pixels and two ownership audits."""
from pathlib import Path
from uuid import UUID
import hashlib,io,json,math,struct
from PIL import Image
from . import thread_context25_type_v1 as core
ROOT=Path(__file__).resolve().parents[1]
SCOPE='dinov3_7B_Thread_context25_native512_mean_QUERY1_v1'
PURPOSE='dino7b_thread_context25_conditionaltype_query1_v1'
GPU='GPU-<HOST_EXECUTION_ID>'
FEATURE_RECIPE=core.RECIPE
SOURCE_PINS={'tools/lab-thread-context25-type-query1-v1.py': '67da892ba31601cb7541e97a0b5ec92c8f72f7cb5cfa36446c93fbaa6c1272ce', 'tools/run-lab-thread-context25-type-query1-v1.py': 'e63d6be4632fad3424845cc55d480afad5ca39153d5a311de9f9505dcfc6cf15', 'mnc_harness/thread_context25_type_query1_guard_v1.py': 'a0fed5ed07c78e9771a47292f4ecba860d7a44708e12e3ca7a71c9f8e0c0cf7d'}
BASELINE=('qa-output/dino-7B-casting-additional-cal64-feature-v2/<HOST_EXECUTION_ID>.json','ad7197a6d4f7a18ad718703c1255a219a376ebd473bf768d4e1cea630fe783f9')
def require(v,c):
    if v is not True:raise ValueError('Thread_QUERY1_'+c)
def sha(b):return hashlib.sha256(b).hexdigest()
def read(p,digest=None):
    p=Path(p);p=p if p.is_absolute() else ROOT/p
    require(not p.is_symlink() and all(not q.is_symlink() for q in p.parents if q.is_relative_to(ROOT)),'no_private_input_links')
    p=p.resolve(strict=True);require(p.is_relative_to(ROOT) and p.is_file(),'private_workspace_file')
    before=p.stat();require(before.st_nlink==1 and not getattr(before,'st_file_attributes',0)&0x400 and 0<before.st_size<=16*1024**2,'bounded_file')
    with p.open('rb') as f:
        import os
        start=os.fstat(f.fileno());b=f.read(16*1024**2+1);end=os.fstat(f.fileno())
    after=p.stat();identity=lambda v:(v.st_dev,v.st_ino,v.st_nlink,v.st_size,v.st_mtime_ns)
    require(identity(before)==identity(start)==identity(end)==identity(after) and len(b)==before.st_size and (digest is None or sha(b)==digest),'unchanged_pin');return b

def pin(p):
    p=Path(p).resolve();b=read(p);return {'path':str(p),'sha256':sha(b),'bytes':len(b)}
def doc(p,digest=None):return json.loads(read(p,digest),parse_constant=lambda _:(_ for _ in()).throw(ValueError('nonfinite_JSON')))
def source_map(f):
    rows=f['source_pins'];out={}
    for row in rows:
        p=str((ROOT/row['path']).resolve());require(p not in out,'unique_source');out[p]=row
    return out
def verify_closed_owned(report):
    """기존 closed CAL64 소유 검증과 같은 조건이며 QUERY1만 고정한다."""
    require(report.get('purpose')==PURPOSE and report.get('state')=='complete_unscored' and report.get('exit_code')==0 and report.get('execution_attempted') is True,'one_QUERY_completed_parent')
    require(all(report.get(k) is True for k in ('cleanup_verified','source_post_verified','ssh_connection_closed')),'owned_source_SSH_not_closed')
    require(type(report.get('new_model_forwards')) is int and report['new_model_forwards']==1 and type(report.get('new_optimizer_updates')) is int and report['new_optimizer_updates']==0
        and type(report.get('REF_CAL_forwards')) is int and report['REF_CAL_forwards']==0 and report.get('CLS_exported') is False and report.get('feature_recipe')==FEATURE_RECIPE,'one_mean_no_REF_CAL_or_optimizer')
    spec=report['spec'];job=report['job_id'];require(str(UUID(job))==job,'canonical_job_id');unit='mnc-harness-'+job+'.service';cwd='/tmp/mnc-harness-1015/'+job
    require(spec['own_uid']==1015 and spec['gpu_uuid']==GPU and spec['cwd']==cwd and spec['command']['training_scope']==SCOPE
        and spec['guardian_sha256']==SOURCE_PINS['mnc_harness/thread_context25_type_query1_guard_v1.py']
        and spec['command']['entrypoint_sha256']==SOURCE_PINS['tools/lab-thread-context25-type-query1-v1.py'],'exact_owned_worker_guard_scope')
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

class ClosedThreadQueryVerifier:
    def __init__(self,source_freeze):
        self.static_pin=pin(source_freeze);self.static=doc(source_freeze,self.static_pin['sha256']);require(self.static['review_state']=='Root_reviewed_frozen','Root_static_review')
        self.static_sources=source_map(self.static)
        for name,digest in SOURCE_PINS.items():require(self.static_sources[str((ROOT/name).resolve())]['sha256']==digest,'exact_worker_parent_guard')
        self.verify_sources()
    def verify_sources(self):
        read(self.static_pin['path'],self.static_pin['sha256'])
        for name,ref in self.static_sources.items():require(len(read(name,ref['sha256']))==ref['bytes'],'static_sources_size')
    def verify(self,receipt,snapshot,crop_binding):
        self.verify_sources();require(set(receipt)=={'path','sha256','bytes'} and pin(receipt['path'])==receipt,'exact_parent_report')
        report=doc(receipt['path'],receipt['sha256']);verify_closed_owned(report)
        host=report['active_host_PSI_monitor'];require(host['samples']>=1 and host['failed'] is False and report.get('host_monitor_failed') is not True,'active_host_protection')
        require(all(host['max_observed'][k]<=v for k,v in host['limits'].items()) and host['limits']=={'memory_full_avg10':.5,'io_full_avg10':2.,'cpu_some_avg10':20.},'host_PSI_limits')
        binding=doc(report['server_binding']['path'],report['server_binding']['sha256']);session=binding['session_id'];require(str(UUID(session))==session,'session_UUID')
        data=ROOT/'runtime/thread-context25-type-query1-v1'/session;folder=ROOT/'qa-output/thread-context25-type-query1-v1'/session
        require(Path(report['server_binding']['path']).resolve()==data/'binding.json' and Path(receipt['path']).resolve()==folder/(report['job_id']+'.json'),'owned_server_session_paths')
        require(set(binding)=={'schema_version','purpose','session_id','inputs','cohort'} and binding['schema_version']==1 and binding['purpose']=='server_owned_Thread_context25_QUERY1_v1','session_binding')
        for name in ('inputs','cohort'):require(Path(binding[name]['path']).resolve()==data/(name+'.json'),'canonical_session_metadata')
        inputs=doc(binding['inputs']['path'],binding['inputs']['sha256']);cohort=doc(binding['cohort']['path'],binding['cohort']['sha256'])
        require(report['server_cohort']==binding['cohort'] and inputs['cohort_sha256']==report['cohort_sha256']==binding['cohort']['sha256'] and report['input_manifest_sha256']==binding['inputs']['sha256'],'same_input_cohort')
        require(cohort['role']=='THREAD_CONTEXT25_CONFIRMED_ROI_QUERY_V1' and len(inputs['samples'])==1 and inputs['schema_version']==1,'one_thread_QUERY')
        require(Path(cohort['request']['path']).resolve()==data/'operator-request.json' and report['original_operator_request']==cohort['request'],'original_snapshot_path')
        saved_snapshot=doc(cohort['request']['path'],cohort['request']['sha256']);require(saved_snapshot==snapshot and core.sha(core.canonical(snapshot))==cohort['request_sha256'],'exact_confirmed_snapshot')
        require(Path(cohort['crop_binding']['path']).resolve()==data/'crop-binding.json','crop_binding_path')
        saved_crop=doc(cohort['crop_binding']['path'],cohort['crop_binding']['sha256']);require(saved_crop==crop_binding and crop_binding['confirmation']==snapshot,'actual_crop_confirmation')
        core.verify_crop_binding(crop_binding)
        row=inputs['samples'][0];expected_sample=core.sha(core.canonical({'request':cohort['request_sha256'],'crop_binding':crop_binding['binding_sha256']}))
        require(set(row)=={'role','sample_id','image_path','image_sha256','decoded_pixel_sha256','width','height'} and row['role']=='QUERY' and row['sample_id']==expected_sample and row['width']==row['height']==512 and Path(row['image_path']).resolve()==data/'crop.png','one_canonical_crop_input')
        require(row['image_sha256']==cohort['encoded_crop_sha256']==crop_binding['PNG_sha256'] and row['decoded_pixel_sha256']==cohort['raw_RGB_sha256']==crop_binding['resized_RGB_sha256'],'crop_rgb_digest')
        png=read(data/'crop.png',row['image_sha256'])
        with Image.open(io.BytesIO(png)) as im:
            require(im.mode=='RGB' and im.format=='PNG' and im.size==(512,512) and getattr(im,'n_frames',1)==1,'native_crop_RGB512')
            im.load();require(sha(im.tobytes())==row['decoded_pixel_sha256'],'actual_crop_pixels')
        freeze=doc(report['freeze']['path'],report['freeze']['sha256']);require(freeze['review_state']=='Root_reviewed_frozen' and freeze['static_registration']=={'path':self.static_pin['path'],'sha256':self.static_pin['sha256']},'same_Root_static_registration')
        dynamic=source_map(freeze)
        for name,ref in self.static_sources.items():require(dynamic[name]==ref,'static_session_source_match')
        for name in ('binding.json','inputs.json','cohort.json','operator-request.json','crop-binding.json','crop.png'):
            require(pin(data/name)==dynamic[str((data/name).resolve())],'frozen_server_inputs')
        prepared=doc(data/'prepared.json');require(prepared['state']=='prepared_no_compute' and prepared['spec']==report['spec'] and prepared['freeze']==report['freeze'] and prepared['job_id']==report['job_id'],'same_prepared_job')
        raw=doc(report['closed_worker_result']['path'],report['closed_worker_result']['sha256']);require(raw['state']=='complete' and raw['purpose']==SCOPE and raw['job_id']==report['job_id'] and raw['cohort_sha256']==binding['cohort']['sha256'] and raw['input_source_sha256']==binding['inputs']['sha256'] and raw['source_pre_post_verified'] is raw['no_more_GPU_launches'] is True,'same_closed_worker')
        require(raw['CLS_exported'] is raw['labels_loaded'] is raw['reference_bank_recomputed'] is raw['prior_detection_head_loaded'] is False and raw['new_optimizer_updates']==0 and raw['role_attempts']==raw['role_features_completed']==raw['role_model_forwards_completed']=={'QUERY':1},'no_labels_or_new_fit')
        baseline=doc(*BASELINE);official=doc(baseline['closed_worker_result']['path'],baseline['closed_worker_result']['sha256'])
        require(raw['official_loader_evidence']==official['official_loader_evidence'] and raw['asset_FD_proof']==official['asset_FD_proof'],'same_official_backbone_FDs_not_Casting_performance')
        require(len(raw['images'])==len(report['closed_features'])==1 and report['samples']==[{'sample_id':expected_sample,'role':'QUERY'}],'single_vector')
        worker=raw['images'][0];closed=report['closed_features'][0];aggregate=report['mean_features']
        require(all(worker[k]==row[k] for k in ('role','sample_id','image_sha256','decoded_pixel_sha256')) and worker['patch_shape']==[1024,4096] and worker['feature_recipe']==FEATURE_RECIPE and worker['CLS_exported'] is worker['CLS_used_by_current_head'] is False,'exact_mean_recipe')
        require(aggregate['shape']==[1,4096] and aggregate['bytes']==16384 and aggregate['dtype']=='float32' and aggregate['byte_order']=='little','mean4096_FP32')
        outfolder=folder/report['job_id'];require(Path(aggregate['path']).resolve()==outfolder/'mean-features.f32' and Path(closed['mean_feature']['path']).resolve()==outfolder/'feature-000-mean.f32' and worker['mean_feature']['path']==report['spec']['cwd']+'/feature-000-mean.f32','closed_vector_paths')
        vector=read(aggregate['path'],aggregate['sha256']);require(vector==read(closed['mean_feature']['path'],closed['mean_feature']['sha256']) and len(vector)==16384 and worker['mean_feature']['sha256']==sha(vector) and worker['mean_feature']['bytes']==16384,'raw_vector_SHA')
        values=struct.unpack('<4096f',vector);require(all(math.isfinite(v) for v in values) and abs(math.sqrt(math.fsum(v*v for v in values))-1)<=1e-4,'finite_unit_vector')
        self.verify_sources()
        return {'feature_bytes':vector,'feature_sha256':sha(vector),'owned_receipt':receipt,'session_id':session,'worker_RGB_sha256':row['decoded_pixel_sha256'],'patch_feature_sha256':worker['patch_normalized_features_sha256'],'source_freeze':report['freeze']}
