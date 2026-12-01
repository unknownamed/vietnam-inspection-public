"""V3 timeout-only byte-stream successor; explicit fake Job/SFTP, no network."""
import ast
from copy import deepcopy
import importlib.util
import json
from pathlib import Path
from types import SimpleNamespace
from uuid import uuid4

import pytest
from mnc_harness import dfine_checkpoint_transfer_v3 as c

PROJECT=Path(__file__).parents[1]


def module(relative):
    p=PROJECT/relative;s=importlib.util.spec_from_file_location('_transfer_v3_'+p.stem.replace('-','_'),p)
    m=importlib.util.module_from_spec(s);s.loader.exec_module(m);return m


def test_frozen_v2_and_base_core_unchanged_v3_core_changes_only_timeout():
    for path,pin in (('mnc_harness/dfine_checkpoint_transfer.py','ca21ebc229ac56ee15f1b8802f37f650766ff35aeefe8cdabc601eeff02f30b1'),
        ('tools/run-dfine-checkpoint-transfer-v2.py','470eaae5a073076312033246518e3d3cd8aa6cc3f8fd499d6a248d9b94afbeec'),
        ('tools/download-dfine-checkpoint-450-v2.py','29746b8254882a01ffc9d85a823ca48a6b4ea633677c1ef8050e029f203521c5')):
        assert c.digest((PROJECT/path).read_bytes())==pin
    before=(PROJECT/'mnc_harness/dfine_checkpoint_transfer.py').read_text(encoding='utf-8')
    after=(PROJECT/'mnc_harness/dfine_checkpoint_transfer_v3.py').read_text(encoding='utf-8')
    assert ast.dump(ast.parse(after.replace('TIMEOUT=300','TIMEOUT=180')),include_attributes=False)==ast.dump(ast.parse(before),include_attributes=False)
    assert (c.TIMEOUT,c.RATE,c.MAX_OBSERVATION_GAP,c.JOB_MEMORY,c.HOST_RESERVE,c.DISK_RESERVE)==(300,16*1024**2,2.,4*1024**3,4*1024**3,16*1024**3)


def test_actual_prior_timeout_and_all_members_socket_absence_metadata_only():
    parent=module('tools/run-dfine-checkpoint-transfer-v3.py');before=parent.FAILED_REPORT.read_bytes();part=c.key(parent.FAILED_PART.stat())
    ctx,fit=parent.metadata();lineage=parent.prior_timeout_lineage()
    assert lineage['prior_elapsed_wall_seconds']==180.21899999999732 and lineage['prior_ssh_close_confirmed'] is None
    assert lineage['partial']['bytes']==650379264 and lineage['partial']['reused'] is False and lineage['fresh_stream_required'] is True
    assert [row['pid'] for row in lineage['posttimeout_local_cleanup']['value']['members']]==[8624,12992]
    assert parent.FAILED_REPORT.read_bytes()==before and c.key(parent.FAILED_PART.stat())==part
    assert ctx['plan']['updates']==450 and fit['sha256']=='7f519b7c93a53a6e182e8f09dd15183eb283b1ae1e8608b9270850bd12082523'
    assert parent.PARENT_TIMEOUT==330 and parent.profile(fit)['timeout_seconds']==300


@pytest.mark.parametrize('change',['no_proof','proof_pin','failed_pin','partial_missing','partial_size','member_alive','tcp_unknown','ssh_promoted'])
def test_wrong_predecessor_facts_block_before_output_or_job(tmp_path,monkeypatch,capsys,change):
    parent=module('tools/run-dfine-checkpoint-transfer-v3.py');local=c.parse(parent.LOCAL_POSTTIMEOUT.read_bytes())
    if change=='no_proof':parent.LOCAL_POSTTIMEOUT_SHA=None
    elif change=='proof_pin':parent.LOCAL_POSTTIMEOUT_SHA='a'*64
    elif change=='failed_pin':parent.FAILED_REPORT_SHA='a'*64
    elif change=='partial_missing':parent.FAILED_PART=tmp_path/'missing.part'
    elif change=='partial_size':parent.FAILED_PART=tmp_path/'wrong.part';parent.FAILED_PART.write_bytes(b'untouched')
    else:
        if change=='member_alive':local['members'][0]['current_pid_alive']=True
        elif change=='tcp_unknown':local['members'][1]['pid_tcp_connection_count']=None
        else:local['remote_ssh_close_confirmed']=True
        parent.LOCAL_POSTTIMEOUT=tmp_path/'controlled-proof.json';raw=c.canonical(local);parent.LOCAL_POSTTIMEOUT.write_bytes(raw);parent.LOCAL_POSTTIMEOUT_SHA=c.digest(raw)
    parent.ROOT=tmp_path/'must-not-create';parent.QA=tmp_path/'no-qa'
    monkeypatch.setattr(parent,'owner_lock',lambda:pytest.fail('no lock or child after rejected evidence'))
    assert parent.main(['--execute'])==2
    assert json.loads(capsys.readouterr().out)['state']=='not_started_or_interrupted'
    assert not parent.ROOT.exists() and not parent.QA.exists()


