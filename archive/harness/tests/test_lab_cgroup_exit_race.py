"""Fixed tiny diagnostic parent/worker fixtures only; no SSH or OS processes."""
from copy import deepcopy
from dataclasses import asdict
import importlib.util
import json
from pathlib import Path
import sys
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).parents[1]


def module(name, relative):
    spec = importlib.util.spec_from_file_location(name, ROOT/relative)
    value = importlib.util.module_from_spec(spec); sys.modules[name] = value
    spec.loader.exec_module(value); return value


parent = module('tiny_diagnostic_parent_fixture', 'tools/run-lab-cgroup-exit-race.py')
worker = module('tiny_diagnostic_worker_fixture', 'tools/lab-cgroup-exit-race-fixture.py')


def test_both_default_entrypoints_inert(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(parent, 'QA', tmp_path/'absent')
    monkeypatch.setattr(parent, 'dependencies', lambda: (_ for _ in ()).throw(AssertionError('no connect or pins')))
    monkeypatch.setattr(worker, 'execute', lambda _: (_ for _ in ()).throw(AssertionError('no kernel or process')))
    assert parent.main([]) == worker.main([]) == 0
    assert all(json.loads(line)['state'] == 'not_executed' for line in capsys.readouterr().out.splitlines())
    assert list(tmp_path.iterdir()) == []


def test_source_gate_cannot_load_missing_or_changed_pin():
    with pytest.raises(ValueError, match='source_not_frozen_or_changed'):
        parent.load(parent.GUARD, None, '_never_loaded_missing')
    with pytest.raises(ValueError, match='source_not_frozen_or_changed'):
        parent.load(parent.GUARD, '0'*64, '_never_loaded_changed')


def test_actual_original_cpu_failed_report_is_accepted_only_as_cleaned_failure_evidence():
    cuda = parent.load(parent.CUDA, parent.CUDA_SHA, '_tiny_actual_local_cuda')
    value = parent.prior_evidence(cuda)
    assert value['job_id'] == '00000000-0000-4000-8000-b7f35452c18b'
    assert value['state'] == 'protected_cpu_recovery_failed_or_unverified'
    assert value['post_exit_audit']['receipt']['state'] == 'guardian_evidence_or_worker_failed'
    assert 'worker_exit_code' not in value['post_exit_audit']['receipt']


def test_fixed_protocol_reaps_all_children_queries_only_own_unit_and_records_bounded_result(monkeypatch):
    rows=[]; calls=[]; waited=[]
    times=iter((0, 0, .2, 12.1, 12.2))
    monkeypatch.setattr(worker.time,'monotonic',lambda:next(times))
    monkeypatch.setattr(worker.time,'sleep',lambda _:None)
    monkeypatch.setattr(worker,'save',lambda name,value:rows.append((name,value)))
    def popen(argv,**kwargs):
        calls.append(argv)
        return SimpleNamespace(wait=lambda timeout:(waited.append(timeout) or 0))
    def run(argv,**kwargs):
        assert argv == ['/usr/bin/systemctl','--user','show','own-unit.service','--property=ActiveState,MainPID,ControlGroup']
        assert kwargs['timeout'] == 2 and kwargs['check'] is True
        return SimpleNamespace(stdout=b'ActiveState=active\n')
    monkeypatch.setattr(worker.subprocess,'Popen',popen);monkeypatch.setattr(worker.subprocess,'run',run)
    value=worker.run_protocol('own-unit.service')
    assert value['waves'] == 2 and value['children_reaped'] == 8 and len(waited) == 8
    assert calls == [['/usr/bin/true']]*8
    assert value['own_unit_queries'] == 1 and value['training_qualification_allowed'] is False
    assert rows[-1] == ('protocol-result.json',value)


def test_fixed_protocol_has_wave_cap_even_if_clock_does_not_advance(monkeypatch):
    monkeypatch.setattr(worker.time,'monotonic',lambda:0)
    monkeypatch.setattr(worker.time,'sleep',lambda _:None)
    monkeypatch.setattr(worker,'save',lambda *_:None)
    monkeypatch.setattr(worker.subprocess,'Popen',lambda *a,**k:SimpleNamespace(wait=lambda **_:0))
    monkeypatch.setattr(worker.subprocess,'run',lambda *a,**k:SimpleNamespace(stdout=b''))
    value=worker.run_protocol('owned.service')
    assert value['waves'] == 120 and value['children_reaped'] == 480


def test_worker_failure_keeps_bounded_artifact_without_raw_message(tmp_path,monkeypatch):
    job=tmp_path/'00000000-0000-4000-8000-2304105c0ac8';job.mkdir()
    monkeypatch.chdir(job);monkeypatch.setattr(worker,'BASE',tmp_path)
    rows=[];monkeypatch.setattr(worker,'save',lambda name,value:rows.append((name,value)))
    monkeypatch.setattr(worker,'execute',lambda _:(_ for _ in ()).throw(ValueError('secret server path')))
    assert worker.main(['--execute']) == 2
    assert rows[0][0] == 'protocol-failure.json' and rows[0][1]['error_code'] is None
    assert 'secret' not in json.dumps(rows)


def fake_transport(tmp_path,monkeypatch,*,artifact_failure=False,second_audit_failure=False,complete_nvml=True):
    # The actual source classes and typed cleanup reducer are retained. Only the
    # network, uid/platform observations and short-lived process execution are fake.
    cuda=parent.load(parent.CUDA,parent.CUDA_SHA,'_tiny_transport_cuda')
    guard=parent.load(parent.GUARD,parent.sha(parent.GUARD),'_tiny_transport_guard')
    monkeypatch.setattr(parent,'GUARD_SHA',parent.sha(parent.GUARD))
    monkeypatch.setattr(parent,'WORKER_SHA',parent.sha(parent.WORKER))
    monkeypatch.setattr(parent,'QA',tmp_path)
    # Real retained original failure local gate was exercised separately above.
    monkeypatch.setattr(parent,'prior_evidence',lambda _:None)
    calls=[];uploaded={};closed=[]
    class File:
        def __init__(self,path):self.path=path
        def __enter__(self):return self
        def write(self,raw):uploaded[self.path]=raw
        def __exit__(self,*args):return False
    class Sftp:
        def mkdir(self,path,mode):calls.append(('mkdir',path,mode))
        def file(self,path,mode):assert mode=='wx';return File(path)
        def chmod(self,path,mode):assert mode==0o600
        def close(self):closed.append('sftp')
    class Channel:
        def exec_command(self,text):calls.append(('launch',text))
        def sendall(self,data):assert data==b'lease\n';calls.append(('lease',))
        def exit_status_ready(self):return True
        def recv_exit_status(self):return 1
        def shutdown_write(self):closed.append('lease_eof')
        def close(self):closed.append('channel')
    channel=Channel()
    connection=SimpleNamespace(open_sftp=lambda:Sftp(),get_transport=lambda:SimpleNamespace(open_session=lambda **_:channel),close=lambda:closed.append('ssh'))
    monkeypatch.setattr(cuda,'connect',lambda:connection)
    audit_count=[]
    def remote(client,source,constants=None,**kwargs):
        assert client is connection
        if source==cuda.SETUP:
            return {'own_uid':1015,'root':cuda.ROOT,'python_sha256':cuda.PYTHON_SHA,
                'python_version':[3,10,12],'isolated':True,'no_site':True}
        if source==cuda.POST_AUDIT:
            audit_count.append(1)
            if second_audit_failure and len(audit_count)==2:raise RuntimeError('fresh read unavailable')
            now=100.0;job=constants['job_id']
            return {'receipt':{'job_id':job,'gpu_uuid':None,'worker_cleanup_verified':True,
                'state':'guardian_evidence_or_worker_failed','diagnostic_failure':{'exception_type':'ProcessLookupError',
                    'phase':'live_kernel_read','raw_message_stored':False}},
                'cgroup_members':[],'guardian_identity_absent':True,'unit_inactive':True,
                'source_pins_unchanged':True,'proc_scan_complete':True,'owned_cwd_processes':[],
                'observed_monotonic':now,'snapshot':{'observed_monotonic':now,'boot_id':'fixture',
                    'logical_cpus':64,'load1':1,'memory_available_bytes':80*1024**3,'swap_free_bytes':0,
                    'memory_psi_full_avg10':0,'gpus':[],'gpu_processes':[],
                    'gpu_telemetry_complete':complete_nvml}}
        assert source==parent.artifact_source(cuda)
        if artifact_failure:raise ValueError('fixture metadata unavailable')
        return {'artifacts':{'protocol-phase.json':{'sha256':'a'*64,'bytes':100,
            'value':{'phase':'before_short_lived_children','diagnostic_only':True}}},'diagnostic_only':True,
            'training_qualification_allowed':False,'artifact_errors':[]}
    monkeypatch.setattr(cuda,'remote_json',remote)
    return cuda,guard,calls,uploaded,closed,audit_count


def test_parent_fake_launch_uses_new_types_caps_owned_lease_and_realtyped_cleanup(tmp_path,monkeypatch):
    cuda,guard,calls,uploaded,closed,audits=fake_transport(tmp_path,monkeypatch)
    value=parent.execute(cuda,guard)
    assert value['state']=='tiny_diagnostic_observed' and value['cleanup_verified'] is True
    assert value['ssh_closed'] is True and len(audits)==2
    assert value['protocol_cause_proven_for_prior_attempt'] is False
    assert value['training_qualification_allowed'] is False and value['runtime_payload_hashed'] is False
    spec=value['spec'];assert spec['policy']['mode']=='cpu' and spec['gpu_uuid'] is None
    assert spec['policy']['max_runtime_seconds']==30 and spec['policy']['lease_ttl_seconds']==5
    assert spec['policy']['memory_max_bytes']==8*1024**3 and spec['policy']['host_memory_reserve_bytes']==32*1024**3
    assert spec['command']['arguments']==('--execute','--source-sha256',parent.WORKER_SHA)
    launch=next(row[1] for row in calls if row[0]=='launch')
    assert 'KillMode=control-group' in launch and 'MemorySwapMax=0' in launch and 'OOMScoreAdjust=1000' in launch
    assert closed==['lease_eof','channel','sftp','ssh']
    assert set(Path(p).name for p in uploaded)=={'spec.json','lab_diagnostic_guard.py','lab-cgroup-exit-race-fixture.py'}
    retained=json.loads((tmp_path/(value['job_id']+'.json')).read_text(encoding='utf-8'))
    assert retained['guardian_diagnostic_failure']['phase']=='live_kernel_read'
    assert len(list((tmp_path/value['job_id']).iterdir()))==3


def test_artifact_failure_never_erases_prior_basiccleanup_and_fresh_cleanup_still_runs(tmp_path,monkeypatch):
    cuda,guard,*_,audits=fake_transport(tmp_path,monkeypatch,artifact_failure=True)
    value=parent.execute(cuda,guard)
    assert value['cleanup_verified'] is True and len(audits)==2
    assert value['artifact_error_type']=='ValueError' and value['artifacts'] is None
    assert value['guardian_diagnostic_failure']['exception_type']=='ProcessLookupError'


def test_failed_later_audit_preserves_actual_initial_basic_evidence_without_inventing_new_observation(tmp_path,monkeypatch):
    cuda,guard,*_,audits=fake_transport(tmp_path,monkeypatch,second_audit_failure=True)
    value=parent.execute(cuda,guard)
    assert value['cleanup_verified'] is True and len(audits)==2
    assert value['audit_error_type']=='RuntimeError' and value['post_exit_audit']['observed_monotonic']==100
    assert value['training_qualification_allowed'] is False


def test_cpu_cleanup_missing_actual_nvml_is_unknown_not_zero(tmp_path,monkeypatch):
    cuda,guard,*_=fake_transport(tmp_path,monkeypatch,complete_nvml=False)
    value=parent.execute(cuda,guard)
    assert value['cleanup_verified'] is None and value['state']=='tiny_diagnostic_unverified'
    assert value['reason']=='diagnostic_actual_complete_nvml_required'


def test_claim_prevents_replaying_identical_diagnostic_after_success_or_failure(tmp_path,monkeypatch):
    cuda,guard,calls,*_=fake_transport(tmp_path,monkeypatch)
    parent.execute(cuda,guard);count=len(calls)
    with pytest.raises(FileExistsError):parent.execute(cuda,guard)
    assert len(calls)==count and len(list((tmp_path/'claims').iterdir()))==1
