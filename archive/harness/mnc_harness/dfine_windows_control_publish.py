"""Bounded publication of this job's CONTROL heartbeat/report only.

The actual native file-I/O probe observed PermissionError/WinError5 while an
own shared-read FD was open. Retry that exact error at the same atomic replace
boundary, with one prepared immutable temporary file and a 0.5s total budget.
No payload/source writer, resource limit or sample timestamp is changed.
"""
from __future__ import annotations
import json
import os
from pathlib import Path
import stat
import time
from uuid import UUID,uuid4

BUDGET=.5
INTERVAL=.01


class ControlPublishError(ValueError):
    def __init__(self,code,publication):
        super().__init__('dfine_windows_migration_control_publish_'+code)
        self.publication=dict(publication)


def canonical(value):return json.dumps(value,sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False).encode()


def validate_control(path,value,*,cwd,job_id,qa_directory=None):
    cwd=Path(cwd).absolute();path=Path(path).absolute()
    if type(job_id) is not str or str(UUID(job_id))!=job_id or cwd.name!=job_id:
        raise ValueError('dfine_windows_migration_control_publish_job_binding_changed')
    if path==cwd/'parent-control-heartbeat.json':
        kind='heartbeat';header=value.get('header',{}) if type(value) is dict else {}
        valid=(header.get('job_id')==job_id and header.get('cwd')==str(cwd)
            and type(value.get('sequence')) is int and value['sequence']>=1)
    elif qa_directory is not None and path==Path(qa_directory).absolute()/(job_id+'.json'):
        kind='report';valid=type(value) is dict and value.get('job_id')==job_id and value.get('cwd')==str(cwd)
    else:raise ValueError('dfine_windows_migration_control_publish_private_path_required')
    if not valid:raise ValueError('dfine_windows_migration_control_publish_value_binding_changed')
    for item in (cwd,*cwd.parents,path.parent,*path.parent.parents):
        info=item.lstat()
        if not stat.S_ISDIR(info.st_mode) or stat.S_ISLNK(info.st_mode) or getattr(info,'st_file_attributes',0)&0x400:
            raise ValueError('dfine_windows_migration_control_publish_private_directory_required')
    if path.exists() or path.is_symlink():
        info=path.lstat()
        if not stat.S_ISREG(info.st_mode) or info.st_nlink!=1 or getattr(info,'st_file_attributes',0)&0x400:
            raise ValueError('dfine_windows_migration_control_publish_plain_control_required')
    return path,kind


def publish_control(path,value,*,cwd,job_id,qa_directory=None,check_fresh=None,clock=time.monotonic,sleep=time.sleep,replace=None):
    started=clock();deadline=started+BUDGET
    evidence={'kind':None,'budget_seconds':BUDGET,'attempts':0,'retries':0,'retry_winerrors':[],
        'elapsed_seconds':None,'atomic_publish_succeeded':False,'sample_values_regenerated':False,
        'same_prepared_temporary':True,'immutable_payload_or_source_modified':False}
    previous=started
    def fresh():
        nonlocal previous
        before=clock()
        if before<previous:raise ControlPublishError('clock_regression',evidence)
        if check_fresh is not None:check_fresh()
        now=clock()
        if now<before:raise ControlPublishError('clock_regression',evidence)
        previous=now;evidence['elapsed_seconds']=now-started
        return now
    path,kind=validate_control(path,value,cwd=cwd,job_id=job_id,qa_directory=qa_directory);evidence['kind']=kind
    if fresh()>=deadline:raise ControlPublishError('budget_exhausted',evidence)
    raw=canonical(value);temporary=path.with_name(path.name+'.'+uuid4().hex+'.tmp')
    evidence['temporary_basename']=temporary.name
    # Same bytes and same temporary file for every replace attempt. Failed
    # temporaries remain as evidence; no recursive cleanup or claim reset.
    with temporary.open('xb') as stream:stream.write(raw);stream.flush();os.fsync(stream.fileno())
    while True:
        if fresh()>=deadline:raise ControlPublishError('budget_exhausted',evidence)
        evidence['attempts']+=1
        try:
            (replace or (lambda source,target:source.replace(target)))(temporary,path)
        except PermissionError as error:
            if type(getattr(error,'winerror',None)) is not int or error.winerror!=5:raise
            evidence['retries']+=1
            if len(evidence['retry_winerrors'])<64:evidence['retry_winerrors'].append(5)
            now=fresh()
            if now>=deadline:raise ControlPublishError('budget_exhausted',evidence) from None
            sleep(min(INTERVAL,deadline-now));continue
        evidence['atomic_publish_succeeded']=True
        if fresh()>deadline:raise ControlPublishError('completed_after_budget',evidence)
        return evidence
