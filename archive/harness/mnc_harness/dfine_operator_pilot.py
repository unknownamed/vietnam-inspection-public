"""Concrete public-data pilot gate; it never registers a factory-qualified model.

All seven retained DEV executions are replayed through the frozen parent and
c1 scorer. A supplied count/report/boolean is not an execution authority. This
module starts no process, opens no transport and imports no ML package.
"""
from __future__ import annotations

from dataclasses import dataclass
import hashlib
import json
from pathlib import Path
import sys
from types import ModuleType

from .dfine_operator_contract import canonical, digest
from .dfine_evaluation import (DfineBatchEvidence, DfineEvaluationRegistration,
    FULL_COUNTS, CLEAN_COUNTS, evaluate_dfine_batches, verify_evaluation_registration)
from .development_data import DevelopmentDataPolicy, load_development_dataset
from .evaluation import FilePin
from .qualification import check_development_targets
from .operator_store import read_pin

PROJECT=Path(__file__).resolve().parent.parent
PARENTS={
    'run-lab-dfine-dev-v3.py':'50a6f55cb6ca9d4e5da3ee4b8ce13b19b86acbba2ec2339a9e5aa25ea0fa9ac4',
    'run-lab-dfine-dev-v4.py':'f0d7ac33fde186af7eb9af3cbb189f9e84c784488e8c7f232486b1aaa5b73d0a'}
DATASET_SHA='79b8f52b6d774cf23a0320b8b526ce67e0b4a9bee23f55b0fa8bb9c7b04f5ac6'
COHORT_SHA='401de4de7e71606306a1b537ae90d85e35c28fe8c6ed623d78f25b825f1b0b29'
WORKER_SHA='a5f6371291b8fd2758e13ffa64b8a3aa06252fc531915bd6c344c5578bf7ba9e'
GEOMETRY_SHA='410f24573e136361edd9d264e4addbd09df9cd3a4198918f5454d3a15952eef2'
POLICY_SHA='0c7146f6d1a57df498e6d0037deb179f884efcceccb29cac847879f997251f66'


@dataclass(frozen=True)
class DfinePublicPilotEvidence:
    """Trusted application injection only; construction by itself proves nothing."""
    parent_source: FilePin
    registration: FilePin
    result: FilePin
    batches: tuple[DfineBatchEvidence,...]
    batch_reports: tuple[FilePin,...]


def _parent(pin):
    pin=FilePin.model_validate(pin)
    if pin.path!=PROJECT/'tools'/pin.path.name or PARENTS.get(pin.path.name)!=pin.sha256:
        raise ValueError('operator_pilot_fixed_concrete_parent_required')
    raw=read_pin(pin.path,pin.sha256,2*1024**2)
    name='_operator_pilot_'+pin.sha256;module=ModuleType(name);module.__file__=str(pin.path)
    sys.modules[name]=module;exec(compile(raw,str(pin.path),'exec'),module.__dict__)
    return module


def assess_public_pilot(evidence):
    if (type(evidence) is not DfinePublicPilotEvidence or type(evidence.batches) is not tuple
            or type(evidence.batch_reports) is not tuple or len(evidence.batches)!=7
            or len(evidence.batch_reports)!=7):
        raise ValueError('operator_pilot_seven_actual_batches_required')
    parent=_parent(evidence.parent_source)
    registration,policy,train,binding=verify_evaluation_registration(evidence.registration)
    if (registration.worker.sha256!=WORKER_SHA or registration.geometry.sha256!=GEOMETRY_SHA
            or registration.inference_policy.sha256!=POLICY_SHA
            or registration.dataset_manifest.sha256!=DATASET_SHA
            or registration.common_clean_cohort.sha256!=COHORT_SHA
            or registration.model_version!=registration.checkpoint.sha256):
        raise ValueError('operator_pilot_model_policy_cohort_changed')
    reports={};seen=set()
    for batch,pin in zip(evidence.batches,evidence.batch_reports):
        if type(batch) is not DfineBatchEvidence or pin.path!=batch.owned_root/'batch-report.json':
            raise ValueError('operator_pilot_original_batch_report_required')
        raw=read_pin(pin.path,pin.sha256,4*1024**2);value=json.loads(raw)
        job=value.get('job_id')
        if job in seen:raise ValueError('operator_pilot_duplicate_batch')
        seen.add(job);reports[str(batch.owned_root)]=pin.sha256
    dataset=load_development_dataset(registration.dataset_manifest.path,
        policy=DevelopmentDataPolicy(allow_provisional_grouping=True))
    actual=evaluate_dfine_batches(dataset,evidence.registration,evidence.batches,
        verifier=parent.ConcreteDfineExecutionVerifier(evidence.registration,reports))
    reported=json.loads(read_pin(evidence.result.path,evidence.result.sha256,16*1024**2))
    # The fixed parent adds this transparent raw-output index after scoring.
    # It remains pinned in the original result; every indexed execution is
    # independently verified above rather than trusted as an extra boolean.
    base={key:value for key,value in reported.items() if key!='raw_output_receipts'}
    if canonical(base)!=canonical(actual):raise ValueError('operator_pilot_actual_rescore_differs')
    full=check_development_targets(actual.get('native_policy'),FULL_COUNTS)
    clean=check_development_targets((actual.get('common_clean_dev') or {}).get('native_policy'),CLEAN_COUNTS)
    if (full['development_targets_met'] is not True or clean['development_targets_met'] is not True):
        raise ValueError('operator_pilot_fixed_public_targets_not_met')
    # Bind all raw inputs so a parent can publish this separate control-plane
    # attestation; the guardian repeats pins, not a claim of factory coverage.
    return {'schema_version':1,'purpose':'dfine_concrete_public_pilot_evidence_v1',
        'parent_source':evidence.parent_source.model_dump(mode='json'),
        'evaluation_registration':evidence.registration.model_dump(mode='json'),
        'result':evidence.result.model_dump(mode='json'),
        'batch_reports':[pin.model_dump(mode='json') for pin in evidence.batch_reports],
        'model_id':registration.model_id,'model_version':registration.model_version,
        'checkpoint_sha256':registration.checkpoint.sha256,'binding':binding,
        'inference_policy_sha256':registration.inference_policy.sha256,
        'runtime_registration_sha256':registration.runtime_registration.sha256,
        'dataset_manifest_sha256':DATASET_SHA,'common_clean_cohort_sha256':COHORT_SHA,
        'full_counts':actual['native_policy']['counts'],
        'clean_counts':actual['common_clean_dev']['native_policy']['counts'],
        'scope':'public_aluminum_hpdc_validation','role':'exposed_development',
        'source_labels_supplied_to_model':False,'physical_identity_verified':False,
        'factory_qualified':False,'release_qualified':False,'confidence':None,'calibration':None}
