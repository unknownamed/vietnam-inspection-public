"""V2 short CPU metadata probe: exact own user-bus + bounded read diagnostics.

Fork of frozen1f5ef0c099303742004283ebac98f8d92e4c4170ea3a65785aedba03f593773d.
The original actual probe is retained. No runtime payload, package/model,
checkpoint, CUDA context or train qualification. Fixed read-only systemctl
show uses only the verified own user bus; no arbitrary environment is restored.
"""
import argparse
import ast
from dataclasses import asdict
import hashlib
import json
import math
import os
from pathlib import Path
import re
import sys
import time
from types import ModuleType

ROOT='/tmp/mnc-harness-1015'
ORIGINAL_SHA='ca1b7c9a2cbb077a5948c2f0f9348ca0b9f41ee3bf519e3564e3a79c71b6885a'
COOPERATIVE_SHA='0664eb24995d2c85162dc8aafd797d64a4ac8c9e6df073fa162852df1153d458'


def read_owned(path,limit,expected=None):
    import stat
    path=Path(path);info=path.lstat()
    if (not stat.S_ISREG(info.st_mode) or info.st_uid!=1015 or info.st_nlink!=1
            or stat.S_IMODE(info.st_mode)!=0o600 or not 0<info.st_size<=limit or path.is_symlink()):
        raise ValueError('runtime_probe_private_file_required')
    descriptor=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
    with os.fdopen(descriptor,'rb') as stream:
        opened=os.fstat(stream.fileno());raw=stream.read(limit+1);after=os.fstat(stream.fileno())
    key=lambda v:(v.st_dev,v.st_ino,v.st_uid,v.st_mode,v.st_nlink,v.st_size,v.st_mtime_ns,v.st_ctime_ns)
    if (key(info)!=key(opened) or key(opened)!=key(after) or key(after)!=key(path.lstat())
            or len(raw)!=info.st_size or expected is not None and hashlib.sha256(raw).hexdigest()!=expected):
        raise ValueError('runtime_probe_private_file_changed')
    return raw


def source(path,expected,name):
    if type(expected) is not str or re.fullmatch('[0-9a-f]{64}',expected) is None:
        raise ValueError('runtime_probe_source_unregistered')
    raw=read_owned(path,256*1024,expected);value=ModuleType(name);value.__file__=str(path)
    sys.modules[name]=value;exec(compile(raw,str(path),'exec'),value.__dict__);return value,raw


def old_metadata_only(guard,raw,path):
    """Exact frozen prefix, deliberately cut BEFORE site inventory/payload I/O."""
    tree=ast.parse(raw);node=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='verify_linux_runtime')
    kept=[]
    for item in node.body:
        if isinstance(item,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='site' for t in item.targets):break
        kept.append(item)
    else:raise ValueError('runtime_probe_frozen_prefix_boundary_changed')
    node.name='_old_metadata_prefix_only';node.body=kept+ast.parse('return root,uid,manifest,files,expected_directories,total').body
    subset=ast.fix_missing_locations(ast.Module(body=[node],type_ignores=[]));scope=dict(guard.__dict__)
    exec(compile(subset,str(path),'exec'),scope);return scope[node.name]


def publish(path,value):
    raw=json.dumps(value,ensure_ascii=False,sort_keys=True,separators=(',',':'),allow_nan=False).encode()
    if len(raw)>65536:raise ValueError('runtime_probe_output_limit')
    temporary=path.with_suffix('.tmp')
    with temporary.open('wb') as stream:stream.write(raw);stream.flush();os.fsync(stream.fileno())
    os.chmod(temporary,0o600);os.replace(temporary,path)


def configure_own_user_bus():
    import stat
    runtime=Path("/run/user/1015");bus=runtime/"bus"
    if os.getuid()!=1015:raise ValueError("runtime_probe_bus_uid_changed")
    for path in (Path("/run"),Path("/run/user"),runtime):
        info=path.lstat()
        if path.is_symlink() or not stat.S_ISDIR(info.st_mode):raise ValueError("runtime_probe_bus_path_alias")
        if path==runtime:
            if info.st_uid!=1015 or stat.S_IMODE(info.st_mode)!=0o700:raise ValueError("runtime_probe_bus_runtime_identity_changed")
        elif info.st_uid!=0 or stat.S_IMODE(info.st_mode)&0o022:
            raise ValueError("runtime_probe_bus_ancestor_writable")
    info=bus.lstat()
    if bus.is_symlink() or not stat.S_ISSOCK(info.st_mode) or info.st_uid!=1015 or info.st_nlink!=1:
        raise ValueError("runtime_probe_bus_socket_identity_changed")
    os.environ["XDG_RUNTIME_DIR"]="/run/user/1015"
    os.environ["DBUS_SESSION_BUS_ADDRESS"]="unix:path=/run/user/1015/bus"
    return {"own_user_bus_verified":True,"user_bus_runtime_dir":"/run/user/1015",
        "user_bus_address":"unix:path=/run/user/1015/bus","restored_environment_keys":["XDG_RUNTIME_DIR","DBUS_SESSION_BUS_ADDRESS"]}


