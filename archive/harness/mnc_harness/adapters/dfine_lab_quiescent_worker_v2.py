"""Explicit pacing hooks around the exact frozen A5, with no model changes.

The original train and mathematical function objects remain original. Only
runtime-import, existing phase announcements, and progress/file I/O delegate
through cooperative quiet boundaries. Initialization includes CPU model/state
loading and CUDA transfers; it is separately bounded, not called a 4s burst.
"""
from __future__ import annotations

import json
import os
from pathlib import Path
import re
import sys
import time
from types import ModuleType

A5_SHA='a5f6371291b8fd2758e13ffa64b8a3aa06252fc531915bd6c344c5578bf7ba9e'


class ProgressStream:
    def __init__(self,stream,observe):self.stream,self.observe=stream,observe
    def __getattr__(self,name):return getattr(self.stream,name)
    def __enter__(self):self.stream.__enter__();return self
    def __exit__(self,*args):return self.stream.__exit__(*args)
    def write(self,value):
        result=self.stream.write(value);self.observe(value);return result


def install(worker,pacer,*,expected_torch,output):
    original_import=worker._import_runtime;original_batch=worker._batch
    original_phase=worker._set_phase;original_plain=worker.plain
    original_publish=worker.publish_training_checkpoint;original_hash=worker._checkpoint_hash
    original_to_cpu=worker._to_cpu
    originals={name:getattr(worker,name) for name in ('train','_forward_loss','_make_model','_criterion','_optimizer',
        '_restore_checkpoint','_save_checkpoint','_configure_fp32_runtime','_train_mode')}
    output=Path(output).absolute();base=type(Path());publication_scope={'post_capture':False}
    capture={'depth':0,'records':[]}
    def imports(*args,**kwargs):
        result=original_import(*args,**kwargs)
        if result[0] is not expected_torch:raise ValueError('lab_quiescence_torch_namespace_changed')
        pacer.boundary('initializing',force=True)
        return result
    def batch(*args,**kwargs):
        # This precedes the next microbatch's CUDA input preparation. A partial
        # accumulation is retained unchanged while paused; it is not durable.
        pacer.boundary('training')
        return original_batch(*args,**kwargs)
    def phase(value):
        original_phase(value)
        if value in ('training_forward_loss','training_backward','training_clip_gradient'):
            pacer.boundary('training')
    def observe(raw):
        value=json.loads(raw)
        if value.get('event')=='crop_exposed':pacer.boundary('training')
    def publish(*args,**kwargs):
        # Original _save_checkpoint already captured model/optimizer/RNG as
        # CPU state before entering this pure serializer/publication function.
        # The next microbatch/phase must obtain a fresh training release.
        if pacer.training_started:pacer.boundary('cpu_maintenance',force=True)
        publication_scope['post_capture']=True
        try:return original_publish(*args,**kwargs)
        finally:publication_scope['post_capture']=False
    def checkpoint_hash(*args,**kwargs):
        if pacer.training_started and publication_scope['post_capture']:pacer.boundary('cpu_maintenance')
        return original_hash(*args,**kwargs)
    def to_cpu(*args,**kwargs):
        # Original _save_checkpoint calls this before pure publication. A
        # final save may follow a prior CPU-maintenance release; copies must
        # reenter the GPU phase rather than pretending to be CPU-only.
        outer=capture['depth']==0
        if outer and pacer.training_started:pacer.boundary('training',force=True)
        started=time.monotonic();capture['depth']+=1
        try:return original_to_cpu(*args,**kwargs)
        finally:
            capture['depth']-=1
            if outer:
                capture['records'].append({'elapsed_seconds':time.monotonic()-started,
                    'training_started':pacer.training_started,'gpu_transfers_have_hard_burst_bound':False})
                if len(capture['records'])>64:capture['records'].pop(0)
    class OutputPath(base):
        def open(self,*args,**kwargs):
            stream=super().open(*args,**kwargs)
            return ProgressStream(stream,observe) if Path(self)==output/'progress.jsonl' else stream
    def plain(value):
        path=original_plain(value)
        return OutputPath(path) if Path(path).absolute()==output else path
    worker._import_runtime=imports;worker._batch=batch;worker._set_phase=phase;worker.plain=plain
    worker.publish_training_checkpoint=publish;worker._checkpoint_hash=checkpoint_hash
    worker._to_cpu=to_cpu
    def unchanged():return all(getattr(worker,name) is value for name,value in originals.items())
    return {'unchanged':unchanged,'original_train_code':originals['train'].__code__,
        'math_functions_replaced':False,'rng_calls_added':False,'initialization_cuda_transfers_have_hard_burst_bound':False,
        'capture_records':capture['records']}


def run_entrypoint(spec,*,guard,torch,protocol):
    """Called exclusively by the registered guardian after owned runtime gates."""
    if (spec.policy.mode!='shared_training' or spec.command.entrypoint_sha256!=A5_SHA
            or spec.command.arguments[:2]!=('train','--assets')):
        raise ValueError('lab_quiescence_fixed_training_entrypoint_required')
    cwd=Path(spec.cwd);identity=guard.read_identity(os.getpid())
    if identity.uid!=spec.own_uid or identity.cwd!=spec.cwd or identity.pgid!=identity.pid:
        raise ValueError('lab_quiescence_worker_identity_unverified')
    def read_file(name):
        return guard._quiescence_read_json(spec,name)
    expected=read_file('quiescence-binding.json');protocol.binding(expected)
    if expected['worker']!={k:getattr(identity,k) for k in ('pid','uid','start_ticks','pgid')}:
        raise ValueError('lab_quiescence_recorded_worker_changed')
    def write_once(name,value):
        if not (re.fullmatch(r'quiescence-ack-[0-9]{6}\.json',name) or name=='quiescence-worker-result.json'):
            raise ValueError('lab_quiescence_worker_output_path_changed')
        guard._quiescence_write_once(spec,name,value,producer='worker')
    pacer=protocol.WorkerPacer(expected,write_once=write_once,read_optional=read_file,synchronize=torch.cuda.synchronize)
    raw=guard._runtime_bytes(Path(spec.command.entrypoint),spec.own_uid,limit=512*1024,expected_sha256=A5_SHA)
    worker=ModuleType('_registered_original_a5_quiescent');worker.__file__=spec.command.entrypoint
    sys.modules[worker.__name__]=worker;exec(compile(raw,spec.command.entrypoint,'exec'),worker.__dict__)
    output=cwd/'training';state=install(worker,pacer,expected_torch=torch,output=output)
    try:
        if not state['unchanged']() or worker.train.__code__ is not state['original_train_code']:
            raise ValueError('lab_quiescence_original_math_changed')
        return worker.main()
    finally:
        write_once('quiescence-worker-result.json',{'schema_version':1,'purpose':protocol.PURPOSE,
            'mathematical_a5_sha256':A5_SHA,'original_train_code_unchanged':worker.train.__code__ is state['original_train_code'],
            'mathematical_function_objects_unchanged':state['unchanged'](),'pacing':pacer.evidence(),
            'bounded_cpu_state_capture_timings':list(state['capture_records']),
            'initialization_cuda_transfers_have_hard_burst_bound':False,'rng_calls_added':False,
            'hard_compute_partition':False,'zero_impact_claimed':False})
