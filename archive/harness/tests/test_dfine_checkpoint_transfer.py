"""No network/native processes/models. Real local bytes + fake SFTP/Job seams."""
import ast
from copy import deepcopy
import importlib.util
import io
import json
import os
from pathlib import Path
from types import SimpleNamespace
from uuid import uuid4
import pytest

from mnc_harness import dfine_checkpoint_transfer as c

PROJECT=Path(__file__).parents[1]


def module(name):
    spec=importlib.util.spec_from_file_location('_transfer_test_'+name.replace('-','_'),PROJECT/'tools'/name)
    value=importlib.util.module_from_spec(spec);spec.loader.exec_module(value);return value


@pytest.fixture
def actual():
    return c.expected_context((PROJECT/'runtime/dfine-development/local-windows-source-450-v1/transfer-plan.json').read_bytes(),
        (PROJECT/'qa-output/dfine-observability-generation/00000000-0000-4000-8000-2f522fcf6d72.json').read_bytes(),PROJECT)


def observation(context):
    return {'source_unit':context['source_unit'],'unit_inactive':True,'cgroup_members':[],
        'owned_cwd_processes':[],'proc_scan_complete':True,'recorded_identities_retired':context['owned_identity_keys'],
        'metadata':context['metadata'],'payload_identity':context['payload_identity'],
        'payload_stat_key':[2050,58223654,1015,33152,1,751602840,1,1],
        'source_pins_unchanged':True,'io_priority_idle_verified':True,'remote_cpu_count':4,'remote_nice':19,
        'load_per_cpu':.1,'python_stat_key':[2050,12,0,33261,1,5000000,1,1],'python_byte_sha_verified':True,
        'available_ram_bytes':40*1024**3,'memory_psi_full_avg10':0.,'model_imported':False,'gpu_used':False,
        'remote_files_modified':False,'processes_signalled':False}


def test_actual_fixed450_origin_and_no_mode_invention(actual):
    assert actual['payload_identity']=={'device':2050,'inode':58223654,'mode':'0600','nlink':1,'regular_file':True,'uid':1015}
    assert len(actual['metadata'])==4
    assert actual['source_cgroup'].endswith('/'+actual['source_unit'])
    assert actual['plan']['updates']==450 and actual['plan']['committed_exposures']==7130
    assert actual['plan']['payload_downloaded'] is False
    c.validate_observation(observation(actual),actual)


@pytest.mark.parametrize('which',[0,1])
def test_mutated_original_bytes_do_not_become_new_origin(which):
    raws=[(PROJECT/'runtime/dfine-development/local-windows-source-450-v1/transfer-plan.json').read_bytes(),
          (PROJECT/'qa-output/dfine-observability-generation/00000000-0000-4000-8000-2f522fcf6d72.json').read_bytes()]
    raws[which]+=b' '
    with pytest.raises(ValueError,match='original_plan_or_cpu_report_changed'):c.expected_context(*raws,PROJECT)


@pytest.mark.parametrize('field,value',[
    ('unit_inactive',False),('cgroup_members',[999]),('owned_cwd_processes',[{}]),('proc_scan_complete',None),
    ('recorded_identities_retired',[]),('source_pins_unchanged',False),('remote_cpu_count',3),('remote_nice',0),
    ('available_ram_bytes',True),('available_ram_bytes',31*1024**3),('memory_psi_full_avg10',.50001),
    ('memory_psi_full_avg10',float('nan')),('gpu_used',None),('remote_files_modified',True),('load_per_cpu',.51)])
def test_unknown_or_pressure_observation_holds(actual,field,value):
    item=observation(actual);item[field]=value
    with pytest.raises(ValueError,match='safety_unverified'):c.validate_observation(item,actual)


class Clock:
    def __init__(self):self.value=0.;self.sleeps=[]
    def __call__(self):return self.value
    def sleep(self,v):self.sleeps.append(v);self.value+=v