def bounded_failure(error,monitor):
    frames=[];trace=error.__traceback__
    while trace is not None:
        name=Path(trace.tb_frame.f_code.co_filename).name
        if name not in ("lab-runtime-metadata-probe-v2.py","runtime-audit-v6.py","subprocess.py","pathlib.py"):
            name="other_reviewed_frame"
        function=trace.tb_frame.f_code.co_name
        frames.append({"module":name,"function":function if re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]{0,79}",function) else "unknown","line":trace.tb_lineno})
        frames=frames[-8:];trace=trace.tb_next
    code=str(error) if isinstance(error,ValueError) and re.fullmatch(r"(?:runtime_probe|lab_)[a-z0-9_]{1,100}",str(error)) else None
    result={"exception_type":type(error).__name__[:80],"error_code":code,"frames":frames,
        "runtime_phase":getattr(monitor,"phase",None),"operation":getattr(monitor,"operation",None),
        "raw_message_stored":False,"locals_or_environment_stored":False}
    if type(getattr(error,"returncode",None)) is int:result["fixed_control_helper_returncode"]=error.returncode
    return result


class ProbeMonitor:
    """All real members remain visible; never project worker into guardian-only."""
    def __init__(self,guard,spec,baseline,reader,*,deadline):
        self.guard,self.spec,self.baseline,self.reader=guard,spec,baseline,reader
        self.deadline=deadline;self.phase='metadata_probe_created';self.last=None
        self.max_gap=0.;self.max_control=0.;self.max_resource=0.;self.max_call=0.;self.checks=0
        self.last_control=None;self.guardian_pid=os.getppid();self.operation='created'
    def set_phase(self,value):
        if type(value) is not str or re.fullmatch('[a-z_]{1,80}',value) is None:raise ValueError('runtime_probe_phase_invalid')
        self.phase=value
    def __call__(self):
        now=time.monotonic();self.operation='between_monitor_calls'
        if now>self.deadline:raise ValueError('runtime_probe_deadline')
        if self.last is not None and now-self.last<self.spec.policy.poll_seconds:return
        if self.last is not None:
            self.max_gap=max(self.max_gap,now-self.last)
            if self.max_gap>.5:raise ValueError('runtime_probe_monitor_stale')
        self.last=now;self.checks+=1;started=time.monotonic()
        self.operation='kernel_control_read'
        try:control=self.guard.read_cgroup_evidence(self.spec)
        finally:self.max_control=max(self.max_control,time.monotonic()-started)
        if self.max_control>.5:raise ValueError('runtime_probe_control_reader_stale')
        problems=self.guard._control_reasons(control,self.spec.policy,now=time.monotonic(),expected_unit=self.spec.unit,expected_main_pid=self.guardian_pid)
        self.last_control=asdict(control)
        if (not control.member_identities or {v.pid for v in control.member_identities}!=set(control.members)
                or os.getpid() not in control.members or self.guardian_pid not in control.members):
            problems.append('runtime_probe_actual_member_inventory_changed')
        for identity in control.member_identities:
            if identity.uid!=1015 or identity.cwd!=self.spec.cwd or identity.cgroup!=control.path:
                problems.append('runtime_probe_member_not_owned')
        started=time.monotonic();self.operation='resource_read'
        try:current=self.reader()
        finally:self.max_resource=max(self.max_resource,time.monotonic()-started)
        if self.max_resource>.5:raise ValueError('runtime_probe_resource_reader_stale')
        problems.extend(self.guard.pressure_reasons(self.baseline,current,self.spec.policy,gpu_uuid=None,now=time.monotonic()))
        if not current.gpu_telemetry_complete:problems.append('runtime_probe_readonly_nvml_incomplete')
        self.max_call=max(self.max_call,time.monotonic()-now)
        if self.max_call>.5:raise ValueError('runtime_probe_monitor_call_stale')
        if problems:raise ValueError('runtime_probe_kernel_or_host_pressure')
        self.operation='metadata_cpu'
    def evidence(self):
        return {'monitor_checks':self.checks,'observed_max_monitor_gap_seconds':self.max_gap,'phase':self.phase,
            'max_control_read_seconds':self.max_control,'max_resource_read_seconds':self.max_resource,
            'max_monitor_call_seconds':self.max_call,'kernel_control_last':self.last_control,'monitor_operation':self.operation}


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--execute',action='store_true')
    args=parser.parse_args(argv)
    if not args.execute:print('{"state":"not_executed","model_imported":false}');return 0
    cwd=Path.cwd();started=time.monotonic();result={'schema_version':1,'purpose':'runtime_manifest_cooperative_monitor_probe_v2',
        'state':'preparing','job_id':cwd.name,'model_imported':False,'gpu_context_created':False,'runtime_payload_hashed':False,
        'checkpoint_read':False,'training_qualified':False,'original_job_cause_reinterpreted':False,'cleanup_verified':None}
    path=cwd/'metadata-probe-result.json';monitor=None;nvml=None;owned=False
    try:
        from uuid import UUID
        if os.getuid()!=1015 or str(cwd.parent)!=ROOT or str(UUID(cwd.name))!=cwd.name:
            raise ValueError('runtime_probe_owned_cwd_required')
        owned=True
        guard,new_raw=source(cwd/'runtime-audit-v6.py',COOPERATIVE_SHA,'_runtime_probe_cooperative_guard')
        old,old_raw=source(cwd/'runtime-audit-v5.py',ORIGINAL_SHA,'_runtime_probe_original_guard')
        spec=guard._load_spec(cwd/'spec.json')
        if (spec.cwd!=str(cwd) or spec.policy.mode!='cpu' or spec.gpu_uuid is not None or spec.policy.max_runtime_seconds!=45
                or spec.command.runtime_registration is not None or spec.command.entrypoint!=str(cwd/'lab-runtime-metadata-probe-v2.py')):
            raise ValueError('runtime_probe_fixed_cpu_spec_required')
        registration=guard.LinuxRuntimeRegistration(**json.loads(read_owned(cwd/'runtime-registration.json',65536)))
        original_registration=old.LinuxRuntimeRegistration(**asdict(registration))
        result.update(original_guard_sha256=ORIGINAL_SHA,cooperative_guard_sha256=COOPERATIVE_SHA,
            source_sha256=hashlib.sha256(read_owned(Path(__file__),65536)).hexdigest(),registration=asdict(registration))
        publish(path,result)
        old_prefix=old_metadata_only(old,old_raw,cwd/'runtime-audit-v5.py')
        stamp=time.monotonic();before=old_prefix(original_registration,own_uid=1015,python_sha256=registration.python_sha256)
        result.update(old_prefix_seconds=time.monotonic()-stamp,state='old_metadata_prefix_read')
        publish(path,result)
        result.update(configure_own_user_bus());publish(path,result)
        nvml=guard.NvmlReader();reader=lambda:guard.read_resources(nvml);baseline=reader()
        monitor=ProbeMonitor(guard,spec,baseline,reader,deadline=started+25)
        monitor();stamp=time.monotonic()
        after=guard._runtime_manifest_metadata(registration,own_uid=1015,python_sha256=registration.python_sha256,monitor=monitor)
        monitor();result.update(new_prefix_seconds=time.monotonic()-stamp,**monitor.evidence())
        if before!=after:raise ValueError('runtime_probe_metadata_semantics_changed')
        result.update(state='metadata_probe_verified',metadata_semantics_equal=True,
            file_count=len(after[3]),declared_site_bytes=after[-1],full_runtime_tree_verified=False)
        return 0
    except BaseException as error:
        result.update(state='metadata_probe_failed',error_type=type(error).__name__,
            error_code=str(error) if isinstance(error,ValueError) and re.fullmatch(r'(?:runtime_probe|lab_)[a-z_0-9]{1,100}',str(error)) else None)
        result['diagnostic_failure']=bounded_failure(error,monitor)
        if monitor is not None:result.update(monitor.evidence())
        return 1
    finally:
        if nvml is not None:
            try:nvml.close();result['nvml_closed']=True
            except Exception as error:result.update(nvml_closed=False,nvml_close_error_type=type(error).__name__,state='metadata_probe_failed')
        result['elapsed_wall_seconds']=time.monotonic()-started
        if owned:publish(path,result)


if __name__=='__main__':raise SystemExit(main())
