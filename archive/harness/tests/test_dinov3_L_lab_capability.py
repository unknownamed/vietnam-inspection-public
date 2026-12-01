"""Pure source/byte/proof tests. No SSH, package/model imports, or GPU work."""
import ast,base64,copy,hashlib,importlib.util,json,os,stat,sys
from pathlib import Path
from types import SimpleNamespace
import pytest

PROJECT=Path(__file__).resolve().parents[1]
def module(relative,name):
    p=PROJECT/relative;s=importlib.util.spec_from_file_location(name,p);m=importlib.util.module_from_spec(s);sys.modules[name]=m;s.loader.exec_module(m);return m
def parent():return module('tools/run-lab-dinov3-l-capability.py','_pure_dino_L_parent')
def loader():return module('mnc_harness/dinov3_offline_backbone.py','_pure_dino_L_loader')

def test_default_inert(monkeypatch,capsys):
    p=parent();monkeypatch.setattr(p,'prepare',lambda:pytest.fail('inert path read credentials or assets'))
    assert p.main([])==0 and json.loads(capsys.readouterr().out)['state']=='not_executed'

def test_only_five_G4_guard_definitions_change():
    def defs(path):
        t=ast.parse((PROJECT/path).read_bytes());return {getattr(x,'name',ast.dump(x.targets[0]) if isinstance(x,ast.Assign) else str(i)):ast.dump(x,include_attributes=False) for i,x in enumerate(t.body)}
    a=defs('profiles/dfine-shared-quiescent-v4/mnc_harness/lab_training_guard_v5.py');b=defs('profiles/dinov3-l-capability-v1/mnc_harness/lab_candidate_guard.py')
    assert set(a)==set(b)
    assert {k for k in a if a[k]!=b[k]}=={"Name(id='FIT_PROBE_SCOPE', ctx=Store())",'ReviewedCommand','_quiescence_modules','_quiescence_completion','terminal_pending_completion'}

def test_registered_policy_keeps_all_protection_floors():
    p=parent();g=p.load(p.GUARD,p.GUARD_SHA,'_pure_dino_guard');v=p.policy(g)
    assert (v.cpu_cores,v.memory_max_bytes,v.host_memory_reserve_bytes)==(4,8*1024**3,32*1024**3)
    assert (v.gpu_budget_mib,v.gpu_context_reserve_mib,v.gpu_free_reserve_mib,v.gpu_fraction)==(12000,1024,16384,.25)
    assert (v.lease_ttl_seconds,v.max_memory_psi_full_avg10,v.poll_seconds,v.max_runtime_seconds)==(5,.5,.1,300)

def test_actual_download_metadata_cold_prepare_no_model_or_transport(monkeypatch):
    p=parent();t,c,a,s=p.prepare();monkeypatch.setattr(t['base'],'connect',lambda:pytest.fail('not a live test'))
    assert len(a)==3 and len(s)==11 and t['loader'].FILES['model.safetensors'][0]==1212559808
    assert c['finalizer']['registration']['file_count']==21218
    assert 'torch' not in sys.modules

def test_exact_cpu_spec_is_independent_of_DFINE_run():
    p=parent();t,c,a,s=p.prepare();job='00000000-0000-4000-8000-79ac8a15af62'
    manifest={'schema_version':1,'purpose':'official_DINOv3_L_guarded_asset_receiver_v1','job_id':job,'file_count':3,
        'files':{n:{'bytes':r['bytes'],'sha256':r['sha256']} for n,r in a.items()}}
    spec=p.cpu_spec(t,job,manifest);restored=p.reconstruct(t['cpu_guard'],p.asdict(spec))
    assert p.asdict(spec)==p.asdict(restored) and spec.policy.mode=='cpu' and spec.gpu_uuid is None
    assert spec.command.runtime_registration is None and '72403f40' not in repr(p.asdict(spec))
    assert all('common' not in pin[0] and 'dfine' not in pin[0] for pin in spec.command.readonly_file_pins)

