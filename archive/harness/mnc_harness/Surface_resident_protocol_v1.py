"""Fixed original7B warm idle extension; no CUDA/native/network imports.

Only resident_idle omits an execution deadline. Existing .5-second observations,
identity, synchronized ACK/release, quiet/foreign checks and all other stage
deadlines remain. Idle is not a final completion marker or resource closure.

The worker synchronizes its own context before publishing a drained ACK and
does not launch more work until the guardian's matching immutable release.
Global load while our work is active is not attributed to another process.
This is sampled cooperative sharing, not compute partitioning or zero impact.
"""
from __future__ import annotations

from dataclasses import dataclass
import hashlib
import json
import math
from pathlib import PurePosixPath
import re
import time
from uuid import UUID

PURPOSE='selected_gpu_cuda_drained_warm_idle_window_v1'
QUIET_SECONDS=2.1
SETTLE_SECONDS=1.1
SAMPLE_GAP_SECONDS=.5
BURST_SECONDS=4.
BOUNDARY_GRACE_SECONDS=3.
INITIALIZING_SECONDS=300.
CPU_MAINTENANCE_SECONDS=180.
RELEASE_WAIT_SECONDS=5.
_SHA=re.compile(r'[0-9a-f]{64}\Z')


def require(ok,code):
    if ok is not True:raise ValueError('lab_quiescence_'+code)


def finite(value):return type(value) in (int,float) and math.isfinite(value)
def canonical(value):return json.dumps(value,ensure_ascii=False,sort_keys=True,separators=(',',':'),allow_nan=False).encode()
def digest(value):return hashlib.sha256(canonical(value)).hexdigest()


def identity(value):
    require(type(value) is dict and set(value)=={'pid','uid','start_ticks','pgid'}
        and all(type(value[k]) is int and value[k]>0 for k in value)
        and value['pid']==value['pgid'],'private_worker_identity_required')
    return value


def binding(value):
    keys={'job_id','cwd','boot_id','gpu_uuid','worker','guardian_key','policy_sha256','profile_sha256'}
    require(type(value) is dict and set(value)==keys and type(value['job_id']) is str
        and str(UUID(value['job_id']))==value['job_id'] and type(value['cwd']) is str
        and str(PurePosixPath(value['cwd']))==value['cwd'] and PurePosixPath(value['cwd']).is_absolute()
        and PurePosixPath(value['cwd']).name==value['job_id'] and '..' not in PurePosixPath(value['cwd']).parts
        and '\\' not in value['cwd'] and type(value['boot_id']) is str and 1<=len(value['boot_id'])<=80
        and type(value['gpu_uuid']) is str and re.fullmatch(r'GPU-[A-Za-z0-9-]{8,90}',value['gpu_uuid']) is not None
        and all(type(value[k]) is str and _SHA.fullmatch(value[k]) for k in ('policy_sha256','profile_sha256')),
        'binding_required')
    identity(value['worker'])
    key=value['guardian_key'];require(type(key) is list and len(key)==3 and all(type(v) is int and v>0 for v in key)
        and key[1]==value['worker']['uid'] and key[0]!=value['worker']['pid'],'guardian_identity_required')
    return value


def ack_name(sequence):
    require(type(sequence) is int and 1<=sequence<=100000,'sequence_required')
    return 'quiescence-ack-%06d.json'%sequence


def release_name(sequence):return ack_name(sequence).replace('ack','release',1)


def validate_ack(value,expected,sequence,*,now):
    require(type(value) is dict and set(value)=={'schema_version','purpose','binding','sequence','stage',
        'synchronize_started_monotonic','drained_monotonic','synchronize_completed','no_launch_until_release'},'ack_shape_changed')
    require(type(value['schema_version']) is int and value['schema_version']==1 and value['purpose']==PURPOSE
        and value['binding']==expected and type(value['sequence']) is int and value['sequence']==sequence
        and value['stage'] in ('initializing','training','cpu_maintenance','resident_idle') and (sequence!=1 or value['stage']=='initializing')
        and value['synchronize_completed'] is True and value['no_launch_until_release'] is True
        and finite(value['synchronize_started_monotonic']) and finite(value['drained_monotonic'])
        and value['synchronize_started_monotonic']<=value['drained_monotonic']
        and finite(now) and 0<=now-value['drained_monotonic']<=SAMPLE_GAP_SECONDS,'drained_ack_binding_or_freshness_changed')
    return value


