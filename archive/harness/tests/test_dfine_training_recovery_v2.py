"""New CPU2 protocol fixtures; no SSH, runtime scan, deserialization or ML."""
from copy import deepcopy
import base64
import hashlib
import importlib.util
import contextlib
import io
import json
import os
from pathlib import Path
import stat
from types import SimpleNamespace
from uuid import uuid4

import pytest
from mnc_harness import dfine_training_recovery_v2 as contract
from mnc_harness import lab_guard as legacy_guard
from test_dfine_training_recovery import cpu as legacy_cpu,plan

PROJECT=Path(__file__).resolve().parent.parent


def load(name,path):
    s=importlib.util.spec_from_file_location(name+uuid4().hex,PROJECT/path);m=importlib.util.module_from_spec(s);s.loader.exec_module(m);return m


def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()


@pytest.fixture
def v2(legacy_cpu,monkeypatch):
    """Actual original717 metadata, explicit synthetic CPU/retirement facts."""
    t=legacy_cpu;helper=load('_cpu2_helper','tools/verify-dfine-training-recovery-v2.py');parent=load('_cpu2_parent','tools/run-lab-dfine-training-recovery-v2.py')
    retirement_raw=contract.canonical({'schema_version':1,'purpose':'explicit local retirement proof fixture'})
    monkeypatch.setattr(contract,'CPU_GUARD_SHA',legacy_guard.__dict__.get('SOURCE_SHA256',t.report['spec']['guardian_sha256']))
    monkeypatch.setattr(contract,'TINY_PARENT_SHA','a'*64);monkeypatch.setattr(contract,'RETIREMENT_PROOF_SHA',contract.digest(retirement_raw))
    calls=[]
    def validator(value,*,guard,expected_parent_sha256):
        calls.append(value);assert expected_parent_sha256=='a'*64
        return {'state':'explicit_fixture_retirement_verified','count':1}
    history=contract.history_from_raw(parent.FAILED_CPU.read_bytes(),parent.FAILED_TINY.read_bytes(),retirement_raw,
        guard=legacy_guard,retirement_validator=validator)
    report=t.report;value=t.result;spec=report['spec'];cwd=spec['cwd'];helper_sha=sha(helper.__file__);contract_sha=sha(contract.__file__)
    spec['guardian_path']=cwd+'/lab_retired_child_guard.py';spec['guardian_sha256']=contract.CPU_GUARD_SHA
    command=spec['command'];command.update(entrypoint=cwd+'/verify-dfine-training-recovery-v2.py',entrypoint_sha256=helper_sha)
    command['arguments']=('--execute','--plan',cwd+'/recovery-plan.json','--plan-sha256',contract.FIXED_PLAN_SHA,
        '--source-sha256',helper_sha,'--contract-sha256',contract_sha)
    command['readonly_file_pins']=[(cwd+'/training-recovery-contract-v2.py',contract_sha),(cwd+'/recovery-plan.json',contract.FIXED_PLAN_SHA),
        (cwd+'/finalize-lab-runtime-permissions.py',contract.PRIMITIVES_SHA),(cwd+'/original-report.json',contract.ORIGINAL_SHA),
        (cwd+'/metadata-audit.json',contract.AUDIT_SHA),(cwd+'/failed-cpu-original.json',contract.FAILED_CPU_SHA),
        (cwd+'/tiny-original.json',contract.FAILED_TINY_SHA),(cwd+'/retirement-proof.json',contract.RETIREMENT_PROOF_SHA),
        (cwd+'/tiny-retirement-validator.py',contract.TINY_PARENT_SHA)]
    report['source_pins']={str(PROJECT/'tools/run-lab-dfine-training-recovery-v2.py'):sha(parent.__file__)}
    report['recovery_history']=deepcopy(history)
    value.update(purpose=contract.RECEIPT_PURPOSE,source_sha256=helper_sha,contract_sha256=contract_sha,
        python_sha256=contract.PYTHON_SHA,recovery_history=history)
    phase={'schema_version':1,'job_id':report['job_id'],'source_sha256':helper_sha,'phase':'completed','sequence':17,'elapsed_wall_seconds':220.5}
    t.audit.update(post_metadata_fresh_audit_verified=True,recovery_helper_failure=None,recovery_metadata_errors={},
        recovery_helper_phase={'value':phase,'sha256':contract.fingerprint(phase),'bytes':len(contract.canonical(phase))})
    t.helper=helper;t.parent=parent;t.validator=validator;t.calls=calls
    return t


