"""Versioned D-FINE safety-observation recovery coordinator, closed until reviewed source registration.

This module drives only the fixed metadata observer and protected CPU verifier.
It returns a same-run successor intent. The TRAIN ledger and guardian retain
exclusive authority to claim and launch that GPU successor.
"""
from __future__ import annotations

import base64
from contextlib import contextmanager
import hashlib
import importlib.util
import json
from pathlib import Path
import sys
import time
from uuid import uuid4

from mnc_harness.resource_yield_recovery_v2 import EvidencePin, RecoveryRecipe, ResourceYieldWorkflow, canonical, digest

PROJECT=Path(__file__).resolve().parent.parent
RECIPE_KIND='safe_yield_receipt_validation_v2'
CONTRACT_SOURCE=PROJECT/'mnc_harness/dfine_observability_recovery.py'
CONTRACT_SHA='db20721ec1b9885a33d307a9abcbf36f686744c55d93d8e073d1250256f03e51'
CPU_PARENT_SOURCE=PROJECT/'tools/run-lab-dfine-observability-generation.py'
CPU_PARENT_SHA='6d71e6efe490c2d82a66cc345c30098fb49819fbcd81da6603b58cb819ef51b0'
CPU_HELPER_SHA='5e32f2b76cd7ce9c4c0107aad94580a53aef93c78b3376ef6e72a50e4375af81'
WORKFLOW_SHA='e62737759ea5a3aeee764200a6463f75dc46f2079aec7555f86c99761de1b9ef'
_cache=None


def _module(path,pin,name):
    if pin is None:raise ValueError('dfine_yield_recipe_source_not_registered')
    raw=EvidencePin(path,pin).read(512*1024);loader=importlib.util.spec_from_file_location(name,path)
    value=importlib.util.module_from_spec(loader);sys.modules[name]=value
    exec(compile(raw,str(path),'exec'),value.__dict__);return value


@contextmanager
def _protected_owner_lock(root,identifier):
    """OS lock only; never infer cleanup from an unlocked or stale local file."""
    if type(identifier) is not str or len(identifier)!=64 or any(c not in '0123456789abcdef' for c in identifier):
        raise ValueError('dfine_yield_workflow_identity_invalid')
    # Full identity remains in SQLite/receipt pins. A prefix collision merely
    # serializes two owners; it cannot grant cleanup or successor authority.
    path=Path(root)/('cpu-'+identifier[:16]+'.lock')
    if path.is_symlink():raise ValueError('dfine_yield_cpu_owner_alias')
    with path.open('a+b') as stream:
        stream.seek(0,2)
        if stream.tell()==0:stream.write(b'0');stream.flush()
        stream.seek(0)
        try:
            if sys.platform=='win32':
                import msvcrt
                msvcrt.locking(stream.fileno(),msvcrt.LK_NBLCK,1)
            else:
                import fcntl
                fcntl.flock(stream.fileno(),fcntl.LOCK_EX|fcntl.LOCK_NB)
        except OSError:raise ValueError('dfine_yield_protected_owner_already_active') from None
        try:yield
        finally:
            stream.seek(0)
            if sys.platform=='win32':msvcrt.locking(stream.fileno(),msvcrt.LK_UNLCK,1)
            else:fcntl.flock(stream.fileno(),fcntl.LOCK_UN)


def _sources():
    global _cache
    workflow=PROJECT/'mnc_harness/resource_yield_recovery_v2.py'
    if WORKFLOW_SHA is None or digest(workflow.read_bytes())!=WORKFLOW_SHA:raise ValueError('dfine_yield_workflow_source_not_registered')
    if _cache is None:
        contract=_module(CONTRACT_SOURCE,CONTRACT_SHA,'_fixed_dfine_safe_yield_contract')
        parent=_module(CPU_PARENT_SOURCE,CPU_PARENT_SHA,'_fixed_dfine_safe_yield_cpu_parent')
        if parent.CONTRACT_SHA!=CONTRACT_SHA or parent.HELPER_SHA!=CPU_HELPER_SHA:
            raise ValueError('dfine_yield_cpu_source_chain_changed')
        tools=parent.tools();_cache=(contract,parent,tools[4])
    else:
        EvidencePin(CONTRACT_SOURCE,CONTRACT_SHA).read(512*1024);EvidencePin(CPU_PARENT_SOURCE,CPU_PARENT_SHA).read(512*1024)
    return _cache


def _pin(value):
    if type(value) is EvidencePin:return value
    if type(value) is not dict or set(value)!={'path','sha256'}:raise ValueError('dfine_yield_actual_raw_pin_required')
    return EvidencePin(Path(value['path']),value['sha256'])