def validate_release(value,expected,sequence,ack,*,now):
    require(type(value) is dict and set(value)=={'schema_version','purpose','binding','sequence','stage','ack_sha256',
        'released_monotonic','quiet_first_monotonic','quiet_last_monotonic','quiet_sample_count','quiet_max_gap_seconds'},
        'release_shape_changed')
    require(type(value['schema_version']) is int and value['schema_version']==1 and value['purpose']==PURPOSE
        and value['binding']==expected and type(value['sequence']) is int and value['sequence']==sequence
        and value['stage']==ack['stage'] and value['ack_sha256']==digest(ack)
        and finite(value['released_monotonic']) and finite(now) and 0<=now-value['released_monotonic']<=SAMPLE_GAP_SECONDS
        and finite(value['quiet_first_monotonic']) and finite(value['quiet_last_monotonic'])
        and ack['drained_monotonic']<=value['quiet_first_monotonic']<=value['quiet_last_monotonic']<=value['released_monotonic']
        and value['quiet_last_monotonic']-value['quiet_first_monotonic']>=QUIET_SECONDS
        and type(value['quiet_sample_count']) is int and value['quiet_sample_count']>=3
        and finite(value['quiet_max_gap_seconds']) and 0<=value['quiet_max_gap_seconds']<=SAMPLE_GAP_SECONDS,
        'quiet_release_binding_or_observations_changed')
    return value


class WorkerPacer:
    """All runtime I/O and own CUDA synchronization are supplied by the owner."""
    def __init__(self,expected,*,write_once,read_optional,synchronize,clock=time.monotonic,sleep=time.sleep):
        self.binding=binding(expected);self.write=write_once;self.read=read_optional;self.synchronize=synchronize
        self.clock,self.sleep=clock,sleep;self.sequence=0;self.completed=0;self.last_release=None;self.training_started=False;self.records=[]
    def boundary(self,stage,*,force=False):
        require(stage in ('initializing','training','cpu_maintenance','resident_idle') and not (self.training_started and stage=='initializing'),'worker_stage_changed')
        now=self.clock()
        if stage=='training' and (not self.training_started or self.last_release['stage']!='training'):force=True
        if stage=='resident_idle' and self.last_release is not None and self.last_release['stage']=='resident_idle':
            require(finite(now) and now>=self.last_release['released_monotonic'],'worker_clock_regressed')
            return False
        if stage=='cpu_maintenance' and self.last_release is not None and self.last_release['stage']=='cpu_maintenance':
            require(0<=now-self.last_release['released_monotonic']<=CPU_MAINTENANCE_SECONDS,'worker_cpu_maintenance_timeout')
            return False
        if self.last_release is not None and not force:
            require(now>=self.last_release['released_monotonic'],'worker_clock_regressed')
            if stage=='initializing' or now-self.last_release['released_monotonic']<BURST_SECONDS:return False
        if self.sequence==0:require(stage=='initializing','initial_quiet_required')
        self.sequence+=1;started=self.clock();self.synchronize();drained=self.clock()
        require(finite(started) and finite(drained) and drained>=started,'synchronize_clock_changed')
        ack={'schema_version':1,'purpose':PURPOSE,'binding':self.binding,'sequence':self.sequence,'stage':stage,
            'synchronize_started_monotonic':started,'drained_monotonic':drained,
            'synchronize_completed':True,'no_launch_until_release':True}
        self.write(ack_name(self.sequence),ack)
        deadline=drained+RELEASE_WAIT_SECONDS
        while True:
            now=self.clock();require(finite(now) and drained<=now<=deadline,'quiet_release_timeout')
            value=self.read(release_name(self.sequence))
            if value is not None:
                self.last_release=validate_release(value,self.binding,self.sequence,ack,now=now)
                self.records.append({'sequence':self.sequence,'stage':stage,'drained_monotonic':drained,
                    'released_monotonic':value['released_monotonic'],'quiet_sample_count':value['quiet_sample_count']})
                if len(self.records)>64:self.records.pop(0)
                self.completed+=1
                if stage=='training':self.training_started=True
                return True
            self.sleep(.02)
    def evidence(self):
        return {'purpose':PURPOSE,'binding':self.binding,'completed_quiet_windows':self.completed,
            'training_gate_opened':self.training_started,'last_release':self.last_release,'bounded_window_history':list(self.records),
            'hard_compute_partition':False,'zero_impact_claimed':False,'gpu_fraction_is_memory_only':True}


