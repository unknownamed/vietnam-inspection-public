"""Opt-in fixed CPU weights-only legacy checkpoint inspection; never authorizes resume."""
import argparse
import base64
import hashlib
import json
import math
import os
from pathlib import Path
import re
import signal
import stat
import subprocess
import sys
import time
import traceback
import threading
import io
import zipfile
from types import ModuleType
from uuid import UUID

BASE=Path('/tmp/mnc-harness-1015')
PLAN_SHA='5aebed5ff94e5a22b3a23215b75d796522a2c4bd2b85f72fce508590581da6f6'
CONTRACT_SHA='67fae3febe84b48bf09f18cfc11c4c7fc2cf7a5d489fff81e77b7dd85d94fd47'  # Filled after independent contract review; no cyclic controller pin.
PRIMITIVES_SHA='26febd704ffd52fa1f332d3a52a4b0efea9172387886f762c0f114eb0362a22a'
PYTHON_SHA='a2f33a6e006989270f4340528eb61f8f97366e00a5d1b602ac8672ea44fc56ae'
_DIAGNOSTICS=None
PHASES=('owned_cpu_admission','cpu_controls_verified','source_and_python_verified','original_inputs_verified',
    'retirement_proof_verified','inspection_inputs_verified','prior_quiescence_before','checkpoint_metadata_verified','original_sources_before',
    'runtime_before','checkpoint_digest_before','checkpoint_zip_verified','torch_cpu_import','reference_schema_load','checkpoint_cpu_load',
    'checkpoint_content_verified','checkpoint_digest_after','runtime_after','original_sources_after','checkpoint_pair_recheck',
    'attestation_publication','completed')


def key(v):return (v.st_dev,v.st_ino,v.st_uid,v.st_mode,v.st_nlink,v.st_size,v.st_mtime_ns,v.st_ctime_ns)


class BoundedDiagnostics:
    """Only two fixed owned metadata files; no raw error text or source paths."""
    def __init__(self,folder,source):
        before=folder.lstat()
        if (folder.parent!=BASE or str(UUID(folder.name))!=folder.name or not stat.S_ISDIR(before.st_mode)
                or before.st_uid!=1015 or stat.S_IMODE(before.st_mode)!=0o700 or re.fullmatch('[0-9a-f]{64}',source or '') is None):
            raise ValueError('training_recovery_v2_diagnostic_scope_invalid')
        self.folder,self.source,self.started=folder,source,time.monotonic();self.owned={};self.current=None;self.sequence=0

    def write(self,name,value,*,replace=False):
        if name not in ('inspection-helper-phase.json','inspection-helper-failure.json','inspection-mismatch.json'):raise ValueError('training_recovery_v2_diagnostic_name_invalid')
        raw=json.dumps(value,sort_keys=True,separators=(',',':'),allow_nan=False).encode()
        if len(raw)>4096:raise ValueError('training_recovery_v2_diagnostic_limit')
        path=self.folder/name;temporary=self.folder/(name+'.new')
        if path.exists() or path.is_symlink():
            if not replace or name not in self.owned or key(path.lstat())!=self.owned[name]:
                raise ValueError('training_recovery_v2_unknown_diagnostic_preserved')
        fd=os.open(temporary,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
        with os.fdopen(fd,'wb') as stream:
            stream.write(raw);stream.flush();os.fsync(stream.fileno());written=os.fstat(stream.fileno())
        if (not stat.S_ISREG(written.st_mode) or written.st_uid!=1015 or written.st_nlink!=1
                or stat.S_IMODE(written.st_mode)!=0o600 or key(temporary.lstat())!=key(written)):
            raise ValueError('training_recovery_v2_diagnostic_identity_changed')
        if name in self.owned and key(path.lstat())!=self.owned[name]:raise ValueError('training_recovery_v2_diagnostic_replaced')
        os.replace(temporary,path);self.owned[name]=key(path.lstat())

    def phase(self,name):
        if name not in PHASES or self.sequence>=len(PHASES):raise ValueError('training_recovery_v2_diagnostic_phase_invalid')
        self.current=name;self.sequence+=1
        self.write('inspection-helper-phase.json',{'schema_version':1,'job_id':self.folder.name,'source_sha256':self.source,
            'phase':name,'sequence':self.sequence,'elapsed_wall_seconds':time.monotonic()-self.started},replace=True)

    def failure(self,error):
        frames=[frame for frame in traceback.extract_tb(error.__traceback__) if Path(frame.filename).name==Path(__file__).name]
        frame=frames[-1] if frames else None;code=str(error)
        code=code if re.fullmatch('(training_recovery|checkpoint_inspection)_[a-z0-9_]{1,100}',code) else None
        value={'schema_version':1,'job_id':self.folder.name,'source_sha256':self.source,'phase':self.current,
            'exception_type':type(error).__name__[:64],'error_code':code,'errno':getattr(error,'errno',None),
            'source_function':None if frame is None else frame.name[:80],'source_line':None if frame is None else frame.lineno,
            'elapsed_wall_seconds':time.monotonic()-self.started,'model_imported':False,'gpu_context_created':False}
        context=getattr(error,'inspection_context',None)
        if context is not None:value['model_state_mismatch']=context
        if type(value['errno']) is not int or not 0<=value['errno']<=4096:value['errno']=None
        self.write('inspection-helper-failure.json',value)


def phase(name):
    if _DIAGNOSTICS is not None:_DIAGNOSTICS.phase(name)


def load_private(path,expected,name):
    before=path.lstat()
    if not stat.S_ISREG(before.st_mode) or before.st_uid!=1015 or before.st_nlink!=1 or stat.S_IMODE(before.st_mode)!=0o600 or before.st_size>256*1024:
        raise ValueError('training_recovery_dependency_owner_invalid')
    with os.fdopen(os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK),'rb') as stream:
        first=os.fstat(stream.fileno());raw=stream.read(256*1024+1);last=os.fstat(stream.fileno())
    if any(key(v)!=key(before) for v in (first,last,path.lstat())) or hashlib.sha256(raw).hexdigest()!=expected:
        raise ValueError('training_recovery_dependency_changed')
    module=ModuleType(name);module.__file__=str(path);sys.modules[name]=module;exec(compile(raw,str(path),'exec'),module.__dict__)
    return module


