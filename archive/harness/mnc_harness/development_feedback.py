"""Read-only verified DEV observations for the existing planning provider.

No controller, executor, model call, budget, target or scorer is replaced here.
Raw comparison output must be independently replayed by its fixed concrete
receipt verifier before a bounded PlanningReference can be registered.
"""
from __future__ import annotations

from dataclasses import dataclass
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import sys
from types import ModuleType
from uuid import UUID

PROJECT = Path(__file__).resolve().parent.parent
SCORER_SHA = 'c1b60547184fffd560e5adba2d0c5466f832b0bcf99aa442b982a6425a8180f2'
TARGET_CHECK_SHA = '670f6160a4f0c2189866b17bbec8b5e2f23a87ba4617ce6fb9fcbba6b38baf4d'
COHORT_SHA = '401de4de7e71606306a1b537ae90d85e35c28fe8c6ed623d78f25b825f1b0b29'
DATASET_SHA = '79b8f52b6d774cf23a0320b8b526ce67e0b4a9bee23f55b0fa8bb9c7b04f5ac6'
DEV_PROFILES = {
    'latest': ('tools/run-lab-dfine-dev-v3.py','50a6f55cb6ca9d4e5da3ee4b8ce13b19b86acbba2ec2339a9e5aa25ea0fa9ac4'),
    'named_epoch': ('tools/run-lab-dfine-dev-v4.py','f0d7ac33fde186af7eb9af3cbb189f9e84c784488e8c7f232486b1aaa5b73d0a'),
}
SHA = re.compile(r'[0-9a-f]{64}\Z')


def canonical(value):
    return json.dumps(value,sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False).encode()


def digest(raw):return hashlib.sha256(raw).hexdigest()


def parse(raw):
    def pairs(items):
        out={}
        for key,value in items:
            if key in out:raise ValueError('development_feedback_duplicate_json_key')
            out[key]=value
        return out
    return json.loads(raw,object_pairs_hook=pairs,
        parse_constant=lambda _:(_ for _ in ()).throw(ValueError('development_feedback_nonfinite_json')))


@dataclass(frozen=True)
class FeedbackPin:
    path:Path
    sha256:str

    def __post_init__(self):
        if not isinstance(self.path,Path) or not self.path.is_absolute() or type(self.sha256) is not str or not SHA.fullmatch(self.sha256):
            raise ValueError('development_feedback_absolute_raw_pin_required')


@dataclass(frozen=True)
class FeedbackRegistration:
    profile:str
    ledger:FeedbackPin
    result:FeedbackPin

    def __post_init__(self):
        if self.profile not in DEV_PROFILES or type(self.ledger) is not FeedbackPin or type(self.result) is not FeedbackPin:
            raise ValueError('development_feedback_fixed_profile_required')


def _read(pin,limit=16*1024**2):
    path=pin.path
    for item in (path,*path.parents):
        if item.is_symlink() or item.exists() and getattr(item.lstat(),'st_file_attributes',0)&0x400:
            raise ValueError('development_feedback_artifact_alias')
    key=lambda s:(s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns)
    # Windows Python 3.12 path-stat ctime is creation time, while CRT fstat
    # exposes a different ctime. Compare each view before/after strictly;
    # cross-view identity uses the shared NTFS file ID, size and mtime.
    shared=lambda s:(s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns)
    before=path.lstat()
    if not stat.S_ISREG(before.st_mode) or before.st_nlink!=1 or not 0<before.st_size<=limit:
        raise ValueError('development_feedback_artifact_size_or_links')
    with path.open('rb') as stream:
        opened=os.fstat(stream.fileno())
        if shared(opened)!=shared(before):raise ValueError('development_feedback_open_identity_changed')
        raw=stream.read(limit+1)
        if key(os.fstat(stream.fileno()))!=key(opened):raise ValueError('development_feedback_fd_changed')
    if key(path.lstat())!=key(before) or digest(raw)!=pin.sha256:
        raise ValueError('development_feedback_raw_bytes_changed')
    return raw


def _module(path,sha,name):
    raw=_read(FeedbackPin(path,sha),2*1024**2)
    value=ModuleType(name);value.__file__=str(path);sys.modules[name]=value
    exec(compile(raw,str(path),'exec'),value.__dict__)
    return value


def comparison_fingerprints():
    return {'data_fingerprint':digest(canonical({'dataset_manifest_sha256':DATASET_SHA,'common_clean_cohort_sha256':COHORT_SHA})),
        'evaluation_contract_fingerprint':digest(canonical({'scorer_sha256':SCORER_SHA,'view':'common_clean_dev.common_top5',
            'common_clean_cohort_sha256':COHORT_SHA,'full175_required':True}))}


