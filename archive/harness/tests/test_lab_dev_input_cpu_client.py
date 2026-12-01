"""DEV CPU activation/receipt/replay fixtures only; no SSH/ML/GPU execution."""

from copy import deepcopy
from dataclasses import asdict
import ast
import hashlib
import importlib.util
import io
import json
from pathlib import Path
import sys
from types import SimpleNamespace
from uuid import UUID, uuid4

import pytest


PROJECT = Path(__file__).resolve().parent.parent


def canonical(value):
    return json.dumps(value,sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False).encode()


def pin(raw):
    return hashlib.sha256(raw).hexdigest()


@pytest.fixture
def client():
    spec=importlib.util.spec_from_file_location('_dev_cpu_test_'+uuid4().hex,PROJECT/'tools/check-lab-guardian.py')
    module=importlib.util.module_from_spec(spec);sys.modules[spec.name]=module;spec.loader.exec_module(module)
    return module


@pytest.fixture
def transfer(client,tmp_path,monkeypatch):
    plan=json.loads((PROJECT/'runtime/dfine-development/dev175-v1/transfer-plan.json').read_bytes())
    files={r['relative_path']:{'bytes':r['bytes'],'sha256':r['sha256'],'mode':r['mode']} for r in plan['files']}
    inventory=dict(schema_version=1,purpose='fixed_dfine_uploaded_dev_inputs_inventory_v1',root=client.DEV_ROOT,
        owner_uid=1015,transfer_plan_sha256=client.DEV_PLAN_SHA,files=files,file_count=184,total_bytes=520881672)
    owner=dict(schema_version=1,kind='fixed_dfine_dev_input_upload',root=client.DEV_ROOT,owner_uid=1015,
        transfer_plan_sha256=client.DEV_PLAN_SHA,source_sha256=client.DEV_UPLOADER_SHA,
        inventory_sha256=client.DEV_INVENTORY_SHA,file_count=184,total_bytes=520881672)
    attempt=str(uuid4());folder=tmp_path/'qa-output/dfine-dev-input-upload';folder.mkdir(parents=True)
    completed={name:dict(kind='commit',relative_path=name,bytes=r['bytes'],expected_sha256=r['sha256'],
        local_stream_sha256=r['sha256'],remote_sha256_verified=False,
        remote_identity=dict(uid=1015,size=r['bytes'],nlink=1)) for name,r in files.items()}
    report=dict(attempt_id=attempt,state='upload_complete_awaiting_guarded_verification',root=client.DEV_ROOT,
        owner_uid=1015,source_sha256=client.DEV_UPLOADER_SHA,transfer_plan_sha256=client.DEV_PLAN_SHA,
        file_count=184,total_bytes=520881672,inventory=inventory,inventory_sha256=client.DEV_INVENTORY_SHA,
        owner=owner,owner_sha256=client.DEV_OWNER_SHA,completed=completed,
        ssh_connection_closed=True,sftp_connection_closed=True,remote_sha256_verified=False,model_loaded=False,
        gpu_used=False,ground_truth_transferred=False,qualified_for_final=False,physical_identity_verified=False,
        exposed_development_inputs=True,upload_result=dict(state='upload_complete_awaiting_guarded_verification',
            file_count=184,total_bytes=520881672,remote_sha256_verified=False))
    pointer=dict(attempt_id=attempt,source_sha256=client.DEV_UPLOADER_SHA,transfer_plan_sha256=client.DEV_PLAN_SHA)
    path=folder/(attempt+'.json')
    def write():
        path.write_bytes(canonical(report));pointer['report_sha256']=pin(path.read_bytes())
        (folder/'transfer-status.json').write_bytes(canonical(pointer))
    write();reviewed=client.reviewed_cuda_client();old_hash=client.hash_file
    monkeypatch.setattr(client,'PROJECT',tmp_path)
    monkeypatch.setattr(client,'reviewed_cuda_client',lambda:reviewed)
    monkeypatch.setattr(client,'hash_file',lambda path:client.DEV_UPLOADER_SHA if Path(path)==tmp_path/'tools/upload-dfine-dev-inputs.py' else old_hash(path))
    return SimpleNamespace(client=client,report=report,pointer=pointer,path=path,folder=folder,write=write)


def test_exact_transfer_and_source_inventory_owner_pass(transfer):
    assert transfer.client.dev_input_transfer_evidence()==transfer.report


@pytest.mark.parametrize('fault',['running','ssh','sftp','source','plan','owner','inventory','completed_missing',
    'stream_sha','remote_uid','remote_size','false_remote_sha','gt','final','physical','original_bytes'])