def test_gpu_spec_has_only_small_metadata_and_exact_upload_pin():
    p=parent();t,c,a,s=p.prepare();job='00000000-0000-4000-8000-dabdcd478fca'
    upload={'job_id':'00000000-0000-4000-8000-f929ce70676d','spec':{'cwd':p.ROOT+'/00000000-0000-4000-8000-f929ce70676d'},'explicit_pure_fixture':True}
    inputs=p.gpu_inputs(t,job,upload)
    pre=json.loads((PROJECT/'qa-output/lab-quiescent-cuda-smoke-v4/00000000-0000-4000-8000-c8a66970dcc5.json').read_bytes())['preflight']
    spec=p.gpu_spec(t,job,pre,c,inputs);pins=dict(spec.command.readonly_file_pins)
    assert spec.command.fit_probe_scope==p.SCOPE and spec.policy==p.policy(t['guard'])
    assert not any(n.endswith('.safetensors') for n in pins)
    assert pins[spec.cwd+'/asset-upload-proof.json']==p.digest(p.canonical(upload))
    assert p.reconstruct(t['guard'],p.asdict(spec))==spec

def test_official_config_and_no_remote_code():
    l=loader();v=json.loads((PROJECT/'runtime/dinov3-assets-v1/L-ea8dc2863c51be0a264bab82070e3e8836b02d51/config.json').read_bytes())
    assert l.validate_config(v)==v
    for field,value in [('auto_map',{'x':'remote.code'}),('hidden_size',4096),('num_hidden_layers',40),('patch_size',14)]:
        bad=copy.deepcopy(v);bad[field]=value
        with pytest.raises(ValueError):l.validate_config(bad)

def test_BF16_meta_allocation_precedes_CPU_allocation():
    source=(PROJECT/'mnc_harness/dinov3_offline_backbone.py').read_text('utf-8')
    assert source.index("with torch.device('meta')")<source.index('encoder.to(dtype=torch.bfloat16)')<source.index("encoder.to_empty(device='cpu')")
    assert 'source.get_tensor(name)' in source and 'load_file(' not in source
    assert "set(source.keys())==set(state)" in source and "set(buffers)=={'rope_embeddings.inv_freq'}" in source

def test_retained_FD_hash_and_rate(tmp_path):
    l=loader();path=tmp_path/'asset';raw=b'fixed-L-asset'*100000;path.write_bytes(raw);before=path.stat();calls=[];sleeps=[]
    with path.open('rb') as f:
        v=l.hash_retained(f,path,before,expected_bytes=len(raw),expected_sha256=hashlib.sha256(raw).hexdigest(),monitor=lambda:calls.append(1),clock=lambda:0.,sleep=sleeps.append)
        assert v['stat_key']==list(l.key(before)) and v['bytes']==len(raw)
    assert len(calls)>=4 and sleeps and sum(sleeps)>0

def test_retained_hash_rejects_wrong_SHA_or_size(tmp_path):
    l=loader();path=tmp_path/'asset';path.write_bytes(b'abcdef');before=path.stat()
    for size,pin in [(5,hashlib.sha256(b'abcdef').hexdigest()),(6,'0'*64)]:
        with path.open('rb') as f,pytest.raises(ValueError):
            l.hash_retained(f,path,before,expected_bytes=size,expected_sha256=pin,monitor=lambda:None,clock=lambda:100.,sleep=lambda n:None)

