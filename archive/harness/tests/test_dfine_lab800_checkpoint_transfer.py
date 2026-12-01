"""Explicit fake bytes/jobs/audits. Actual origin reads are JSON/source only."""
import ast,hashlib,importlib.util,io,json,stat,sys
from copy import deepcopy
from pathlib import Path
from types import SimpleNamespace
import pytest

ROOT=Path(__file__).resolve().parents[1]
PARENT='tools/run-dfine-lab800-checkpoint-transfer.py'
WORKER='tools/download-dfine-lab800-checkpoint.py'

def module(path,name):
    spec=importlib.util.spec_from_file_location(name,ROOT/path);m=importlib.util.module_from_spec(spec);sys.modules[name]=m;spec.loader.exec_module(m);return m

@pytest.fixture(scope='module')
def actual():
    p=module(PARENT,'_LAB800_actual_metadata_fixture')
    p.CORE_SHA=hashlib.sha256(p.CORE.read_bytes()).hexdigest();p.WORKER_SHA=hashlib.sha256(p.WORKER.read_bytes()).hexdigest()
    x=p.prepare();return SimpleNamespace(p=p,c=p.c,x=x)

def test_default_inert_before_any_evidence_or_transport(monkeypatch,capsys):
    p=module(PARENT,'_LAB800_default_inert');w=module(WORKER,'_LAB800_worker_default')
    monkeypatch.setattr(p,'prepare',lambda:pytest.fail('no preparation/default'))
    assert p.main([])==w.main([])==0
    assert all(json.loads(row)['state']=='not_executed' for row in capsys.readouterr().out.splitlines())

def test_pending_source_registration_closed_before_read(monkeypatch):
    p=module(PARENT,'_LAB800_unregistered')
    monkeypatch.setattr(p,'CORE_SHA',None);monkeypatch.setattr(Path,'read_bytes',lambda _:pytest.fail('closed gate reads no files'))
    with pytest.raises(ValueError,match='registration_pending'):p.prepare()

def test_actual_origin_history_no_payload_Torch_or_native_query(actual):
    x=actual.x;c=actual.c
    assert x['source_checkpoint']['updates']==800 and x['source_checkpoint']['committed_exposures']==12680
    assert x['source_checkpoint']['sha256']==c.PAYLOAD_SHA and x['source_checkpoint']['bytes']==751602840
    assert '/2f13d825-' in x['source_checkpoint']['path'] and '/b62cc615-' not in x['source_checkpoint']['path']
    assert len(x['history']['attempts'])==3 and x['history']['state']=='blocked'
    assert x['source_registration']['Windows_seven_row_history']['sha256']=='0fbaa3ad64857669ba03ca0a7c7f8110765305dc5bccf0214c04cb5a13b6058c'
    assert x['source_registration']['new_CPU_or_generation_qualification_claimed'] is False
    assert x['source_registration']['late_journal_retention_receipt']['sha256']=='6a59216c92c5182f9a0ab7b58493eb998467706a43a2bf804dce998a5828bcd0'
    assert 'torch' not in sys.modules and 'torchvision' not in sys.modules