def test_incomplete_changed_or_labelled_transfer_never_activates(transfer,fault):
    t=transfer;r=t.report
    if fault=='running':r['state']='connected_owned_transfer'
    if fault=='ssh':r['ssh_connection_closed']=None
    if fault=='sftp':r['sftp_connection_closed']=False
    if fault=='source':r['source_sha256']='0'*64
    if fault=='plan':r['transfer_plan_sha256']='0'*64
    if fault=='owner':r['owner']['source_sha256']='0'*64
    if fault=='inventory':next(iter(r['inventory']['files'].values()))['bytes']+=1
    if fault=='completed_missing':r['completed'].pop(next(iter(r['completed'])))
    if fault=='stream_sha':next(iter(r['completed'].values()))['local_stream_sha256']='0'*64
    if fault=='remote_uid':next(iter(r['completed'].values()))['remote_identity']['uid']=999
    if fault=='remote_size':next(iter(r['completed'].values()))['remote_identity']['size']=0
    if fault=='false_remote_sha':r['remote_sha256_verified']=True
    if fault=='gt':r['ground_truth_transferred']=True
    if fault=='final':r['qualified_for_final']=True
    if fault=='physical':r['physical_identity_verified']=True
    t.write()
    if fault=='original_bytes':t.path.write_bytes(t.path.read_bytes()+b' ')
    with pytest.raises(ValueError):t.client.dev_input_transfer_evidence()


def test_real_fixed_cpu_input_set_and_dependencies_are_pinned(client):
    cwd='/tmp/mnc-harness-1015/'+str(uuid4())
    extra,pins,args=client.dev_input_job_files(cwd,{'python_sha256':'a2f33a6e006989270f4340528eb61f8f97366e00a5d1b602ac8672ea44fc56ae'})
    assert len(extra)==2 and len(pins)==4
    assert dict(pins)[client.DEV_ROOT+'/.upload-owner.json']==client.DEV_OWNER_SHA
    assert dict(pins)[client.DEV_ROOT+'/.transfer/inventory.json']==client.DEV_INVENTORY_SHA
    assert args==('--execute','--plan',cwd+'/transfer-plan.json','--plan-sha256',client.DEV_PLAN_SHA,
        '--source-sha256',client.DEV_VERIFIER_SHA,'--python-sha256','a2f33a6e006989270f4340528eb61f8f97366e00a5d1b602ac8672ea44fc56ae')
    with pytest.raises(ValueError):client.dev_input_job_files(cwd,{'python_sha256':'0'*64})


def test_post_audit_reads_exact_published_body_then_actual_nvml_protocol(client,monkeypatch):
    metadata=dict(dev_input_verification_result={'guard_job_id':'new'},dev_input_verification_receipt={'guard_job_id':'old'},
        dev_input_verification_receipt_sha256='f'*64)
    calls=[];constants={'owned_uuid':'fixture'}
    module=SimpleNamespace(COMMON='fixed-common\n',POST_AUDIT='actual-fixed-post-audit',audit_constants=lambda spec:constants)
    def remote(connection,source,value,**kwargs):
        calls.append((source,value));return deepcopy(metadata if len(calls)==1 else {'receipt':{},'snapshot':{'gpu_telemetry_complete':True}})
    module.remote_json=remote
    monkeypatch.setattr(client,'reviewed_cuda_client',lambda:module)
    result=client.dev_input_post_audit(object(),object())
    assert result['dev_input_verification_receipt']['guard_job_id']=='old'
    assert 'dev-input-verification-result.json' in calls[0][0] and 'json.loads(raw)' in calls[0][0]
    assert calls[1]==(module.POST_AUDIT,constants)


