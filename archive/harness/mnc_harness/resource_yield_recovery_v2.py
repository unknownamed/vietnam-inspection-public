"""Versioned safe-yield protocol fork of frozen ea6569f0.

Adds an explicitly observed utilization-observation safety stop. It does not
claim that foreign contention was measured; GPU reuse has a separate fresh
usable-telemetry admission. No execution/network defaults.

A registered, reviewed receipt validator must establish actual ownership,
cleanup, resource and protected-CPU facts from immutable raw evidence. This
module owns durable waits/claims, never lab processes or a generic executor.
"""
from __future__ import annotations

from contextlib import contextmanager
from dataclasses import asdict,dataclass
import hashlib
import json
import math
import os
from pathlib import Path
import re
import sqlite3
import sys
import time
from types import ModuleType
from uuid import UUID

SHA=re.compile(r'[0-9a-f]{64}\Z')
RESOURCE_REASONS=frozenset({'host_memory_headroom_low','host_memory_pressure','host_cpu_pressure','gpu_free_reserve_low',
    'new_other_gpu_process','other_gpu_memory_growth','other_gpu_compute_pressure'})
OBSERVABILITY_REASONS=frozenset({'other_gpu_utilization_unverified_under_load'})
IDENTITY=('run_id','job_id','binding_sha256','policy_sha256','runtime_sha256','source_profile_sha256','budget_sha256',
          'checkpoint_sha256','sidecar_sha256','pointer_sha256','commit_sha256','updates','committed_exposures','cursor')


def canonical(value):return json.dumps(value,sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False).encode()
def digest(raw):return hashlib.sha256(raw).hexdigest()
def number(value):return type(value) in (int,float) and math.isfinite(value)


def plain(path):
    path=Path(os.path.abspath(path))
    for item in (path,*path.parents):
        if item.is_symlink() or item.exists() and getattr(item.lstat(),'st_file_attributes',0)&0x400:
            raise ValueError('resource_yield_path_alias')
    return path


@dataclass(frozen=True)
class EvidencePin:
    path:Path
    sha256:str
    def __post_init__(self):
        object.__setattr__(self,'path',plain(self.path))
        if type(self.sha256) is not str or not SHA.fullmatch(self.sha256):raise ValueError('resource_yield_pin_invalid')
    def read(self,limit=4*1024**2):
        plain(self.path);before=self.path.lstat()
        if not self.path.is_file() or before.st_nlink!=1 or before.st_size>limit:raise ValueError('resource_yield_evidence_invalid')
        flags=os.O_RDONLY|getattr(os,'O_NOFOLLOW',0)|getattr(os,'O_BINARY',0)
        with os.fdopen(os.open(self.path,flags),'rb') as stream:
            opened=os.fstat(stream.fileno())
            if (before.st_dev,before.st_ino,before.st_size)!=(opened.st_dev,opened.st_ino,opened.st_size):
                raise ValueError('resource_yield_evidence_fd_changed')
            raw=stream.read(limit+1)
            closed=os.fstat(stream.fileno())
        after=self.path.lstat()
        key=lambda s:(s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns)
        if len(raw)>limit or key(before)!=key(after) or key(opened)!=key(closed) or digest(raw)!=self.sha256:
            raise ValueError('resource_yield_evidence_changed')
        return raw