def system_python_hash(helper):
    path=Path(sys.executable).resolve()
    if path!=Path('/usr/bin/python3.10'):raise ValueError('training_recovery_fixed_system_python_required')
    before=helper.checked(path,private=False)
    if before.st_uid!=0 or before.st_mode&0o022 or not 0<before.st_size<=8*1024**2:
        raise ValueError('training_recovery_root_python_owner_invalid')
    with os.fdopen(os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK),'rb') as stream:
        first=os.fstat(stream.fileno());raw=stream.read(8*1024**2+1);last=os.fstat(stream.fileno())
    if len(raw)>8*1024**2 or any(key(v)!=key(before) for v in (first,last,helper.checked(path,private=False))):
        raise ValueError('training_recovery_root_python_changed')
    return hashlib.sha256(raw).hexdigest()


def ancestors(path,helper):
    if not path.is_relative_to(BASE):raise ValueError('training_recovery_private_path_escape')
    for parent in path.parents:
        if parent==BASE or parent.is_relative_to(BASE):helper.checked(parent,directory=True)


class Monitor:
    """Independent pressure sampler remains live during CPU import/deserialization."""
    def __init__(self):
        self.start=time.monotonic();self.last=None;self.gap=0.;self.checks=0;self.error=None;self.done=threading.Event()
        self.thread=threading.Thread(target=self.run,name='owned-inspection-pressure',daemon=True)
    def start_watch(self):self.thread.start();self.sample()
    def run(self):
        try:
            while not self.done.is_set():
                now=time.monotonic()
                if self.last is not None:self.gap=max(self.gap,now-self.last)
                self.last=now;self.checks+=1
                if self.gap>2 or now-self.start>850:raise ValueError('training_recovery_pressure_monitor_stale_or_deadline')
                mem=next(int(line.split()[1])*1024 for line in Path('/proc/meminfo').read_text().splitlines() if line.startswith('MemAvailable:'))
                full=next(line for line in Path('/proc/pressure/memory').read_text().splitlines() if line.startswith('full '))
                psi=float(dict(item.split('=',1) for item in full.split()[1:])['avg10'])
                if mem<32*1024**3 or not math.isfinite(psi) or not 0<=psi<=.5:raise ValueError('training_recovery_host_pressure_stop_ours_first')
                self.done.wait(.1)
        except BaseException as error:self.error=error;self.done.set()
    def sample(self):
        if self.error is not None:raise self.error
        if self.last is not None and time.monotonic()-self.last>2:raise ValueError('training_recovery_pressure_monitor_stale_or_deadline')
    def close(self):self.done.set();self.thread.join(timeout=1)


class BoundedReader(io.RawIOBase):
    """Seekable owned-FD reader; every actual read shares a 64MiB/s ceiling."""
    def __init__(self,stream,monitor,*,rate=64*1024**2,clock=time.monotonic,sleep=time.sleep):
        self.stream=stream;self.monitor=monitor;self.rate=rate;self.clock=clock;self.sleep=sleep;self.started=clock();self.total=0
        if hasattr(os,'posix_fadvise'):os.posix_fadvise(stream.fileno(),0,0,os.POSIX_FADV_SEQUENTIAL)
    def readable(self):return True
    def seekable(self):return True
    def tell(self):return self.stream.tell()
    def seek(self,offset,whence=0):return self.stream.seek(offset,whence)
    def read(self,size=-1):
        if size<0:
            current=self.stream.tell();end=self.stream.seek(0,2);self.stream.seek(current);size=end-current
            if not 0<=size<=16*1024**2:raise ValueError('checkpoint_inspection_unspecified_read_limit')
        blocks=[];left=size
        while left:
            n=min(left,1024**2);self.monitor.sample();delay=(self.total+n)/self.rate-(self.clock()-self.started)
            if delay>0:self.sleep(delay)
            self.monitor.sample();offset=self.stream.tell();data=self.stream.read(n)
            self.total+=len(data)
            if hasattr(os,'posix_fadvise') and data:os.posix_fadvise(self.stream.fileno(),offset,len(data),os.POSIX_FADV_DONTNEED)
            blocks.append(data);left-=len(data)
            if len(data)<n:break
        return b''.join(blocks)
    def readinto(self,buffer):
        data=self.read(len(buffer));buffer[:len(data)]=data;return len(data)