def test_retained_hash_detects_named_inode_replacement(tmp_path,monkeypatch):
    l=loader();path=tmp_path/'asset';path.write_bytes(b'abcdef');before=path.stat();changed=[False];real=Path.lstat
    # Windows forbids replacing this open file. Supply a changed named inode
    # explicitly to exercise the Linux no-follow-FD versus named-path predicate.
    def named(self,*args,**kwargs):
        s=real(self,*args,**kwargs)
        if self==path and changed[0]:
            values={n:getattr(s,n) for n in ('st_dev','st_ino','st_uid','st_mode','st_nlink','st_size','st_mtime_ns','st_ctime_ns')};values['st_ino']+=1;return SimpleNamespace(**values)
        return s
    monkeypatch.setattr(Path,'lstat',named)
    def mutate():changed[0]=True
    with path.open('rb') as f,pytest.raises(ValueError):
        l.hash_retained(f,path,before,expected_bytes=6,expected_sha256=hashlib.sha256(b'abcdef').hexdigest(),monitor=mutate,clock=lambda:0.,sleep=lambda n:None)

class Destination:
    def __init__(self):self.data=bytearray();self.closed=False
    def __enter__(self):return self
    def __exit__(self,*args):self.closed=True
    def settimeout(self,n):assert n==.5
    def set_pipelined(self,v):assert v is False
    def stat(self):return SimpleNamespace(st_uid=1015,st_mode=stat.S_IFREG|0o600,st_size=len(self.data))
    def write(self,b):self.data.extend(b)
    def flush(self):pass
class SFTP:
    def __init__(self):self.dest=Destination()
    def file(self,path,mode):assert path=='/owned/asset.incoming' and mode=='r+b';return self.dest

def test_upload_stream_full_SHA_and_no_pipeline(tmp_path):
    p=parent();raw=b'x'*(p.CHUNK+100);path=tmp_path/'asset';path.write_bytes(raw);sftp=SFTP();checks=[];sleep=[]
    n=p.transfer_stream(sftp,path,'/owned/asset.incoming',len(raw),p.digest(raw),lambda:checks.append(1),clock=lambda:0.,sleep=sleep.append)
    assert n==len(raw) and sftp.dest.data==raw and sftp.dest.closed and len(checks)>=5 and sleep

def test_upload_stream_immediately_stops_when_guard_stops(tmp_path):
    p=parent();path=tmp_path/'asset';path.write_bytes(b'foo');sftp=SFTP()
    def stopped():raise ValueError('simulated_guard_stopped')
    with pytest.raises(ValueError):p.transfer_stream(sftp,path,'/owned/asset.incoming',3,p.digest(b'foo'),stopped)
    assert sftp.dest.data==b'' and sftp.dest.closed

def test_actual_closed_CPU_guard_cleanup_replay_is_typed():
    p=parent();t,c,a,s=p.prepare();path=PROJECT/'runtime/dfine-lab800-checkpoint-transfer-v2/00000000-0000-4000-8000-08054a12103b/transfer-result.json'
    if not path.exists():pytest.skip('local actual CPU receipt is excluded from source delivery')
    leaf=json.loads(path.read_bytes());spec=p.reconstruct(t['cpu_guard'],leaf['remote_spec']);record={'audits':leaf['remote_audits']}
    assert p.typed_audits(t,record,t['cpu_guard'],spec,success=True) is True
    bad=copy.deepcopy(record);bad['audits'][1]['owned_cwd_processes']=[999]
    with pytest.raises(ValueError):p.typed_audits(t,bad,t['cpu_guard'],spec)
    bad=copy.deepcopy(record);bad['audits'][1]['snapshot']['observed_monotonic']=bad['audits'][0]['snapshot']['observed_monotonic']
    with pytest.raises(ValueError):p.typed_audits(t,bad,t['cpu_guard'],spec)

def test_boolean_cleanup_is_never_a_receipt():
    p=parent();t,c,a,s=p.prepare();job='00000000-0000-4000-8000-11a0652f1848';manifest={'job_id':job}
    spec=p.cpu_spec(t,job,manifest)
    with pytest.raises((ValueError,KeyError,TypeError)):p.typed_audits(t,{'audits':[{'cleanup_verified':True},{'cleanup_verified':True}]},t['cpu_guard'],spec)