@pytest.fixture
def completion(client,monkeypatch):
    reviewed=client.reviewed_cuda_client();job=str(uuid4());cwd='/tmp/mnc-harness-1015/'+job
    python='a2f33a6e006989270f4340528eb61f8f97366e00a5d1b602ac8672ea44fc56ae'
    with monkeypatch.context() as local:
        local.setattr(client,'PROJECT',PROJECT)
        extra,pins,args=client.dev_input_job_files(cwd,{'python_sha256':python})
    spec=client.JobSpec(job_id=job,approved_root='/tmp/mnc-harness-1015',cwd=cwd,own_uid=1015,
        guardian_path=cwd+'/lab_guard.py',guardian_sha256='3a7e2ba6cc694620ab6cd3c712ff5301a22ca15197e46cad21d7597c36a20659',
        command=client.ReviewedCommand(python_executable='/usr/bin/python3.10',python_sha256=python,
            entrypoint=cwd+'/verify-dfine-dev-inputs.py',entrypoint_sha256=client.DEV_VERIFIER_SHA,
            review_ref='explicit-fixture-only',arguments=args,readonly_file_pins=pins),
        policy=client.GuardPolicy(shared_authorized_ref='explicit-fixture',mode='cpu',max_runtime_seconds=900,lease_ttl_seconds=15))
    result=dict(schema_version=1,state='dfine_dev_inputs_full_sha256_verified',root=client.DEV_ROOT,owner_uid=1015,
        guard_job_id=job,source_sha256=client.DEV_VERIFIER_SHA,python_sha256=python,
        integrity_helper_sha256='26febd704ffd52fa1f332d3a52a4b0efea9172387886f762c0f114eb0362a22a',
        transfer_plan_sha256=client.DEV_PLAN_SHA,inventory_sha256=client.DEV_INVENTORY_SHA,upload_owner_sha256=client.DEV_OWNER_SHA,
        uploader_source_sha256=client.DEV_UPLOADER_SHA,file_count=184,total_bytes=520881672,sha256_bytes_actually_read=520881672,
        expected_files_fingerprint=client.DEV_FILES_SHA,actual_files_fingerprint=client.DEV_FILES_SHA,
        full_inventory_and_sha256_verified=True,package_code_imported=False,model_loaded=False,gpu_used=False,
        model_ready=None,gpu_ready=None,ground_truth_transferred=False,qualified_for_final=False,physical_identity_verified=False,
        exposed_development_inputs=True,source_manifest_sha256=client.DEV_SOURCE_MANIFEST_SHA,samples=175,batches=7,batch_size=25,
        hash_io_policy=dict(bytes_per_second=64*1024**2,cache_advice='SEQUENTIAL_and_per_chunk_DONTNEED',advisory_only=True),
        io_priority={'fixture':True},memory_trace={'fixture':True})
    published=deepcopy(result);sha=pin(canonical(published));result['verification_receipt_sha256']=sha
    # A retained actual historical observation supplies complete typed shape.
    # This is synthetic current-job cleanup evidence, not a new live proof.
    historical=json.loads((PROJECT/'qa-output/lab-guard/00000000-0000-4000-8000-4c8b1c65c5e6.json').read_bytes())
    audit=deepcopy(historical['post_exit_audit'])
    audit.update(dev_input_verification_result=result,dev_input_verification_receipt=published,
                 dev_input_verification_receipt_sha256=sha)
    audit['receipt'].update(job_id=job,gpu_uuid=None,guardian_sha256=spec.guardian_sha256,policy_sha256=spec.policy.fingerprint)
    report=dict(scenario='verify_dfine_dev_inputs',job_id=job,exit_code=0,cleanup_verified=True,ssh_connection_closed=True,
        spec=asdict(spec),post_exit_audit=audit)
    monkeypatch.setattr(client,'reviewed_cuda_client',lambda:reviewed)
    return SimpleNamespace(client=client,report=report,result=result,published=published,spec=spec,audit=audit)


def test_full_typed_completion_passes_and_preserved_publication_can_have_prior_job(completion):
    t=completion;assert t.client.validate_dev_input_completion(t.report)
    t.published.update(guard_job_id=str(uuid4()),memory_trace={'prior':True},io_priority={'prior':True})
    sha=pin(canonical(t.published));t.result['verification_receipt_sha256']=sha
    t.audit['dev_input_verification_receipt_sha256']=sha
    assert t.client.validate_dev_input_completion(t.report)


@pytest.mark.parametrize('field,bad',[('full_inventory_and_sha256_verified',1),('samples',True),('batches',True),
    ('batch_size',True),('ground_truth_transferred',0),('qualified_for_final',True),('physical_identity_verified',True),
    ('exposed_development_inputs',1),('source_manifest_sha256','0'*64),('file_count',183),('total_bytes',1),
    ('sha256_bytes_actually_read',0),('actual_files_fingerprint','0'*64),('upload_owner_sha256','0'*64),
    ('source_sha256','0'*64),('uploader_source_sha256','0'*64),('model_loaded',True),('gpu_used',True)])
def test_typed_complete_byte_role_and_source_contract_cannot_be_relabelled(completion,field,bad):
    completion.result[field]=bad
    with pytest.raises(ValueError):completion.client.validate_dev_input_completion(completion.report)


@pytest.mark.parametrize('fault',['no_flag','unit_active','guardian_present','source_pins','proc_scan','nvml_unknown',
    'nvml_incomplete','exitbool','ssh','body_changed','body_sha','wrong_policy','readonly_missing','wrong_args','audit_only'])
