"""Actual local byte/ledger checks with explicit OS/NVML fixtures; no SSH/ML."""
from copy import deepcopy
from dataclasses import asdict
import importlib.util
import io
import json
import os
from pathlib import Path
import stat
import sys
from types import SimpleNamespace
from uuid import uuid4

import pytest

PROJECT=Path(__file__).resolve().parent.parent


def load(path,name):
    spec=importlib.util.spec_from_file_location(name+uuid4().hex,path)
    module=importlib.util.module_from_spec(spec);sys.modules[spec.name]=module;spec.loader.exec_module(module)
    return module


@pytest.fixture
def parent():return load(PROJECT/'tools/run-lab-dfine-dev.py','_dev_parent_')


@pytest.fixture
def collected(parent,tmp_path,monkeypatch):
    fixtures=load(PROJECT/'tests/test_lab_dfine_inference_guard_v2.py','_dev_guard_fixtures_')
    approved=fixtures.approved.__wrapped__(monkeypatch);guard=fixtures.guard
    monkeypatch.setattr(parent,'PYTHON_SHA','1'*64)
    monkeypatch.setattr(parent,'GUARD_SHA','4'*64);monkeypatch.setattr(parent,'TRAIN_CLIENT_SHA','7'*64)
    monkeypatch.setattr(parent,'TRAIN_GUARD_SHA','5'*64);monkeypatch.setattr(parent,'guard_module',lambda:guard)
    cuda=parent.cuda_module();monkeypatch.setattr(parent,'cuda_module',lambda:cuda)
    model=tmp_path/'model/latest.pth';model.parent.mkdir();model.write_bytes(b'explicit synthetic checkpoint bytes, not a Torch archive')
    checkpoint=parent.file_digest(model);approved.sidecar['sha256']=checkpoint
    side=approved.put(approved.approval['checkpoint']['receipt']['path'],approved.sidecar)
    approved.train['durable_checkpoint'].update(sha256=checkpoint,receipt=side)
    approved.train['post_exit_audit']['checkpoint_readback']['sha256']=checkpoint
    approved.train['post_exit_audit']['checkpoint_receipt']['sha256']=side['sha256']
    trained={'report':approved.train,'checkpoint':approved.train['durable_checkpoint'],
        'binding':approved.approval['binding'],'registration':approved.approval['runtime_registration'],'gpu_uuid':fixtures.GPU,
        'context':{'plan':json.loads((PROJECT/'runtime/dfine-development/lab-stage-v2/transfer-plan.json').read_bytes())}}
    monkeypatch.setattr(parent,'DEV_RECEIPT_SHA',parent.digest(parent.canonical(approved.published)))
    dependencies=parent.dependency_preflight()
    context={'guard':guard,'trained':trained,'dev':{'report':approved.dev,'published':approved.published},'parent_dependencies':dependencies}
    folder=tmp_path/fixtures.JOB;folder.mkdir()
    spec,metadata,uploads=parent.make_batch(context,fixtures.RUN,fixtures.JOB,0,folder)
    raw_request=uploads['request.json'];request=parent.parse(raw_request);approval=parent.parse(uploads['inference-approval.json'])
    initial=fixtures.control(spec);post={**approved.post,'job_id':spec.job_id,'guardian_sha256':parent.GUARD_SHA,
        'inference_scope':guard.INFERENCE_SCOPE,'state':'dfine_inference_runtime_postexit_verified',
        'kernel_control_last':json.loads(json.dumps(asdict(initial)))}
    runtime={'registration':trained['registration'],'state':'dfine_inference_worker_complete_pending_guardian_postexit',
        'tree_verification':'full_exact_inventory_and_sha256','file_count':50,'site_bytes':1000000,
        'isolated':True,'no_site':True,'dont_write_bytecode':True,'pth_executed':False,'package_code_imported':True,
        'cuda_allocator_bootstrap_verified':True,'torch_version':trained['registration']['torch_version'],
        'torch_cuda_version':trained['registration']['torch_cuda_version'],'torch_backend':'cuda',
        'loaded_package_origins':{'torch':trained['registration']['root']+'/site/torch/__init__.py'}}
    allocator={'backend':'pytorch_caching_allocator','gpu_uuid':spec.gpu_uuid,'runtime_registration':trained['registration'],
        'inference_scope':guard.INFERENCE_SCOPE,'total_device_bytes':49140*1024**2,'allocator_budget_bytes':12000*1024**2,
        'fraction':min(.25,12000/49140)}
    report=fixtures.clean_report(spec.job_id,parent.GUARD_SHA,spec.gpu_uuid);audit=report['post_exit_audit'];receipt=audit['receipt']
    receipt.update(policy_sha256=spec.policy.fingerprint,unit=spec.unit,worker_exit_code=0,
        remaining_worker_processes=0,remaining_owned_gpu_processes=0,inference_scope=guard.INFERENCE_SCOPE,
        inference_approval_sha256=spec.command.inference_approval_pin[1],evaluation_run_id=fixtures.RUN,batch_index=0,
        dfine_inference_runtime_postexit_verified=True,
        dfine_inference_runtime_postexit={'path':spec.cwd+'/guardian-runtime-postexit.json','sha256':parent.digest(parent.canonical(post))},
        kernel_control_initial=json.loads(json.dumps(asdict(initial))),live_kernel_monitor={'checks':40,'observed_max_gap_seconds':.3},
        admission={'admitted':True,'policy_sha256':spec.policy.fingerprint,'cgroup_readback_sha256':initial.readback_sha256,'gpu_uuid':spec.gpu_uuid})
    audit.update(runtime_receipt=runtime,allocator_receipt=allocator)
    output={'schema_version':1,'checkpoint_sha256':checkpoint,'contract_sha256':guard._TRAIN_CONTRACT,
        'score_floor':.005,'global_nms_iou':.5,'global_top_k':100,'coordinate_system':'normalized_original_xyxy',
        'scores_are_calibrated_probabilities':False,**parent.PRECISION,
        'samples':{r['sample_id']:{'raw_detections':[],'detections':[],'tile_count':12,'image_sha256':r['image_sha256']} for r in request['samples']}}
    documents={'request.json':request,'inference-approval.json':approval,'guard-receipt.json':receipt,
        'runtime-receipt.json':runtime,'allocator-receipt.json':allocator,'guardian-runtime-postexit.json':post,'predictions.json':output}
    artifacts={}
    for name,value in documents.items():
        raw=parent.canonical(value);(folder/name).write_bytes(raw)
        artifacts[name]={'path':spec.cwd+'/'+name,'sha256':parent.digest(raw),'bytes':len(raw)}
    (folder/'predictions-scoring-projection.json').write_bytes(parent.scoring_projection(parent.canonical(output),checkpoint))
    report.update(state='batch_output_and_cleanup_verified',spec=asdict(spec),exit_code=0,execution_attempted=True,
        evaluation_run_id=fixtures.RUN,ssh_connection_closed=True,checkpoint_sha256=checkpoint,metadata_artifacts=metadata,
        artifacts=artifacts,parent_source_sha256=parent.digest(parent.local_bytes(parent.__file__,2*1024**2)),
        source_pins={spec.guardian_path:parent.GUARD_SHA,spec.command.entrypoint:spec.command.entrypoint_sha256},
        artifact_readback={'unit_inactive_before_read':True,'observed_host_pressure_max_gap_seconds':.03,
            'source_pins_unchanged':True,'io_priority_idle_verified':True,'host_pressure_checks':10},parent_dependency_preflight=dependencies)
    report.update(cuda.evaluate_cleanup(audit,spec))
    def retain(name):
        raw=parent.canonical(documents[name]);(folder/name).write_bytes(raw)
        artifacts[name].update(sha256=parent.digest(raw),bytes=len(raw))
    return SimpleNamespace(p=parent,guard=guard,cuda=cuda,report=report,folder=folder,documents=documents,
        context=context,spec=spec,request=request,approval=approval,model=model,checkpoint=checkpoint,retain=retain)