def test_actual_local_compiled_parent_bootstrap_initializes_contract_before_connect(actual,monkeypatch):
    """Execute real worker+parent+metadata; only native, network and writes fake."""
    import builtins
    p=actual.p;w=module(WORKER,'_LAB800_real_worker_bootstrap')
    job='00000000-0000-4000-8000-072e4e6126bd';cwd=ROOT/'runtime/dfine-lab800-checkpoint-transfer-v1'/job
    request=p.request(actual.x,job);raw=actual.c.canonical(request);saved=[];connected=[]
    real_read=Path.read_bytes;real_exec=builtins.exec
    monkeypatch.setattr(Path,'cwd',classmethod(lambda cls:cwd))
    monkeypatch.setattr(Path,'read_bytes',lambda path:raw if path==cwd/'request.json' else real_read(path))
    flags={name:getattr(sys.flags,name) for name in dir(sys.flags) if not name.startswith('_') and not callable(getattr(sys.flags,name))}
    flags.update(isolated=1,no_site=1,dont_write_bytecode=1);monkeypatch.setattr(sys,'flags',SimpleNamespace(**flags))
    monkeypatch.setattr(sys,'path',list(sys.path))
    def controlled_exec(code,globals=None,locals=None):
        real_exec(code,globals,locals)
        if globals is not None and globals.get('__file__')==str(ROOT/PARENT):
            original=globals['prepare']
            def prepare():
                context=original()  # Real registered cold metadata path.
                c=globals['c'];read=c.read;load=c.load
                c.read=lambda path,*a,**kw:c.canonical({}) if Path(path)==cwd/'owner-context.json' else read(path,*a,**kw)
                c.native_owner=lambda _: {'explicit_native_fixture':True}
                c.write_new=lambda path,value:saved.append((str(path),deepcopy(value)))
                def fixed_load(pair,name):
                    value=load(pair,name)
                    if pair[0]=='tools/run-lab-cuda-smoke.py':
                        def stopped_connect():connected.append(True);raise ValueError('lab800_transfer_explicit_connect_boundary')
                        value.connect=stopped_connect
                    return value
                c.load=fixed_load;return context
            globals['prepare']=prepare
    monkeypatch.setattr(builtins,'exec',controlled_exec)
    assert w.local_download(hashlib.sha256(raw).hexdigest())==1
    assert connected==[True] and len(saved)==1
    assert saved[0][1]['error_code']=='lab800_transfer_explicit_connect_boundary'
    assert saved[0][1]['ssh_connection_closed'] is True and saved[0][1]['remote_cleanup_verified'] is False

@pytest.mark.parametrize('exists',[False,True])
def test_exact_artifact_helper_defines_its_folder_in_frozen_COMMON_scope(actual,capsys,exists):
    """Execute generated suffix; COMMON supplies no preexisting `folder`."""
    w=module(WORKER,'_LAB800_exact_artifact_script');c=actual.c
    cuda=c.load(('tools/run-lab-cuda-smoke.py',actual.x['old'].SOURCES['tools/run-lab-cuda-smoke.py']),'_LAB800_frozen_COMMON_fixture')
    source=w.artifact_source(cuda);assert source.startswith(cuda.COMMON);ast.parse(source)
    raw=w.canonical({'job_id':'explicit-fixture','bytes':3});seen=[]
    class FakePath:
        def __init__(self,value):self.value=str(value)
        def __truediv__(self,name):return FakePath(self.value+'/'+name)
        def exists(self):return exists
    scope={'c':{'cwd':'/tmp/mnc-harness-1015/explicit','artifact_name':'remote-before.json'},'pathlib':SimpleNamespace(Path=FakePath),
        'directory':lambda path:seen.append(('directory',path.value)),
        'content':lambda path,limit:(seen.append(('content',path.value,limit)) or raw),'hashlib':hashlib,'json':json}
    assert 'folder' not in scope
    exec(compile(source[len(cuda.COMMON):],'<exact generated artifact suffix>','exec'),scope)
    result=json.loads(capsys.readouterr().out)
    assert result['missing'] is not exists and seen[0]==('directory','/tmp/mnc-harness-1015/explicit')
    if exists:assert result['value']==json.loads(raw) and result['sha256']==hashlib.sha256(raw).hexdigest()

class Clock:
    value=0.
    def __call__(self):return self.value
    def sleep(self,n):self.value+=n

@pytest.mark.parametrize('change',['none','bytes_changed','identity_changed','short','extra'])
def test_same_open_FD_full_hash_before_and_after_and_rate(change):
    w=module(WORKER,'_LAB800_pure_FD_hash');raw=b'fake-checkpoint-bytes'*20;wire=io.BytesIO(raw);clock=Clock();checks=[]
    key=[1,2,1015,0o100600,1,len(raw),3,4];original=list(key)
    def check():checks.append(1);w.require(key==original,'test_FD_identity_changed')
    expected=hashlib.sha256(raw).hexdigest()
    if change=='short':wire=io.BytesIO(raw[:-1])
    elif change=='extra':wire=io.BytesIO(raw+b'x')
    if change in ('short','extra'):
        with pytest.raises(ValueError):w.hash_open_payload(wire,expected_bytes=len(raw),expected_sha256=expected,check=check,clock=clock,sleep=clock.sleep,rate=100)
        return
    assert w.hash_open_payload(wire,expected_bytes=len(raw),expected_sha256=expected,check=check,clock=clock,sleep=clock.sleep,rate=100)==expected
    assert clock.value>=len(raw)/100 and len(checks)>=3
    if change=='bytes_changed':wire.seek(0);wire.write(b'x')
    elif change=='identity_changed':key[1]+=1
    if change=='none':assert w.hash_open_payload(wire,expected_bytes=len(raw),expected_sha256=expected,check=check,clock=clock,sleep=clock.sleep,rate=100)==expected
    else:
        with pytest.raises(ValueError):w.hash_open_payload(wire,expected_bytes=len(raw),expected_sha256=expected,check=check,clock=clock,sleep=clock.sleep,rate=100)