def test_artifact_actual_bytes_cannot_be_replaced_with_claims():
    p=parent();value={'actual':'CPU fixture'};raw=p.canonical(value);row={'sha256':p.digest(raw),'bytes':len(raw),'raw_base64':base64.b64encode(raw).decode(),'value':value}
    proof={'source_pins_unchanged':True,'artifacts':{'result.json':row}}
    assert p.raw_artifact(proof,'result.json')==value
    for key,replacement in [('sha256','0'*64),('bytes',True),('value',{'actual':'fabricated'})]:
        bad=copy.deepcopy(proof);bad['artifacts']['result.json'][key]=replacement
        with pytest.raises(ValueError):p.raw_artifact(bad,'result.json')

def test_worker_no_GPU_after_finished_marker():
    tree=ast.parse((PROJECT/'tools/lab-dinov3-l-capability.py').read_bytes());fn=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='_run_capability')
    started=False
    for row in fn.body:
        if isinstance(row,ast.Expr) and isinstance(row.value,ast.Call) and isinstance(row.value.func,ast.Name) and row.value.func.id=='write':
            if any(isinstance(a,ast.Constant) and a.value=='quiescence-compute-finished.json' for a in row.value.args):started=True;continue
        if started:
            assert not any(isinstance(n,ast.Attribute) and isinstance(n.value,ast.Name) and n.value.id=='torch' for n in ast.walk(row))
    assert started

def test_worker_hash_phase_is_CPU_only_and_not_false_training_claim():
    source=(PROJECT/'tools/lab-dinov3-l-capability.py').read_text('utf-8')
    assert "loader.verify_retained_after(lease,lambda:pacer.boundary('cpu_maintenance'))" in source
    assert "'candidate_TRAIN_or_accuracy_qualified':False" in source
    assert "'probe_weights_must_not_initialize_full_training':True" in source
    assert "'real_TRAIN_or_DEV_images':0" in source

def test_source_and_generated_helpers_parse_under_LAB_Python310():
    p=parent();t,c,a,s=p.prepare()
    for relative in ['tools/run-lab-dinov3-l-capability.py','tools/lab-dinov3-l-capability.py','mnc_harness/dinov3_offline_backbone.py']:
        ast.parse((PROJECT/relative).read_bytes(),feature_version=(3,10))
    ast.parse(p.artifact_script(t['base'],['receiver-ready.json','receiver-done.json']),feature_version=(3,10))
    ast.parse(p.quiet_artifact_script(t['base']),feature_version=(3,10))
    ast.parse(p.no_worker_audit_script(t['base']),feature_version=(3,10))

@pytest.fixture
def denied_fixture():
    p=parent();t,c,a,s=p.prepare();path=PROJECT/'runtime/dfine-lab800-checkpoint-transfer-v2/00000000-0000-4000-8000-08054a12103b/transfer-result.json'
    if not path.exists():pytest.skip('local immutable CPU receipt is excluded from delivery')
    leaf=json.loads(path.read_bytes());g=t['cpu_guard'];spec=p.reconstruct(g,leaf['remote_spec']);audits=copy.deepcopy(leaf['remote_audits'])
    # Explicit fake denial built from known control/telemetry shapes. No actual
    # historical outcome is changed and this fixture confers no qualification.
    for audit in audits:
        r=audit['receipt'];owner=r['guardian'];r['state']='admission_denied';r['admission']['admitted']=False
        r['admission']['reasons']=['host_memory_reserve_insufficient'];r['owned_identity_keys']=[[owner[k] for k in ('pid','uid','start_ticks')]]
        for name in ('worker','worker_exit_code','worker_returncode_after_owned_cleanup','kernel_control_last'):r.pop(name,None)
        r['remaining_worker_processes']=0;r['remaining_owned_gpu_processes']=0;r['main_popen_reap_events']=[];r['retired_pids']=[]
        for name in ('kernel_control_initial','kernel_control_cleanup'):
            ctl=r[name];ctl['members']=[owner['pid']]
            if 'member_identities' in ctl:ctl['member_identities']=[owner]
            if 'retired_members' in ctl:ctl['retired_members']=[]
            if 'cpu_affinities' in ctl:ctl['cpu_affinities']=[x for x in ctl['cpu_affinities'] if x[0]==owner['pid']]
            if 'nice_values' in ctl:ctl['nice_values']=[x for x in ctl['nice_values'] if x[0]==owner['pid']]
        audit['worker_ready_exists']=False;audit['runtime_receipt']=None;audit['allocator_receipt']=None;audit['cuda_result']=None
        audit['no_worker_artifact_absence']={n:True for n in p.NO_WORKER_MARKERS}
    record={'audits':audits,'execution_attempted':True,'ssh_connection_closed':True,
        'artifacts':{'source_pins_unchanged':True,'artifacts':{}},'explicit_fake_denial':True}
    return p,t,g,spec,record