def test_default_cli_is_inert_before_any_admission_or_network(parent,monkeypatch,capsys):
    monkeypatch.setattr(parent,'parent_evidence',lambda:pytest.fail('must stay inert'))
    assert parent.main([])==0
    assert json.loads(capsys.readouterr().out)['metrics'] is None


def test_actual_retained_dev_cpu_proof_is_consumed_before_pending_training(parent):
    value=parent.dev_evidence()
    assert value['report']['job_id']=='00000000-0000-4000-8000-f59f65babf16'
    assert value['published']['sha256_bytes_actually_read']==520881672
    assert value['published']['samples']==175 and value['published']['ground_truth_transferred'] is False
    assert parent.TRAIN_CLIENT_SHA=="64944abc05337424102f0ecd095600f9d9f6a066e29ad208a89b3e98892e5abf"


def test_execute_admission_stays_closed_before_credentials_or_ledger(parent,monkeypatch,capsys,tmp_path):
    monkeypatch.setattr(parent,"TRAIN_POINTER",tmp_path/"missing-qualified-checkpoint.json")
    monkeypatch.setattr(parent,'cuda_module',lambda:pytest.fail('must not connect'))
    monkeypatch.setattr(parent,'EvaluationLedger',lambda *a:pytest.fail('must not allocate a failed execution ledger'))
    assert parent.main(['--execute'])==2
    result=json.loads(capsys.readouterr().out)
    assert result['execution_attempted'] is False and result['metrics'] is None