def verify(t):
    raw=contract.canonical(t.result);t.audit.update(recovery_runtime_receipt=deepcopy(t.result),
        recovery_runtime_receipt_sha256=contract.digest(raw),recovery_runtime_receipt_raw_base64=base64.b64encode(raw).decode())
    return contract.validate_cpu_report(t.report,guard=legacy_guard,expected_helper_sha256=sha(t.helper.__file__),
        expected_contract_sha256=sha(contract.__file__),expected_parent_sha256=sha(t.parent.__file__),retirement_validator=t.validator)


def test_original_fixed_plan_keeps_exact_v1_bytes_and_50_800(plan):
    original=(PROJECT/'qa-output/dfine-lab-training-v3/00000000-0000-4000-8000-5b95028fe82a.json').read_bytes()
    audit=(PROJECT/'qa-output/dfine-training-metadata-audit/00000000-0000-4000-8000-5b95028fe82a/00000000-0000-4000-8000-c4c49c5e31f5/audit.json').read_bytes()
    value=contract.fixed_plan(original,audit);contract.validate_plan(value)
    assert value==plan and contract.fingerprint(value)==contract.FIXED_PLAN_SHA and len(value['source_pins'])==198
    assert value['checkpoint']['updates']==50 and value['original_elapsed_wall_seconds']==553.0417819023132


def test_v2_requires_actual_revalidated_retirement_proof_and_preserves_failures(v2):
    value=verify(v2)
    assert len(v2.calls)==2 and value['checkpoint']['committed_exposures']==800
    assert value['recovery_history']['failed_cpu_attempt']['elapsed_wall_seconds']==216.33454728126526
    assert value['recovery_history']['original_tiny_failure']['prior_cpu_causality_proven'] is False


@pytest.mark.parametrize('fault',['no_validator','retirement_raw','validator_result','old_cost','tiny_causality','phase_missing','phase_incomplete',
    'phase_hash','phase_source','failure_present','failure_unreadable','fresh_audit_missing','old_guard_path','old_entrypoint','history_pin','psi','ram','reserve','python'])
def test_v2_unknown_or_weakened_evidence_never_qualifies(v2,fault):
    t=v2;r=t.report;a=t.audit;v=t.result
    if fault=='no_validator':t.validator=None
    if fault=='retirement_raw':v['recovery_history']['retirement_validation']['raw_report_base64']=base64.b64encode(b'{}').decode()
    if fault=='validator_result':t.validator=lambda *args,**kwargs:{'different':'unchecked result'}
    if fault=='old_cost':v['recovery_history']['failed_cpu_attempt']['elapsed_wall_seconds']=0
    if fault=='tiny_causality':v['recovery_history']['original_tiny_failure']['prior_cpu_causality_proven']=True
    if fault=='phase_missing':a['recovery_helper_phase']=None
    if fault=='phase_incomplete':a['recovery_helper_phase']['value']['phase']='runtime_after'
    if fault=='phase_hash':a['recovery_helper_phase']['sha256']='0'*64
    if fault=='phase_source':a['recovery_helper_phase']['value']['source_sha256']='0'*64
    if fault=='failure_present':a['recovery_helper_failure']={'value':{'exception_type':'ValueError'}}
    if fault=='failure_unreadable':a['recovery_metadata_errors']={'recovery_helper_failure':'ValueError'}
    if fault=='fresh_audit_missing':a['post_metadata_fresh_audit_verified']=False
    if fault=='old_guard_path':r['spec']['guardian_path']=r['spec']['cwd']+'/lab_guard.py'
    if fault=='old_entrypoint':r['spec']['command']['entrypoint']=r['spec']['cwd']+'/verify-dfine-training-recovery.py'
    if fault=='history_pin':r['spec']['command']['readonly_file_pins']=r['spec']['command']['readonly_file_pins'][:-1]
    if fault=='psi':r['spec']['policy']['max_memory_psi_full_avg10']=1.
    if fault=='ram':r['spec']['policy']['memory_max_bytes']=16*1024**3
    if fault=='reserve':r['spec']['policy']['host_memory_reserve_bytes']=16*1024**3
    if fault=='python':v['python_sha256']='0'*64
    with pytest.raises((ValueError,TypeError,KeyError)):verify(t)