def prepare_weights_only_cpu_torch(torch,site):
    if (not Path(torch.__file__).resolve().is_relative_to(site) or torch.__version__!='2.9.1+cu128'
            or torch.version.cuda!='12.8' or torch.cuda.is_initialized()):
        raise ValueError('checkpoint_inspection_pinned_cpu_torch_required')
    # Pinned Torch nested import registers two defaults. Remove ALL user safe
    # globals; never add an allowlist or retry unrestricted deserialization.
    torch.serialization.clear_safe_globals()
    if torch.serialization.get_safe_globals()!=[]:raise ValueError('checkpoint_inspection_empty_safe_globals_required')
    return True


def bounded_load(path,before,helper,torch,monitor):
    if torch.serialization.get_safe_globals()!=[]:raise ValueError('checkpoint_inspection_empty_safe_globals_required')
    with os.fdopen(os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK),'rb',buffering=0) as stream:
        if key(os.fstat(stream.fileno()))!=key(before):raise ValueError('checkpoint_inspection_load_fd_changed')
        reader=BoundedReader(stream,monitor)
        state=torch.load(reader,map_location='cpu',weights_only=True,mmap=False)
        if any(key(v)!=key(before) for v in (os.fstat(stream.fileno()),helper.checked(path))):raise ValueError('checkpoint_inspection_load_identity_changed')
    monitor.sample();return state


def verify_zip(path,before,helper,monitor):
    with os.fdopen(os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK),'rb',buffering=0) as stream:
        if key(os.fstat(stream.fileno()))!=key(before):raise ValueError('checkpoint_inspection_zip_fd_changed')
        with zipfile.ZipFile(BoundedReader(stream,monitor)) as archive:
            rows=archive.infolist();names=set();total=0;pickles=0
            if not 1<=len(rows)<=65536:raise ValueError('checkpoint_inspection_zip_count_invalid')
            for item in rows:
                p=Path(item.filename);total+=item.file_size
                if (item.filename in names or p.is_absolute() or '..' in p.parts or '\\' in item.filename or item.is_dir()
                        or item.flag_bits&1 or item.compress_type!=zipfile.ZIP_STORED or not 0<=item.file_size<=2*1024**3
                        or total>2*1024**3):raise ValueError('checkpoint_inspection_zip_inventory_invalid')
                names.add(item.filename)
                if item.filename.endswith('/data.pkl'):
                    pickles+=1
                    if item.file_size>16*1024**2:raise ValueError('checkpoint_inspection_pickle_size_invalid')
                with archive.open(item) as entry:
                    while entry.read(1024**2):monitor.sample()
            if pickles!=1:raise ValueError('checkpoint_inspection_single_pickle_required')
        if any(key(v)!=key(before) for v in (os.fstat(stream.fileno()),helper.checked(path))):raise ValueError('checkpoint_inspection_zip_identity_changed')
    return {'entries':len(rows),'uncompressed_bytes':total,'crc_verified':True}


def inspect_python_rng(value):
    if (type(value) is not tuple or len(value)!=3 or type(value[0]) is not int or value[0]!=3
            or type(value[1]) is not tuple or len(value[1])!=625
            or any(type(x) is not int or not 0<=x<=2**32-1 for x in value[1][:-1])
            or type(value[1][-1]) is not int or not 0<=value[1][-1]<=624
            or value[2] is not None and (type(value[2]) is not float or not math.isfinite(value[2]))):
        raise ValueError('checkpoint_inspection_python_rng_invalid')
    return True


def tensor(value,torch,*,floating=None):
    if (type(value) is not torch.Tensor or value.device.type!='cpu' or value.layout!=torch.strided or value.requires_grad
            or value.numel()>500000000 or floating is True and value.dtype!=torch.float32):
        raise ValueError('checkpoint_inspection_cpu_plain_tensor_required')
    return value


def finite(value,torch,*,nonnegative=False):
    tensor(value,torch)
    flat=value.reshape(-1)
    for offset in range(0,flat.numel(),1024**2):
        row=flat[offset:offset+1024**2]
        if not bool(torch.isfinite(row).all()) or nonnegative and not bool((row>=0).all()):
            raise ValueError('checkpoint_inspection_tensor_nonfinite_or_negative')
    return True