def test_exact_fp32_request_raw_projection_and_real_typed_cleanup_fixture(collected):
    t=collected;spec,approval=t.p.verify_batch(t.report,t.folder,guard=t.guard,cuda=t.cuda)
    assert spec==t.spec and approval['sample_count']==25
    assert len(t.request['samples'])==25
    assert set(t.request['samples'][0])=={'sample_id','image_path','image_sha256','decoded_pixel_sha256','width','height'}
    raw=t.p.parse((t.folder/'predictions.json').read_bytes());projected=t.p.parse((t.folder/'predictions-scoring-projection.json').read_bytes())
    assert set(raw)-set(projected)==set(t.p.PRECISION)
    assert not any(key in projected for key in t.p.PRECISION)


@pytest.mark.parametrize('fault',['exit_bool','no_execution','ssh_open','unit_active','own_gpu','nvml_incomplete',
    'proc_incomplete','guard_source','policy','worker_pgid','kernel','post_kernel','monitor_gap','live_gap','post_pending',
    'post_rawsha','runtime_site','runtime_nosite','runtime_import_origin','allocator_fraction','readback_pressure','readback_bool',
    'raw_tamper','projection_tamper','request_gt','approval_changed','checkpoint_changed','training_probe'])
def test_verifier_rejects_false_success_or_broken_byte_kernel_nvml_chain(collected,fault):
    t=collected;r=t.report;a=r['post_exit_audit'];d=t.documents
    if fault=='exit_bool':r['exit_code']=False
    if fault=='no_execution':r['execution_attempted']=False
    if fault=='ssh_open':r['ssh_connection_closed']=False
    if fault=='unit_active':a['unit_inactive']=False
    if fault=='own_gpu':a['snapshot']['gpu_processes'].append({'gpu_uuid':t.spec.gpu_uuid,'pid':111,'uid':1015,'start_ticks':200,'used_mib':1})
    if fault=='nvml_incomplete':a['snapshot']['gpu_telemetry_complete']=False
    if fault=='proc_incomplete':a['proc_scan_complete']=False
    if fault=='guard_source':a['receipt']['guardian_sha256']='0'*64;t.retain('guard-receipt.json')
    if fault=='policy':a['receipt']['policy_sha256']='0'*64;t.retain('guard-receipt.json')
    if fault=='worker_pgid':a['receipt']['worker']['pgid']=999;t.retain('guard-receipt.json')
    if fault=='kernel':a['receipt']['kernel_control_initial']['memory_max_bytes']=16*1024**3;t.retain('guard-receipt.json')
    if fault=='post_kernel':d['guardian-runtime-postexit.json']['kernel_control_last']['memory_swap_max_bytes']=1;t.retain('guardian-runtime-postexit.json')
    if fault=='monitor_gap':d['guardian-runtime-postexit.json']['observed_max_monitor_gap_seconds']=.501;t.retain('guardian-runtime-postexit.json')
    if fault=='live_gap':a['receipt']['live_kernel_monitor']['observed_max_gap_seconds']=.501;t.retain('guard-receipt.json')
    if fault=='post_pending':a['receipt']['dfine_inference_runtime_postexit_verified']=None;t.retain('guard-receipt.json')
    if fault=='post_rawsha':a['receipt']['dfine_inference_runtime_postexit']['sha256']='0'*64;t.retain('guard-receipt.json')
    if fault=='runtime_site':d['runtime-receipt.json']['site_bytes']+=1;t.retain('runtime-receipt.json')
    if fault=='runtime_nosite':d['runtime-receipt.json']['no_site']=False;t.retain('runtime-receipt.json')
    if fault=='runtime_import_origin':d['runtime-receipt.json']['loaded_package_origins']['torch']='/usr/local/lib/torch/__init__.py';t.retain('runtime-receipt.json')
    if fault=='allocator_fraction':d['allocator-receipt.json']['fraction']=.001;t.retain('allocator-receipt.json')
    if fault=='readback_pressure':r['artifact_readback']['observed_host_pressure_max_gap_seconds']=2.01
    if fault=='readback_bool':r['artifact_readback']['host_pressure_checks']=True
    if fault=='raw_tamper':(t.folder/'predictions.json').write_bytes(b'{}')
    if fault=='projection_tamper':(t.folder/'predictions-scoring-projection.json').write_bytes(b'{}')
    if fault=='request_gt':d['request.json']['samples'][0]['is_defect']=False;t.retain('request.json')
    if fault=='approval_changed':d['inference-approval.json']['sample_count']=24;t.retain('inference-approval.json')
    if fault=='checkpoint_changed':r['checkpoint_sha256']='0'*64
    if fault=='training_probe':
        target=next(row for path,row in r['metadata_artifacts'].items() if path.endswith('/training-parent-report.json'))
        path=t.folder/target['local_name'];v=t.p.read(path);v['state']='fit_probe_and_cleanup_verified';path.write_bytes(t.p.canonical(v))
    with pytest.raises((ValueError,KeyError,TypeError)):
        t.p.verify_batch(r,t.folder,guard=t.guard,cuda=t.cuda)