def _diagnostic_summary(result,raw_sha256):
    """Projection only. Public registration first performs the concrete replay."""
    from .dfine_evaluation import FULL_COUNTS,CLEAN_COUNTS
    from .qualification import check_development_targets
    native=result.get('native_policy') or {};clean=(result.get('common_clean_dev') or {}).get('common_top5') or {}
    clean_native=(result.get('common_clean_dev') or {}).get('native_policy') or {}
    view_reports=(('full175_native','전체 DEV175 · 원래 정책',native,FULL_COUNTS),
        ('clean157_native','clean157 · 원래 정책',clean_native,CLEAN_COUNTS),
        ('clean157_common5','clean157 · 공통 5영역 비교',clean,CLEAN_COUNTS))
    views={};below=[]
    for name,label,report,cohort in view_reports:
        expected=(cohort.samples,cohort.positive,cohort.negative,cohort.ground_truth_instances)
        counts=report.get('counts') or {}
        if (report.get('complete') is not True or report.get('engine_errors') or report.get('missing_sample_ids')
                or any(type(counts.get(key)) is not int or counts[key]!=value for key,value in zip(
                    ('expected_samples','positive_images','negative_images','ground_truth_instances'),expected))
                or type(counts.get('completed_samples')) is not int or counts['completed_samples']!=expected[0]
                or any(type(counts.get(key)) is not int or counts[key]<0 for key in ('tp','fn','fp','tn','matched_instances','predicted_boxes'))
                or counts['tp']+counts['fn']!=expected[1] or counts['fp']+counts['tn']!=expected[2]
                or counts['matched_instances']>min(expected[3],counts['predicted_boxes'])):
            raise ValueError('development_feedback_incomplete_or_engine_failure_not_performance')
        target=check_development_targets(report,cohort)
        if target['image_recall']<.95:below.append(label+': 불량 사진 미검출')
        if target['normal_image_fpr']>.02:below.append(label+': 정상 사진 오탐')
        classes=report['metrics']['per_source_class_location_recall']
        observed=sorted(({key:row[key] for key in ('source_class','matched','total')} for row in classes),
            key=lambda x:(-(x['total']-x['matched']),x['source_class']))
        views[name]={'label':label,'region_cap':5 if name=='clean157_common5' else 100,
            'cohort':dict(zip(('samples','positive_images','negative_images','ground_truth_instances'),expected)),
            'counts':{key:counts[key] for key in ('tp','fn','fp','tn','matched_instances','predicted_boxes')},
            'target_assessment':target,'unmatched_ground_truth_regions':expected[3]-counts['matched_instances'],
            'source_class_location_observations':observed[:8],
            'source_class_observations_total':len(observed),'source_class_observations_omitted':max(0,len(observed)-8)}
    if (result.get('role')!='exposed_development' or result.get('source_labels_supplied_to_model') is not False
            or result.get('confidence') is not None or result.get('physical_identity_verified') is not False
            or result.get('factory_qualified') is not False or result.get('release_qualified') is not False
            or result.get('common_region_cap')!=5 or clean.get('cohort_sha256')!=COHORT_SHA
            or clean_native.get('cohort_sha256')!=COHORT_SHA
            or result.get('clean_view_withheld_until_full175_complete') is not False):
        raise ValueError('development_feedback_fixed_exposed_comparison_required')
    counts=clean['counts'];recall=counts['tp']/35;fpr=counts['fp']/122
    out={'schema_version':1,'purpose':'verified_exposed_DEV_diagnostic_feedback_v1','raw_result_sha256':raw_sha256,
        'candidate_id':result.get('candidate_id'),'checkpoint_sha256':(result.get('binding') or {}).get('model_sha256'),
        'comparison':{'full_samples':175,'clean_samples':157,'positive_images':35,'negative_images':122,
            'ground_truth_instances':59,'region_cap':5,'common_clean_cohort_sha256':COHORT_SHA,'scorer_sha256':SCORER_SHA},
        'counts_view':'clean157_common5','counts':{key:counts[key] for key in ('tp','fn','fp','tn','matched_instances','predicted_boxes')},
        'views':views,
        'observed':{'defect_recall':recall,'normal_false_positive_rate':fpr,
            'missed_defect_images':counts['fn'],'normal_false_alarms':counts['fp'],
            'unmatched_ground_truth_regions':59-counts['matched_instances'],
            'unmatched_predicted_regions':counts['predicted_boxes']-counts['matched_instances']},
        'fixed_goals':{'defect_recall_min':.95,'normal_false_positive_rate_max':.02},
        'below_goal_areas':below,
        'diagnosis_scope':'지표와 영역 검출 관측이며 원인 확정은 아님',
        'role':'exposed_development','calibration_data':False,'unused_final_test':False,
        'physical_independence_verified':False,'factory_qualified':False,'confidence':None,
        'token_meter':{'status':'no_token_meter_applicable','reason':'deterministic_readonly_feedback_projection',
            'planner_input_tokens':None,'planner_output_tokens':None},'raw_report_in_planner_context':False}
    if len(canonical(out))>8192:raise ValueError('development_feedback_projection_too_large')
    return out