@pytest.mark.parametrize('name',['tools/verify-dfine-training-recovery-v2.py','tools/run-lab-dfine-training-recovery-v2.py'])
def test_default_inert_without_dependency_or_ssh(name,capsys,monkeypatch):
    m=load('_cpu2_inert',name)
    for attr in ('execute','tools'):
        if hasattr(m,attr):monkeypatch.setattr(m,attr,lambda *args:pytest.fail('default must be inert'))
    assert m.main([])==0 and json.loads(capsys.readouterr().out)['state']=='not_executed'


@pytest.fixture
def diagnostics(tmp_path,monkeypatch):
    m=load('_cpu2_diagnostics','tools/verify-dfine-training-recovery-v2.py');monkeypatch.setattr(m,'BASE',tmp_path)
    folder=tmp_path/str(uuid4());folder.mkdir()
    lstat,fstat=Path.lstat,os.fstat
    def facts(s):
        v=SimpleNamespace(**{k:getattr(s,k) for k in ('st_dev','st_ino','st_uid','st_mode','st_nlink','st_size','st_mtime_ns','st_ctime_ns')})
        v.st_uid=1015;v.st_mode=stat.S_IFMT(s.st_mode)|(0o700 if stat.S_ISDIR(s.st_mode) else 0o600)
        # Windows delays timestamps until handle close; test actual file bytes,
        # device/inode/mode/link/size while production Linux retains exact ns.
        if os.name=='nt':v.st_mtime_ns=v.st_ctime_ns=0
        return v
    monkeypatch.setattr(Path,'lstat',lambda p:facts(lstat(p)));monkeypatch.setattr(os,'fstat',lambda fd:facts(fstat(fd)))
    monkeypatch.setattr(os,'O_NOFOLLOW',getattr(os,'O_NOFOLLOW',0),raising=False)
    return m,folder,m.BoundedDiagnostics(folder,'a'*64)


def test_real_bounded_phase_publication_and_sanitized_failure(diagnostics):
    m,folder,d=diagnostics
    for name in m.PHASES:d.phase(name)
    phase=json.loads((folder/'recovery-helper-phase.json').read_bytes())
    assert phase['sequence']==17 and phase['phase']=='completed'
    try:raise ValueError('private_secret_password_not_for_logs')
    except ValueError as error:d.failure(error)
    raw=(folder/'recovery-helper-failure.json').read_bytes();failure=json.loads(raw)
    assert len(raw)<=4096 and b'private_secret' not in raw and failure['error_code'] is None
    assert failure['exception_type']=='ValueError'


def test_unknown_phase_file_is_preserved(diagnostics):
    m,folder,d=diagnostics;path=folder/'recovery-helper-phase.json';path.write_bytes(b'unknown-owned-file')
    with pytest.raises(ValueError,match='unknown_diagnostic_preserved'):d.phase('owned_cpu_admission')
    assert path.read_bytes()==b'unknown-owned-file'