def observation(c,x):
    return {'source_unit':x['source_unit'],'unit_inactive':True,'cgroup_members':[],'owned_cwd_processes':[],
        'proc_scan_complete':True,'recorded_identities_retired':x['owned_identity_keys'],'metadata':x['metadata'],
        'payload_identity':x['payload_identity'],'payload_stat_key':[2050,58224575,1015,0o100600,1,c.PAYLOAD_BYTES,11,12],
        'source_pins_unchanged':True,'io_priority_idle_verified':True,'remote_cpu_count':4,'remote_nice':19,
        'load_per_cpu':.1,'available_ram_bytes':40*1024**3,'memory_psi_full_avg10':0.,
        'python_stat_key':[1]*8,'python_byte_sha_verified':True,'model_imported':False,'gpu_used':False,'remote_files_modified':False,'processes_signalled':False}

def leaf_fixture(actual):
    p,c,x=actual.p,actual.c,actual.x;job='00000000-0000-4000-8000-18784699ba63'
    audit=json.loads((ROOT/'qa-output/lab-gpu-quiescence-cpu-probe'/ (job+'.json')).read_bytes())['post_exit_audit']
    g=c.load(c.CPU_GUARD,'_LAB800_fixture_CPU_guard');cuda=c.load(('tools/run-lab-cuda-smoke.py',x['old'].SOURCES['tools/run-lab-cuda-smoke.py']),'_LAB800_fixture_transport')
    spec=p.remote_spec(x,job,g,cuda);audit=deepcopy(audit);audit['receipt']['policy_sha256']=spec.policy.fingerprint
    before=observation(c,x['transfer_context']);after=deepcopy(before)
    fd={'state':'owned_FD_fullhash_before_and_after_verified','job_id':job,'source_registration_sha256':c.digest(c.canonical(x['source_registration'])),
        'path':x['source_checkpoint']['path'],'bytes':c.PAYLOAD_BYTES,'sha256_before':c.PAYLOAD_SHA,'sha256_after':c.PAYLOAD_SHA,
        'payload_identity':x['transfer_context']['payload_identity'],'same_open_FD_retained':True,'before_stat_key':before['payload_stat_key'],
        'after_stat_key':after['payload_stat_key'],'rate_limit_bytes_per_second':c.RATE,'checkpoint_deserialized':False,'GPU_used':False,'source_modified':False}
    from dataclasses import asdict
    second=deepcopy(audit);second['observed_monotonic']+=.01;second['snapshot']['observed_monotonic']+=.01
    return {'state':'readonly_LAB800_checkpoint_bytes_verified','ssh_connection_closed':True,'remote_cleanup_verified':True,
        'source_registration':x['source_registration'],'stream':{'before':before,'after':after,'bytes':c.PAYLOAD_BYTES,'sha256':c.PAYLOAD_SHA,
            'sftp_single_stream':True,'rate_limit_bytes_per_second':c.RATE,'host_pressure_checks':3,'observed_max_source_check_gap_seconds':.5,'elapsed_seconds':70.},
        'remote_FD_proof':fd,'remote_guard_job_id':job,'remote_spec':asdict(spec),'remote_audits':[audit,second],
        'published':{'path':x['transfer_context']['plan']['payload']['local_destination'],'sha256':c.PAYLOAD_SHA,'bytes':c.PAYLOAD_BYTES,'identity':[1,2,1,c.PAYLOAD_BYTES,3]},
        'checkpoint_deserialized':False,'model_imported':False,'gpu_used':False,'remote_source_files_modified':False,'training_ledger_modified':False,'binding_migrated':False}