def test_actual_cleaned_kernel_and_publication_proofs_are_required(completion,fault):
    t=completion
    if fault=='no_flag':t.report['cleanup_verified']=None
    if fault=='unit_active':t.audit['unit_inactive']=False
    if fault=='guardian_present':t.audit['guardian_identity_absent']=False
    if fault=='source_pins':t.audit['source_pins_unchanged']=False
    if fault=='proc_scan':t.audit['proc_scan_complete']=False
    if fault=='nvml_unknown':
        # CPU still requires the same genuinely complete typed audit input.
        t.audit['snapshot']['gpu_processes']=[{'not':'a typed process'}]
    if fault=='nvml_incomplete':t.audit['snapshot']['gpu_telemetry_complete']=False
    if fault=='exitbool':t.report['exit_code']=False
    if fault=='ssh':t.report['ssh_connection_closed']=False
    if fault=='body_changed':t.published['qualified_for_final']=True
    if fault=='body_sha':t.audit['dev_input_verification_receipt_sha256']='0'*64
    if fault=='wrong_policy':t.report['spec']['policy']['max_runtime_seconds']=901
    if fault=='readonly_missing':t.report['spec']['command']['readonly_file_pins']=t.report['spec']['command']['readonly_file_pins'][:-1]
    if fault=='wrong_args':t.report['spec']['command']['arguments']=['--other']
    if fault=='audit_only':t.report['audit_only']=True
    with pytest.raises((ValueError,TypeError)):t.client.validate_dev_input_completion(t.report)


def test_pointer_promotes_only_saved_qualified_uuid_and_preserves_conflict(completion,tmp_path,monkeypatch):
    t=completion;monkeypatch.setattr(t.client,'PROJECT',tmp_path)
    filename=tmp_path/'qa-output/lab-guard'/(t.report['job_id']+'.json');filename.parent.mkdir(parents=True)
    filename.write_bytes(canonical(t.report))
    with pytest.raises(ValueError):t.client.publish_dev_input_success(t.report,filename)
    t.report['dev_input_verification_verified']=True;filename.write_bytes(canonical(t.report))
    pointer=t.client.publish_dev_input_success(t.report,filename);original=pointer.read_bytes()
    assert json.loads(original)['original_report_sha256']==pin(filename.read_bytes())
    assert t.client.publish_dev_input_success(t.report,filename)==pointer
    t.report['extra_current_report_fact']=True;filename.write_bytes(canonical(t.report))
    with pytest.raises(ValueError,match='pointer preserved'):t.client.publish_dev_input_success(t.report,filename)
    assert pointer.read_bytes()==original


def test_recorded_stage_never_replays_failed_or_unqualified_dev(completion,tmp_path,monkeypatch):
    t=completion;monkeypatch.setattr(t.client,'PROJECT',tmp_path)
    folder=tmp_path/'qa-output/lab-guard';folder.mkdir(parents=True)
    path=folder/(t.report['job_id']+'.json');old_hash=t.client.hash_file
    monkeypatch.setattr(t.client,'hash_file',lambda p:t.client.DEV_VERIFIER_SHA if Path(p)==tmp_path/'tools/verify-dfine-dev-inputs.py' else old_hash(p))
    for flag,expected in ((None,False),(True,True)):
        t.report['dev_input_verification_verified']=flag;path.write_bytes(canonical(t.report))
        decision=t.client.recorded_stage('verify_dfine_dev_inputs')
        assert decision['executed'] is False and decision['successful'] is expected
    t.result['full_inventory_and_sha256_verified']=False;path.write_bytes(canonical(t.report))
    assert t.client.recorded_stage('verify_dfine_dev_inputs')['successful'] is False


def test_existing_train_patch_handlers_are_identical_to_actual_frozen_snapshot(client):
    prior=json.loads((PROJECT/'qa-output/lab-guard/00000000-0000-4000-8000-2a5b54280b89.json').read_bytes())
    path=Path(prior['local_source_snapshot'])/'check-lab-guardian.py'
    assert pin(path.read_bytes())==prior['client_source_sha256']
    defs=lambda raw:{n.name:n for n in ast.parse(raw).body if isinstance(n,ast.FunctionDef)}
    before=defs(path.read_text(encoding='utf-8'));after=defs(Path(client.__file__).read_text(encoding='utf-8'))
    for name in ('remote_json','reviewed_cuda_client','asset_transfer_evidence','asset_post_audit',
                 'validate_asset_completion','patch_post_audit','validate_patch_completion'):
        assert ast.dump(before[name])==ast.dump(after[name]),name