def test_helper_failure_records_only_fixed_relative_function_and_line(diagnostics):
    m,folder,d=diagnostics;d.phase('checkpoint_payload')
    before=SimpleNamespace(st_uid=1015,st_nlink=1,st_mode=stat.S_IFREG|0o600,st_size=12)
    try:m.verify_checkpoint_payload(Path('fixture-only.pth'),before,'a'*64,SimpleNamespace(hash_file=lambda *args:'b'*64))
    except ValueError as error:d.failure(error)
    value=json.loads((folder/'recovery-helper-failure.json').read_bytes())
    assert value['phase']=='checkpoint_payload' and value['source_function']=='verify_checkpoint_payload'
    assert value['source_line']>0 and value['error_code']=='training_recovery_checkpoint_payload_sha256_changed'
    assert 'fixture-only.pth' not in json.dumps(value)


@pytest.mark.parametrize('fresh_failure',[False,True])
def test_actual_parent_readback_preserves_basic_cleanup_when_metadata_or_fresh_read_fails(fresh_failure):
    parent=load('_cpu2_cleanup','tools/run-lab-dfine-training-recovery-v2.py');calls=[];recorded=[]
    def remote(client,source,constants,**kwargs):
        calls.append(source)
        if source=='post':
            if fresh_failure and calls.count('post')>1:raise TimeoutError('explicit fresh observation unavailable')
            return {'unit_inactive':True,'snapshot':{'gpu_telemetry_complete':True},'cleanup_verified':True}
        raise ValueError('explicit artifact unavailable')
    cuda=SimpleNamespace(COMMON='common',POST_AUDIT='post',audit_constants=lambda spec:{},remote_json=remote)
    value=parent.post_audit(object(),object(),cuda,record_basic=recorded.append)
    assert calls==['post','common'+calls[1][len('common'):],'post'] and recorded[0]['cleanup_verified'] is True
    assert value['basic_post_exit_audit']['cleanup_verified'] is True and value['recovery_metadata_readback_error_type']=='ValueError'
    assert value['post_metadata_fresh_audit_verified'] is (not fresh_failure)


def test_real_metadata_source_keeps_phase_when_receipt_json_is_invalid(tmp_path):
    parent=load('_cpu2_metadata','tools/run-lab-dfine-training-recovery-v2.py')
    (tmp_path/'recovery-runtime-receipt.json').write_bytes(b'not-json')
    phase={'phase':'runtime_after','source_sha256':'a'*64};(tmp_path/'recovery-helper-phase.json').write_bytes(contract.canonical(phase))
    def remote(client,source,constants,**kwargs):
        if source=='post':return {'unit_inactive':True,'snapshot':{'gpu_telemetry_complete':True}}
        def content(path,limit):
            raw=path.read_bytes();assert len(raw)<=limit;return raw
        env={'c':{'cwd':str(tmp_path)},'pathlib':__import__('pathlib'),'json':json,'hashlib':hashlib,
             'directory':lambda p:None,'content':content}
        output=io.StringIO()
        with contextlib.redirect_stdout(output):exec(compile(source,'<explicit-local-metadata-fixture>','exec'),env)
        return json.loads(output.getvalue())
    cuda=SimpleNamespace(COMMON='',POST_AUDIT='post',audit_constants=lambda spec:{},remote_json=remote)
    value=parent.post_audit(object(),object(),cuda)
    assert value['recovery_helper_phase']['value']==phase and value['recovery_runtime_receipt'] is None
    assert value['recovery_metadata_errors']=={'receipt':'JSONDecodeError'}


def test_frozen_original_recovery_files_remain_unchanged():
    expected={'mnc_harness/dfine_training_recovery.py':'8f3e58e4f7bef6155cc6e7d6d39303aecbefe0f61f9ca530859a8a6701a7e1b8',
        'tools/verify-dfine-training-recovery.py':'d1c7704f3f1a1a78000287cddc11f56c4da1f69f9356af7ae63d00fa3cc88765',
        'tools/run-lab-dfine-training-recovery.py':'b920db3f6fb961c6af9d0bae2d879c8b1406f56d2d034c7e7c8b9cc5d9118b0b'}
    assert {p:sha(PROJECT/p) for p in expected}==expected