def verified_feedback(registration):
    """Re-score retained seven batches, including actual typed cleanup proofs.

    This reads existing artifacts only. It does not call parent.main,
    evaluate_complete, EvaluationLedger, a model, an SSH client or a worker.
    """
    if type(registration) is not FeedbackRegistration:raise ValueError('development_feedback_registration_required')
    source,sha=DEV_PROFILES[registration.profile]
    parent=_module(PROJECT/source,sha,'_development_feedback_fixed_dev_parent')
    parent.dependency_preflight()
    _read(FeedbackPin(PROJECT/'mnc_harness/dfine_evaluation.py',SCORER_SHA),1024**2)
    _read(FeedbackPin(PROJECT/'mnc_harness/qualification.py',TARGET_CHECK_SHA),1024**2)
    _read(FeedbackPin(PROJECT/'configs/data/solidair-surface-v1.manifest.json',DATASET_SHA),4*1024**2)
    _read(FeedbackPin(PROJECT/'configs/comparison/common-clean-dev.json',COHORT_SHA),128*1024)
    ledger=parse(_read(registration.ledger,4*1024**2));saved=parse(_read(registration.result))
    if (ledger.get('state')!='complete' or ledger.get('result_sha256')!=registration.result.sha256
            or type(ledger.get('batches')) is not list or len(ledger['batches'])!=7):
        raise ValueError('development_feedback_complete_fixed_DEV_ledger_required')
    run=ledger.get('evaluation_run_id')
    if type(run) is not str or str(UUID(run))!=run:raise ValueError('development_feedback_evaluation_identity_required')
    if (registration.ledger.path.name!='run.json' or registration.ledger.path.parent.parent!=parent.QA/'runs'
            or not SHA.fullmatch(registration.ledger.path.parent.name)
            or ledger.get('identity_sha256')!=registration.ledger.path.parent.name):
        raise ValueError('development_feedback_fixed_parent_ledger_required')
    folder=registration.ledger.path.parent/run
    if registration.result.path!=folder/'evaluation-result.json':raise ValueError('development_feedback_result_outside_owned_run')
    from .dfine_evaluation import DfineBatchEvidence,evaluate_dfine_batches
    from .development_data import DevelopmentDataPolicy,load_development_dataset
    from .evaluation import FilePin
    documents={};batches=[];pins=[registration.ledger,registration.result];raw_outputs=[];seen=set()
    for index,row in enumerate(ledger['batches']):
        job=row.get('job_id')
        if type(job) is not str or str(UUID(job))!=job or job in seen:raise ValueError('development_feedback_repeated_job')
        seen.add(job);root=folder/'batches'/job
        report_pin=FeedbackPin(root/'batch-report.json',row['report_sha256'])
        report=parse(_read(report_pin,4*1024**2));pins.append(report_pin)
        spec,approval=parent.verify_batch(report,root)
        if (type(row.get('batch_index')) is not int or row['batch_index']!=index
                or Path(row.get('report_path',''))!=report_pin.path or approval.get('batch_index')!=index
                or approval.get('sample_count')!=25 or approval.get('sample_offset')!=0):
            raise ValueError('development_feedback_registered_batch_sequence_changed')
        def pin(name):
            artifact=report['artifacts'][name];value=FeedbackPin(root/name,artifact['sha256'])
            _read(value,parent.ARTIFACT_LIMITS.get(name,4*1024**2));pins.append(value)
            return FilePin(path=value.path,sha256=value.sha256)
        request=pin('request.json');raw=pin('predictions.json')
        projection=FeedbackPin(root/'predictions-scoring-projection.json',
            digest(parent.scoring_projection(_read(FeedbackPin(raw.path,raw.sha256),parent.MAX_RESULT_BYTES),approval['checkpoint']['sha256'])))
        _read(projection,parent.MAX_RESULT_BYTES);pins.append(projection)
        post=FeedbackPin(root/'post-exit-audit.json',digest(canonical(report['post_exit_audit'])))
        _read(post,4*1024**2);pins.append(post)
        batches.append(DfineBatchEvidence(owned_root=root,request=request,result=FilePin(path=projection.path,sha256=projection.sha256),
            guard_receipt=pin('guard-receipt.json'),post_exit_audit=FilePin(path=post.path,sha256=post.sha256),runtime_receipt=pin('runtime-receipt.json')))
        documents[str(root)]=report_pin.sha256
        raw_outputs.append({'job_id':job,'batch_report':{'path':str(report_pin.path),'sha256':report_pin.sha256},
            'raw_output':{'path':str(raw.path),'sha256':raw.sha256},
            'scoring_projection':{'path':str(projection.path),'sha256':projection.sha256},
            'request':{'path':str(request.path),'sha256':request.sha256}})
    registration_pin=FilePin(path=folder/'evaluation-registration.json',sha256=saved['candidate_sha256'])
    reg_pin=FeedbackPin(registration_pin.path,registration_pin.sha256);reg=parse(_read(reg_pin));pins.append(reg_pin)
    if reg['common_clean_cohort']['sha256']!=COHORT_SHA or reg['dataset_manifest']['sha256']!=DATASET_SHA:
        raise ValueError('development_feedback_comparison_cohort_changed')
    dataset=load_development_dataset(PROJECT/'configs/data/solidair-surface-v1.manifest.json',
        policy=DevelopmentDataPolicy(allow_provisional_grouping=True))
    replay=evaluate_dfine_batches(dataset,registration_pin,tuple(batches),
        verifier=parent.ConcreteDfineExecutionVerifier(registration_pin,documents))
    replay['raw_output_receipts']=raw_outputs
    if canonical(replay)!=canonical(saved):raise ValueError('development_feedback_raw_result_differs_from_verified_replay')
    for value in pins:_read(value,parent.MAX_RESULT_BYTES)
    return _diagnostic_summary(replay,registration.result.sha256)