def inspect_optimizer(value,updates,torch):
    if type(value) is not dict or set(value)!={'state','param_groups'} or type(value['state']) is not dict or type(value['param_groups']) is not list:
        raise ValueError('checkpoint_inspection_optimizer_root_invalid')
    groups=value['param_groups'];ids=[];allowed={'lr','betas','eps','weight_decay','amsgrad','maximize','foreach','capturable','differentiable','fused','decoupled_weight_decay','dfine_base_lr','params'}
    if not 1<=len(groups)<=4:raise ValueError('checkpoint_inspection_optimizer_groups_invalid')
    for group in groups:
        if type(group) is not dict or set(group)!=allowed:raise ValueError('checkpoint_inspection_optimizer_group_fields_invalid')
        if (type(group['betas']) is not tuple or group['betas']!=(.9,.999) or any(type(v) is not float for v in group['betas']) or group['eps']!=1e-8 or type(group['weight_decay']) not in (int,float) or group['weight_decay'] not in (0,.000125)
                or any(group[k] is not False for k in ('amsgrad','maximize','capturable','differentiable'))
                or group['foreach'] is not None or group['fused'] is not None or group['decoupled_weight_decay'] is not True
                or type(group['dfine_base_lr']) is not float or group['dfine_base_lr'] not in (.000125,.00000125)
                or type(group['lr']) not in (float,int) or not math.isfinite(group['lr'])
                or not math.isclose(group['lr'],group['dfine_base_lr']*updates/200,rel_tol=1e-12,abs_tol=1e-16)
                or type(group['params']) is not list or not group['params'] or any(type(i) is not int for i in group['params'])):
            raise ValueError('checkpoint_inspection_optimizer_group_values_invalid')
        ids.extend(group['params'])
    if ids!=list(range(len(ids))) or not value['state'] or any(type(i) is not int or i not in ids for i in value['state']):
        raise ValueError('checkpoint_inspection_optimizer_parameter_ids_invalid')
    max_step=0
    for item in value['state'].values():
        if type(item) is not dict or set(item)!={'step','exp_avg','exp_avg_sq'}:raise ValueError('checkpoint_inspection_optimizer_state_fields_invalid')
        step=tensor(item['step'],torch,floating=True);a=tensor(item['exp_avg'],torch,floating=True);b=tensor(item['exp_avg_sq'],torch,floating=True)
        finite(step,torch);finite(a,torch);finite(b,torch,nonnegative=True)
        n=step.item()
        if step.ndim!=0 or type(n) not in (int,float) or not 0<n<=updates or int(n)!=n or a.shape!=b.shape:
            raise ValueError('checkpoint_inspection_optimizer_moment_or_step_invalid')
        max_step=max(max_step,int(n))
    if max_step!=updates:raise ValueError('checkpoint_inspection_optimizer_latest_step_missing')
    return {'groups':len(groups),'group_parameters':len(ids),'populated_states':len(value['state']),'max_step':max_step}


def expected_anchors(torch):
    levels=[]
    for level,(h,w) in enumerate(((128,128),(64,64),(32,32))):
        y,x=torch.meshgrid(torch.arange(h),torch.arange(w),indexing='ij')
        xy=(torch.stack([x,y],dim=-1).unsqueeze(0)+.5)/torch.tensor([w,h],dtype=torch.float32)
        wh=torch.ones_like(xy)*.05*(2.0**level);levels.append(torch.concat([xy,wh],dim=-1).reshape(-1,h*w,4))
    a=torch.concat(levels,dim=1);mask=((a>.01)*(a<.99)).all(-1,keepdim=True)
    return torch.where(mask,torch.log(a/(1-a)),torch.inf),mask


def _dtype(value):
    text=str(value)
    return text if re.fullmatch(r'torch\.(float16|float32|float64|bfloat16|int8|int16|int32|int64|uint8|bool|complex64|complex128)',text) else 'other_dtype'


def _shape(value):
    dimensions=list(value.shape)
    if len(dimensions)>12 or any(type(n) is not int or not 0<=n<=500000000 for n in dimensions):return None
    return dimensions


def _model_mismatch(name,value,expected_shape,expected_dtype,reference):
    if type(name) is not str or not re.fullmatch(r'[A-Za-z0-9_.]{1,180}',name):name='unregistered_key'
    context={'schema_version':1,'purpose':'bounded_model_state_schema_mismatch_not_tensor_values','key':name,
        'actual_shape':_shape(value),'actual_dtype':_dtype(value.dtype),'expected_shape':list(expected_shape),
        'expected_dtype':_dtype(expected_dtype),'reference_shape':_shape(reference),'reference_dtype':_dtype(reference.dtype),
        'actual_is_complex':bool(value.is_complex()),'actual_is_quantized':bool(value.is_quantized),'tensor_values_saved':False}
    if len(json.dumps(context,separators=(',',':')).encode())>2048:raise ValueError('checkpoint_inspection_mismatch_limit')
    error=ValueError('checkpoint_inspection_model_shape_or_precision_changed');error.inspection_context=context
    if _DIAGNOSTICS is not None:
        try:_DIAGNOSTICS.write('inspection-mismatch.json',context)
        except (OSError,ValueError) as write_error:context['mismatch_artifact_error_type']=type(write_error).__name__[:64]
    raise error