def test_exact_denied_admission_with_two_fresh_absences_cleans_only_our_guardian(denied_fixture):
    p,t,g,spec,record=denied_fixture
    assert p.typed_audits(t,record,g,spec) is True
    with pytest.raises(ValueError):p.typed_audits(t,record,g,spec,success=True)

@pytest.mark.parametrize('bad', ['SSH_open','lease_unknown','source_changed','guardian_present','member_present','owned_PID_present',
    'no_GPU_telemetry','worker_ready','worker_go','allocator','started_worker','terminal_reap','non_denial','admitted','snapshot_replay','weakened_CPU'])
def test_no_worker_cleanup_never_accepts_unknown_or_started_work(denied_fixture,bad):
    p,t,g,spec,record=denied_fixture;a=record['audits'][1];r=a['receipt']
    if bad=='SSH_open':record['ssh_connection_closed']=False
    elif bad=='lease_unknown':record['lease_close_unverified']=True
    elif bad=='source_changed':a['source_pins_unchanged']=False
    elif bad=='guardian_present':a['guardian_identity_absent']=False
    elif bad=='member_present':a['cgroup_members']=[r['guardian']['pid']]
    elif bad=='owned_PID_present':a['owned_cwd_processes']=[991]
    elif bad=='no_GPU_telemetry':a['snapshot']['gpu_telemetry_complete']=False
    elif bad=='worker_ready':a['worker_ready_exists']=True
    elif bad=='worker_go':a['no_worker_artifact_absence']['worker-go']=False
    elif bad=='allocator':a['allocator_receipt']={'GPU_used':True}
    elif bad=='started_worker':r['worker']=copy.deepcopy(r['guardian'])
    elif bad=='terminal_reap':r['main_popen_reap_events']=[{'wait_completed':True}]
    elif bad=='non_denial':r['state']='worker_failed'
    elif bad=='admitted':r['admission']['admitted']=True
    elif bad=='snapshot_replay':a['snapshot']['observed_monotonic']=record['audits'][0]['snapshot']['observed_monotonic']
    elif bad=='weakened_CPU':r['kernel_control_initial']['cpu_affinities']=[[r['guardian']['pid'],list(range(8))]]
    with pytest.raises((ValueError,KeyError,TypeError)):p.typed_audits(t,record,g,spec)

def test_current_fixed_head_supports_backbone_pin_keyword():
    tree=ast.parse((PROJECT/'mnc_harness/dinov3_detection_candidate.py').read_bytes());fn=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='build_model')
    assert 'backbone_sha256' in [v.arg for v in fn.args.kwonlyargs]

def test_positive_box_supervision_and_both_nonzero_gradients_are_retained():
    for path in ('tools/lab-dinov3-l-capability.py','tools/run-lab-dinov3-l-capability.py'):
        source=(PROJECT/path).read_text('utf-8')
        assert 'actual_positive_box_supervision_required' in source
    worker=(PROJECT/'tools/lab-dinov3-l-capability.py').read_text('utf-8')
    assert "require(float(norm)>0,'actual_nonzero_head_gradient_required')" in worker