def planning_scope_with_feedback(scope,registration):
    """Use the existing registered-scope prompt; never invent an experiment row."""
    from .planning import PlanningReference,PlanningScope
    if type(scope) is not PlanningScope:raise ValueError('development_feedback_planning_scope_required')
    expected=comparison_fingerprints()
    if any(getattr(scope,key)!=value for key,value in expected.items()):
        raise ValueError('development_feedback_planning_comparison_contract_mismatch')
    if type(registration) is not FeedbackRegistration:raise ValueError('development_feedback_registration_required')
    reference_id='verified-dev-'+registration.result.sha256
    if any(row.id==reference_id for row in scope.evidence):raise ValueError('development_feedback_already_registered')
    if any(row.id.startswith('verified-dev-') for row in scope.evidence):
        raise ValueError('development_feedback_registered_planning_scope_is_immutable')
    summary=verified_feedback(registration)
    reference=PlanningReference(id=reference_id,summary=canonical(summary).decode())
    return scope.model_copy(update={'evidence':(*scope.evidence,reference)})


def candidate_comparison_readiness(*,scope,seed,binding,runtime):
    """Pure metadata check. The existing full-DEV-only CPU scorer stays closed."""
    from .candidates import SeedSnapshot
    from .planning import PlanningScope
    from .experiments import FrozenEvaluationBinding
    from .candidate_runtime import CandidateCpuRuntime
    expected=comparison_fingerprints();reason='fixed_comparison_candidate_scorer_not_registered'
    if type(scope) is not PlanningScope or type(seed) is not SeedSnapshot or type(binding) is not FrozenEvaluationBinding:
        reason='development_feedback_candidate_registration_missing'
    elif any(getattr(scope,key)!=value or getattr(binding,key)!=value for key,value in expected.items()):
        reason='development_feedback_candidate_comparison_contract_mismatch'
    elif scope.implementation_fingerprint!=seed.expected_fingerprint:
        reason='development_feedback_candidate_seed_mismatch'
    elif binding.runtime_fingerprint is None or binding.runtime_fingerprint!=getattr(runtime,'fingerprint',None):
        reason='development_feedback_candidate_runtime_mismatch'
    elif type(runtime) is CandidateCpuRuntime:
        reason='candidate_cpu_scorer_has_no_clean157_common5_registration'
    return {'ready':False,'reason':reason,'novel_candidate_training_connected':False,
        'fixed_comparison':expected,'targets_changed':False,'planner_invoked':False,'usage':None}
