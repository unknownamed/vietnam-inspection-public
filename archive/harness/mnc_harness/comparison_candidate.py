"""Registered CPU candidate comparison using the unchanged isolated worker.

The candidate declares its image decision and region order. There are no raw
region scores in this protocol: first-five selection is not confidence sorting.
All labels and scoring remain in this parent, after verified child cleanup.
"""
from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace
from uuid import uuid4

from . import candidate_runtime as base
from .candidates import canonical,sha256,_plain
from .development_data import load_development_dataset
from .evaluation import EvaluationPrediction,ExpectedCounts
from .experiments import ArtifactFile,EvaluationOutcome,FrozenEvaluationBinding
from .research import ProviderFailure

PROJECT=Path(__file__).resolve().parent.parent
SOURCE_PINS={'candidate_runtime.py':'9cd64898496af1de8ef384fc981622f65b7d1b488fe9adf4ac5e55e43dc3deed',
    'comparison.py':'5fb7bae153c52ac46eca4993603ebbd2ceb9e5bc91d00846d782a1c5ad5d74d1',
    'qualification.py':'670f6160a4f0c2189866b17bbec8b5e2f23a87ba4617ce6fb9fcbba6b38baf4d'}
DATASET_SHA='79b8f52b6d774cf23a0320b8b526ce67e0b4a9bee23f55b0fa8bb9c7b04f5ac6'
COHORT_SHA='401de4de7e71606306a1b537ae90d85e35c28fe8c6ed623d78f25b825f1b0b29'
COHORT_PATH=PROJECT/'configs/comparison/common-clean-dev.json'
NATIVE_POLICY={'version':'candidate_declared_order_v1','image_decision':'candidate_declared_boolean_v1',
    'native_region_cap':100,'common_region_cap':5,'raw_region_scores_available':False,
    'confidence_sorting_claimed':False,'scores_are_calibrated_probabilities':False}


def metric_contract():
    """Common denominators/matcher/caps, separate from model-specific policy."""
    return {'schema_version':1,'purpose':'parent_owned_comparable_exposed_DEV_metrics_v1',
        'dataset_manifest_sha256':DATASET_SHA,'common_clean_cohort_sha256':COHORT_SHA,
        'full_counts':{'samples':175,'positive':53,'negative':122,'ground_truth_instances':93},
        'clean_counts':{'samples':157,'positive':35,'negative':122,'ground_truth_instances':59},
        'coordinate_system':'normalized_xywh','iou_threshold':.5,
        'matching':'maximum_cardinality_one_to_one_class_agnostic_v1',
        'native_region_cap':100,'common_region_cap':5,'full175_required_before_clean_views':True,
        'missing_or_failed_metrics':None,'comparison_source_sha256':SOURCE_PINS['comparison.py'],
        'target_checker_sha256':SOURCE_PINS['qualification.py'],'defect_recall_min':.95,'normal_fpr_max':.02,
        'role':'exposed_development','qualified_for_final':False}


def metric_fingerprint():return sha256(canonical(metric_contract()).encode())
def data_fingerprint():return sha256(canonical({'dataset_manifest_sha256':DATASET_SHA,'common_clean_cohort_sha256':COHORT_SHA}).encode())


def binding_from_manifest(path,*,policy=None,runtime_fingerprint=None):
    dataset=load_development_dataset(path,policy=policy)
    if dataset.manifest_sha256!=DATASET_SHA or base._hash_file(COHORT_PATH)!=COHORT_SHA:
        raise ValueError('comparison_candidate_fixed_data_changed')
    dev=next(row for row in dataset.manifest.expected_counts if row.role=='DEV')
    return FrozenEvaluationBinding(data_fingerprint=data_fingerprint(),evaluation_contract_fingerprint=metric_fingerprint(),
        expected_counts=ExpectedCounts(**dev.model_dump(exclude={'role'})),sample_ids=tuple(x.sample_id for x in dataset.model_inputs('DEV')),
        registration_ref=str(dataset.manifest_path),training_data_ref=str(dataset.manifest_path)+'#TRAIN',
        training_data_fingerprint=base._role_fingerprint(dataset,'TRAIN'),runtime_fingerprint=runtime_fingerprint)