@pytest.mark.parametrize('field',list(__import__('mnc_harness.lab_dfine_inference_guard_v2',fromlist=['PRECISION_METADATA']).PRECISION_METADATA))
def test_precision_metadata_cannot_be_removed_or_coerced(collected,field):
    t=collected;raw=t.documents['predictions.json'];raw[field]=None;t.retain('predictions.json')
    with pytest.raises(ValueError):t.p.verify_batch(t.report,t.folder,guard=t.guard,cuda=t.cuda)


def test_concrete_bridge_verifier_binds_all_expected_pins_and_actual_raw_checkpoint(collected):
    from mnc_harness.dfine_evaluation import DfineBatchEvidence,DfineExecutionExpectation
    from mnc_harness.evaluation import FilePin
    t=collected;p=t.p;folder=t.folder
    (folder/'post-exit-audit.json').write_bytes(p.canonical(t.report['post_exit_audit']))
    (folder/'batch-report.json').write_bytes(p.canonical(t.report))
    reg={'checkpoint':{'path':str(t.model),'sha256':t.checkpoint},'runtime_registration':{'sha256':'a'*64},'resource_policy':{'sha256':'b'*64}}
    path=folder/'registration.json';path.write_bytes(p.canonical(reg));registration=FilePin(path=path,sha256=p.file_digest(path))
    def pin(name):return FilePin(path=folder/name,sha256=p.file_digest(folder/name))
    evidence=DfineBatchEvidence(owned_root=folder,request=pin('request.json'),result=pin('predictions-scoring-projection.json'),
        guard_receipt=pin('guard-receipt.json'),post_exit_audit=pin('post-exit-audit.json'),runtime_receipt=pin('runtime-receipt.json'))
    rows={n:{'path':str(getattr(evidence,n).path),'sha256':getattr(evidence,n).sha256} for n in
        ('request','result','guard_receipt','post_exit_audit','runtime_receipt')}
    expected=DfineExecutionExpectation(registration.sha256,p.digest(p.canonical(rows)),evidence.request.sha256,
        evidence.result.sha256,t.checkpoint,t.spec.command.entrypoint_sha256,'a'*64,'b'*64)
    verifier=p.ConcreteDfineExecutionVerifier(registration,{str(folder):p.file_digest(folder/'batch-report.json')})
    proof=verifier.verify_execution(evidence,expected=expected)
    assert proof.worker_pid==proof.worker_pgid==111 and proof.worker_exit_code==0 and proof.remaining_owned_gpu_processes==0
    t.model.write_bytes(b'changed actual checkpoint bytes')
    with pytest.raises(ValueError,match='local_checkpoint_changed'):verifier.verify_execution(evidence,expected=expected)


