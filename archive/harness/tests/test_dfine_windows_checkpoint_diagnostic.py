"""CPU diagnostic real parent lifecycle with explicit fake native Job only."""
from contextlib import contextmanager
from copy import deepcopy
import hashlib
import importlib.util
import json
from pathlib import Path
from types import SimpleNamespace
from uuid import UUID

import pytest

PROJECT=Path(__file__).parents[1]


def module(filename):
    p=PROJECT/'tools'/filename;s=importlib.util.spec_from_file_location('_cpu_diag_test_'+p.stem.replace('-','_'),p)
    m=importlib.util.module_from_spec(s);s.loader.exec_module(m);return m


def test_default_inert_and_no_registration_before_native_outputs(tmp_path,monkeypatch,capsys):
    p=module('run-dfine-windows-checkpoint-diagnostic.py');w=module('diagnose-dfine-windows-checkpoint.py')
    monkeypatch.setattr(p,'WORKER_SHA',None);monkeypatch.setattr(p,'ROOT',tmp_path/'never-created')
    assert p.main([])==w.main([])==0 and p.main(['--execute'])==2
    assert not list(tmp_path.iterdir()) and 'source_not_registered' in capsys.readouterr().out


def test_actual_failed_fit_origin_metadata_without_payload_load_or_qualification():
    w=module('diagnose-dfine-windows-checkpoint.py');before=set(__import__('sys').modules)
    original=w.FIT_REPORT.read_bytes();report,side=w.source_context()
    assert hashlib.sha256(original).hexdigest()==w.FIT_REPORT_SHA
    assert side['sha256']==w.PAYLOAD_SHA and side['purpose']=='fit_probe_discarded' and side['updates']==1
    assert report['overall_verified'] is False and report['cleanup_verified'] is True
    assert w.PAYLOAD.stat().st_size==751602648 and w.FIT_REPORT.read_bytes()==original
    assert 'torch' not in set(__import__('sys').modules)-before


@pytest.mark.parametrize('case',['completed','both_loads_failed','worker_failure','cleanup_unknown','native_changed','metadata_bad'])
def test_real_main_fake_job_cleanup_and_no_fit_qualification(tmp_path,monkeypatch,capsys,case):
    p=module('run-dfine-windows-checkpoint-diagnostic.py');w=module('diagnose-dfine-windows-checkpoint.py')
    fit=w.fixed_module(w.FIT_PARENT,w.FIT_PARENT_SHA,'_diag_fixture_frozen_fit');runtime=fit.runtime;controls=fit.support()
    from mnc_harness import process_runner,local_gpu_job
    p.ROOT=tmp_path/'run';p.QA=tmp_path/'qa';p.WORKER_SHA=hashlib.sha256(p.WORKER.read_bytes()).hexdigest()
    monkeypatch.setattr(p,'metadata',lambda:(w,fit,runtime,process_runner,local_gpu_job))
    events=[]
    @contextmanager
    def lock(_):p.ROOT.mkdir();events.append('lock');yield;events.append('unlock')
    monkeypatch.setattr(p,'owner_lock',lock)
    monkeypatch.setattr(fit,'support',lambda:controls)
    monkeypatch.setattr(controls,'own_controls',lambda child:{'cpu_count':4,'cpu_affinity_mask':15,'priority_class':'BELOW_NORMAL','priority_class_value':0x4000})
    monkeypatch.setattr(runtime,'host_resources',lambda _:{'available_ram_bytes':20*1024**3,'disk_free_bytes':40*1024**3,'observed_monotonic':p.time.monotonic()})
    monkeypatch.setattr(p.time,'sleep',lambda _:None)
    job='00000000-0000-4000-8000-b5ac832931cc';counter={'poll':0}
    monkeypatch.setattr(p,'uuid4',lambda:UUID(job))
    class Job:
        job=object();evidence={}
        def start(self,args,env,cwd,memory):
            events.append('start');assert args==[str(fit.PYTHON),'-I','-S','-B',str(p.WORKER),'--execute','--source-sha256',p.WORKER_SHA]
            assert memory==8192 and env['CUDA_VISIBLE_DEVICES']==''
            self.evidence={'pid':123,'owner_sid':'S-1-5-21-456','process_created_filetime':777,'job_assigned_before_resume':True,'breakaway_allowed':False}
        def resume(self):
            events.append('resume');cwd=p.ROOT/job
            native={**self.evidence,'cpu_count':4,'job_memory_max_bytes':runtime.JOB_MEMORY_BYTES,'gpu_uuid':None}
            tree={'manifest_sha256':w.MANIFEST_SHA,'actual_all_file_sha256_verified':True}
            leaf={'state':'cpu_checkpoint_diagnostic_completed_not_fit_qualified','original_fit_report_sha256':w.FIT_REPORT_SHA,
                'source_payload_sha256':w.PAYLOAD_SHA,'payload_before':{'sha256':w.PAYLOAD_SHA},'payload_after':{'sha256':w.PAYLOAD_SHA},
                'runtime_prepost':{'before':tree,'after':deepcopy(tree)},'native_controls_before':native,'native_controls_after':deepcopy(native),
                'load_attempts':[{'method':method,'outcome':'failed' if case=='both_loads_failed' else 'loaded','weights_only':True,'map_location':'cpu'} for method in ('path','owned_file_handle')],
                'cuda_initialized_before':False,'cuda_initialized_after':False}
            leaf.update({k:False for k in ('gpu_used','gpu_queried','model_constructed','optimizer_constructed','rng_restored','fit_qualified','training_qualified','performance_qualified','original_payload_or_sidecar_modified','network_used')})
            if case=='native_changed':leaf['native_controls_after']['pid']=124
            if case=='metadata_bad':leaf['load_attempts']=None
            p.write(cwd/'diagnostic-result.json',leaf)
            if case=='worker_failure':p.write(cwd/'diagnostic-failure.json',{'error_code':'dfine_windows_checkpoint_diagnostic_fixture_error'})
        def poll(self):counter['poll']+=1;return None if counter['poll']==1 else (1 if case=='worker_failure' else 0)
        def cleanup(self):
            events.append('cleanup');self.job=None
            return {'cleanup_verified':False,'remaining_processes':None} if case=='cleanup_unknown' else {'cleanup_verified':True,'remaining_processes':0}
    monkeypatch.setattr(process_runner,'_WindowsJob',Job)
    member=local_gpu_job.OwnedJobMember(123,777,'S-1-5-21-456')
    monkeypatch.setattr(local_gpu_job,'observe_job_members',lambda _:(member,))
    good=case in ('completed','both_loads_failed')
    assert p.main(['--execute'])==(0 if good else 1)
    summary=json.loads(capsys.readouterr().out);report=json.loads(Path(summary['path']).read_bytes())
    assert report['overall_verified'] is good and report['fit_qualified'] is report['training_qualified'] is report['performance_qualified'] is False
    assert report['gpu_used'] is report['gpu_queried'] is report['network_used'] is False
    assert events==['lock','start','resume','cleanup','unlock']
    assert report['cleanup_verified'] is (case!='cleanup_unknown')