def score_predictions(dataset,snapshot,binding,artifact,predictions):
    """One immutable native prediction map supplies all four fixed views."""
    from .comparison import evaluate_development_predictions,evaluate_common_clean_subset
    from .qualification import ExpectedCohort,check_development_targets
    if (dataset.manifest_sha256!=DATASET_SHA or binding.data_fingerprint!=data_fingerprint()
            or binding.evaluation_contract_fingerprint!=metric_fingerprint()
            or base._hash_file(COHORT_PATH)!=COHORT_SHA):raise ValueError('comparison_candidate_scoring_binding_changed')
    labels=dataset.trusted_labels('DEV');ids={x.sample_id for x in labels}
    if type(predictions) is not dict or set(predictions)-ids or ids!=set(binding.sample_ids):
        raise ValueError('comparison_candidate_prediction_membership_invalid')
    native={}
    for identity,value in predictions.items():
        parsed=EvaluationPrediction.model_validate(value)
        if len(parsed.boxes)>100 or parsed.error is None and parsed.image_defective is False and parsed.boxes:
            raise ValueError('comparison_candidate_native_policy_invalid')
        native[identity]=parsed
    common={key:value.model_copy(update={'boxes':value.boxes[:5]}) for key,value in native.items()}
    full=evaluate_development_predictions(dataset,native)
    expected=binding.expected_counts
    if ((expected.samples,expected.positive,expected.negative,expected.target_instances)!=(175,53,122,93)
            or len({x.group_id for x in labels})!=expected.groups):
        raise ValueError('comparison_candidate_denominators_changed')
    views=targets=None
    if full['complete']:
        spec={'path':str(COHORT_PATH),'sha256':COHORT_SHA,'bytes':COHORT_PATH.stat().st_size}
        views={'full175_native':full,'full175_common5':evaluate_development_predictions(dataset,common),
            'clean157_native':evaluate_common_clean_subset(dataset,native,spec),
            'clean157_common5':evaluate_common_clean_subset(dataset,common,spec)}
        full_expected=ExpectedCohort(samples=175,positive=53,negative=122,ground_truth_instances=93)
        clean_expected=ExpectedCohort(samples=157,positive=35,negative=122,ground_truth_instances=59)
        targets={name:check_development_targets(value,full_expected if name.startswith('full175') else clean_expected)
            for name,value in views.items()}
    counts={key:value for key,value in full['counts'].items() if key!='candidate_groups'}
    counts['physical_groups']=expected.groups
    keys=('image_recall','normal_image_fpr','image_precision','image_f1','location_recall','box_precision')
    return {'artifact_fingerprint':snapshot.fingerprint,'data_fingerprint':binding.data_fingerprint,
        'evaluation_contract_fingerprint':binding.evaluation_contract_fingerprint,
        'trained_artifact_fingerprint':None if artifact is None else artifact.fingerprint,
        'runtime_fingerprint':binding.runtime_fingerprint,'sample_ids':list(binding.sample_ids),
        'complete':full['complete'],'missing_sample_ids':full['missing_sample_ids'],'engine_errors':full['engine_errors'],
        'counts':counts,'metrics':None if full['metrics'] is None else {key:full['metrics'][key] for key in keys},
        'primary_pipeline_view':'full175_native','controller_comparison_view':'clean157_common5',
        'comparison_views':views,'development_targets':targets,'comparable_metric_contract':metric_contract(),
        'candidate_native_policy':{**NATIVE_POLICY,'candidate_source_fingerprint':snapshot.fingerprint},
        'confidence':None,'qualified_for_final':False,'factory_qualified':False,'role':'exposed_development',
        'source_labels_supplied_to_model':False,'physical_identity_verified':False}


def inspect_comparison_implementation():
    root=Path(__file__).parent
    return tuple(ArtifactFile(path=root/name,sha256=base._hash_file(root/name))
        for name in sorted((*SOURCE_PINS,'comparison_candidate.py')))


def _new(path,value):
    _plain(path)
    raw=value if isinstance(value,bytes) else canonical(value).encode()
    with path.open('xb') as stream:stream.write(raw)
    return {'path':str(path),'sha256':sha256(raw)}


