"""One recorded normal-deadline CPU recovery under the same TRAIN OS lock.

Default inert. Does not reclassify the original report or mutate its ledger.
The fixed parent owns all remote process/resource/cleanup enforcement.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import stat
import sys
from types import ModuleType
from uuid import uuid4

ROOT=Path(__file__).resolve().parent.parent
TRAIN=ROOT/'tools/run-lab-dfine-train-v5.py'
TRAIN_SHA='1462272b3f213ef49d8da08b855b55b7f66cdc05d66167c274e95395a99f75c5'
PARENT=ROOT/'tools/run-lab-dfine-deadline-generation.py'
PARENT_SHA='9a851a5eff896acbfd573966921c20b55ee25998a5f2e74cb5492805a00ac16f'
REGISTRATION_SHA='f0fbb75aab95c45806e10bb1717aae18c9d2d2bbbb58f8045e75a5a124a917fd'
ORIGINAL_JOB='00000000-0000-4000-8000-e808b732001c'
ORIGINAL_SHA='17bd6fb60af7ca1054d99431022da1cd54c27bbf78885bc6f1400b77b9049c59'
TRAINING_IDENTITY='f0e02508a21e96002cfcdbfdfa006e6256069e3646776bc3bddedab643cf0fba'
TRAINING_RUN='00000000-0000-4000-8000-9b15371571e9'
CONTRACT_SHA='cf14876598087c7be8781c796b9ae13d9af2ebe6e0a7b4d7b487d3c074f4fa13'
HELPER_SHA='77eff198e3d7056aee1ff75db07586540beee272576998511506b0cb42044db2'
HISTORY=(('00000000-0000-4000-8000-5b95028fe82a','577cd779e12555557a7d8a598a5a3fd2ab4b1bb7d7aed7423dfe57608224cdf3'),
    ('00000000-0000-4000-8000-76862a15ac4e','b952ffe3de847731024256165743bb3c074ef6738b20d0021b3c02c4bbb4416c'),
    (ORIGINAL_JOB,ORIGINAL_SHA))


def canonical(value):return json.dumps(value,ensure_ascii=False,sort_keys=True,separators=(',',':'),allow_nan=False).encode()


def plain(path):
    path=Path(path)
    for item in (path,*path.parents):
        if item.is_symlink() or item.exists() and getattr(item.lstat(),'st_file_attributes',0)&0x400:
            raise ValueError('reviewed_deadline_local_alias')
    return path


def read_local(path,limit):
    path=plain(path);before=path.lstat()
    if not stat.S_ISREG(before.st_mode) or before.st_nlink!=1 or not 0<before.st_size<=limit:
        raise ValueError('reviewed_deadline_local_file_invalid')
    raw=path.read_bytes();after=path.lstat()
    key=lambda value:(value.st_dev,value.st_ino,value.st_size,value.st_mtime_ns,value.st_ctime_ns)
    if key(before)!=key(after) or len(raw)!=before.st_size:raise ValueError('reviewed_deadline_local_file_changed')
    return raw


def atomic_json(path,value,*,expected_raw=None):
    """Exclusive first publication; replace only our last exact marker bytes."""
    path=plain(path);raw=canonical(value)
    if len(raw)>16384:raise ValueError('reviewed_deadline_marker_limit')
    if expected_raw is not None and read_local(path,16384)!=expected_raw:
        raise ValueError('reviewed_deadline_marker_changed')
    temporary=path.with_name(path.name+'.'+uuid4().hex+'.tmp');created=False;identity=None
    try:
        with temporary.open('xb') as stream:
            created=True;info=os.fstat(stream.fileno())
            identity=(info.st_dev,info.st_ino)
            stream.write(raw);stream.flush();os.fsync(stream.fileno())
        if expected_raw is None:
            os.link(temporary,path)  # Atomic no-overwrite reservation on NTFS/POSIX.
        else:
            if read_local(path,16384)!=expected_raw:raise ValueError('reviewed_deadline_marker_changed')
            os.replace(temporary,path)
        return raw
    finally:
        if created and temporary.exists():
            info=temporary.lstat()
            if (info.st_dev,info.st_ino)!=identity or not stat.S_ISREG(info.st_mode):
                raise ValueError('reviewed_deadline_temporary_identity_changed')
            temporary.unlink()  # Only this invocation's exact exclusive file.


def admission(ledger,train,context,identity):
    """Read-only exact ended history under the original controller OS lock."""
    value=ledger.value;rows=value.get('attempts');path=Path(ledger.path)
    if (identity!=TRAINING_IDENTITY or value.get('identity_sha256')!=identity or value.get('training_run_id')!=TRAINING_RUN
            or type(value.get('schema_version')) is not int or value['schema_version']!=1
            or value.get('state')!='blocked' or value.get('active_job_id') is not None
            or value.get('active_protected_job_id') is not None or type(rows) is not list or len(rows)!=3
            or json.loads(read_local(path,4*1024**2))!=value):
        raise ValueError('reviewed_deadline_exact_blocked_owner_required')
    ledger.attach_recovery(context['recovery'])
    if getattr(ledger,'pending_recovery',None) is not None:
        raise ValueError('reviewed_deadline_existing_recovery_history_required')
    keys=('job_id','chunk_index','state','started_at','ended_at','elapsed_wall_seconds','stop_reason','cleanup_verified')
    for index,(row,(job,pin)) in enumerate(zip(rows,HISTORY)):
        raw=read_local(train.QA/(job+'.json'),4*1024**2);report=json.loads(raw)
        if (hashlib.sha256(raw).hexdigest()!=pin or row.get('job_id')!=job or row.get('report_sha256')!=pin
                or report.get('training_run_id')!=TRAINING_RUN or type(report.get('chunk_index')) is not int or report['chunk_index']!=index
                or row.get('ended_at') is None or canonical({key:row.get(key) for key in keys})!=canonical({key:report.get(key) for key in keys})):
            raise ValueError('reviewed_deadline_original_history_or_cost_changed')


def load(path,pin,name):
    raw=read_local(path,256*1024)
    if hashlib.sha256(raw).hexdigest()!=pin:raise ValueError('reviewed_deadline_parent_changed')
    value=ModuleType(name);value.__file__=str(path);sys.modules[name]=value
    exec(compile(raw,str(path),'exec'),value.__dict__)
    return value


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--execute',action='store_true')
    if not parser.parse_args(argv).execute:
        print(json.dumps({'state':'not_executed','ssh_connected':False,'model_loaded':False}));return 0
    parent=load(PARENT,PARENT_SHA,'_reviewed_deadline_cpu_parent')
    if parent.CONTRACT_SHA!=CONTRACT_SHA or parent.HELPER_SHA!=HELPER_SHA:
        raise ValueError('reviewed_deadline_cpu_profile_changed')
    contract,*_=parent.tools()
    train=load(TRAIN,TRAIN_SHA,'_reviewed_deadline_training_owner')
    train.load_fit_parent();context=train.parent_evidence()
    identity=train.training_identity(context['fit_evidence'])
    original=read_local(parent.TRAIN_QA/(ORIGINAL_JOB+'.json'),4*1024**2)
    if hashlib.sha256(original).hexdigest()!=ORIGINAL_SHA:raise ValueError('reviewed_deadline_original_changed')
    reg_path=parent.QA/'registrations'/(REGISTRATION_SHA+'.json');reg_raw=read_local(reg_path,16384)
    if hashlib.sha256(reg_raw).hexdigest()!=REGISTRATION_SHA:raise ValueError('reviewed_deadline_registration_changed')
    registration=contract.source_registration(contract.parse(reg_raw))
    if identity!=TRAINING_IDENTITY or train.QA!=parent.TRAIN_QA:
        raise ValueError('reviewed_deadline_training_identity_changed')
    run_path=train.QA/'runs'/identity/'run.json';read_local(run_path,4*1024**2)
    read_local(run_path.parent/'controller.lock',64)  # Require the existing lock, never create a new run.
    # Hold the same OS lock used by TRAIN and DEV until the CPU owner has
    # finished final cleanup. The old ledger bytes are strictly read only.
    with train.RunLedger(identity) as ledger:
        before=read_local(ledger.path,4*1024**2)
        try:
            admission(ledger,train,context,identity)
            folder=plain(parent.QA/'root-launch');folder.mkdir(parents=True,exist_ok=True)
            marker=folder/(REGISTRATION_SHA+'.json');job=str(uuid4())
            record={'schema_version':1,'state':'reserved','job_id':job,'original_job_id':ORIGINAL_JOB,
                'original_report_sha256':ORIGINAL_SHA,'registration_sha256':REGISTRATION_SHA,
                'parent_sha256':PARENT_SHA,'contract_sha256':CONTRACT_SHA,'helper_sha256':HELPER_SHA,
                'owner_training_identity':identity,'original_ledger_sha256':hashlib.sha256(before).hexdigest(),
                'launcher_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}
            marker_raw=atomic_json(marker,record)
            print(json.dumps({'state':'reserved_deadline_cpu_recovery','job_id':job,'marker':str(marker)}),flush=True)
            try:
                fresh=parent.poll_resources(original,registration=registration)
                record.update(state='fresh_clearance_recorded',fresh_clearance=fresh)
                marker_raw=atomic_json(marker,record,expected_raw=marker_raw)
                clearance_path=parent.QA/'resources'/(fresh['sha256']+'.json')
                if Path(fresh['path'])!=clearance_path:raise ValueError('reviewed_deadline_clearance_path_changed')
                clearance=read_local(clearance_path,1024**2)
                if hashlib.sha256(clearance).hexdigest()!=fresh['sha256']:raise ValueError('reviewed_deadline_clearance_bytes_changed')
                result=parent.run_protected(original,clearance,registration=registration,job_id=job)
                record['result']=result
                if read_local(ledger.path,4*1024**2)!=before:raise ValueError('reviewed_deadline_original_ledger_changed')
                record.update(state=result['state'],result=result)
                print(json.dumps(result),flush=True)
                return 0 if result['state']=='deadline_generation_cpu_and_cleanup_verified' else 2
            except BaseException as error:
                record.update(state='interrupted_or_failed',error_type=type(error).__name__)
                raise
            finally:
                atomic_json(marker,record,expected_raw=marker_raw)
        finally:
            if read_local(ledger.path,4*1024**2)!=before:raise ValueError('reviewed_deadline_original_ledger_changed')


if __name__=='__main__':raise SystemExit(main())