@dataclass(frozen=True,kw_only=True)
class RecoveryRecipe:
    """Trusted application registration; never supplied by HTTP/model output.

    The source exports RECIPE_KIND and pure validate(stage,raw,context). Its
    reviewed implementation must reconstruct real typed receipt/source/kernel/
    NVML facts; normalized bools supplied directly by a caller are not accepted.
    No actual generic lab recipe is registered by this module.
    """
    source:EvidencePin
    review_ref:str
    registration:EvidencePin|None=None
    def __post_init__(self):
        if (type(self.source) is not EvidencePin or not self.review_ref
                or self.registration is not None and type(self.registration) is not EvidencePin):raise ValueError('resource_yield_recipe_invalid')
    @property
    def fingerprint(self):return digest(canonical({'source_sha256':self.source.sha256,'review_ref':self.review_ref,
        'registration_sha256':None if self.registration is None else self.registration.sha256}))
    def validate(self,stage,raw,context):
        code=self.source.read(512*1024);name='_reviewed_resource_yield_'+self.source.sha256
        module=ModuleType(name);module.__file__=str(self.source.path);sys.modules[name]=module
        exec(compile(code,str(self.source.path),'exec'),module.__dict__)
        if getattr(module,'RECIPE_KIND',None)!='safe_yield_receipt_validation_v2' or not callable(getattr(module,'validate',None)):
            raise ValueError('resource_yield_recipe_interface_invalid')
        registration=None if self.registration is None else self.registration.read(65536)
        context=json.loads(canonical(context))
        if registration is not None:
            context['source_registration']=json.loads(registration);context['source_registration_sha256']=self.registration.sha256
        value=module.validate(stage,raw,context)
        if type(value) is not dict or len(canonical(value))>65536 or self.source.read(512*1024)!=code:
            raise ValueError('resource_yield_recipe_result_invalid')
        if registration is not None and self.registration.read(65536)!=registration:raise ValueError('resource_yield_source_registration_changed')
        return value


@dataclass(frozen=True)
class YieldBackoff:
    minimum_seconds:int=60
    maximum_seconds:int=900
    admission_max_age_seconds:int=2
    def __post_init__(self):
        # This is a wait policy, not authorization to alter model/GPU budgets.
        if asdict(self)!={'minimum_seconds':60,'maximum_seconds':900,'admission_max_age_seconds':2}:
            raise ValueError('resource_yield_wait_policy_unreviewed')
    def delay(self,count):return min(self.maximum_seconds,self.minimum_seconds*2**min(max(count-1,0),4))