class ComparisonCandidateRuntime(base.CandidateCpuRuntime):
    """Unchanged worker/staging/TRAIN/OS boundary, new parent comparison only."""
    def __init__(self,*args,comparison_implementation_pins=(),**kwargs):
        self.comparison_implementation_pins=tuple(comparison_implementation_pins)
        self.last_evaluation_pin=None
        super().__init__(*args,**kwargs)

    def _configuration(self):
        return canonical({'base':json.loads(super()._configuration()),'metric_contract':metric_contract(),
            'candidate_native_policy':NATIVE_POLICY,'comparison_implementation_pins':[
                {'path':str(x.path),'sha256':x.sha256} for x in self.comparison_implementation_pins]})

    def readiness(self):
        value=super().readiness();root=Path(__file__).parent
        registered=({x.path.name for x in self.comparison_implementation_pins}==set(SOURCE_PINS)|{'comparison_candidate.py'}
            and len(self.comparison_implementation_pins)==len(SOURCE_PINS)+1
            and all(x.path.parent==root for x in self.comparison_implementation_pins)
            and all(x.sha256==SOURCE_PINS[x.path.name] for x in self.comparison_implementation_pins if x.path.name in SOURCE_PINS))
        return {**value,'ready':value['ready'] and registered,'comparison_implementation_registered':registered,
            'comparable_metric_contract_sha256':metric_fingerprint(),'native_region_order':'candidate_declared_order_v1',
            'native_dfine_gpu_training_registered':False,
            'reason':value['reason'] if not value['ready'] else 'comparison_implementation_missing' if not registered else 'ready'}

    def _require_enabled(self):
        super()._require_enabled()
        if not self.readiness()['comparison_implementation_registered']:
            raise ProviderFailure('comparison_candidate_implementation_missing',consumed_tokens=0,cleanup_verified=True)
        for pin in self.comparison_implementation_pins:
            if base._hash_file(pin.path)!=pin.sha256:
                raise ProviderFailure('comparison_candidate_implementation_changed',consumed_tokens=0,cleanup_verified=True)

    def _dataset(self,binding):
        value=binding_from_manifest(self.manifest_path,policy=self.policy,runtime_fingerprint=self.fingerprint)
        if binding!=value:raise ValueError('comparison_candidate_development_binding_changed')
        return load_development_dataset(self.manifest_path,policy=self.policy)

    def evaluator(self,snapshot,binding,artifact):
        self._require_enabled();stage=None;observed_tokens=0
        try:
            base._verify_snapshot(snapshot);dataset=self._dataset(binding)
            if artifact is not None:artifact.verify()
            stage,samples=self._stage(dataset,snapshot,'DEV');output=stage/'results';output.mkdir()
            value=self._run(snapshot,stage,samples,'predict',output,artifact)
            if set(value)!={'schema_version','phase','candidate_fingerprint','runtime_fingerprint','predictions'}:
                raise ValueError('candidate_prediction_manifest_invalid')
            pin=value['predictions'];path=output/'predictions.json'
            if (type(pin) is not dict or pin.get('path')!=path.name or path.stat().st_size>32_000_000
                    or base._hash_file(path)!=pin.get('sha256')):raise ValueError('candidate_predictions_changed')
            raw=path.read_bytes();predictions=json.loads(raw);report=score_predictions(dataset,snapshot,binding,artifact,predictions)
            retained=self.runtime_root/'comparisons'/str(uuid4());_plain(retained);retained.mkdir(parents=True,exist_ok=False)
            raw_pin=_new(retained/'predictions.json',raw)
            receipt=self.last_worker_receipt_path
            if receipt is None or self._cleanup_evidence() is not True:
                raise ProviderFailure('candidate_worker_cleanup_unverified',consumed_tokens=0,cleanup_verified=None)
            report['comparison_execution']={'request_sha256':self._active_execution['request_sha256'],
                'manifest_sha256':self._active_execution['manifest_sha256'],'receipt':{'path':str(receipt),'sha256':base._hash_file(receipt)},
                'runtime_root':str(self.executor.runtime_root),'memory_limit_mb':self.executor.memory_limit_mb,
                'timeout_seconds':self.executor.timeout_seconds,'max_cpu_threads':self.executor.max_cpu_threads,
                'predictions':raw_pin,'usage_provenance':'no_token_meter_applicable_deterministic_cpu_candidate',
                'model_api_calls_available':False,'gpu_used':False}
            record=_new(retained/'comparison.json',report);self.last_evaluation_pin=record
            report={**report,'retained_comparison':record}
            if report['engine_errors']:
                codes=set(report['engine_errors'].values())
                code='candidate_interface_invalid' if 'candidate_interface_invalid' in codes else 'candidate_predict_failed'
                if not codes<={'candidate_interface_invalid','candidate_predict_failed'}:code='candidate_prediction_error_invalid'
                raise base.CandidateRuntimeFailure(code,cleanup_verified=True,report=report)
            return EvaluationOutcome(report=report,usage=base.ZERO_LOCAL_TOKEN_USAGE,cleanup_verified=True)
        except BaseException as error:
            observed_tokens=error.consumed_tokens if isinstance(error,ProviderFailure) else 0
            cleanup=self._cleanup_evidence() if isinstance(error,base.WorkerExecutionError) else error.cleanup_verified if isinstance(error,ProviderFailure) else True
            if not isinstance(error,Exception):raise
            code=error.code if isinstance(error,(base.WorkerExecutionError,ProviderFailure)) else str(error) if isinstance(error,ValueError) else 'candidate_evaluation_infrastructure_failed'
            # This is an invalid candidate output, not an evaluator/ownership
            # failure. Preserve the original pipeline's bounded replan path.
            if code=='comparison_candidate_native_policy_invalid':code='candidate_interface_invalid'
            if not base.re.fullmatch(r'[a-z][a-z0-9_]{0,95}',code):code='candidate_evaluation_infrastructure_failed'
            raise base.CandidateRuntimeFailure(code,consumed_tokens=observed_tokens,cleanup_verified=cleanup,
                receipt_path=self.last_worker_receipt_path or self.executor.last_receipt_path,report=getattr(error,'report',None)) from None
        finally:
            if stage is not None:
                try:base._clean_owned_directory(stage,self.runtime_root/'staging',remove_root=True)
                except (OSError,ValueError):raise ProviderFailure('candidate_staging_cleanup_unverified',consumed_tokens=observed_tokens,cleanup_verified=False) from None

    def verify_retained(self,report,snapshot,binding,artifact):
        """Replay raw observations and the exact retained OS cleanup receipt."""
        self._require_enabled();base._verify_snapshot(snapshot)
        if artifact is not None:artifact.verify()
        pin=report.get('retained_comparison') or {};path=Path(pin['path']);_plain(path)
        if (path.name!='comparison.json' or path.parent.parent!=self.runtime_root/'comparisons'
                or base._hash_file(path)!=pin.get('sha256')):raise ValueError('comparison_candidate_retained_report_changed')
        saved=json.loads(path.read_bytes())
        if saved!={k:v for k,v in report.items() if k!='retained_comparison'}:
            raise ValueError('comparison_candidate_retained_report_changed')
        execution=saved['comparison_execution'];raw=execution['predictions'];raw_path=Path(raw['path'])
        if raw_path!=path.parent/'predictions.json' or base._hash_file(raw_path)!=raw['sha256']:
            raise ValueError('comparison_candidate_retained_predictions_changed')
        receipt=Path(execution['receipt']['path'])
        if base._hash_file(receipt)!=execution['receipt']['sha256']:
            raise ValueError('comparison_candidate_retained_receipt_changed')
        context=SimpleNamespace(runtime_root=self.executor.runtime_root,last_receipt_path=receipt,
            max_cpu_threads=self.executor.max_cpu_threads,memory_limit_mb=self.executor.memory_limit_mb,
            timeout_seconds=self.executor.timeout_seconds)
        if execution['runtime_root']!=str(context.runtime_root) or any(execution[k]!=getattr(context,k)
                for k in ('max_cpu_threads','memory_limit_mb','timeout_seconds')):
            raise ValueError('comparison_candidate_retained_runtime_changed')
        if self.isolating_executor.verify_cleanup_receipt(receipt,request_sha256=execution['request_sha256'],
                manifest_sha256=execution['manifest_sha256'],cpu_executor=context) is not True:
            raise ValueError('comparison_candidate_retained_cleanup_unknown')
        replay=score_predictions(self._dataset(binding),snapshot,binding,artifact,json.loads(raw_path.read_bytes()))
        if replay!={k:v for k,v in saved.items() if k!='comparison_execution'}:
            raise ValueError('comparison_candidate_retained_scoring_changed')
        return saved
