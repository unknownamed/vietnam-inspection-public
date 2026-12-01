"""Read-only bounded terminal-process facts. Never retirement authority.

No poll/wait/signal/control writes, CUDA, model or network calls. A future
explicitly reviewed profile may call this at an existing failure boundary;
none of the frozen guardians is patched or activated by this module.
"""
from __future__ import annotations
import os
from pathlib import Path, PurePosixPath
import re
import time


def require(ok):
    if ok is not True:raise ValueError('lab_terminal_diagnostic_input_invalid')


def bounded_read(path,limit):
    fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
    with os.fdopen(fd,'rb') as stream:
        value=stream.read(limit+1)
    require(len(value)<=limit);return value


def error_fact(error):
    return {'exception_type':type(error).__name__[:64],
        'errno':error.errno if type(getattr(error,'errno',None)) is int else None,
        'winerror':error.winerror if type(getattr(error,'winerror',None)) is int else None}


def parse_stat(raw,pid,uid):
    require(type(raw) is bytes and 0<len(raw)<=8192 and raw.startswith((str(pid)+' (').encode()))
    fields=raw.decode('utf-8').rsplit(')',1)[1].split()
    require(len(fields)>=20 and re.fullmatch('[RSDZTtXxIKWP]',fields[0]) is not None)
    ppid,pgid,start=int(fields[1]),int(fields[2]),int(fields[19])
    require(ppid>=0 and pgid>0 and start>0)
    return {'key':[pid,uid,start],'proc_state':fields[0],'parent_pid':ppid,'process_group':pgid}


def terminal_snapshot(pid,*,own_uid,cgroup,expected_key=None,recorded_main=None,
        proc_root=Path('/proc'),cgroup_root=Path('/sys/fs/cgroup'),read_bytes=bounded_read,
        lstat=lambda path:path.lstat(),readlink=os.readlink,clock=time.monotonic):
    """Independent observations, retaining missing/failed facts as None.

    recorded_main is data from the trusted existing Popen registry, containing
    pid/uid/start_ticks/pgid/parent_pid/returncode. This function never invokes
    the handle, so diagnostic reads cannot reap away the observed exit seam.
    """
    require(type(pid) is int and pid>0 and type(own_uid) is int and own_uid>0
        and type(cgroup) is str and str(PurePosixPath(cgroup))==cgroup and cgroup.startswith('/')
        and '..' not in PurePosixPath(cgroup).parts and '\\' not in cgroup and '\x00' not in cgroup)
    if expected_key is not None:
        require(type(expected_key) in (tuple,list) and len(expected_key)==3
            and all(type(v) is int and v>0 for v in expected_key) and expected_key[0]==pid)
    if recorded_main is not None:
        require(type(recorded_main) is dict and set(recorded_main)=={'pid','uid','start_ticks','pgid','parent_pid','returncode'}
            and all(type(recorded_main[k]) is int and recorded_main[k]>0 for k in ('pid','uid','start_ticks','pgid','parent_pid'))
            and (recorded_main['returncode'] is None or type(recorded_main['returncode']) is int))
    started=clock();errors={};root=Path(proc_root)/str(pid)
    value={'schema_version':1,'purpose':'bounded_terminal_candidate_diagnostic_v1','pid':pid,
        'expected_key':list(expected_key) if expected_key is not None else None,
        'proc_present_before':None,'proc_present_after':None,'observed_key':None,'same_expected_key':None,
        'proc_state':None,'parent_pid':None,'process_group':None,'same_stat_key_after':None,
        'own_uid_observed':None,'cwd_readable':None,'same_owned_cgroup':None,'fresh_cgroup_contains_pid':None,
        'recorded_main_pid':recorded_main['pid'] if recorded_main is not None else None,
        'recorded_main_returncode':recorded_main['returncode'] if recorded_main is not None else None,
        'same_recorded_main_key':None,'read_errors':errors,'signals_sent':False,'wait_or_poll_called':False,
        'accepted_as_retired':False,'qualification_authority':False}
    def attempt(name,operation):
        try:return operation()
        except (OSError,ValueError,UnicodeError,IndexError) as error:errors[name]=error_fact(error);return None
    def present(name):
        try:lstat(root);return True
        except (FileNotFoundError,ProcessLookupError):return False
        except OSError as error:errors[name]=error_fact(error);return None
    value['proc_present_before']=present('proc_directory_before')
    if value['proc_present_before'] is True:
        info=attempt('proc_owner',lambda:lstat(root))
        if info is not None:
            value['own_uid_observed']=info.st_uid==own_uid
            facts=attempt('proc_stat',lambda:parse_stat(read_bytes(root/'stat',8192),pid,info.st_uid))
            if facts is not None:
                key=facts.pop('key');value.update(facts);value['observed_key']=key
                if expected_key is not None:value['same_expected_key']=key==list(expected_key)
                if recorded_main is not None:value['same_recorded_main_key']=key==[recorded_main[k] for k in ('pid','uid','start_ticks')]
            # Never inspect another UID's cwd or cgroup detail.
            if value['own_uid_observed'] is True:
                cwd=attempt('owned_proc_cwd',lambda:readlink(root/'cwd'));value['cwd_readable']=cwd is not None
                raw=attempt('owned_proc_cgroup',lambda:read_bytes(root/'cgroup',8192))
                if raw is not None:
                    lines=attempt('owned_proc_cgroup_parse',lambda:raw.decode().splitlines())
                    if lines is not None:
                        group=next((line.split(':',2)[2] for line in lines if line.startswith('0::')),None)
                        value['same_owned_cgroup']=group==cgroup if group is not None else None
                if facts is not None:
                    after=attempt('proc_stat_after',lambda:parse_stat(read_bytes(root/'stat',8192),pid,lstat(root).st_uid))
                    if after is not None:value['same_stat_key_after']=after['key']==value['observed_key']
    members=attempt('fresh_cgroup_membership',lambda:read_bytes(Path(cgroup_root)/cgroup.lstrip('/')/'cgroup.procs',65536))
    if members is not None:
        parsed=attempt('fresh_cgroup_membership_parse',lambda:tuple(int(v) for v in members.split()))
        if parsed is not None:value['fresh_cgroup_contains_pid']=pid in parsed
    value['proc_present_after']=present('proc_directory_after');value['observed_monotonic']=clock()
    value['elapsed_seconds']=value['observed_monotonic']-started
    return value