def test_ledger_os_lock_and_failed_unchanged_replay_preserve_history(parent,tmp_path,monkeypatch):
    monkeypatch.setattr(parent,'QA',tmp_path);identity='a'*64
    with parent.EvaluationLedger(identity) as ledger:
        assert ledger.begin() is True
        job=str(uuid4());ledger.reserve(0,job)
        with pytest.raises(ValueError,match='already_active'):
            with parent.EvaluationLedger(identity):pass
        with pytest.raises(ValueError,match='batch_replay'):ledger.reserve(0,str(uuid4()))
        ledger.value['state']='blocked';ledger.save();before=ledger.path.read_bytes()
    with parent.EvaluationLedger(identity) as ledger:
        with pytest.raises(ValueError,match='prior_attempt'):ledger.begin()
        assert ledger.path.read_bytes()==before and len(ledger.value['batches'])==1


def test_missing_batch_keeps_every_denominator_and_metrics_missing(parent):
    result=parent.incomplete('one_failed_batch',6)
    assert result['metrics'] is result['common_clean_dev'] is result['confidence'] is None
    assert result['full_dev_counts']=={'samples':175,'positive':53,'negative':122,'ground_truth_instances':93}
    assert result['common_clean_counts']=={'samples':157,'positive':35,'negative':122,'ground_truth_instances':59}
    with pytest.raises(ValueError,match='seven_batches'):parent.evaluate_complete({},SimpleNamespace(value={'batches':[{}]*6}))


def test_checkpoint_download_reads_actual_bytes_and_preserves_partial_on_sha_failure(parent,tmp_path,monkeypatch):
    raw=b'synthetic-trained-checkpoint-byte-fixture'*1000
    class ReadStream(io.BytesIO):
        def settimeout(self,seconds):assert seconds==1.5
    class Remote:
        def file(self,*args):return ReadStream(raw)
        def close(self):pass
    client=SimpleNamespace(open_sftp=lambda:Remote())
    cuda=SimpleNamespace(remote_json=lambda *a,**k:{'key':[1,2,1015,0o100600,1,len(raw),3,4]})
    monkeypatch.setattr(parent,'cuda_module',lambda:cuda)
    monkeypatch.setattr(parent.shutil,'disk_usage',lambda path:SimpleNamespace(free=100*1024**3))
    monkeypatch.setattr(parent.time,'sleep',lambda delay:None)
    checkpoint={'path':'/tmp/mnc-harness-1015/'+str(uuid4())+'/training/latest.pth','bytes':len(raw),'sha256':parent.digest(raw)}
    target=tmp_path/'ok/latest.pth';parent.download_checkpoint(client,checkpoint,target)
    assert target.read_bytes()==raw and target.stat().st_nlink==1
    broken=tmp_path/'bad/latest.pth';checkpoint['sha256']='0'*64
    with pytest.raises(ValueError,match='download_sha256'):parent.download_checkpoint(client,checkpoint,broken)
    assert not broken.exists() and broken.with_suffix('.pth.partial').read_bytes()==raw