def _identity(proof):
    names=('run_id','job_id','binding_sha256','policy_sha256','runtime_sha256','source_profile_sha256','budget_sha256',
        'checkpoint_sha256','sidecar_sha256','pointer_sha256','commit_sha256','updates','committed_exposures','cursor')
    return {name:proof.get(name) for name in names}


def validate(stage,raw,context):
    """Pure receipt normalization; production callers cannot inject booleans."""
    contract,parent,guard=_sources();registration=contract.source_registration(context.get('source_registration'))
    if contract.fingerprint(registration)!=context.get('source_registration_sha256'):
        raise ValueError('dfine_yield_registered_source_bytes_changed')
    report=contract.parse(raw);workflow=context.get('workflow')
    if stage=='yield':proof=contract.prior_report(report,guard=guard,registration=registration)
    else:
        if type(workflow) is not dict:raise ValueError('dfine_yield_persistent_origin_required')
        original=_pin(workflow['original_evidence']).read()
        prior=contract.prior_report(contract.parse(original),guard=guard,registration=registration)
        if stage in ('resources','admission'):
            verifier=contract.resource_report if stage=='resources' else contract.gpu_resource_report
            proof=verifier(report,guard=guard,registration=registration,expected_parent_sha256=CPU_PARENT_SHA)
            if report.get('original_report_sha256')!=digest(original):raise ValueError('dfine_yield_resource_origin_changed')
            if stage=='admission':
                recovered=_pin(workflow['recovery']);cpu=contract.parse(recovered.read(16*1024**2))
                value=contract.validate_cpu_report(cpu,guard=guard,source_registration=registration,
                    expected_helper_sha256=CPU_HELPER_SHA,expected_contract_sha256=CONTRACT_SHA,expected_parent_sha256=CPU_PARENT_SHA)
                if report.get('recovery_sha256')!=recovered.sha256:raise ValueError('dfine_yield_fresh_admission_recovery_changed')
                durable=value['durable_checkpoint'];proof.update(_identity(prior))
                proof.update(checkpoint_sha256=durable['sha256'],sidecar_sha256=durable['receipt']['sha256'],
                    pointer_sha256=durable['pointer']['sha256'],commit_sha256=durable['commit']['sha256'],
                    **{k:durable[k] for k in ('updates','committed_exposures','cursor')})
                if proof['kind'] not in ('fresh_same_run_admission_verified','known_resources_unavailable'):
                    raise ValueError('dfine_yield_admission_resources_unavailable')
                proof.update(recovery_sha256=recovered.sha256)
        elif stage=='protected':
            actual_original=base64.b64decode(report.get('original_training_report_raw_base64',''),validate=True)
            actual_clearance=base64.b64decode(report.get('resource_clearance_raw_base64',''),validate=True)
            if (not 0<len(actual_original)<=4*1024**2 or digest(actual_original)!=digest(original)
                    or not 0<len(actual_clearance)<=1024**2 or digest(actual_clearance)!=workflow['clearance']['sha256']):
                raise ValueError('dfine_yield_protected_raw_origin_or_clearance_changed')
            try:
                value=contract.validate_cpu_report(report,guard=guard,source_registration=registration,
                    expected_helper_sha256=CPU_HELPER_SHA,expected_contract_sha256=CONTRACT_SHA,expected_parent_sha256=CPU_PARENT_SHA)
            except ValueError:
                # A second independent validator must positively prove a known
                # CPU resource stop and cleanup. Failure is never relabelled.
                yielded=contract.cpu_resource_yield(report,guard=guard,source_registration=registration,
                    expected_helper_sha256=CPU_HELPER_SHA,expected_contract_sha256=CONTRACT_SHA,expected_parent_sha256=CPU_PARENT_SHA)
                return {**_identity(prior),**yielded,'raw_evidence_sha256':digest(raw)}
            if value['original_report_sha256']!=digest(original):raise ValueError('dfine_yield_protected_origin_changed')
            durable=value['durable_checkpoint'];proof={**_identity(prior),'kind':'protected_runtime_checkpoint_verified',
                'protected_job_id':report['job_id'],'observed_at_unix':report['ended_at'],
                'clearance_sha256':value['clearance_sha256'],'cleanup_verified':True,'model_imported':False,'gpu_used':False,
                'full_runtime_before_and_after_verified':True,'checkpoint_payload_sha256_verified':True,
                'sidecar_raw_sha256_verified':True,'source_inventory_verified':True,'durable_checkpoint':durable,
                'checkpoint_sha256':durable['sha256'],'sidecar_sha256':durable['receipt']['sha256'],
                'pointer_sha256':durable['pointer']['sha256'],'commit_sha256':durable['commit']['sha256'],
                **{k:durable[k] for k in ('updates','committed_exposures','cursor')},'elapsed_wall_seconds':report['elapsed_wall_seconds']}
        else:raise ValueError('dfine_yield_unknown_recipe_stage')
    proof['raw_evidence_sha256']=digest(raw);return proof