class GuardianPacer:
    """The existing guardian checks ownership/kernel/host/lease on every poll."""
    def __init__(self,expected,*,write_once,read_optional,initial_selected_utilization,clock=time.monotonic):
        self.binding=binding(expected);self.write=write_once;self.read=read_optional;self.clock=clock
        require(type(initial_selected_utilization) is int and 0<=initial_selected_utilization<=10,'initial_aggregate_load_changed')
        self.created=self.clock();self.initial_util=initial_selected_utilization;self.sequence=1;self.ack=None;self.first=None;self.last=None
        self.samples=0;self.max_gap=0.;self.last_release=None;self.window_count=0;self.maximum_quiet_utilization=0;self.training_started=False
    def observe(self,snapshot,*,owned_gpu_keys):
        now=self.clock();require(finite(now),'guardian_clock_invalid')
        if self.last_release is None:require(0<=now-self.created<=INITIALIZING_SECONDS,'initial_ack_timeout')
        if self.last_release is not None and self.ack is None:
            allowed=(INITIALIZING_SECONDS if self.last_release['stage']=='initializing' else CPU_MAINTENANCE_SECONDS
                if self.last_release['stage']=='cpu_maintenance' else BURST_SECONDS+BOUNDARY_GRACE_SECONDS)
            require(0<=now-self.last_release['released_monotonic'] and
                (self.last_release['stage']=='resident_idle' or now-self.last_release['released_monotonic']<=allowed),
                'worker_boundary_timeout')
        value=self.read(ack_name(self.sequence))
        if self.ack is not None:require(value==self.ack,'ack_changed_during_quiet')
        if self.ack is None and value is not None:
            self.ack=validate_ack(value,self.binding,self.sequence,now=now)
            if self.last_release is not None:
                require(self.ack['drained_monotonic']>=self.last_release['released_monotonic'],'ack_replayed')
                require(not self.training_started or self.ack['stage']!='initializing','initializing_after_training')
            self.first=self.last=None;self.samples=0;self.max_gap=0.
        worker=self.binding['worker'];worker_key=(worker['pid'],worker['uid'],worker['start_ticks'])
        require(worker_key in owned_gpu_keys,'exact_worker_key_not_owned')
        for process in snapshot.gpu_processes:
            key=(process.pid,process.uid,process.start_ticks)
            if key in owned_gpu_keys:require(key==worker_key and process.gpu_uuid==self.binding['gpu_uuid'],'additional_owned_gpu_producer_unquiet')
        if self.ack is None:
            if self.last_release is not None and self.last_release['stage'] in ('cpu_maintenance','resident_idle'):
                # This is a source-bound no-launch CPU phase after a completed
                # drained quiet window, so new aggregate work is external.
                require(snapshot.gpu_telemetry_complete is True and snapshot.boot_id==self.binding['boot_id']
                    and finite(snapshot.observed_monotonic) and 0<=now-snapshot.observed_monotonic<=SAMPLE_GAP_SECONDS,
                    'cpu_maintenance_gpu_snapshot_unknown')
                gpu=next((g for g in snapshot.gpus if g.uuid==self.binding['gpu_uuid']),None)
                require(gpu is not None and type(gpu.utilization_percent) is int and 0<=gpu.utilization_percent<=10
                    and gpu.utilization_percent<=self.initial_util+5,'cpu_maintenance_external_activity_observed')
            return None
        require(snapshot.gpu_telemetry_complete is True and snapshot.boot_id==self.binding['boot_id']
            and finite(snapshot.observed_monotonic) and 0<=now-snapshot.observed_monotonic<=SAMPLE_GAP_SECONDS
            and snapshot.observed_monotonic>=self.ack['drained_monotonic'],'quiet_gpu_snapshot_unknown')
        gpu=next((g for g in snapshot.gpus if g.uuid==self.binding['gpu_uuid']),None)
        require(gpu is not None and type(gpu.utilization_percent) is int and 0<=gpu.utilization_percent<=100,'quiet_selected_gpu_missing')
        # Aggregate utilization can still cover our just-drained work. The
        # original guardian continues host/memory/ownership/lease checks here;
        # these settle samples are never labelled external activity or quiet.
        if snapshot.observed_monotonic-self.ack['drained_monotonic']<SETTLE_SECONDS:return None
        require(gpu.utilization_percent<=10 and gpu.utilization_percent<=self.initial_util+5,'quiet_external_activity_observed')
        self.maximum_quiet_utilization=max(self.maximum_quiet_utilization,gpu.utilization_percent)
        observed=snapshot.observed_monotonic
        if self.last is not None:
            gap=observed-self.last;require(0<gap<=SAMPLE_GAP_SECONDS,'quiet_sample_gap_or_replay')
            self.max_gap=max(self.max_gap,gap)
        else:self.first=observed
        self.last=observed;self.samples+=1
        if self.last-self.first<QUIET_SECONDS or self.samples<3:return None
        release={'schema_version':1,'purpose':PURPOSE,'binding':self.binding,'sequence':self.sequence,'stage':self.ack['stage'],
            'ack_sha256':digest(self.ack),'released_monotonic':now,'quiet_first_monotonic':self.first,
            'quiet_last_monotonic':self.last,'quiet_sample_count':self.samples,'quiet_max_gap_seconds':self.max_gap}
        validate_release(release,self.binding,self.sequence,self.ack,now=now);self.write(release_name(self.sequence),release)
        self.last_release=release;self.sequence+=1;self.ack=None;self.window_count+=1
        if release['stage']=='training':self.training_started=True
        return release
    def evidence(self):
        return {'purpose':PURPOSE,'binding':self.binding,'completed_quiet_windows':self.window_count,
            'last_release':self.last_release,'maximum_observed_quiet_gpu_utilization_percent':self.maximum_quiet_utilization,
            'initializing_deadline_seconds':INITIALIZING_SECONDS,'compute_burst_seconds':BURST_SECONDS,
            'boundary_grace_seconds':BOUNDARY_GRACE_SECONDS,'quiet_observation_seconds':QUIET_SECONDS,
            'post_drain_settle_seconds':SETTLE_SECONDS,
            'cpu_maintenance_deadline_seconds':CPU_MAINTENANCE_SECONDS,
            'hard_compute_partition':False,'zero_impact_claimed':False,'per_process_sm_samples_required':False}