@pytest.mark.parametrize('change',['none','FD_hash','FD_key','FD_not_retained','source_identity','stream_hash','stream_gap','SSH','source_role','bad_remote_policy','one_cleanup','identical_cleanup','bare_cleanup_booleans'])
def test_typed_FD_stream_and_remote_cleanup_gate(actual,change):
    p,c,x=actual.p,actual.c,actual.x;leaf=deepcopy(leaf_fixture(actual))
    if change=='FD_hash':leaf['remote_FD_proof']['sha256_after']='a'*64
    elif change=='FD_key':leaf['remote_FD_proof']['after_stat_key']=[2]*8
    elif change=='FD_not_retained':leaf['remote_FD_proof']['same_open_FD_retained']=False
    elif change=='source_identity':leaf['stream']['after']['payload_identity']['inode']+=1
    elif change=='stream_hash':leaf['stream']['sha256']='b'*64
    elif change=='stream_gap':leaf['stream']['observed_max_source_check_gap_seconds']=2.01
    elif change=='SSH':leaf['ssh_connection_closed']=False
    elif change=='source_role':leaf['binding_migrated']=True
    elif change=='bad_remote_policy':leaf['remote_spec']['policy']['lease_ttl_seconds']=6
    elif change=='one_cleanup':leaf['remote_audits'].pop()
    elif change=='identical_cleanup':leaf['remote_audits'][1]=deepcopy(leaf['remote_audits'][0])
    elif change=='bare_cleanup_booleans':leaf={'remote_cleanup_verified':True,'ssh_connection_closed':True}
    if change=='none':
        assert c.validate_leaf(leaf,x)==leaf['published'];assert p.validate_remote(leaf,x).job_id==leaf['remote_guard_job_id']
    else:
        with pytest.raises((ValueError,KeyError,TypeError)):
            c.validate_leaf(leaf,x);p.validate_remote(leaf,x)

@pytest.mark.parametrize('kind',['bare','failed_verified','cleanup_unknown','remote_unknown'])
def test_failure_owner_clear_requires_retained_two_typed_audits(actual,kind):
    p=actual.p;leaf=deepcopy(leaf_fixture(actual))
    for a in leaf['remote_audits']:
        a['receipt']['state']='worker_failed';a['receipt']['worker_exit_code']=1
    report={'cleanup_verified':True,'remaining_processes':0,'execution_attempted':True,'transfer-failure.json':{'value':leaf}}
    if kind=='bare':report['transfer-failure.json']['value']={'ssh_connection_closed':True,'remote_cleanup_verified':True}
    elif kind=='cleanup_unknown':report['cleanup_verified']=None
    elif kind=='remote_unknown':leaf['remote_audits'][1]['unit_inactive']=False
    assert p.owner_cleanup_authorized(report,actual.x) is (kind=='failed_verified')