@pytest.mark.parametrize('exit_code',[0,1])
def test_real_parent_lifecycle_launch_lease_close_and_after_audit_with_explicit_transport_fixture(collected,tmp_path,monkeypatch,exit_code):
    t=collected;p=t.p;cuda=t.cuda;events=[];context=t.context;context['cuda']=cuda
    context['trained']['context'].update(preparation={'preparation_pins':[]},finalizer={},finalizer_report={})
    channel=SimpleNamespace(exec_command=lambda command:events.append('launch'),sendall=lambda raw:events.append('lease'),
        exit_status_ready=lambda:True,recv_exit_status=lambda:exit_code,shutdown_write=lambda:events.append('lease_eof'),
        close=lambda:events.append('channel_closed'))
    transport=SimpleNamespace(is_active=lambda:True,open_session=lambda **kwargs:channel)
    sftp=SimpleNamespace(mkdir=lambda *args,**kwargs:events.append('own_mkdir'),
        file=lambda *args:io.BytesIO(),chmod=lambda *args:None,close=lambda:events.append('sftp_closed'))
    client=SimpleNamespace(get_transport=lambda:transport,open_sftp=lambda:sftp,close=lambda:events.append('ssh_closed'))
    monkeypatch.setattr(cuda,'connect',lambda:client)
    def remote(connection,source,constants=None,**kwargs):
        if source==cuda.SETUP:return {'own_uid':1015,'root':p.ROOT,'python_sha256':p.PYTHON_SHA,
            'python_version':[3,10,12],'isolated':True,'no_site':True}
        if source==cuda.PREFLIGHT:return {'baseline':{'gpus':[{'uuid':t.spec.gpu_uuid}]},'current':{'gpus':[{'uuid':t.spec.gpu_uuid}]}}
        if source==cuda.POST_AUDIT:events.append('fresh_external_audit');return deepcopy(t.report['post_exit_audit'])
        pytest.fail('unexpected remote helper')
    monkeypatch.setattr(cuda,'remote_json',remote)
    monkeypatch.setattr(cuda,'registration_from_preflight',lambda *args:t.guard.LinuxRuntimeRegistration(**context['trained']['registration']))
    monkeypatch.setattr(cuda,'select_gpu',lambda *args:t.spec.gpu_uuid)
    monkeypatch.setattr(p,'download_checkpoint',lambda *args:events.append('checkpoint_bytes_gate'))
    local=p.local_bytes
    monkeypatch.setattr(p,'local_bytes',lambda path,*args,**kwargs:b'explicit synthetic guard' if Path(path)==p.GUARD_SOURCE else local(path,*args,**kwargs))
    folder=tmp_path/'lifecycle'/t.spec.job_id
    def collect(connection,spec,owned):
        events.append('bounded_artifact_readback_then_fresh_audit')
        for name in p.ARTIFACT_LIMITS:(owned/name).write_bytes((t.folder/name).read_bytes())
        return deepcopy(t.report['post_exit_audit']),deepcopy(t.report['artifacts']),deepcopy(t.report['artifact_readback'])
    monkeypatch.setattr(p,'collect_artifacts',collect)
    report=p.run_batch(context,t.report['evaluation_run_id'],0,folder,t.model)
    assert report['cleanup_verified'] is True and report['ssh_connection_closed'] is True
    assert report['state']==('batch_output_and_cleanup_verified' if exit_code==0 else 'batch_failed_or_unverified')
    assert events.index('launch')<events.index('lease')<events.index('lease_eof')<events.index('fresh_external_audit')<events.index('ssh_closed')
    if exit_code==0:assert 'bounded_artifact_readback_then_fresh_audit' in events
    assert report['metrics'] is None