def test_default_inert_no_model_transport_or_process(monkeypatch,capsys):
    parent=module('tools/run-dfine-checkpoint-transfer-v3.py');worker=module('tools/download-dfine-checkpoint-450-v3.py')
    monkeypatch.setattr(parent,'metadata',lambda:pytest.fail('default must not load evidence/credentials'))
    assert parent.main([])==worker.main([])==0
    assert all(json.loads(line)['state']=='not_executed' for line in capsys.readouterr().out.splitlines())


@pytest.mark.parametrize('elapsed,should_finish',[(210.,True),(331.,False)])
def test_real_owned_parent_uses_330_not_stream300_and_always_cleans(tmp_path,monkeypatch,elapsed,should_finish):
    parent=module('tools/run-dfine-checkpoint-transfer-v3.py');ctx,fit=parent.metadata();lineage=parent.prior_timeout_lineage()
    parent.QA=tmp_path/'qa';parent.QA.mkdir();job=str(uuid4());cwd=tmp_path/job;cwd.mkdir();calls=[]
    monkeypatch.setattr(parent,'metadata',lambda:(ctx,fit));monkeypatch.setattr(parent,'prior_timeout_lineage',lambda:lineage)
    clock={'value':0.,'poll':0}
    monkeypatch.setattr(parent.time,'monotonic',lambda:clock['value']);monkeypatch.setattr(parent.time,'sleep',lambda _:None)
    monkeypatch.setattr(c,'host_resources',lambda _:{'available_ram_bytes':20*1024**3,'disk_free_bytes':40*1024**3,'observed_monotonic':clock['value']})
    class Job:
        job=object();evidence={'pid':123,'owner_sid':'S-1-explicit-fixture','process_created_filetime':77,'job_assigned_before_resume':True,'breakaway_allowed':False}
        def start(self,args,env,folder,memory):
            calls.append('start');assert args[4]==str(parent.WORKER) and env['CUDA_VISIBLE_DEVICES']=='' and memory==4096
            request=c.parse((folder/'request.json').read_bytes());assert request['prior_timeout_lineage']==lineage
            assert request['core_sha256']==c.digest(parent.CORE.read_bytes()) and args[-1]==parent.sha(folder/'request.json')
        def resume(self):calls.append('resume')
        def poll(self):
            clock['poll']+=1
            if clock['poll']==1:clock['value']=elapsed;return None
            return 0
        def cleanup(self):calls.append('cleanup');self.job=None;return {'cleanup_verified':True,'remaining_processes':0}
    member=SimpleNamespace(pid=123,value=lambda:{'pid':123,'owner_sid':'S-1-explicit-fixture','process_created_filetime':77})
    members=SimpleNamespace(observe_job_members=lambda _:(member,),remember_members=lambda history,values:history.update({(123,77):member}))
    controls=SimpleNamespace(environment=lambda _:{},own_controls=lambda _:{'cpu_count':4,'cpu_affinity_mask':15,'priority_class':'BELOW_NORMAL','priority_class_value':0x4000})
    result=parent.execute_owned(job,cwd,ctx,fit,controls,Job,members);report=c.parse(Path(result['path']).read_bytes())
    assert calls==['start','resume','cleanup'] and report['cleanup_verified'] is True and report['remaining_processes']==0
    if should_finish:assert report['exit_code']==0 and 'error_code' not in report
    else:assert report['error_code']=='checkpoint_transfer_private_job_timeout' and 'exit_code' not in report
    assert report['overall_verified'] is False  # No fabricated transfer leaf in this timing-only fixture.


@pytest.mark.parametrize('count,success',[(420,True),(620,False)])
def test_stream_can_finish_after_old_180_while_300_stays_hard_boundary(tmp_path,monkeypatch,count,success):
    fixtures=module('tests/test_dfine_checkpoint_transfer.py');parent=module('tools/run-dfine-checkpoint-transfer-v3.py');ctx=parent.source_metadata()
    class Clock(fixtures.Clock):
        def __init__(self):super().__init__();self.value=0.
    clock=Clock();raw=b'a'*count
    class SlowWire(fixtures.Stream):
        def read(self,n=-1):clock.value+=.5;return super().read(n)
    wire=SlowWire(raw);sftp=fixtures.Sftp(wire);client=SimpleNamespace(open_sftp=lambda:sftp)
    ctx=deepcopy(ctx);ctx['plan']['payload'].update(bytes=count,sha256=c.digest(raw))
    monkeypatch.setattr(c,'CHUNK',1)  # Tiny virtual stream; production chunk constant remains 256KiB.
    if success:
        proof=c.transfer(client,ctx,tmp_path/'ours.part',observe=lambda phase:fixtures.observation(ctx),host_check=lambda _:None,clock=clock,sleep=clock.sleep)
        assert 180<proof['elapsed_seconds']<300 and proof['observed_max_source_check_gap_seconds']<=2
    else:
        with pytest.raises(ValueError,match='deadline_or_observation_gap'):
            c.transfer(client,ctx,tmp_path/'ours.part',observe=lambda phase:fixtures.observation(ctx),host_check=lambda _:None,clock=clock,sleep=clock.sleep)
    assert wire.closed and sftp.closed