def inspect_state(state,reference_model,torch,plan):
    # reference_model is ONLY a CPU weights-only state mapping, never a model.
    fields={'schema_version','purpose','binding','settings','model','optimizer','scaler','cursor','updates','committed_exposures','python_rng','torch_rng','cuda_rng','gradients_pending'}|set(_CONTRACT.PRECISION)
    if type(state) is not dict or set(state)!=fields:raise ValueError('checkpoint_inspection_state_fields_invalid')
    _CONTRACT.validate_progress(state)
    if state['binding']!=plan['binding'] or _CONTRACT.fingerprint(state['settings'])!=plan['binding']['settings_sha256'] or state['scaler']!={}:
        raise ValueError('checkpoint_inspection_binding_settings_or_scaler_changed')
    if any(type(state[k]) is not type(v) or state[k]!=v for k,v in _CONTRACT.PRECISION.items()):raise ValueError('checkpoint_inspection_precision_changed')
    model=state['model']
    if type(model) is not dict or not isinstance(reference_model,dict) or set(model)!=set(reference_model):raise ValueError('checkpoint_inspection_reference_keyset_changed')
    schema=[];anchor,mask=expected_anchors(torch)
    if tuple(anchor.shape)!=(1,21504,4) or int(mask.sum())!=20744 or int((~mask).sum())!=760:raise ValueError('checkpoint_inspection_source_anchor_recomputation_invalid')
    for name,t in model.items():
        tensor(t,torch);ref=reference_model[name];tensor(ref,torch)
        shape=tuple(ref.shape)
        if name=='decoder.anchors':
            if t.dtype!=torch.float32 or not torch.equal(t,anchor):raise ValueError('checkpoint_inspection_exact_anchor_cache_required')
        elif name=='decoder.valid_mask':
            if t.dtype!=torch.bool or not torch.equal(t,mask):raise ValueError('checkpoint_inspection_exact_valid_mask_required')
        elif name in ('decoder.reg_scale','decoder.decoder.reg_scale'):
            # Pinned decoder constructors receive reg_scale=8 (int). Module.to
            # preserves integral parameters; the official COCO archive stores8.0.
            # This is the sole source-proven integral exception to float reference.
            if (tuple(t.shape)!=(1,) or t.dtype!=torch.int64 or t.item()!=8 or tuple(ref.shape)!=(1,)
                    or ref.dtype!=torch.float32 or ref.item()!=8):_model_mismatch(name,t,(1,),torch.int64,ref)
        else:
            if name=='decoder.denoising_class_embed.weight':shape=(2,*shape[1:])
            elif name in {'decoder.enc_score_head.'+k for k in ('weight','bias')}|{'decoder.dec_score_head.'+str(i)+'.'+k for i in range(6) for k in ('weight','bias')}:shape=(1,*shape[1:])
            if (tuple(t.shape)!=shape or t.is_complex() or t.is_quantized
                    or (t.dtype!=torch.float32 if ref.is_floating_point() else t.dtype!=ref.dtype)):
                _model_mismatch(name,t,shape,torch.float32 if ref.is_floating_point() else ref.dtype,ref)
            if t.is_floating_point():finite(t,torch)
        schema.append([name,str(t.dtype),list(t.shape)])
    optimizer=inspect_optimizer(state['optimizer'],state['updates'],torch);inspect_python_rng(state['python_rng'])
    for rng in [state['torch_rng'],*(state['cuda_rng'] if type(state['cuda_rng']) is list else [])]:
        tensor(rng,torch)
        if rng.dtype!=torch.uint8 or rng.ndim!=1 or not 1<=rng.numel()<=1024**2:raise ValueError('checkpoint_inspection_rng_tensor_invalid')
    if type(state['cuda_rng']) is not list or len(state['cuda_rng'])!=1:raise ValueError('checkpoint_inspection_single_cuda_rng_record_required')
    internal={k:state[k] for k in ('schema_version','purpose','binding','cursor','updates','committed_exposures','gradients_pending',*_CONTRACT.PRECISION)}
    internal['settings_sha256']=_CONTRACT.fingerprint(state['settings'])
    return internal,{'state':'strict_cpu_weights_only_structure_and_finiteness_verified','model_tensor_count':len(model),
        'model_schema_sha256':_CONTRACT.fingerprint(sorted(schema)),'model_floating_state_finite_except_exact_anchor_cache':True,
        'anchor_cache':{'shape':[1,21504,4],'valid_rows':20744,'invalid_rows':760,'positive_inf_entries':3040,'exact_source_recomputation':True},
        'integer_parameter_exceptions':_CONTRACT.INTEGER_PARAMETER_EXCEPTIONS,
        'optimizer_structure_and_finite_moments_verified':True,'optimizer':optimizer,'optimizer_parameter_name_alignment_claimed':False,'rng_structure_verified':True}


_CONTRACT=None


def quiescent(plan,helper):
    import subprocess
    previous=plan['prior_receipt'];unit=previous['unit'];group=previous['guardian']['cgroup']
    result=subprocess.run(['/usr/bin/systemctl','--user','show',unit,'--property=ActiveState,LoadState,ControlGroup'],
        stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,text=True,timeout=3)
    fields=dict(line.split('=',1) for line in result.stdout.splitlines() if '=' in line)
    if (fields.get('ActiveState') not in ('inactive','failed') or fields.get('LoadState') not in ('loaded','not-found','masked')
            or fields.get('ControlGroup') and fields['ControlGroup']!=group):raise ValueError('training_recovery_prior_unit_active_or_unknown')
    cgroup=Path('/sys/fs/cgroup')/group.lstrip('/')
    if cgroup.exists() and (cgroup/'cgroup.procs').read_text().split():raise ValueError('training_recovery_prior_cgroup_not_empty')
    for pid,uid,ticks in previous['owned_identity_keys']:
        proc=Path('/proc')/str(pid)
        try:
            current=(pid,proc.stat().st_uid,int((proc/'stat').read_text().rsplit(')',1)[1].split()[19]))
            if current==(pid,uid,ticks):raise ValueError('training_recovery_prior_process_still_present')
        except (FileNotFoundError,ProcessLookupError):pass
    return {'unit':unit,'unit_inactive':True,'recorded_identities_retired':previous['owned_identity_keys'],'processes_signalled':False}