@pytest.mark.parametrize('close_ok,no_launch',[(True,False),(False,False),(True,True)])
def test_actual_stage_cleanup_order_uses_closed_SSH_without_fabricating_it(denied_fixture,tmp_path,monkeypatch,close_ok,no_launch):
    p,t,g,spec,fixture=denied_fixture;b=t['base'];events=[];called=[];audits=copy.deepcopy(fixture['audits'])
    monkeypatch.setattr(p,'QA',tmp_path);context=t['old'].parent_evidence(t)
    class Writer:
        def __enter__(self):return self
        def __exit__(self,*args):pass
        def write(self,raw):pass
    class Transfer:
        def mkdir(self,*args,**kwargs):pass
        def file(self,*args,**kwargs):return Writer()
        def chmod(self,*args):pass
        def close(self):events.append('sftp_closed')
    class Channel:
        def exec_command(self,*args):events.append('dispatch')
        def sendall(self,*args):pass
        def exit_status_ready(self):return True
        def recv_exit_status(self):return 1
        def shutdown_write(self):events.append('lease_closed')
        def close(self):events.append('channel_closed')
    class Transport:
        def is_active(self):return True
        def open_session(self,**kwargs):return Channel()
    class Client:
        def open_sftp(self):return Transfer()
        def get_transport(self):return Transport()
        def close(self):
            events.append('SSH_close_attempt')
            if not close_ok:raise OSError('explicit_fake_close_failure')
            events.append('SSH_closed')
    client=Client();counter=[0]
    def remote(client,script,constants=None,**kwargs):
        if script==b.SETUP:
            if no_launch:raise ValueError('explicit_fake_platform_denied_before_dispatch')
            return {'own_uid':1015,'root':p.ROOT,'python_sha256':b.PYTHON_SHA,'python_version':[3,10,12],'isolated':True,'no_site':True}
        if script==b.NO_LAUNCH_AUDIT:
            a=copy.deepcopy(audits[0]);return {'job_id':spec.job_id,'cwd':spec.cwd,'unit':spec.unit,'no_launch_requested':True,
                'resource_admitted':False,'unit_not_found':True,'unit_inactive':True,'owned_cwd_processes':[],
                'proc_scan_complete':True,'source_pins_unchanged':True,'snapshot':a['snapshot'],'observed_monotonic':a['observed_monotonic']}
        if script==b.POST_AUDIT:return copy.deepcopy(audits[0])
        if script==p.no_worker_audit_script(b):
            n=min(counter[0],1);counter[0]+=1;return copy.deepcopy(audits[n])
        assert 'receiver-ready.json' in script
        return copy.deepcopy(fixture['artifacts'])
    original=p.typed_audits
    def typed(t,record,g,spec,**kwargs):
        events.append('typed_cleanup');called.append(record.get('ssh_connection_closed'))
        assert 'SSH_close_attempt' in events
        if close_ok:assert events.index('SSH_closed')<events.index('typed_cleanup')
        return original(t,record,g,spec,**kwargs)
    monkeypatch.setattr(b,'connect',lambda:client);monkeypatch.setattr(b,'remote_json',remote);monkeypatch.setattr(p,'typed_audits',typed)
    record=p.stage_job(t,context,spec,{'lab_guard.py':b'# explicit inert staged source'})
    assert record['ssh_connection_closed'] is close_ok
    if no_launch:
        assert record['execution_attempted'] is False and record['cleanup_verified'] is True and called==[] and 'dispatch' not in events
    else:
        assert record['execution_attempted'] is True and called==[close_ok]
        assert record['cleanup_verified'] is (True if close_ok else None)
        assert len(record['audits'])==2
