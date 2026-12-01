"""Version 3 private audited-TRAIN parent shim; default inert.

Forked from SHA4bab4b84c5597549c3845253646aac8f4bbc28b7e65bed7855b0a1768e3d0fe5.
Only the fixed audited TRAIN profile changed. Previous wrappers stay frozen.

The application supplies a hash-bound fixed parent request. A private cancel
marker schedules SIGINT in the main Python thread so the reviewed parent's
existing finally block can close its lease and collect real cleanup evidence.
This shim cannot certify remote cleanup and never sends remote signals itself.
"""
import _thread
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import signal
import stat
import sys
from threading import Event, Thread
from types import ModuleType
from uuid import UUID

PROJECT=Path(__file__).resolve().parent.parent
PARENTS={'train':('tools/run-lab-dfine-train-audited.py',('--execute','--continue-until-complete','--audit-reader-profile-sha256','36d85ceaa89ce003096063ff3421855443e890304387f692a9f08cf91e354632')),
         'dev':('tools/run-lab-dfine-dev-v3.py',('--execute',))}
PARENT_SHA={'train':'e4adce22e8fa4f65962bddee3a5fb6e7e0d2567c364ea56884511664a670aa57',
    'dev':'50a6f55cb6ca9d4e5da3ee4b8ce13b19b86acbba2ec2339a9e5aa25ea0fa9ac4'}


def plain(path):
    path=Path(path).absolute()
    for item in (path,*path.parents):
        if item.is_symlink() or item.exists() and getattr(item.lstat(),'st_file_attributes',0)&0x400:
            raise ValueError('reviewed_lab_stage_path_alias')
    return path


def read(path,limit,expected=None):
    path=plain(path);before=path.lstat()
    if not stat.S_ISREG(before.st_mode) or before.st_nlink!=1 or before.st_size>limit:
        raise ValueError('reviewed_lab_stage_file_invalid')
    with path.open('rb') as stream:raw=stream.read(limit+1)
    after=path.lstat()
    if ((before.st_dev,before.st_ino,before.st_size,before.st_mtime_ns)!=(after.st_dev,after.st_ino,after.st_size,after.st_mtime_ns)
            or len(raw)>limit or expected is not None and hashlib.sha256(raw).hexdigest()!=expected):
        raise ValueError('reviewed_lab_stage_source_changed')
    return raw


def run(request_path,request_sha):
    folder=plain(Path.cwd())
    if (str(UUID(folder.name))!=folder.name or plain(request_path)!=folder/'request.json'
            or not sys.flags.isolated or not sys.dont_write_bytecode):raise ValueError('reviewed_lab_stage_private_request_required')
    request=json.loads(read(request_path,32768,request_sha));stage=request.get('stage')
    if stage not in PARENTS:raise ValueError('reviewed_lab_stage_not_registered')
    relative,arguments=PARENTS[stage];parent=PROJECT/relative
    if (type(PARENT_SHA[stage]) is not str or re.fullmatch('[0-9a-f]{64}',PARENT_SHA[stage]) is None
            or request.get('parent_sha256')!=PARENT_SHA[stage]
            or type(request.get('schema_version')) is not int or request['schema_version']!=1 or request.get('parent_path')!=str(parent)
            or request.get('arguments')!=list(arguments) or request.get('stage_id')!=folder.name
            or request.get('wrapper_sha256')!=hashlib.sha256(read(__file__,65536)).hexdigest()):
        raise ValueError('reviewed_lab_stage_fixed_command_required')
    raw=read(parent,2*1024**2,request.get('parent_sha256'))
    module=ModuleType('_reviewed_owned_lab_parent');module.__file__=str(parent);sys.modules[module.__name__]=module
    cancelled=Event();done=Event()
    def monitor():
        while not done.wait(.05):
            marker=folder/'cancel.json'
            if marker.exists():
                # Exclusive creation makes the name visible before the local
                # writer has flushed its complete tiny document. Never lose
                # cancellation because that bounded transient read is partial.
                try:value=json.loads(read(marker,1024))
                except (ValueError,OSError,UnicodeError):continue
                if value=={'stage_id':folder.name,'request_sha256':request_sha}:
                    cancelled.set();_thread.interrupt_main(signal.SIGINT);return
    watcher=Thread(target=monitor,name='owned-lab-parent-cancel',daemon=True)
    result={'schema_version':1,'stage_id':folder.name,'stage':stage,'request_sha256':request_sha,
            'parent_sha256':request['parent_sha256'],'remote_cleanup_verified':None}
    try:
        exec(compile(raw,str(parent),'exec'),module.__dict__)
        # Start only after trusted module import, before any parent admission.
        watcher.start()
        if (folder/'cancel.json').exists():raise InterruptedError('reviewed_lab_stage_cancelled_before_parent')
        result['parent_exit_code']=module.main(list(arguments))
    except BaseException as error:
        result.update(parent_exit_code=None,error_type=type(error).__name__)
    finally:
        done.set()
        if watcher.is_alive():watcher.join(timeout=.2)
        result.update(cancel_requested=cancelled.is_set() or (folder/'cancel.json').exists(),
                      cancellation_mechanism='private_marker_main_thread_sigint')
        with (folder/'wrapper-result.json').open('xb') as stream:
            stream.write(json.dumps(result,sort_keys=True,separators=(',',':')).encode());stream.flush();os.fsync(stream.fileno())
    return 0 if result.get('parent_exit_code')==0 else 2


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--execute',action='store_true')
    parser.add_argument('--request');parser.add_argument('--request-sha256');args=parser.parse_args(argv)
    if not args.execute:print(json.dumps({'state':'not_executed','remote_cleanup_verified':None}));return 0
    return run(args.request,args.request_sha256)


if __name__=='__main__':raise SystemExit(main())