@pytest.mark.parametrize('fault',[None,'hardlink','foreign_uid','public_mode'])
def test_owned_readback_helper_really_reads_fd_bytes_with_explicit_linux_control_facts(collected,monkeypatch,capsys,fault):
    import base64,hashlib,signal,subprocess,time
    t=collected;p=t.p;folder=t.folder
    target=folder/'predictions.json'
    if fault=='hardlink':os.link(target,folder/'untrusted-alias')
    old_lstat,old_fstat,old_read=Path.lstat,os.fstat,Path.read_text
    def copied(info):
        fields=('st_dev','st_ino','st_uid','st_nlink','st_size','st_mtime_ns','st_ctime_ns','st_mode')
        value=SimpleNamespace(**{name:getattr(info,name) for name in fields})
        value.st_uid=1015;value.st_mode=stat.S_IFMT(info.st_mode)|(0o700 if stat.S_ISDIR(info.st_mode) else 0o600)
        if os.name=='nt':value.st_ctime_ns=value.st_mtime_ns
        if info.st_ino==target.stat().st_ino:
            if fault=='foreign_uid':value.st_uid=999
            if fault=='public_mode':value.st_mode=stat.S_IFREG|0o664
        return value
    monkeypatch.setattr(Path,'lstat',lambda path:copied(old_lstat(path)))
    monkeypatch.setattr(os,'fstat',lambda fd:copied(old_fstat(fd)))
    for name,value in [('O_NOFOLLOW',0),('O_NONBLOCK',0),('POSIX_FADV_SEQUENTIAL',2),('POSIX_FADV_DONTNEED',4)]:
        monkeypatch.setattr(os,name,getattr(os,name,value),raising=False)
    monkeypatch.setattr(os,'posix_fadvise',lambda *args:None,raising=False)
    monkeypatch.setattr(signal,'alarm',lambda *args:None,raising=False)
    monkeypatch.setattr(subprocess,'run',lambda *args,**kwargs:SimpleNamespace(stdout='ActiveState=inactive\nLoadState=not-found\n'))
    def text(path,*args,**kwargs):
        if path.as_posix()=='/proc/meminfo':return 'MemAvailable: 83886080 kB\n'
        if path.as_posix()=='/proc/pressure/memory':return 'full avg10=0.00 avg60=0.00 avg300=0.00 total=0\n'
        return old_read(path,*args,**kwargs)
    monkeypatch.setattr(Path,'read_text',text)
    source=p.artifact_readback_source(t.cuda).removeprefix(t.cuda.COMMON)
    namespace={'c':{'cwd':str(folder),'unit':t.spec.unit},'os':os,'pathlib':__import__('pathlib'),'stat':stat,
        'time':time,'json':json,'sys':sys,'hashlib':hashlib,'load_guard':lambda:None,'directory':lambda path:None,
        'io_get':3<<13,'source_pins':lambda:True}
    if fault:
        with pytest.raises(ValueError):exec(compile(source,'<fixed-dev-readback-fixture>','exec'),namespace)
    else:
        exec(compile(source,'<fixed-dev-readback-fixture>','exec'),namespace)
        result=json.loads(capsys.readouterr().out)
        for name,row in result['artifacts'].items():
            raw=base64.b64decode(row['base64']);assert raw==(folder/name).read_bytes() and p.digest(raw)==row['sha256']
        assert result['bytes_per_second_limit']==64*1024**2 and result['host_pressure_checks']>0


def test_training_proof_loads_reviewed_fit_parent_before_spec_reconstruction(collected):
    t=collected;p=t.p;report=deepcopy(t.context['trained']['report']);events=[]
    report['ssh_connection_closed']=True;report['source_pins']={str(p.TRAIN_CLIENT):p.TRAIN_CLIENT_SHA}
    context={'fit_evidence':{'binding':report['expected_binding']}}
    spec=SimpleNamespace(job_id=report['job_id'],gpu_uuid=t.spec.gpu_uuid,guardian_sha256=p.TRAIN_GUARD_SHA,
        policy=SimpleNamespace(max_snapshot_age_seconds=2),command=SimpleNamespace(entrypoint=t.guard.INFERENCE_ENTRYPOINT,
            entrypoint_sha256=t.guard.INFERENCE_WORKER_SHA256,runtime_registration=t.spec.command.runtime_registration))
    def parent_context():events.append('pinned_fit_parent_loaded');return context
    def reconstruct(value,guard):
        assert events==['pinned_fit_parent_loaded'];events.append('spec_reconstructed');return spec
    train=SimpleNamespace(parent_evidence=parent_context,guard_module=lambda:t.guard,reconstruct_spec=reconstruct,
        classify_chunk=lambda *args:(report['state'],report['durable_checkpoint'],'explicit-fixture-normal-deadline'))
    value=p.training_evidence(train,report,t.guard)
    assert value['checkpoint']['updates']==50 and events==['pinned_fit_parent_loaded','spec_reconstructed']


def test_terminal_summary_is_bounded_and_preserves_full_result_on_disk(parent,tmp_path):
    result={'native_policy':{'complete':True,'counts':{'expected_samples':175,'tp':53},'metrics':{'image_recall':1.,'normal_image_fpr':0.},
        'per_image_diagnostics':['x'*10000]*1000},'common_top5':None,'common_clean_dev':None,'binding':{'model_sha256':'a'*64}}
    path=tmp_path/'full-result.json';path.write_bytes(parent.canonical(result));before=path.read_bytes()
    ledger=SimpleNamespace(value={'evaluation_run_id':str(uuid4()),'batches':[{'cleanup_verified':True}]*7})
    summary=parent.result_summary(result,ledger,path)
    assert len(parent.canonical(summary))<4096 and summary['cleanup_verified'] is True
    assert summary['native_policy']['metrics']['image_recall']==1.
    assert path.read_bytes()==before and 'per_image_diagnostics' not in str(summary)