def publish(path,raw,helper):
    if path.exists() or path.is_symlink():raise ValueError('training_recovery_existing_result_preserved')
    temporary=path.with_suffix('.new');fd=os.open(temporary,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
    with os.fdopen(fd,'wb') as stream:stream.write(raw);stream.flush();os.fsync(stream.fileno())
    before=helper.checked(temporary);os.link(temporary,path,follow_symlinks=False)
    for target in (temporary,path):
        after=target.lstat()
        if (after.st_dev,after.st_ino,after.st_uid,after.st_nlink)!=(before.st_dev,before.st_ino,1015,2):
            raise ValueError('training_recovery_publication_identity_changed')
    temporary.unlink()
    if helper.read_bytes(path,limit=1024**2)!=raw:raise ValueError('training_recovery_publication_bytes_changed')


def verify_checkpoint_payload(path,before,expected,helper):
    if (before.st_uid!=1015 or before.st_nlink!=1 or stat.S_IMODE(before.st_mode)!=0o600
            or not 0<before.st_size<=2*1024**3 or helper.hash_file(path,before)!=expected):
        raise ValueError('training_recovery_checkpoint_payload_sha256_changed')
    return expected




_MONITOR=None


def execute(args):
    global _MONITOR
    try:return execute_body(args)
    finally:
        if _MONITOR is not None:_MONITOR.close()


def execute_body(args):
    global _DIAGNOSTICS,_CONTRACT,_MONITOR
    cwd=Path.cwd()
    if (CONTRACT_SHA is None or sys.platform!='linux' or sys.version_info[:2]!=(3,10) or os.getuid()!=1015
            or not sys.flags.isolated or not sys.flags.no_site or not sys.dont_write_bytecode or cwd.parent!=BASE
            or str(UUID(cwd.name))!=cwd.name or Path(args.plan)!=cwd/'recovery-plan.json' or args.plan_sha256!=PLAN_SHA
            or args.contract_sha256!=CONTRACT_SHA or len(os.sched_getaffinity(0))>4 or os.getpriority(os.PRIO_PROCESS,0)!=19
            or Path('/proc/self/oom_score_adj').read_text().strip()!='1000'):
        raise ValueError('training_recovery_reviewed_owned_cpu_job_required')
    _DIAGNOSTICS=BoundedDiagnostics(cwd,args.source_sha256);phase('owned_cpu_admission')
    helper=load_private(cwd/'finalize-lab-runtime-permissions.py',PRIMITIVES_SHA,'_fixed_inspection_fd_primitives')
    helper.checked(cwd,directory=True);helper.checked(BASE,directory=True)
    group=next(line.split(':',2)[2] for line in Path('/proc/self/cgroup').read_text().splitlines() if line.startswith('0::'))
    if not group.endswith('/mnc-harness-'+cwd.name+'.service'):raise ValueError('training_recovery_exact_cpu_cgroup_required')
    control=Path('/sys/fs/cgroup')/group.lstrip('/')
    if (not 0<int((control/'memory.max').read_text())<=8*1024**3 or (control/'memory.swap.max').read_text().strip()!='0'
            or (control/'memory.oom.group').read_text().strip()!='1'
            or os.getpid() not in [int(v) for v in (control/'cgroup.procs').read_text().split()]):
        raise ValueError('training_recovery_actual_cpu_memory_controls_required')
    phase('cpu_controls_verified')
    os.environ['XDG_RUNTIME_DIR']='/run/user/1015';os.environ['DBUS_SESSION_BUS_ADDRESS']='unix:path=/run/user/1015/bus'
    if helper.hash_file(Path(__file__))!=args.source_sha256 or system_python_hash(helper)!=PYTHON_SHA:raise ValueError('training_recovery_source_or_python_changed')
    phase('source_and_python_verified')
    contract=load_private(cwd/'checkpoint-inspection-contract-v3.py',CONTRACT_SHA,'_fixed_checkpoint_inspection_contract');_CONTRACT=contract
    original=helper.read_bytes(cwd/'original-report.json',limit=4*1024**2,expected=contract.ORIGINAL_SHA)
    audit=helper.read_bytes(cwd/'metadata-audit.json',limit=4*1024**2,expected=contract.AUDIT_SHA)
    plan=helper.read_json(args.plan,limit=256*1024,expected=PLAN_SHA)
    if plan!=contract.fixed_plan(original,audit):raise ValueError('training_recovery_plan_not_from_fixed_originals')
    contract.validate_plan(plan);phase('original_inputs_verified')
    guardian=load_private(cwd/'lab_retired_child_guard.py',contract.CPU_GUARD_SHA,'_fixed_inspection_retired_guard')
    tiny=load_private(cwd/'tiny-retirement-validator.py',contract.TINY_PARENT_SHA,'_fixed_inspection_retirement_validator')
    historical_guard=load_private(cwd/'historical-retirement-guard.py',contract.HISTORICAL_GUARD_SHA,'_fixed_inspection_historical_guard')
    live_validator=load_private(cwd/'live-guard-validator.py',contract.LIVE_PARENT_SHA,'_fixed_inspection_live_guard_validator')
    live_validation=contract.validate_live_proof(helper.read_bytes(cwd/'live-guard-proof.json',limit=1024**2,expected=contract.LIVE_PROOF_SHA),
        guard=guardian,validator=live_validator.validate_success)
    history=contract.history_from_raw(helper.read_bytes(cwd/'failed-cpu-original.json',limit=4*1024**2,expected=contract.FAILED_CPU_SHA),
        helper.read_bytes(cwd/'tiny-original.json',limit=1024**2,expected=contract.FAILED_TINY_SHA),
        helper.read_bytes(cwd/'retirement-proof.json',limit=1024**2,expected=contract.RETIREMENT_PROOF_SHA),guard=historical_guard,retirement_validator=tiny.validate_success)
    phase('retirement_proof_verified')
    actual_plan=contract.validate_inspection_inputs(helper.read_bytes(cwd/'checkpoint-journal-probe.json',limit=4*1024**2,expected=contract.PROBE_SHA),
        helper.read_bytes(cwd/'failed-cpu-v2.json',limit=4*1024**2,expected=contract.FAILED_CPU2_SHA))
    if (Path(args.inspection_plan)!=cwd/'inspection-plan.json' or args.inspection_plan_sha256!=contract.fingerprint(actual_plan)
            or helper.read_json(args.inspection_plan,limit=65536,expected=args.inspection_plan_sha256)!=actual_plan):raise ValueError('checkpoint_inspection_exact_inspection_plan_required')
    provenance=contract.validate_provenance(helper.read_bytes(cwd/'previous-inspection.json',limit=4*1024**2,expected=contract.PRIOR_INSPECTION_SHA),
        helper.read_bytes(cwd/'previous-inspection-quiescence.json',limit=4*1024**2,expected=contract.EXTERNAL_QUIESCENCE_SHA),
        helper.read_bytes(cwd/'worker-exit-diagnostic.json',limit=4*1024**2,expected=contract.REAP_DIAGNOSTIC_SHA),
        helper.read_bytes(cwd/'previous-prelaunch-failure.json',limit=4*1024**2,expected=contract.PRELAUNCH_FAILURE_SHA),guard=guardian)
    phase('inspection_inputs_verified');helper.idle_io();monitor=Monitor();_MONITOR=monitor;monitor.start_watch();helper._TRACE=monitor
    phase('prior_quiescence_before');previous_before=quiescent(plan,helper)
    cp=plan['checkpoint'];path=Path(cp['path']);sidepath=Path(cp['receipt']['path']);ancestors(path,helper)
    before=helper.checked(path);side_before=helper.checked(sidepath)
    if (stat.S_IMODE(before.st_mode)!=0o600 or stat.S_IMODE(side_before.st_mode)!=0o600 or before.st_size!=751602712
            or (before.st_dev,before.st_ino,before.st_mtime_ns,before.st_ctime_ns)!=(2050,58223267,1792093738246292360,1792093738792291211)):
        raise ValueError('checkpoint_inspection_probe_payload_identity_changed')
    side_raw=helper.read_bytes(sidepath,limit=128*1024,expected=contract.SIDECAR_SHA)
    if contract.parse(side_raw)!=cp['sidecar_value']:raise ValueError('training_recovery_actual_sidecar_changed')
    phase('checkpoint_metadata_verified')
    def sources():
        for name,expected in plan['source_pins']:
            monitor.sample();p=Path(name);ancestors(p,helper)
            if helper.hash_file(p)!=expected:raise ValueError('training_recovery_original_source_pin_changed')
    def runtime():
        directories=helper.verify_tree(plan['runtime_registration'],allow_open_directories=False)
        return {'state':'full_exact_inventory_and_sha256_verified','registration':plan['runtime_registration'],'file_count':21218,
            'site_bytes':7294966618,'tree_sha256':plan['runtime_registration']['tree_sha256'],'directory_count':len(directories)}
    phase('original_sources_before');sources();phase('runtime_before');runtime_before=runtime();monitor.sample()
    phase('checkpoint_digest_before');actual_sha=helper.hash_file(path,before)
    digest_observation={'schema_version':1,'purpose':'actual_legacy_checkpoint_digest_not_qualification','path':str(path),
        'bytes':before.st_size,'sha256':actual_sha,'original_sidecar_declared_sha256':contract.CHECKPOINT_SHA,
        'sidecar_matches_payload':actual_sha==contract.CHECKPOINT_SHA,'resume_authorized':False,'guard_job_id':cwd.name}
    publish(cwd/'checkpoint-digest.json',contract.canonical(digest_observation),helper)
    if actual_sha!=contract.ACTUAL_PAYLOAD_SHA:raise ValueError('checkpoint_inspection_prior_observed_payload_changed')
    phase('checkpoint_zip_verified');zip_summary=verify_zip(path,before,helper,monitor)
    phase('torch_cpu_import')
    site=Path(plan['runtime_registration']['root'])/'site'
    os.environ['CUDA_VISIBLE_DEVICES']='';os.environ['OMP_NUM_THREADS']='4';os.environ['MKL_NUM_THREADS']='4'
    if any(name=='torch' or name.startswith('torch.') for name in sys.modules):raise ValueError('checkpoint_inspection_torch_preloaded')
    sys.path.insert(0,str(site))  # Exact parent-pinned full read-only inventory already verified. No addsitedir/PTH.
    import torch
    prepare_weights_only_cpu_torch(torch,site)
    torch.set_num_threads(4);torch.set_num_interop_threads(1);monitor.sample()
    phase('reference_schema_load')
    reference_path=BASE/'assets/dfine-train-seed42-v2/weights/dfine_x_coco.pth';ancestors(reference_path,helper);reference_before=helper.checked(reference_path)
    if helper.hash_file(reference_path,reference_before)!=contract.COCO_SHA:raise ValueError('checkpoint_inspection_reference_coco_pin_changed')
    reference=bounded_load(reference_path,reference_before,helper,torch,monitor)
    if type(reference) is not dict:raise ValueError('checkpoint_inspection_reference_container_invalid')
    ref=reference.get('ema',{}).get('module') if isinstance(reference.get('ema'),dict) else None
    if not isinstance(ref,dict):ref=reference.get('model')
    if not isinstance(ref,dict):raise ValueError('checkpoint_inspection_reference_container_invalid')
    phase('checkpoint_cpu_load');state=bounded_load(path,before,helper,torch,monitor)
    phase('checkpoint_content_verified')
    with torch.no_grad():internal,scan=inspect_state(state,ref,torch,plan)
    if torch.serialization.get_safe_globals()!=[] or torch.cuda.is_initialized():raise ValueError('checkpoint_inspection_cuda_or_allowlist_changed')
    scan.update(torch_version=torch.__version__,torch_cuda_build=torch.version.cuda,safe_globals=[],default_safe_globals_cleared=True,cuda_initialized_before=False,cuda_initialized_after=False,
        load_policy={'weights_only':True,'map_location':'cpu','mmap':False,'bounded_fd_bytes_per_second':64*1024**2},zip=zip_summary)
    del state,ref,reference
    phase('checkpoint_digest_after');after_sha=helper.hash_file(path,before)
    if after_sha!=actual_sha:raise ValueError('checkpoint_inspection_payload_changed_during_inspection')
    phase('runtime_after');runtime_after=runtime();phase('original_sources_after');sources();monitor.sample()
    phase('checkpoint_pair_recheck')
    if (key(helper.checked(path))!=key(before) or key(helper.checked(sidepath))!=key(side_before)
            or helper.read_bytes(sidepath,limit=128*1024,expected=contract.SIDECAR_SHA)!=side_raw):raise ValueError('training_recovery_checkpoint_pair_changed')
    previous_after=quiescent(plan,helper)
    identity=lambda st:{'device':st.st_dev,'inode':st.st_ino,'uid':st.st_uid,'mode':'0600','nlink':st.st_nlink,'regular_file':True,
        'mtime_ns':st.st_mtime_ns,'ctime_ns':st.st_ctime_ns}
    checkpoint={'path':str(path),'sha256':actual_sha,'payload_sha256_before':actual_sha,'payload_sha256_after':after_sha,'bytes':before.st_size,
        'receipt':cp['receipt'],'sidecar_value':cp['sidecar_value'],'sidecar_raw_base64':base64.b64encode(side_raw).decode('ascii'),
        'checkpoint_identity':identity(before),'sidecar_identity':identity(side_before),'internal':internal,'content_inspection':scan,
        'stale_sidecar_matches_payload':actual_sha==contract.CHECKPOINT_SHA}
    result={'schema_version':1,'purpose':contract.RECEIPT_PURPOSE,'state':contract.STATE,'guard_job_id':cwd.name,
        'source_sha256':args.source_sha256,'contract_sha256':CONTRACT_SHA,'integrity_helper_sha256':PRIMITIVES_SHA,'python_sha256':PYTHON_SHA,
        'original_job_id':contract.JOB,'training_run_id':contract.RUN,'original_report_sha256':contract.ORIGINAL_SHA,'metadata_audit_sha256':contract.AUDIT_SHA,
        'plan_sha256':PLAN_SHA,'inspection_plan':actual_plan,'binding':plan['binding'],'runtime_registration':plan['runtime_registration'],
        'recovery_history':history,'live_guard_validation':live_validation,'inspection_provenance':provenance,'runtime_before':runtime_before,'runtime_after':runtime_after,'checkpoint':checkpoint,
        'source_pins_verified':plan['source_pins'],'source_pins_fingerprint':plan['source_pins_fingerprint'],
        'original_state_preserved':True,'original_report_modified':False,'run_ledger_modified':False,'checkpoint_deserialized':True,
        'model_imported':False,'model_constructed':False,'optimizer_constructed':False,'rng_restored':False,'gpu_context_created':False,
        'resume_authorized':False,'migration_performed':False,'prior_quiescence_before':previous_before,'prior_quiescence_after':previous_after,
        'hash_io_policy':{'bytes_per_second':64*1024**2,'cache_advice':'SEQUENTIAL_and_per_chunk_DONTNEED','host_memory_reserve_bytes':32*1024**3,
            'max_memory_psi_full_avg10':.5,'io_priority_idle_verified':True,'pressure_checks':monitor.checks,'observed_max_pressure_gap_seconds':monitor.gap}}
    contract.validate_result(result,plan);monitor.sample();raw=contract.canonical(result)
    phase('attestation_publication');publish(cwd/'checkpoint-inspection-attestation.json',raw,helper);publish(cwd/'checkpoint-inspection-result.json',raw,helper)
    phase('completed');return result


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--execute',action='store_true')
    for name in ('plan','plan-sha256','source-sha256','contract-sha256','inspection-plan','inspection-plan-sha256'):parser.add_argument('--'+name)
    args=parser.parse_args(argv)
    if not args.execute:print(json.dumps({'state':'not_executed','checkpoint_deserialized':False,'gpu_context_created':False}));return 0
    def stopped(signum,frame):raise InterruptedError('training_recovery_own_cpu_job_stopped')
    signal.signal(signal.SIGTERM,stopped)
    try:
        result=execute(args);print(json.dumps({'state':result['state'],'resume_authorized':False,'sha256':result['checkpoint']['sha256']}));return 0
    except BaseException as error:
        if _DIAGNOSTICS is not None:
            try:_DIAGNOSTICS.failure(error)
            except BaseException:pass
        print(json.dumps({'state':'checkpoint_inspection_failed','error_type':type(error).__name__,'resume_authorized':False}));return 2


if __name__=='__main__':raise SystemExit(main())