class DfineResourceYieldCoordinator:
    """Persistent fixed-recipe steps; no open executor or automatic GPU launch."""
    def __init__(self,root,*,source_registration_pin:EvidencePin):
        if type(source_registration_pin) is not EvidencePin:raise ValueError('dfine_yield_trusted_registration_pin_required')
        self.registration_pin=source_registration_pin;contract,parent,guard=_sources()
        raw=source_registration_pin.read(65536);self.registration=contract.source_registration(contract.parse(raw))
        if contract.canonical(self.registration)!=raw:raise ValueError('dfine_yield_canonical_registration_required')
        source=Path(__file__);self.recipe=RecoveryRecipe(source=EvidencePin(source,digest(source.read_bytes())),
            registration=source_registration_pin,review_ref='repository:fixed-dfine-observation-safety-recovery-v2')
        self.workflow=ResourceYieldWorkflow(root,recipe=self.recipe)

    def _status(self,identifier):
        value=self.workflow.status(identifier);now=time.time()
        value['protected_cpu_recipe_registered']=True
        value['gpu_execution_authorized']=False
        value['raw_utilization_evidence_registered']=False
        value['background_resource_polling_connected']=False
        value['workflow_ref']={'root':str(self.workflow.root),'database':str(self.workflow.root/'yield-recovery.sqlite3'),
            'recipe_fingerprint':self.recipe.fingerprint,'source_registration_sha256':self.registration_pin.sha256}
        value['next_poll_seconds']=max(0.,(value.get('not_before_unix') or now)-now)
        if value['state']=='protected_execution_inflight':value['requires_retained_cpu_report_or_independent_audit']=True
        if value['state']=='successor_intent_reserved':
            report_pin=_pin(value['recovery']);report=json.loads(report_pin.read(16*1024**2));audit=report['post_exit_audit']
            value['successor_intent']={'job_id':value['successor_job_id'],'cpu_report':value['recovery'],
                'cpu_receipt':{'path':'/tmp/mnc-harness-1015/'+report['job_id']+'/observability-generation-receipt.json',
                    'sha256':audit['observability_generation_receipt_sha256']},'durable_checkpoint':value['durable_checkpoint'],
                'source_registration_sha256':self.registration_pin.sha256}
        return value

    def observe_yield(self,report_pin):
        value=self.workflow.record_yield(_pin(report_pin));return self._status(value['yield_id'])

    def advance(self,identifier):
        value=self._status(identifier);contract,parent,guard=_sources()
        original=_pin(value['original_evidence']).read()
        if value['state']=='waiting_resources' and value['next_poll_seconds']<=0:
            pin=parent.poll_resources(original,registration=self.registration)
            self.workflow.consider_resources(identifier,_pin({'path':pin['path'],'sha256':pin['sha256']}))
        elif value['state']=='awaiting_protected_verification':
            # The caller persists this CPU UUID in its owning ledger BEFORE
            # invoking run_protected(). A hard local exit cannot hide the unit.
            self.workflow.reserve_protected_verification(identifier,str(uuid4()))
        elif value['state']=='awaiting_fresh_admission':
            # Structural adapter absence cannot be fixed by another SSH poll.
            # Preserve the completed CPU proof and release this controller.
            self.workflow.await_observability_adapter_registration(identifier)
        elif value['state']=='ready_for_successor_claim':self.workflow.reserve_successor_intent(identifier,str(uuid4()))
        return self._status(identifier)

    def run_protected(self,identifier):
        with _protected_owner_lock(self.workflow.root,identifier):
            return self._run_protected_owned(identifier)

    def _run_protected_owned(self,identifier):
        value=self._status(identifier)
        if value['state']!='protected_execution_inflight':raise ValueError('dfine_yield_owned_cpu_intent_required')
        contract,parent,guard=_sources();job=value['active_protected_job_id'];path=parent.QA/(job+'.json')
        if not path.exists():
            parent.run_protected(_pin(value['original_evidence']).read(),_pin(value['clearance']).read(),
                registration=self.registration,job_id=job)
        # Existing started/failed files are consumed as evidence, never replayed.
        pin=EvidencePin(path,digest(path.read_bytes()));self.workflow.record_protected_verification(identifier,pin)
        return self._status(identifier)