@pytest.mark.parametrize('state,active,accepted',[('paused',None,True),('complete',None,True),('active','own-running-uuid',False),('blocked',None,False)])
def test_training_controller_lock_is_held_before_dev_and_never_changes_training_ledger(parent,tmp_path,state,active,accepted):
    identity='a'*64;path=tmp_path/'runs'/identity/'run.json';path.parent.mkdir(parents=True);path.write_bytes(b'original ledger bytes')
    events=[];job=str(uuid4());report={'job_id':job,'state':'training_chunk_paused_and_cleanup_verified'}
    class Locked:
        value={'state':state,'active_job_id':active,'attempts':[{'job_id':job,'state':report['state']}]}
        def __init__(self,key):assert key==identity
        def __enter__(self):events.append('train_lock_acquired');return self
        def __exit__(self,*args):events.append('train_lock_released')
    train=SimpleNamespace(QA=tmp_path,training_identity=lambda evidence:identity,RunLedger=Locked)
    context={'train':train,'trained':{'report':report,'context':{'fit_evidence':{}}}}
    if accepted:
        with parent.training_idle_lease(context):
            assert events==['train_lock_acquired'];events.append('dev_body')
    else:
        with pytest.raises(ValueError,match='not_quiescent'):
            with parent.training_idle_lease(context):pytest.fail('active training must prevent DEV')
    assert events[-1]=='train_lock_released' and path.read_bytes()==b'original ledger bytes'


def test_actual_parent_dependency_preflight_imports_all_non_ml_components_without_ssh(parent):
    value=parent.dependency_preflight()
    assert value['versions']==parent.PARENT_PACKAGE_VERSIONS and value['ssh_or_ml_executed'] is False
    assert value['provenance_sha256']=='93d624b1c411699c12acd1de77eb98c8aefb608dffcc3d9965aeae060d4360a9'
    assert set(value['origins'])=={'paramiko','bcrypt','cffi','cryptography','invoke','pycparser','nacl','pydantic','PIL.Image'}
    assert 'torch' not in sys.modules


@pytest.mark.parametrize('fault',['version','missing_package','environment','receipt','origin','ml_module'])
def test_dependency_failures_are_rejected_before_execution(parent,tmp_path,monkeypatch,fault):
    if fault=='version':
        original=parent.importlib.metadata.version
        monkeypatch.setattr(parent.importlib.metadata,'version',lambda name:'999' if name=='paramiko' else original(name))
    if fault=='missing_package':
        monkeypatch.setattr(parent.importlib.metadata,'version',lambda name:(_ for _ in ()).throw(parent.importlib.metadata.PackageNotFoundError(name)))
    if fault=='environment':monkeypatch.setattr(sys,'prefix',str(tmp_path))
    if fault=='receipt':
        path=tmp_path/'dependency.json';path.write_bytes(b'{}');monkeypatch.setattr(parent,'PARENT_DEPENDENCY_REPORT',path)
    if fault=='origin':
        original=parent.importlib.import_module
        monkeypatch.setattr(parent.importlib,'import_module',lambda name:SimpleNamespace(__file__=str(tmp_path/'outside.py')) if name=='paramiko' else original(name))
    if fault=='ml_module':monkeypatch.setitem(sys.modules,'torch',SimpleNamespace())
    with pytest.raises((ValueError,ImportError)):parent.dependency_preflight()


def test_missing_import_is_reported_before_any_ssh_admission(parent,monkeypatch,capsys):
    monkeypatch.setattr(parent,'dependency_preflight',lambda:(_ for _ in ()).throw(ImportError('explicit-test-missing-dependency')))
    monkeypatch.setattr(parent,'parent_evidence',lambda:pytest.fail('must not start admission'))
    assert parent.main(['--execute'])==2
    value=json.loads(capsys.readouterr().out)
    assert value['execution_attempted'] is False and value['metrics'] is None and value['error_type']=='ImportError'