def test_actual_main_dev_path_only_stages_tiny_inputs_and_uses_pinned_connect_and_typed_cleanup(transfer,completion,monkeypatch):
    """Execute main with explicit fake transport, real local pins and validation.

    No SSH object or GPU/model is constructed. Historical typed observation is
    a synthetic cleanup fixture; the remote byte hash result is fixture-only.
    """
    t=transfer;c=t.client;fixture=completion
    root=c.PROJECT;job=fixture.report['job_id'];calls=[];remote_files={}
    for relative in ('mnc_harness/lab_guard.py','tools/verify-dfine-dev-inputs.py',
        'tools/finalize-lab-runtime-permissions.py','runtime/dfine-development/dev175-v1/transfer-plan.json'):
        target=root/relative;target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes((PROJECT/relative).read_bytes())
    key=b'explicit-synthetic-server-public-key'
    (root/'qa-output/lab-resource-inventory.json').write_bytes(canonical({'server_public_key_sha256':pin(key)}))
    class RemoteFile(io.StringIO):
        def __init__(self,path):super().__init__();self.path=path
        def __exit__(self,*args):remote_files[self.path]=self.getvalue();return super().__exit__(*args)
    sftp=SimpleNamespace(mkdir=lambda path,mode:calls.append(('mkdir',path,mode)),
        put=lambda local,remote:calls.append(('put',Path(local).name,remote)),
        chmod=lambda path,mode:calls.append(('chmod',path,mode)),file=lambda path,mode:RemoteFile(path))
    sftp.close=lambda:calls.append(('sftp_closed',))
    channel=SimpleNamespace(exec_command=lambda command:calls.append(('launch',command)),
        sendall=lambda data:calls.append(('lease',data)),exit_status_ready=lambda:True,
        shutdown_write=lambda:None,recv_stderr_ready=lambda:False,recv_exit_status=lambda:0,close=lambda:None)
    transport=SimpleNamespace(get_remote_server_key=lambda:SimpleNamespace(asbytes=lambda:key),
        open_session=lambda timeout:channel)
    connection=SimpleNamespace(load_system_host_keys=lambda:None,set_missing_host_key_policy=lambda policy:None,
        get_transport=lambda:transport,open_sftp=lambda:sftp,close=lambda:calls.append(('ssh_closed',)))
    class MissingPolicy:pass
    monkeypatch.setitem(sys.modules,'paramiko',SimpleNamespace(MissingHostKeyPolicy=MissingPolicy,
        SSHClient=lambda:connection,SSHException=RuntimeError))
    reviewed=c.reviewed_cuda_client()
    def connect():calls.append(('pinned_connect',));return connection
    monkeypatch.setattr(reviewed,'connect',connect)
    def setup(connection,source):
        assert source==reviewed.SETUP;calls.append(('no_site_setup',))
        return {'root':'/tmp/mnc-harness-1015','own_uid':1015,'python_sha256':fixture.spec.command.python_sha256}
    monkeypatch.setattr(reviewed,'remote_json',setup)
    monkeypatch.setattr(c,'recorded_stage',lambda scenario:None)
    monkeypatch.setattr(c,'dev_input_transfer_evidence',lambda:t.report)
    monkeypatch.setattr(c,'uuid4',lambda:UUID(job))
    monkeypatch.setattr(sys,'argv',['check-lab-guardian.py','--scenario','verify_dfine_dev_inputs'])
    def post(connection,spec):
        assert spec.policy.mode=='cpu' and spec.policy.max_runtime_seconds==900 and spec.policy.lease_ttl_seconds==15
        assert spec.gpu_uuid is None and spec.command.entrypoint_sha256==c.DEV_VERIFIER_SHA
        audit=deepcopy(fixture.audit);audit['receipt']['policy_sha256']=spec.policy.fingerprint
        calls.append(('fresh_typed_post_audit',));return audit
    monkeypatch.setattr(c,'post_audit',post)
    assert c.main()==0
    pointer=json.loads((root/'qa-output/dfine-dev-input-upload/verification-success.json').read_bytes())
    original=root/'qa-output/lab-guard'/(job+'.json')
    assert pointer['dev_input_verification_verified'] is True and pointer['original_report_sha256']==pin(original.read_bytes())
    assert [row[1] for row in calls if row[0]=='put']==['lab_guard.py','verify-dfine-dev-inputs.py','transfer-plan.json','finalize-lab-runtime-permissions.py']
    launch=next(row[1] for row in calls if row[0]=='launch')
    assert '-I -S -B' in launch and 'RuntimeMaxSec=920' in launch
    assert ('pinned_connect',) in calls and ('no_site_setup',) in calls and ('fresh_typed_post_audit',) in calls
    assert ('sftp_closed',) in calls and ('ssh_closed',) in calls