class ResourceYieldWorkflow:
    """Metadata state machine. Original reports/run ledgers are read-only."""
    def __init__(self,root,*,recipe:RecoveryRecipe|None=None,clock=None):
        if recipe is not None and type(recipe) is not RecoveryRecipe:raise ValueError('resource_yield_registration_invalid')
        self.root=plain(root);self.recipe=recipe;self.clock=clock or time.time;self.wait=YieldBackoff()

    def readiness(self):
        try:registered=self.recipe is not None and bool(self.recipe.source.read(512*1024))
        except (OSError,ValueError):registered=False
        return {'protocol_ready':registered,'execution_connected':False,'reason':'receipt_recipe_registered_execution_unconnected' if registered else 'receipt_recipe_not_registered'}

    @contextmanager
    def _db(self):
        self.root.mkdir(parents=True,exist_ok=True);db=sqlite3.connect(self.root/'yield-recovery.sqlite3',timeout=10)
        db.row_factory=sqlite3.Row
        try:
            db.execute('BEGIN IMMEDIATE')
            db.executescript('CREATE TABLE IF NOT EXISTS yields(id TEXT PRIMARY KEY,job_id TEXT UNIQUE,state TEXT NOT NULL,value TEXT NOT NULL);'
                'CREATE TABLE IF NOT EXISTS events(id INTEGER PRIMARY KEY,at REAL NOT NULL,yield_id TEXT,stage TEXT NOT NULL,evidence_sha256 TEXT,details TEXT NOT NULL);'
                'CREATE UNIQUE INDEX IF NOT EXISTS evidence_once ON events(yield_id,stage,evidence_sha256) WHERE evidence_sha256 IS NOT NULL;')
            # executescript ends an earlier transaction; acquire the write lease
            # again before any state read/claim, including two competing callers.
            db.execute('BEGIN IMMEDIATE');yield db;db.commit()
        except BaseException:db.rollback();raise
        finally:db.close()

    def _retain(self,pin):
        if type(pin) is not EvidencePin:raise ValueError('resource_yield_actual_raw_pin_required')
        raw=pin.read(16*1024**2);folder=self.root/'evidence';folder.mkdir(parents=True,exist_ok=True);path=folder/(pin.sha256+'.json')
        if path.exists():
            if path.read_bytes()!=raw:raise ValueError('resource_yield_retained_evidence_changed')
        else:
            try:
                with path.open('xb') as stream:stream.write(raw);stream.flush();os.fsync(stream.fileno())
            except FileExistsError:
                if path.read_bytes()!=raw:raise ValueError('resource_yield_retained_evidence_changed')
        return raw,{'path':str(path),'sha256':pin.sha256}

    def _validate(self,stage,pin,context):
        if self.recipe is None:raise ValueError('resource_yield_receipt_recipe_not_registered')
        raw,retained=self._retain(pin);value=self.recipe.validate(stage,raw,context)
        if value.get('raw_evidence_sha256')!=pin.sha256:raise ValueError('resource_yield_validator_raw_binding_changed')
        return value,retained

    def _event(self,db,identifier,stage,pin,**details):
        db.execute('INSERT INTO events(at,yield_id,stage,evidence_sha256,details) VALUES(?,?,?,?,?)',
            (self.clock(),identifier,stage,None if pin is None else pin.sha256,canonical(details).decode()))

    def _store(self,db,identifier,state,value):
        value['state']=state;db.execute('UPDATE yields SET state=?,value=? WHERE id=?',(state,canonical(value).decode(),identifier))

    def _load(self,db,identifier):
        row=db.execute('SELECT * FROM yields WHERE id=?',(identifier,)).fetchone()
        if row is None:raise ValueError('resource_yield_unknown_record')
        value=json.loads(row['value'])
        if value.get('recipe_fingerprint')!=(None if self.recipe is None else self.recipe.fingerprint):
            raise ValueError('resource_yield_recipe_changed_requires_coordinator')
        return value

    def status(self,identifier):
        with self._db() as db:
            value=self._load(db,identifier);events=db.execute('SELECT * FROM events WHERE yield_id=? ORDER BY id',(identifier,)).fetchall()
        costs=[json.loads(row['details']).get('elapsed_wall_seconds') for row in events if row['evidence_sha256'] is not None]
        known=[cost for cost in costs if number(cost) and cost>=0]
        return {**value,'known_wall_seconds_subtotal':sum(known),'unknown_wall_cost_records':len(costs)-len(known),
            'total_wall_seconds':sum(known) if len(known)==len(costs) else None,'event_count':len(events),'execution_connected':False}

    def _identity(self,value):
        for name in ('run_id','job_id'):UUID(value[name])
        for name in IDENTITY[2:7]:
            if type(value.get(name)) is not str or not SHA.fullmatch(value[name]):raise ValueError('resource_yield_bound_identity_invalid')
        generation=IDENTITY[7:]
        if all(value.get(name) is None for name in generation):return
        for name in IDENTITY[7:11]:
            if type(value.get(name)) is not str or not SHA.fullmatch(value[name]):raise ValueError('resource_yield_bound_generation_invalid')
        cursor=value.get('cursor')
        if (type(value.get('updates')) is not int or value['updates']<=0 or type(value.get('committed_exposures')) is not int
                or value['committed_exposures']<value['updates'] or type(cursor) is not dict or set(cursor)!={'epoch','index'}
                or any(type(v) is not int or v<0 for v in cursor.values())):raise ValueError('resource_yield_checkpoint_declaration_invalid')

    def _same(self,proof,value,stage):
        reference=value.get('verified_identity') if stage=='admission' else value['yield']
        if reference is None:reference=value['yield']
        keys=IDENTITY[:7] if stage=='protected' and all(reference.get(k) is None for k in IDENTITY[7:]) else IDENTITY
        if any(proof.get(key)!=reference[key] for key in keys):raise ValueError('resource_yield_binding_budget_or_progress_changed')
        self._identity(proof)

    def _known_yield(self,value):
        self._identity(value);reasons=value.get('stop_reasons')
        measured=(value.get('kind')=='known_resource_yield' and value.get('positive_resource_cause_observed') is True
            and type(reasons) is list and bool(reasons) and set(reasons)<=RESOURCE_REASONS)
        observation=(value.get('kind')=='known_safety_observation_yield'
            and value.get('cause_kind')=='utilization_observation_unavailable'
            and value.get('positive_resource_cause_observed') is False
            and value.get('positive_safety_observation_stop_observed') is True
            and type(reasons) is list and set(reasons)==OBSERVABILITY_REASONS)
        if (not (measured or observation) or type(reasons) is not list or not reasons
                or len(reasons)!=len(set(reasons))
                or value.get('cleanup_verified') is not True
                or value.get('model_failure_present') is not False or value.get('numerical_failure_present') is not False
                or type(value.get('owned_resources_remaining')) is not int or value['owned_resources_remaining']!=0
                or not number(value.get('stopped_at_unix'))
                or value['stopped_at_unix']>self.clock() or not SHA.fullmatch(value.get('resource_signature',''))):
            raise ValueError('resource_yield_known_cause_and_actual_cleanup_required')

    def record_yield(self,pin):
        raw,retained=self._retain(pin);identifier=digest(canonical({'recipe':None if self.recipe is None else self.recipe.fingerprint,'report':pin.sha256}))
        with self._db() as db:
            prior=db.execute('SELECT id FROM yields WHERE id=?',(identifier,)).fetchone()
            if prior:return self._load(db,identifier)
            value={'yield_id':identifier,'recipe_fingerprint':None if self.recipe is None else self.recipe.fingerprint,
                'original_evidence':retained,'yield':None,'poll_count':0,'protected_attempts':[],'resource_anchor':None,
                'not_before_unix':None,'recovery':None,'admission':None,'successor_job_id':None,'active_protected_job_id':None}
            try:
                proof=self.recipe.validate('yield',raw,{'now_unix':self.clock()}) if self.recipe is not None else {}
                if proof.get('raw_evidence_sha256')!=pin.sha256:raise ValueError('resource_yield_raw_origin_unverified')
                self._known_yield(proof)
                duplicate=db.execute('SELECT id FROM yields WHERE job_id=?',(proof['job_id'],)).fetchone()
                if duplicate:raise ValueError('resource_yield_original_job_variant_requires_coordinator')
                count=db.execute('SELECT COUNT(*) FROM yields WHERE json_extract(value,\'$.yield.run_id\')=?',(proof['run_id'],)).fetchone()[0]+1
                value.update({'yield':proof,'resource_anchor':proof['resource_signature'],
                    'not_before_unix':proof['stopped_at_unix']+self.wait.delay(count),'state':'waiting_resources'})
                job=proof['job_id'];error=None
            except Exception as failure:job=None;value['state']='coordinator_hold';error=type(failure).__name__
            db.execute('INSERT INTO yields VALUES(?,?,?,?)',(identifier,job,value['state'],canonical(value).decode()))
            self._event(db,identifier,'yield',pin,retained=retained,error_type=error,
                elapsed_wall_seconds=None if value['yield'] is None else value['yield'].get('elapsed_wall_seconds'))
        return self.status(identifier)

    def _advance(self,identifier,stage,pin,expected):
        with self._db() as db:
            value=self._load(db,identifier)
            if db.execute('SELECT id FROM events WHERE yield_id=? AND stage=? AND evidence_sha256=?',(identifier,stage,pin.sha256)).fetchone():return value
            if value['state'] not in ((expected,) if isinstance(expected,str) else expected):raise ValueError('resource_yield_transition_not_admitted')
            if (stage=='resources' or stage=='admission' and value.get('not_before_unix') is not None) and self.clock()<value['not_before_unix']:return value
            try:
                proof,retained=self._validate(stage,pin,{'now_unix':self.clock(),'workflow':value});self._same(proof,value,stage)
                observed=proof.get('observed_at_unix')
                if not number(observed) or not -.1<=self.clock()-observed<=self.wait.admission_max_age_seconds:
                    raise ValueError('resource_yield_fresh_actual_proof_required')
                if stage=='resources':
                    value['poll_count']+=1
                    cpu_only=value['yield']['kind']=='known_safety_observation_yield'
                    if cpu_only and (proof.get('host_telemetry_complete') is not True
                            or proof.get('full_nvml_inventory_complete') is not True
                            or proof.get('gpu_resume_admitted') is not False):
                        raise ValueError('resource_yield_independent_cpu_clearance_required')
                    if (proof.get('kind')=='known_cpu_resources_unavailable' if cpu_only else
                            proof.get('kind')=='known_resources_unavailable' and proof.get('telemetry_complete') is True):
                        state='waiting_resources';value['not_before_unix']=self.clock()+self.wait.delay(value['poll_count']+1)
                    elif ((proof.get('kind')=='cpu_resource_clearance_verified' if cpu_only else
                              proof.get('kind')=='resource_clearance_verified' and proof.get('telemetry_complete') is True)
                            and proof.get('resource_signature')!=value['resource_anchor'] and proof.get('boot_id')==value['yield'].get('boot_id')
                            and (cpu_only or set(proof.get('cleared_stop_reasons',[]))==set(value['yield']['stop_reasons']))
                            and observed>=value['not_before_unix']):
                        state='awaiting_protected_verification';value['clearance']=retained
                    else:raise ValueError('resource_yield_new_positive_clearance_required')
                elif stage=='protected':
                    if value.get('active_protected_job_id') is not None and proof.get('protected_job_id')!=value['active_protected_job_id']:
                        raise ValueError('resource_yield_owned_cpu_job_changed')
                    value['protected_attempts'].append(retained)
                    if (proof.get('kind')=='known_resource_verification_yield' and proof.get('cleanup_verified') is True
                            and proof.get('positive_resource_cause_observed') is True and proof.get('model_imported') is False
                            and proof.get('gpu_used') is False and proof.get('stop_reasons')
                            and type(proof.get('owned_resources_remaining')) is int and proof['owned_resources_remaining']==0
                            and type(proof.get('resource_signature')) is str and SHA.fullmatch(proof['resource_signature'])
                            and set(proof['stop_reasons'])<=RESOURCE_REASONS):
                        state='waiting_resources';value['poll_count']+=1;value['resource_anchor']=proof['resource_signature']
                        value['active_protected_job_id']=None
                        value['not_before_unix']=self.clock()+self.wait.delay(value['poll_count']+1)
                    elif (proof.get('kind')=='protected_runtime_checkpoint_verified' and proof.get('clearance_sha256')==value['clearance']['sha256']
                            and proof.get('cleanup_verified') is True and proof.get('model_imported') is False and proof.get('gpu_used') is False
                            and all(proof.get(k) is True for k in ('full_runtime_before_and_after_verified','checkpoint_payload_sha256_verified',
                                'sidecar_raw_sha256_verified','source_inventory_verified'))):
                        if any(proof.get(k) is None for k in IDENTITY[7:]):raise ValueError('resource_yield_verified_generation_missing')
                        state='awaiting_fresh_admission';value['recovery']=retained;value['active_protected_job_id']=None
                        value['verified_identity']={key:proof[key] for key in IDENTITY}
                        value['durable_checkpoint']=proof.get('durable_checkpoint')
                    else:raise ValueError('resource_yield_full_protected_verification_required')
                elif stage=='admission':
                    if value['yield']['kind']=='known_safety_observation_yield' and (
                            proof.get('full_nvml_inventory_complete') is not True
                            or proof.get('per_process_utilization_usable') is not True
                            or proof.get('prior_observation_stop_resolved') is not True):
                        # A fresh known GPU observation deficit is a wait, not
                        # permission to run; unknown ownership/integrity holds.
                        if (proof.get('kind')!='known_resources_unavailable'
                                or proof.get('telemetry_complete') is not True
                                or proof.get('full_nvml_inventory_complete') is not True):
                            raise ValueError('resource_yield_gpu_observation_still_unverified')
                    if proof.get('kind')=='known_resources_unavailable' and proof.get('telemetry_complete') is True:
                        state=('awaiting_fresh_admission' if value['yield']['kind']=='known_safety_observation_yield' else 'waiting_resources')
                        value['poll_count']+=1;value['resource_anchor']=proof['resource_signature']
                        value['not_before_unix']=self.clock()+self.wait.delay(value['poll_count']+1);value['admission']=None
                    elif (proof.get('kind')!='fresh_same_run_admission_verified' or proof.get('recovery_sha256')!=value['recovery']['sha256']
                            or proof.get('cleanup_verified') is not True or proof.get('telemetry_complete') is not True
                            or proof.get('resource_limits_unchanged') is not True):raise ValueError('resource_yield_fresh_admission_unverified')
                    else:state='ready_for_successor_claim';value['admission']={**retained,'observed_at_unix':observed}
                else:raise ValueError('resource_yield_unknown_stage')
                error=None
            except Exception as failure:state='coordinator_hold';proof={};retained=None;error=type(failure).__name__
            self._store(db,identifier,state,value);self._event(db,identifier,stage,pin,retained=retained,error_type=error,
                elapsed_wall_seconds=proof.get('elapsed_wall_seconds'))
        return self.status(identifier)

    def consider_resources(self,identifier,pin):return self._advance(identifier,'resources',pin,'waiting_resources')
    def record_protected_verification(self,identifier,pin):return self._advance(identifier,'protected',pin,('awaiting_protected_verification','protected_execution_inflight'))
    def record_fresh_admission(self,identifier,pin):return self._advance(identifier,'admission',pin,'awaiting_fresh_admission')

    def await_observability_adapter_registration(self,identifier):
        """Persist a structural stop without observing resources or granting authority.

        A source registration change requires an explicit reviewed handoff. Time
        passing cannot turn an absent adapter into a transient resource signal.
        """
        with self._db() as db:
            value=self._load(db,identifier)
            if value['state']=='awaiting_observability_adapter_registration':return self.status(identifier)
            if (value['state']!='awaiting_fresh_admission' or value.get('active_protected_job_id') is not None
                    or value.get('recovery') is None or value.get('durable_checkpoint') is None
                    or value['yield']['kind']!='known_safety_observation_yield'):
                raise ValueError('resource_yield_registration_wait_requires_verified_cpu')
            value['registration_wait_reason']='raw_per_process_utilization_evidence_not_registered'
            value['not_before_unix']=None;value['admission']=None
            self._store(db,identifier,'awaiting_observability_adapter_registration',value)
            self._event(db,identifier,'adapter_registration_wait',None,elapsed_wall_seconds=0.,
                resources_observed=False,gpu_execution_authorized=False,requires_reviewed_source_registration=True)
        return self.status(identifier)

    def reserve_protected_verification(self,identifier,job_id):
        if type(job_id) is not str or str(UUID(job_id))!=job_id:raise ValueError('resource_yield_protected_uuid_invalid')
        with self._db() as db:
            value=self._load(db,identifier)
            if value['state']!='awaiting_protected_verification':raise ValueError('resource_yield_protected_claim_not_admitted')
            if job_id==value['yield']['job_id'] or db.execute('SELECT id FROM yields WHERE json_extract(value,\'$.active_protected_job_id\')=?',(job_id,)).fetchone():
                raise ValueError('resource_yield_protected_uuid_already_owned')
            value['active_protected_job_id']=job_id;self._store(db,identifier,'protected_execution_inflight',value)
            self._event(db,identifier,'protected_intent',None,protected_job_id=job_id,cleanup_verified=None)
        return self.status(identifier)

    def reserve_successor_intent(self,identifier,job_id):
        if type(job_id) is not str or str(UUID(job_id))!=job_id:raise ValueError('resource_yield_successor_uuid_invalid')
        with self._db() as db:
            value=self._load(db,identifier)
            age=None if value.get('admission') is None else self.clock()-value['admission']['observed_at_unix']
            if value['state']!='ready_for_successor_claim' or not number(age) or not 0<=age<=self.wait.admission_max_age_seconds:
                raise ValueError('resource_yield_successor_claim_stale_or_already_reserved')
            if job_id==value['yield']['job_id']:raise ValueError('resource_yield_original_job_replay_forbidden')
            if db.execute('SELECT id FROM yields WHERE json_extract(value,\'$.successor_job_id\')=?',(job_id,)).fetchone():
                raise ValueError('resource_yield_successor_uuid_already_reserved')
            value['successor_job_id']=job_id;self._store(db,identifier,'successor_intent_reserved',value)
            self._event(db,identifier,'successor_intent',None,successor_job_id=job_id,
                execution_authorized=False,requires_existing_training_ledger_atomic_claim_and_guard_admission=True)
        return self.status(identifier)
