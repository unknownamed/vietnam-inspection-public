"""Small current TRAIN tip/owner record; not a qualification authority or lock.

Writers must already hold the ORIGINAL f0 controller lock and common local
execution mutex through final native/GPU cleanup. Initialization/backend choice
is a separate Root action. A migration never advances TRAIN progress here.
"""
from __future__ import annotations
import hashlib
import json
import os
from pathlib import Path
import re
import stat
from uuid import UUID, uuid4

RUN='00000000-0000-4000-8000-9b15371571e9'
IDENTITY='f0e02508a21e96002cfcdbfdfa006e6256069e3646776bc3bddedab643cf0fba'
RELATIVE='runtime/dfine-backend-owner-v1.json'
PURPOSE='same_run_current_qualified_training_tip_and_active_backend_v1'
BACKENDS={'windows_cuda','lab_cuda'}
SCOPE='qualified_training_checkpoint_not_performance'


def canonical(v):return json.dumps(v,sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False).encode()
def digest(raw):return hashlib.sha256(raw).hexdigest()
def require(ok,code):
    if ok is not True:raise ValueError('dfine_backend_owner_'+code)
def sha(v):return type(v) is str and re.fullmatch('[0-9a-f]{64}',v) is not None
def _pin(v):
    require(type(v) is dict and set(v)=={'path','sha256'} and type(v.get('path')) is str
        and sha(v.get('sha256')) and 0<len(v['path'])<=1024,'source_report_required')
    p=Path(v['path']);require('..' not in p.parts and p.suffix=='.json','source_report_path_changed')


def validate(v):
    require(type(v) is dict and set(v)=={'schema_version','purpose','training_run_id','identity_sha256','revision',
        'previous_sha256','selected_backend','active','latest'} and type(v['schema_version']) is int and v['schema_version']==1
        and v['purpose']==PURPOSE and v['training_run_id']==RUN and v['identity_sha256']==IDENTITY
        and type(v['revision']) is int and v['revision']>=0 and (v['previous_sha256'] is None if v['revision']==0 else sha(v['previous_sha256']))
        and (v['selected_backend'] is None or v['selected_backend'] in BACKENDS),'schema_changed')
    tip=v['latest'];require(type(tip) is dict and set(tip)=={'source_report','payload_sha256','updates','committed_exposures','cursor','scope'}
        and tip['scope']==SCOPE and sha(tip['payload_sha256']) and type(tip['updates']) is int and 650<=tip['updates']<=2520
        and type(tip['committed_exposures']) is int and 10300<=tip['committed_exposures']<=39920,'qualified_training_tip_required')
    _pin(tip['source_report']);cursor=tip['cursor']
    require(type(cursor) is dict and set(cursor)=={'epoch','index'} and all(type(cursor[k]) is int for k in cursor)
        and 0<=cursor['epoch']<=40 and 0<=cursor['index']<998,'cursor_changed')
    require(tip['committed_exposures']==998*cursor['epoch']+cursor['index']
        and tip['updates']==63*cursor['epoch']+cursor['index']//16 and cursor['index']%16==0,'progress_inconsistent')
    active=v['active']
    if active is not None:
        require(type(active) is dict and set(active)=={'backend','attempt_id','parent_source_sha256','registration_sha256'}
            and active['backend'] in BACKENDS and active['backend']==v['selected_backend']
            and type(active['attempt_id']) is str and str(UUID(active['attempt_id']))==active['attempt_id']
            and sha(active['parent_source_sha256']) and sha(active['registration_sha256']),'active_owner_changed')
    return v


def read(root,*,expected_sid,sid_reader):
    path=Path(root).resolve()/RELATIVE
    require(type(expected_sid) is str and expected_sid.startswith('S-1-'),'actual_sid_required')
    for node in (path,*path.parents):
        info=node.lstat();require(not stat.S_ISLNK(info.st_mode) and not getattr(info,'st_file_attributes',0)&0x400,'alias_path')
    key=lambda s:(s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_nlink)
    before=path.stat();require(stat.S_ISREG(before.st_mode) and before.st_nlink==1 and 0<before.st_size<=16384,'plain_bounded_file_required')
    require(sid_reader(path)==expected_sid,'file_sid_changed')
    with path.open('rb') as stream:
        opened=os.fstat(stream.fileno());raw=stream.read(16385);after=os.fstat(stream.fileno())
    require(len(raw)==before.st_size and all(key(s)==key(before) for s in (opened,after,path.stat()))
        and sid_reader(path)==expected_sid,'stable_fd_or_sid_changed')
    value=validate(json.loads(raw));require(canonical(value)==raw,'canonical_record_required')
    return value,digest(raw)


def require_latest(root,*,expected_source_report_sha256,expected_payload_sha256,progress,requested_backend,expected_sid,sid_reader):
    value,pin=read(root,expected_sid=expected_sid,sid_reader=sid_reader)
    require(requested_backend in BACKENDS and value['active'] is None
        and value['selected_backend'] in (None,requested_backend),'other_backend_or_unknown_owner_holds')
    tip=value['latest'];require(tip['source_report']['sha256']==expected_source_report_sha256
        and tip['payload_sha256']==expected_payload_sha256 and {k:tip[k] for k in progress}==progress
        and set(progress)=={'updates','committed_exposures','cursor'},'stale_training_tip')
    return value,pin


def compare_exchange(root,expected_sha256,value,*,expected_sid,sid_reader,locks_held,cleanup_verified=False):
    """CAS supplements the two existing locks; it does not create a new lock."""
    require(locks_held is True,'original_two_locks_required');validate(value)
    old,pin=read(root,expected_sid=expected_sid,sid_reader=sid_reader)
    require(pin==expected_sha256 and value['revision']==old['revision']+1 and value['previous_sha256']==pin,'compare_exchange_failed')
    require(value['latest']['updates']>=old['latest']['updates'] and value['latest']['committed_exposures']>=old['latest']['committed_exposures'],
        'training_rollback_forbidden')
    if value['latest']['updates']==old['latest']['updates']:
        require(value['latest']==old['latest'],'migration_or_same_update_cannot_relabel_tip')
    if old['active'] is not None and value['active'] is None:
        require(cleanup_verified is True,'unknown_owner_cannot_be_cleared')
    if old['active'] is not None and value['active'] is not None:
        require(value['active']==old['active'],'active_owner_cannot_be_replaced')
        require(value['latest']==old['latest'],'active_owner_cannot_advance_tip')
    if value['latest']['updates']>old['latest']['updates']:
        require(value['active'] is None and cleanup_verified is True,'tip_advance_requires_cleanup')
    path=Path(root).resolve()/RELATIVE;temporary=path.with_name(path.name+'.'+uuid4().hex+'.tmp');raw=canonical(value)
    try:
        with temporary.open('xb') as stream:stream.write(raw);stream.flush();os.fsync(stream.fileno())
        require(sid_reader(temporary)==expected_sid,'new_file_sid_changed')
        require(read(root,expected_sid=expected_sid,sid_reader=sid_reader)[1]==pin,'compare_exchange_failed')
        os.replace(temporary,path)
    finally:
        if temporary.exists():temporary.unlink()
    return read(root,expected_sid=expected_sid,sid_reader=sid_reader)