class Stream(io.BytesIO):
    def __init__(self,raw,clock=None):super().__init__(raw);self.requests=[];self.timeout=None;self.clock=clock
    def settimeout(self,value):self.timeout=value
    def read(self,n=-1):
        self.requests.append(n)
        if self.clock is not None:self.clock.value+=.01
        return super().read(n)


class Sftp:
    def __init__(self,stream):self.stream=stream;self.closed=False;self.opened=[]
    def file(self,path,mode):self.opened.append((path,mode));return self.stream
    def close(self):self.closed=True


def fake_transfer(actual,tmp_path,raw,*,transmitted=None,observe=None,host=None,clock=None):
    ctx=deepcopy(actual);ctx['plan']['payload'].update(bytes=len(raw),sha256=c.digest(raw))
    stream=Stream(raw if transmitted is None else transmitted,clock);sftp=Sftp(stream);client=SimpleNamespace(open_sftp=lambda:sftp)
    part=tmp_path/(uuid4().hex+'.part');clock=clock or Clock()
    result=c.transfer(client,ctx,part,observe=observe or (lambda phase:observation(ctx)),host_check=host or (lambda remaining:None),clock=clock,sleep=clock.sleep)
    return result,part,stream,sftp,ctx


def test_actual_stream_byte_sha_limiter_close_and_exclusive_publish(actual,tmp_path):
    raw=bytes(range(256))*(c.CHUNK//256*3)+b'end';clock=Clock()
    proof,part,stream,sftp,ctx=fake_transfer(actual,tmp_path,raw,clock=clock)
    assert stream.closed and sftp.closed and stream.timeout==1.
    assert max(stream.requests)<=c.CHUNK and sftp.opened==[(actual['plan']['payload']['remote_path'],'rb')]
    assert proof['sha256']==c.digest(raw) and proof['bytes']==len(raw)
    assert clock.value>=len(raw)/c.RATE
    out=tmp_path/'payload.pth';published=c.publish(part,out,proof)
    assert out.read_bytes()==raw and published['identity']==list(c.key(out.stat())) and not part.exists()
    another=tmp_path/'another.part';another.write_bytes(b'other')
    with pytest.raises(FileExistsError):c.publish(another,out,{'part_identity':list(c.key(another.stat())),'bytes':5,'sha256':c.digest(b'other')})
    assert out.read_bytes()==raw


@pytest.mark.parametrize('kind',['short','extra','corrupt'])
def test_stream_mismatch_preserves_partial_and_never_publishes(actual,tmp_path,kind):
    raw=b'abcdef';wire={'short':b'abc','extra':b'abcdefx','corrupt':b'ABCDEF'}[kind]
    stream=Stream(wire);sftp=Sftp(stream);ctx=deepcopy(actual);ctx['plan']['payload'].update(bytes=len(raw),sha256=c.digest(raw))
    part=tmp_path/'failure.part';clock=Clock()
    with pytest.raises(ValueError):c.transfer(SimpleNamespace(open_sftp=lambda:sftp),ctx,part,
        observe=lambda phase:observation(ctx),host_check=lambda remaining:None,clock=clock,sleep=clock.sleep)
    assert part.exists() and stream.closed and sftp.closed and list(tmp_path.iterdir())==[part]


def test_changed_source_identity_after_stream_rejects(actual,tmp_path):
    calls=0
    def observe(phase):
        nonlocal calls
        calls+=1;value=observation(actual)
        if calls>1:value['payload_stat_key'][-1]+=1
        return value
    with pytest.raises(ValueError,match='remote_payload_changed'):fake_transfer(actual,tmp_path,b'a',observe=observe)
    assert len(list(tmp_path.glob('*.part')))==1


def test_pressure_or_interrupt_closes_only_our_stream(actual,tmp_path):
    for failure in (ValueError('checkpoint_transfer_local_disk_reserve_low'),KeyboardInterrupt()):
        stream=Stream(b'a');sftp=Sftp(stream);ctx=deepcopy(actual);ctx['plan']['payload'].update(bytes=1,sha256=c.digest(b'a'));clock=Clock()
        with pytest.raises(type(failure)):
            c.transfer(SimpleNamespace(open_sftp=lambda:sftp),ctx,tmp_path/(uuid4().hex+'.part'),observe=lambda phase:observation(ctx),
                host_check=lambda remaining:(_ for _ in ()).throw(failure),clock=clock,sleep=clock.sleep)
        assert stream.closed and sftp.closed and not stream.requests


def test_local_host_reserves_exact_and_unknown_fail():
    good={'available_ram_bytes':8*1024**3,'disk_free_bytes':c.DISK_RESERVE+100,'observed_monotonic':1.}
    c.check_host(good,remaining=100,admission=True,now=1.)
    for changed in ({**good,'available_ram_bytes':8*1024**3-1},{**good,'disk_free_bytes':c.DISK_RESERVE+99},
                    {**good,'observed_monotonic':-2.},{**good,'available_ram_bytes':True}):
        with pytest.raises(ValueError):c.check_host(changed,remaining=100,admission=True,now=1.)


def test_reserved_failure_cost_cannot_be_retried_or_reset(tmp_path):
    parent=module('run-dfine-checkpoint-transfer.py');index=tmp_path/'attempts.json'
    rows=parent.reserve(index,'a'*64,str(uuid4()));rows['attempts'][0].update(state='failed',elapsed_wall_seconds=12.3)
    parent.save(index,rows);before=index.read_bytes()
    with pytest.raises(ValueError,match='no_retry'):parent.reserve(index,'a'*64,str(uuid4()))
    assert index.read_bytes()==before


@pytest.mark.parametrize('interruption',[OSError('simulated unlink error'),KeyboardInterrupt()])
def test_fault_after_link_retains_two_links_and_blocks_same_attempt(tmp_path,monkeypatch,interruption):
    parent=module('run-dfine-checkpoint-transfer.py');index=tmp_path/'attempt-index.json';job=str(uuid4())
    rows=parent.reserve(index,'f'*64,job);part=tmp_path/'ours.part';destination=tmp_path/'payload.pth';part.write_bytes(b'checkpoint bytes')
    proof={'part_identity':list(c.key(part.stat())),'bytes':part.stat().st_size,'sha256':c.digest(part.read_bytes())}
    original_unlink=Path.unlink
    def fault(path,*args,**kwargs):
        if path==part:raise interruption
        return original_unlink(path,*args,**kwargs)
    monkeypatch.setattr(Path,'unlink',fault)
    with pytest.raises(c.PublicationHold) as caught:c.publish(part,destination,proof)
    assert part.exists() and destination.exists() and part.stat().st_nlink==destination.stat().st_nlink==2
    assert caught.value.publication_hold['state']=='linked_part_unlink_not_confirmed'
    assert caught.value.publication_hold['automatic_deletion_attempted'] is False
    rows['attempts'][0].update(state='checkpoint_transfer_not_qualified',elapsed_wall_seconds=4.2,
        publication_hold=caught.value.publication_hold,cleanup_verified=True)
    parent.save(index,rows);before=index.read_bytes()
    with pytest.raises(ValueError,match='no_retry'):parent.reserve(index,'f'*64,str(uuid4()))
    assert index.read_bytes()==before and destination.read_bytes()==b'checkpoint bytes'


def test_default_invocations_and_closed_fit_never_start_network(capsys):
    parent=module('run-dfine-checkpoint-transfer.py');worker=module('download-dfine-checkpoint-450.py')
    assert parent.main([])==worker.main([])==0
    assert parent.main(['--execute'])==2
    assert 'fresh_windows_fit_not_registered' in capsys.readouterr().out


def test_registered_source_metadata_seam_real_base_exe_dll_and_original_snapshots():
    parent=module('run-dfine-checkpoint-transfer.py');result=parent.source_metadata()
    assert result['plan']['updates']==450 and len(result['metadata'])==4 and parent.FIT_ADMISSION is None
    with pytest.raises(ValueError,match='fresh_windows_fit_not_registered'):parent.metadata()


def test_remote_helper_has_fixed_readonly_recipe_no_payload_hash_or_commands():
    ast.parse(c.REMOTE_OBSERVATION)
    assert "os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK" in c.REMOTE_OBSERVATION
    assert "subprocess.run(['/usr/bin/systemctl','--user','show'" in c.REMOTE_OBSERVATION
    assert 'signal.alarm(4)' in c.REMOTE_OBSERVATION and '32*1024**3' in c.REMOTE_OBSERVATION
    for forbidden in ('chmod(','unlink(','os.kill(','torch','safetensors','pickle','systemctl stop','systemctl start'):
        assert forbidden not in c.REMOTE_OBSERVATION


@pytest.mark.parametrize('failure_mode',['dispatch_error','publication_hold'])
def test_real_main_private_job_dispatch_failure_preserves_cleanup_and_sourceinputs(actual,tmp_path,monkeypatch,failure_mode):
    parent=module('run-dfine-checkpoint-transfer.py');cwd=tmp_path/str(uuid4());cwd.mkdir();qa=tmp_path/'qa';qa.mkdir()
    monkeypatch.setattr(parent,'QA',qa);monkeypatch.setattr(parent,'WORKER_SHA','a'*64);monkeypatch.setattr(parent,'CORE_SHA','b'*64)
    fit={'path':'fixed-fit.json','sha256':'c'*64};monkeypatch.setattr(parent,'metadata',lambda:(actual,fit))
    monkeypatch.setattr(c,'host_resources',lambda _: {'available_ram_bytes':20*1024**3,'disk_free_bytes':40*1024**3,'observed_monotonic':parent.time.monotonic()})
    calls=[]
    class FakeJob:
        def __init__(self):self.job=True;self.evidence={'pid':51,'owner_sid':'S-test','process_created_filetime':123,'job_assigned_before_resume':True,'breakaway_allowed':False}
        def start(self,args,env,folder,memory):
            calls.append((args,env,folder,memory))
            assert args[:4]==[str(parent.PYTHON),'-I','-S','-B'] and env['CUDA_VISIBLE_DEVICES']=='' and memory==4096
            request=c.parse((folder/'request.json').read_bytes())
            assert request['context']==actual and request['fresh_fit_report']==fit
            assert args[-1]==c.digest((folder/'request.json').read_bytes())
        def resume(self):
            if failure_mode=='dispatch_error':raise RuntimeError('untrusted secret must never appear')
            part=cwd/'retained.part';part.write_bytes(b'ours');destination=cwd/'linked.pth';os.link(part,destination)
            hold={'state':'linked_part_unlink_not_confirmed','part_path':str(part),'destination_path':str(destination),
                'expected_sha256':c.digest(b'ours'),'expected_bytes':4,'automatic_deletion_attempted':False}
            c.write_new(cwd/'publication-intent.json',{'state':'publication_not_yet_confirmed','automatic_reconciliation_allowed':False})
            c.write_new(cwd/'transfer-failure.json',{'error_type':'PublicationHold','publication_hold':hold,'ssh_connection_closed':True})
        def poll(self):return 1
        def cleanup(self):calls.append('cleanup');self.job=False;return {'cleanup_verified':True,'remaining_processes':0}
    member=SimpleNamespace(pid=51,value=lambda:{'pid':51,'owner_sid':'S-test','process_created_filetime':123})
    members=SimpleNamespace(observe_job_members=lambda child:(member,),remember_members=lambda history,values:history.update({(51,123):member}))
    controls=SimpleNamespace(environment=lambda _: {},own_controls=lambda _: {'cpu_count':4,'cpu_affinity_mask':15,'priority_class':'BELOW_NORMAL','priority_class_value':0x4000})
    result=parent.execute_owned(cwd.name,cwd,actual,fit,controls,FakeJob,members)
    report=c.parse(Path(result['path']).read_bytes())
    assert calls[-1]=='cleanup' and report['cleanup_verified'] is True and report['remaining_processes']==0
    assert report['overall_verified'] is False and report['error_type']==('RuntimeError' if failure_mode=='dispatch_error' else 'ValueError') and report['elapsed_wall_seconds']>=0
    assert b'untrusted secret' not in Path(result['path']).read_bytes()
    assert (cwd/'owner-context.json').exists() and result['state']=='checkpoint_transfer_not_qualified'
    if failure_mode=='publication_hold':
        assert 'transfer-result.json' not in report and report['transfer-failure.json']['value']['publication_hold']['automatic_deletion_attempted'] is False
        assert (cwd/'retained.part').stat().st_nlink==(cwd/'linked.pth').stat().st_nlink==2


def complete_receipt(actual):
    fit={'path':'fixed-fit.json','sha256':'c'*64};controls={'cpu_count':4,'cpu_affinity_mask':15,'priority_class':'BELOW_NORMAL'}
    identity={'pid':51,'owner_sid':'S-test','process_created_filetime':123}
    native={**identity,**controls,'job_memory_max_bytes':c.JOB_MEMORY}
    leaf={'state':'readonly_checkpoint_bytes_verified','ssh_connection_closed':True,'transfer_plan_sha256':c.PLAN_SHA,
        'source_cpu_report_sha256':c.CPU_REPORT_SHA,'fresh_fit_report':fit,'source_pins_unchanged':True,
        'native_controls_before':native,'native_controls_after':native,
        'checkpoint_deserialized':False,'model_imported':False,'gpu_used':False,'remote_files_modified':False,
        'remote_ledger_modified':False,'local_binding_migrated':False,'processes_signalled':False,
        'stream':{'before':observation(actual),'after':observation(actual),'bytes':c.PAYLOAD_BYTES,'sha256':c.PAYLOAD_SHA,
            'rate_limit_bytes_per_second':c.RATE,'sftp_single_stream':True,'host_pressure_checks':2,
            'observed_max_source_check_gap_seconds':.6,'elapsed_seconds':60.},
        'published':{'path':actual['plan']['payload']['local_destination'],'sha256':c.PAYLOAD_SHA,'bytes':c.PAYLOAD_BYTES}}
    return {**identity,'state':'checkpoint_bytes_transferred_and_cpu_cleanup_verified','overall_verified':True,'cleanup_verified':True,
        'remaining_processes':0,'source_pins_unchanged':True,'parent_source_sha256':'a'*64,'worker_sha256':'b'*64,
        'fresh_fit_report':fit,'controls':controls,'job_memory_max_bytes':c.JOB_MEMORY,'job_assigned_before_resume':True,
        'breakaway_allowed':False,'observed_owned_members':[identity],'exit_code':0,'transfer-result.json':{'value':leaf}}


@pytest.mark.parametrize('mutation',[
    lambda r:r.update(cleanup_verified=None),lambda r:r.update(remaining_processes=False),lambda r:r.update(exit_code=False),
    lambda r:r.update(fresh_fit_report={}),lambda r:r.update(source_pins_unchanged=False),
    lambda r:r.update(observed_owned_members=[{'pid':51,'owner_sid':'foreign','process_created_filetime':123}]),
    lambda r:r['transfer-result.json']['value'].update(ssh_connection_closed=False),
    lambda r:r['transfer-result.json']['value'].update(local_binding_migrated=True),
    lambda r:r['transfer-result.json']['value']['stream'].update(elapsed_seconds=1.),
    lambda r:r['transfer-result.json']['value']['stream'].update(sha256='0'*64),
    lambda r:r['transfer-result.json']['value']['stream']['after'].update(unit_inactive=False),
    lambda r:r['transfer-result.json']['value']['native_controls_after'].update(cpu_count=3),
])
def test_complete_receipt_and_falsified_cleanup_source_or_stream_reject(actual,mutation):
    report=complete_receipt(actual)
    c.validate_receipt(report,actual,parent_sha='a'*64,worker_sha='b'*64,fit_report_pin=report['fresh_fit_report'])
    mutation(report)
    with pytest.raises(ValueError):c.validate_receipt(report,actual,parent_sha='a'*64,worker_sha='b'*64,fit_report_pin={'path':'fixed-fit.json','sha256':'c'*64})