@pytest.mark.parametrize('change',['none','native_owner','unknown_cleanup'])
def test_complete_explicit_fake_parent_report_replays_all_layers(actual,tmp_path,monkeypatch,change):
    p,c,x=actual.p,actual.c,actual.x;leaf=deepcopy(leaf_fixture(actual));job=leaf['remote_guard_job_id']
    monkeypatch.setattr(p,'ROOT',tmp_path/'private-transfer')
    native={'pid':123,'owner_sid':'S-1-explicit-fixture','process_created_filetime':77,'cpu_affinity_mask':15,
        'cpu_count':4,'priority_class':'BELOW_NORMAL','job_memory_max_bytes':c.JOB_MEMORY}
    leaf.update(native_controls_before=deepcopy(native),native_controls_after=deepcopy(native))
    report={'state':'LAB800_checkpoint_bytes_and_owned_cleanup_verified','job_id':job,'cwd':str(p.ROOT/job),
        'profile':p.profile(x),'parent_source_sha256':p.sha(Path(p.__file__)),'worker_sha256':p.WORKER_SHA,
        'overall_verified':True,'cleanup_verified':True,'remaining_processes':0,'source_pins_unchanged':True,
        'source_histories_unchanged':True,'job_memory_max_bytes':c.JOB_MEMORY,'job_assigned_before_resume':True,
        'breakaway_allowed':False,'exit_code':0,'elapsed_wall_seconds':480.,'controls':{'cpu_affinity_mask':15,'cpu_count':4,'priority_class':'BELOW_NORMAL'},
        'pid':123,'owner_sid':'S-1-explicit-fixture','process_created_filetime':77,
        'observed_owned_members':[{'pid':123,'owner_sid':'S-1-explicit-fixture','process_created_filetime':77}]}
    if change=='native_owner':leaf['native_controls_after']['owner_sid']='S-1-other'
    elif change=='unknown_cleanup':report['cleanup_verified']=None
    report['transfer-result.json']={'path':str(p.ROOT/job/'transfer-result.json'),'value':leaf,'sha256':c.digest(c.canonical(leaf))}
    original=c.plain
    fake_stat=SimpleNamespace(st_dev=1,st_ino=2,st_nlink=1,st_size=c.PAYLOAD_BYTES,st_mtime_ns=3,st_mode=stat.S_IFREG|0o600)
    monkeypatch.setattr(c,'plain',lambda path:SimpleNamespace(lstat=lambda:fake_stat) if str(path)==leaf['published']['path'] else original(path))
    if change=='none':
        proof=p.validate_success(report,context=x)
        assert proof['published']==leaf['published'] and proof['transfer_elapsed_wall_seconds']==480.
        assert proof['checkpoint_deserialized'] is proof['training_resume_authorized'] is False
    else:
        with pytest.raises(ValueError):p.validate_success(report,context=x)

@pytest.mark.parametrize('elapsed,finished',[(590.,True),(601.,False)])
def test_private_parent_600_deadline_and_always_cleanup(actual,tmp_path,monkeypatch,elapsed,finished):
    p,c,x=actual.p,actual.c,actual.x;p.QA=tmp_path/'qa';p.QA.mkdir();job='00000000-0000-4000-8000-676a3a34ff0f';cwd=tmp_path/job;cwd.mkdir();calls=[]
    clock=Clock();monkeypatch.setattr(p.time,'monotonic',clock);monkeypatch.setattr(p.time,'sleep',lambda _:None)
    monkeypatch.setattr(c,'host_resources',lambda _:{'available_ram_bytes':20*1024**3,'disk_free_bytes':40*1024**3,'observed_monotonic':clock.value})
    class Job:
        job=object();evidence={'pid':123,'owner_sid':'S-1-explicit-fixture','process_created_filetime':77,'job_assigned_before_resume':True,'breakaway_allowed':False}
        def start(self,args,env,folder,memory):
            calls.append('start');assert args[4]==str(p.WORKER) and env['CUDA_VISIBLE_DEVICES']=='' and memory==4096
            assert c.parse((folder/'request.json').read_bytes())['source_registration']==x['source_registration']
        def resume(self):calls.append('resume')
        def poll(self):
            if clock.value==0:clock.value=elapsed;return None
            return 0
        def cleanup(self):calls.append('cleanup');self.job=None;return {'cleanup_verified':True,'remaining_processes':0}
    member=SimpleNamespace(pid=123,value=lambda:{'pid':123,'owner_sid':'S-1-explicit-fixture','process_created_filetime':77})
    members=SimpleNamespace(observe_job_members=lambda _:(member,),remember_members=lambda history,values:history.update({(123,77):member}))
    controls=SimpleNamespace(environment=lambda _:{},own_controls=lambda _:{'cpu_count':4,'cpu_affinity_mask':15,'priority_class':'BELOW_NORMAL','priority_class_value':0x4000})
    report,path=p.execute_owned(job,cwd,x,controls,Job,members)
    assert calls==['start','resume','cleanup'] and report['cleanup_verified'] is True and report['remaining_processes']==0
    assert report['overall_verified'] is False  # Timing fixture supplies no invented byte proof.
    assert ('error_type' not in report) is finished
    if not finished:assert report['error_code']=='lab800_transfer_private_job_timeout'
