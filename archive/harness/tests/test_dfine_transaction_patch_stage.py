"""Actual local patch bytes/publication plus synthetic Linux facts; no SSH/ML.

Windows fixtures translate Linux UID/mode/ctime and owned CPU startup flags.
File bytes, SHA, inode/link metadata, exclusive writes and preserved old assets
remain real. The fixed production source and its parent pins are never edited.
"""

from copy import deepcopy
import ast
from dataclasses import asdict
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import stat
import sys
from types import SimpleNamespace
from uuid import uuid4

import pytest


PROJECT = Path(__file__).resolve().parent.parent
PLAN = PROJECT / "runtime/dfine-development/transaction-v6/patch-plan.json"
PLAN_SHA = "d57e6b334cefc59056c040790f848fadc125aeb6b63df7fa15e6765012e15df7"
HELPER_SHA = "da7b377c42e2722cb7c3d55c01e2c71ea8c1dd726a58492a2ac437db8d16c52d"
PYTHON_SHA = "a2f33a6e006989270f4340528eb61f8f97366e00a5d1b602ac8672ea44fc56ae"


def pin(raw):return hashlib.sha256(raw).hexdigest()


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False).encode()


def load(name, filename):
    spec = importlib.util.spec_from_file_location(name + uuid4().hex, PROJECT / "tools" / filename)
    module = importlib.util.module_from_spec(spec);sys.modules[spec.name] = module;spec.loader.exec_module(module)
    return module


def copied_stat(info):
    fields = ("st_dev", "st_ino", "st_mode", "st_uid", "st_gid", "st_nlink", "st_size", "st_mtime_ns", "st_ctime_ns", "st_file_attributes")
    values = {key: getattr(info, key, 0) for key in fields}
    values.update(st_uid=1015, st_mode=stat.S_IFMT(info.st_mode) | (0o700 if stat.S_ISDIR(info.st_mode) else 0o600))
    if os.name == "nt":values["st_ctime_ns"] = values["st_mtime_ns"]
    return SimpleNamespace(**values)


@pytest.fixture
def stage():return load("_dfine_patch_stage_", "stage-dfine-transaction-patch.py")


@pytest.fixture
def client():return load("_dfine_patch_parent_", "run-lab-dfine-transaction-stage.py")


@pytest.fixture
def tree(tmp_path, monkeypatch, stage):
    base = tmp_path / "lab";assets = base / "assets";assets.mkdir(parents=True)
    cwd = base / str(uuid4());cwd.mkdir();root = assets / "dfine-transaction-v6"
    old = assets / "dfine-train-seed42-v2";(old / ".transfer").mkdir(parents=True)
    (old / "untouched-weights.bin").write_bytes(b"existing original weights must stay unchanged")
    (old / "untouched-train.image").write_bytes(b"existing original image must stay unchanged")
    actual = json.loads((PROJECT / "qa-output/dfine-lab-upload/asset-verification-success.json").read_bytes())
    old_receipt = canonical(actual["post_exit_audit"]["asset_verification_receipt"])
    assert pin(old_receipt) == stage.ORIGINAL_RECEIPT_SHA
    (old / ".transfer/verification-receipt.json").write_bytes(old_receipt)
    plan = json.loads(PLAN.read_bytes());plan["root"] = str(root)
    for row in plan["files"]:
        raw = Path(row["local_path"]).read_bytes()
        assert len(raw) == row["bytes"] and pin(raw) == row["sha256"]
        (cwd / row["input_name"]).write_bytes(raw)
    (cwd / "patch-plan.json").write_bytes(canonical(plan))
    dependency = PROJECT / "tools/finalize-lab-runtime-permissions.py"
    (cwd / dependency.name).write_bytes(dependency.read_bytes())
    system_python = cwd / "fixed-system-python"
    system_python.write_bytes(b"synthetic root-owned fixed interpreter bytes\n")
    python_inode = (system_python.stat().st_dev, system_python.stat().st_ino)
    helper = load("_dfine_patch_integrity_", dependency.name)
    old_lstat, old_fstat, old_read_text = Path.lstat, os.fstat, Path.read_text
    overrides = {}
    def linux_lstat(path):
        value = copied_stat(old_lstat(path));changes = overrides.get(str(path), {})
        for key, replacement in changes.items():setattr(value, key, replacement)
        return value
    monkeypatch.setattr(Path, "lstat", linux_lstat)
    def linux_fstat(fd):
        info = old_fstat(fd);value = copied_stat(info)
        if (info.st_dev, info.st_ino) == python_inode:
            value.st_uid = 0;value.st_mode = stat.S_IFREG | 0o755
            for key, replacement in overrides.get(str(system_python), {}).items():setattr(value, key, replacement)
        return value
    monkeypatch.setattr(os, "fstat", linux_fstat)
    monkeypatch.setattr(os, "O_NOFOLLOW", getattr(os, "O_NOFOLLOW", 0), raising=False)
    monkeypatch.setattr(os, "O_NONBLOCK", getattr(os, "O_NONBLOCK", 0), raising=False)
    monkeypatch.setattr(os, "posix_fadvise", lambda *args: None, raising=False)
    monkeypatch.setattr(os, "POSIX_FADV_SEQUENTIAL", 2, raising=False)
    monkeypatch.setattr(os, "POSIX_FADV_DONTNEED", 4, raising=False)
    monkeypatch.setattr(helper.time, "sleep", lambda value: None)
    overrides[str(system_python)] = {"st_uid": 0, "st_mode": stat.S_IFREG | 0o755}
    actual_executable = sys.executable
    class Paths:
        def __call__(self, value):
            # Translate only the production allowlisted interpreter name to
            # this real fixture file; do not replace the hash/read functions.
            return system_python if str(value) in (actual_executable, "/usr/bin/python3.10") else Path(value)
        @staticmethod
        def cwd():return Path.cwd()
    monkeypatch.setattr(stage, "Path", Paths())
    monkeypatch.setattr(stage, "PYTHON_SHA", pin(system_python.read_bytes()))
    monkeypatch.setattr(helper, "idle_io", lambda: {"fixture_idle_io_verified": True})
    monkeypatch.setattr(stage, "load_primitives", lambda path: helper)
    monkeypatch.setattr(stage, "BASE", base);monkeypatch.setattr(stage, "ROOT", root)
    monkeypatch.setattr(stage, "PLAN_SHA", pin(canonical(plan)))
    monkeypatch.setattr(sys, "platform", "linux");monkeypatch.setattr(sys, "version_info", (3, 10, 0))
    flags = SimpleNamespace(**{name: getattr(sys.flags, name) for name in dir(sys.flags) if not name.startswith("_")})
    flags.isolated = flags.no_site = True
    monkeypatch.setattr(sys, "flags", flags)
    monkeypatch.setattr(sys, "dont_write_bytecode", True)
    monkeypatch.setattr(os, "getuid", lambda: 1015, raising=False)
    monkeypatch.setattr(os, "sched_getaffinity", lambda pid: {0, 1, 2, 3}, raising=False)
    monkeypatch.setattr(os, "PRIO_PROCESS", 0, raising=False)
    monkeypatch.setattr(os, "getpriority", lambda *args: 19, raising=False)
    monkeypatch.setattr(Path, "read_text", lambda path, *args, **kwargs: "1000" if path.as_posix() == "/proc/self/oom_score_adj" else old_read_text(path, *args, **kwargs))
    monkeypatch.chdir(cwd)
    original = {str(path): (path.read_bytes(), path.stat().st_mtime_ns) for path in old.rglob("*") if path.is_file()}
    args = SimpleNamespace(plan=str(cwd / "patch-plan.json"), plan_sha256=stage.PLAN_SHA, source_sha256=HELPER_SHA)
    return SimpleNamespace(stage=stage, helper=helper, args=args, base=base, root=root, old=old, cwd=cwd,
        original=original, plan=plan, overrides=overrides, system_python=system_python)


def old_preserved(tree):
    assert tree.original == {str(path): (path.read_bytes(), path.stat().st_mtime_ns) for path in tree.old.rglob("*") if path.is_file()}


def test_fixed_real_five_file_plan_and_sources_have_exact_pins(stage):
    assert pin(PLAN.read_bytes()) == PLAN_SHA
    assert pin(Path(stage.__file__).read_bytes()) == HELPER_SHA
    plan = json.loads(PLAN.read_bytes())
    assert tuple(row["relative_path"] for row in plan["files"]) == stage.MEMBERS
    assert sum(row["bytes"] for row in plan["files"]) == 99728
    for index, row in enumerate(plan["files"]):
        raw = Path(row["local_path"]).read_bytes()
        assert row["input_name"] == f"patch-{index}.bin" and row["mode"] == 0o600
        assert len(raw) == row["bytes"] and pin(raw) == row["sha256"]


def test_default_is_inert_before_dependency_or_tree_read(stage, monkeypatch, capsys):
    monkeypatch.setattr(sys, "argv", [stage.__file__])
    monkeypatch.setattr(stage, "execute", lambda args: pytest.fail("must not execute"))
    assert stage.main() == 0
    assert json.loads(capsys.readouterr().out)["state"] == "not_executed"


def test_actual_publish_all_five_bytes_sha_receipt_and_preserve_old_assets(tree):
    result = tree.stage.execute(tree.args)
    assert result["state"] == "dfine_transaction_patch_sha256_verified"
    assert result["file_count"] == 5 and result["total_bytes"] == 99728
    assert result["model_imported"] is result["gpu_used"] is False
    assert result["original_images_copied"] == 0 and result["original_labels_or_splits_modified"] is False
    receipt_path = tree.root / ".transaction-receipt.json"
    assert pin(receipt_path.read_bytes()) == result["published_receipt_sha256"]
    assert json.loads(receipt_path.read_bytes()) == {key: value for key, value in result.items() if key != "published_receipt_sha256"}
    for row in tree.plan["files"]:
        destination = tree.root / row["relative_path"]
        assert destination.read_bytes() == (tree.cwd / row["input_name"]).read_bytes()
        assert destination.stat().st_nlink == 1 and not destination.with_name(destination.name + ".new").exists()
    old_preserved(tree)


@pytest.mark.parametrize("change", ["input_same_size_tamper", "input_hardlink", "original_receipt", "plan_pin", "source_pin", "input_mode", "input_uid"])
def test_changed_owned_inputs_or_original_receipt_fail_before_new_payloads(tree, change):
    target = tree.cwd / "patch-2.bin"
    if change == "input_same_size_tamper":target.write_bytes(b"x" * target.stat().st_size)
    if change == "input_hardlink":os.link(target, tree.cwd / "external-alias")
    if change == "original_receipt":
        (tree.old / ".transfer/verification-receipt.json").write_bytes(b"{}")
        tree.original = {str(path): (path.read_bytes(), path.stat().st_mtime_ns) for path in tree.old.rglob("*") if path.is_file()}
    if change == "plan_pin":tree.args.plan_sha256 = "0" * 64
    if change == "source_pin":tree.args.source_sha256 = "0" * 64
    if change == "input_mode":tree.overrides[str(target)] = {"st_mode": stat.S_IFREG | 0o664}
    if change == "input_uid":tree.overrides[str(target)] = {"st_uid": 999}
    with pytest.raises(ValueError):tree.stage.execute(tree.args)
    assert not tree.root.exists();old_preserved(tree)


@pytest.mark.parametrize("change", ["unknown_owner", "unknown_member", "unknown_extra", "known_partial"])
def test_unknown_owned_root_files_are_preserved_without_overwrite(tree, change):
    tree.root.mkdir()
    if change == "unknown_owner":path = tree.root / ".transaction-owner.json"
    elif change == "unknown_member":path = tree.root / tree.stage.MEMBERS[0]
    elif change == "known_partial":path = tree.root / ".transaction-owner.json.new"
    else:path = tree.root / "unknown.bin"
    path.parent.mkdir(parents=True, exist_ok=True);path.write_bytes(b"unknown preserve me")
    before = path.read_bytes()
    with pytest.raises((ValueError, FileExistsError)):tree.stage.execute(tree.args)
    assert path.read_bytes() == before and not (tree.root / ".transaction-receipt.json").exists()
    old_preserved(tree)


def test_dependency_exact_bytes_are_loaded_without_any_package_import(tree, monkeypatch):
    actual = load("_dfine_patch_dependency_loader_", "stage-dfine-transaction-patch.py")
    helper = actual.load_primitives(tree.cwd)
    assert helper.READ_BYTES_PER_SECOND == 64 * 1024 ** 2
    dependency = tree.cwd / "finalize-lab-runtime-permissions.py"
    raw = dependency.read_bytes();dependency.write_bytes(raw + b"\n")
    with pytest.raises(ValueError, match="dependency_changed"):actual.load_primitives(tree.cwd)


def test_system_interpreter_uses_actual_root_owned_0755_fd_hash(tree):
    # Root owner-write0755 is valid; this must not reuse private UID1015 rules.
    with pytest.raises(ValueError, match="owner_or_mode_invalid"):
        tree.helper.checked(tree.system_python)
    assert tree.stage.system_python_hash(tree.helper) == pin(tree.system_python.read_bytes())


@pytest.mark.parametrize("change", ["foreign_uid", "group_write", "world_write", "empty", "oversize", "hardlink", "arbitrary_executable"])
def test_system_interpreter_policy_is_fixed_root_nonpublic_writable_bounded_and_unaliased(tree, monkeypatch, change):
    target = tree.system_python
    if change == "foreign_uid":tree.overrides[str(target)]["st_uid"] = 1015
    if change == "group_write":tree.overrides[str(target)]["st_mode"] = stat.S_IFREG | 0o775
    if change == "world_write":tree.overrides[str(target)]["st_mode"] = stat.S_IFREG | 0o757
    if change == "empty":target.write_bytes(b"")
    if change == "oversize":target.write_bytes(b"x" * (8 * 1024 ** 2 + 1))
    if change == "hardlink":os.link(target, tree.cwd / "interpreter-alias")
    if change == "arbitrary_executable":monkeypatch.setattr(sys, "executable", "/tmp/arbitrary-python")
    with pytest.raises(ValueError):tree.stage.system_python_hash(tree.helper)


def test_system_interpreter_fd_identity_change_is_rejected(tree, monkeypatch):
    original_fstat = os.fstat
    def changed(fd):
        value = original_fstat(fd)
        if value.st_ino == tree.system_python.stat().st_ino:value.st_mtime_ns += 1
        return value
    monkeypatch.setattr(os, "fstat", changed)
    with pytest.raises(ValueError, match="system_python_changed"):tree.stage.system_python_hash(tree.helper)


@pytest.mark.parametrize('fault',['schema_bool','purpose','worker','old_root','extra_name','input_basename'])
def test_new_fp32_plan_cannot_be_relabelled_or_expand_members(tree,fault):
    if fault=='schema_bool':tree.plan['schema_version']=True
    if fault=='purpose':tree.plan['purpose']='source_rgb_digest_correction_only_v3'
    if fault=='worker':tree.plan['worker_sha256']='0'*64
    if fault=='old_root':tree.plan['root']=str(tree.old)
    if fault=='extra_name':tree.plan['files'][0]['relative_path']='original-labels.json'
    if fault=='input_basename':tree.plan['files'][0]['input_name']='../other.bin'
    raw=canonical(tree.plan);(tree.cwd/'patch-plan.json').write_bytes(raw)
    monkey=pin(raw);tree.stage.PLAN_SHA=monkey;tree.args.plan_sha256=monkey
    with pytest.raises(ValueError):tree.stage.execute(tree.args)
    assert not tree.root.exists();old_preserved(tree)


def test_historical_patch_source_and_shared_protection_functions_are_unchanged(stage):
    path=PROJECT/'tools/stage-dfine-numerics-patch.py'
    assert pin(path.read_bytes())=='c5ff59d1d3408940a12104da229cfacf06eee2a73cc73b89bd88c41201181b01'
    definitions=lambda raw:{n.name:n for n in ast.parse(raw).body if isinstance(n,ast.FunctionDef)}
    old=definitions(path.read_text(encoding='utf-8'));new=definitions(Path(stage.__file__).read_text(encoding='utf-8'))
    for name in ('publish','system_python_hash'):
        assert ast.dump(old[name])==ast.dump(new[name]),name
    ast.parse(Path(stage.__file__).read_text(encoding='utf-8'),feature_version=(3,10))



from test_dfine_training_recovery import cpu as legacy_cpu,plan
from mnc_harness import lab_owned_worker_reap_guard as current_guard
import base64


@pytest.fixture
def parent_completion(legacy_cpu,client):
    t=legacy_cpu;report=t.report;cwd=report['spec']['cwd'];job=report['job_id'];spec=report['spec'];command=spec['command'];inventory=client.plan()
    spec.update(guardian_path=cwd+'/lab_retired_child_guard.py',guardian_sha256=client.GUARD_SHA,policy=asdict(client.policy(current_guard)))
    command.update(entrypoint=cwd+'/stage-dfine-transaction-patch.py',entrypoint_sha256=client.HELPER_SHA,
        arguments=('--execute','--plan',cwd+'/patch-plan.json','--plan-sha256',client.PLAN_SHA,'--source-sha256',client.HELPER_SHA))
    command['readonly_file_pins']=[(cwd+'/patch-plan.json',client.PLAN_SHA),(cwd+'/finalize-lab-runtime-permissions.py',client.PRIMITIVES_SHA),
        (client.ROOT+'/assets/dfine-train-seed42-v2/.transfer/verification-receipt.json',client.ORIGINAL_RECEIPT_SHA),
        *[(cwd+'/patch-'+str(i)+'.bin',r['sha256']) for i,r in enumerate(inventory['files'])]]
    t.audit['receipt'].update(guardian_sha256=client.GUARD_SHA,policy_sha256=client.policy(current_guard).fingerprint,worker_cleanup_verified=True)
    tiny=client.module(client.TINY,client.TINY_SHA,'_transaction_test_tiny')
    report.update(state='transaction_patch_cpu_and_cleanup_verified',retirement_validation=tiny.validate_success(json.loads(client.TINY_REPORT.read_bytes()),
        guard=current_guard,expected_parent_sha256=client.TINY_SHA),source_pins={str(Path(client.__file__)):client.sha(client.__file__)})
    published={'schema_version':1,'purpose':client.PURPOSE,'owner_uid':1015,'root':client.TARGET,'plan_sha256':client.PLAN_SHA,'source_sha256':client.HELPER_SHA,
        'original_asset_receipt_sha256':client.ORIGINAL_RECEIPT_SHA,'state':'dfine_transaction_patch_sha256_verified','guard_job_id':job,
        'files':{r['relative_path']:{'sha256':r['sha256'],'bytes':r['bytes']} for r in inventory['files']},'file_count':5,'total_bytes':client.TOTAL_BYTES,
        'worker_sha256':client.WORKER_SHA,'python_sha256':client.PYTHON_SHA,'model_imported':False,'gpu_used':False,
        'original_images_copied':0,'original_labels_or_splits_modified':False,'io_priority':{'fixture':True}}
    t.audit.update(post_metadata_fresh_audit_verified=True,transaction_metadata_errors={},transaction_patch_receipt=published,
        transaction_patch_receipt_sha256=client.fp(published),transaction_patch_receipt_raw_base64=base64.b64encode(client.canonical(published)).decode(),
        transaction_patch_result={**published,'published_receipt_sha256':client.fp(published)})
    t.client=client;return t


def test_parent_requires_current_exact_cpu_spec_actual_body_and_typed_cleanup(parent_completion):
    t=parent_completion;result=t.client.validate_success(t.report,guard=current_guard)
    assert result['receipt']['worker_sha256']==t.client.WORKER_SHA
    assert result['receipt']['original_images_copied']==0

@pytest.mark.parametrize('fault',['resultsha','body','cleanup','ssh','worker','policy','guard','entrypoint','plan','inputs','metadata','fresh','retirement','source'])
def test_parent_rejects_incomplete_or_relabelled_publication(parent_completion,fault):
    t=parent_completion;r=t.report;a=t.audit
    if fault=='resultsha':a['transaction_patch_result']['published_receipt_sha256']='0'*64
    if fault=='body':a['transaction_patch_receipt']['gpu_used']=True
    if fault=='cleanup':r['cleanup_verified']=None
    if fault=='ssh':r['ssh_connection_closed']=False
    if fault=='worker':a['receipt']['state']='worker_failed'
    if fault=='policy':r['spec']['policy']['host_memory_reserve_bytes']=16*1024**3
    if fault=='guard':r['spec']['guardian_sha256']='0'*64
    if fault=='entrypoint':r['spec']['command']['entrypoint']='unregistered.py'
    if fault=='plan':r['spec']['command']['arguments']=tuple(r['spec']['command']['arguments'])+('--other',)
    if fault=='inputs':r['spec']['command']['readonly_file_pins']=[]
    if fault=='metadata':a['transaction_metadata_errors']={'receipt':'ValueError'}
    if fault=='fresh':a['post_metadata_fresh_audit_verified']=False
    if fault=='retirement':r['retirement_validation']={}
    if fault=='source':r['source_pins']={}
    with pytest.raises((ValueError,KeyError,TypeError)):t.client.validate_success(r,guard=current_guard)


def test_parent_default_inert_before_dependencies_credentials_or_report_paths(client,monkeypatch,capsys,tmp_path):
    monkeypatch.setattr(client,'tools',lambda:pytest.fail('must remain inert'));monkeypatch.setattr(client,'QA',tmp_path/'absent')
    assert client.main([])==0 and not list(tmp_path.iterdir())
    assert json.loads(capsys.readouterr().out)['state']=='not_executed'


def test_parent_post_audit_retains_basic_cleanup_and_requires_fresh_after_metadata(client):
    calls=[];record=[]
    class Cuda:
        COMMON='COMMON';POST_AUDIT='POST'
        def audit_constants(self,spec):return {'cwd':'explicit-fixture'}
        def remote_json(self,ssh,source,constants,**kwargs):
            calls.append(source)
            if source=='POST':return {'unit_inactive':True,'fixture_typed_external_audit':True}
            raise ValueError('explicit artifact read failure')
    result=client.post_audit(object(),object(),Cuda(),record.append)
    assert len(calls)==3 and calls[0]==calls[-1]=='POST'
    assert record==[{'unit_inactive':True,'fixture_typed_external_audit':True}]
    assert result['post_metadata_fresh_audit_verified'] is True and result['transaction_metadata_errors']=={'outer':'ValueError'}
    assert result['basic_post_exit_audit']['unit_inactive'] is True



def test_actual_stage_main_uploads_production_guard_and_all_spec_pins_without_network(client,tmp_path,monkeypatch):
    import io
    values=client.tools();dev,cuda,guard,context=values;uploaded={};closed=[];requests=[]
    preflight=json.loads((PROJECT/'qa-output/dfine-checkpoint-inspection/00000000-0000-4000-8000-6d081fcb6e20.json').read_bytes())['preflight']
    monkeypatch.setattr(client,'tools',lambda:values);monkeypatch.setattr(client,'QA',tmp_path/'qa')
    class Sink(io.BytesIO):
        def __init__(self,name):super().__init__();self.name=name
        def __exit__(self,*args):uploaded[self.name]=self.getvalue();self.close()
    class Sftp:
        def mkdir(self,path,mode):assert path.startswith(client.ROOT+'/') and mode==0o700
        def file(self,path,mode):assert mode=='wx';return Sink(path)
        def chmod(self,path,mode):assert mode==0o600
        def close(self):closed.append('sftp')
    class Session:
        def open_sftp(self):return Sftp()
        def get_transport(self):
            def stopped(**kwargs):raise RuntimeError('explicit fixture stops before dispatch')
            return SimpleNamespace(is_active=lambda:True,open_session=stopped)
        def close(self):closed.append('ssh_fixture')
    def remote(ssh,source,*args,**kwargs):
        requests.append(source)
        if source==cuda.SETUP:return {'own_uid':1015,'root':client.ROOT,'python_sha256':client.PYTHON_SHA,'python_version':[3,10,12],'isolated':True,'no_site':True}
        if source==cuda.PREFLIGHT:return preflight
        pytest.fail('no other remote operations allowed')
    def post(ssh,spec,cuda,record_basic):
        result={'unit_inactive':True,'explicit_inert_post_fixture':True};record_basic(result);return result
    monkeypatch.setattr(cuda,'connect',lambda:Session());monkeypatch.setattr(cuda,'remote_json',remote)
    monkeypatch.setattr(client,'post_audit',post);monkeypatch.setattr(cuda,'evaluate_cleanup',lambda *a,**k:{'cleanup_verified':True})
    assert client.main(['--execute'])==2 and requests==[cuda.SETUP,cuda.PREFLIGHT] and closed==['sftp','ssh_fixture']
    report=json.loads(next(p for p in (tmp_path/'qa').glob('*.json') if not p.name.endswith('.claim.json')).read_bytes());spec=report['spec']
    assert report['execution_attempted'] is False and report['error_type']=='RuntimeError'
    assert uploaded[spec['guardian_path']]==client.GUARD_SOURCE.read_bytes()
    assert hashlib.sha256(uploaded[spec['guardian_path']]).hexdigest()==client.GUARD_SHA
    assert json.loads(uploaded[spec['cwd']+'/spec.json'])==spec
    assert hashlib.sha256(uploaded[spec['command']['entrypoint']]).hexdigest()==spec['command']['entrypoint_sha256']
    for path,pin in spec['command']['readonly_file_pins']:
        if path.startswith(spec['cwd']+'/'):assert hashlib.sha256(uploaded[path]).hexdigest()==pin
        else:assert path==client.ROOT+'/assets/dfine-train-seed42-v2/.transfer/verification-receipt.json' and pin==client.ORIGINAL_RECEIPT_SHA
    assert not (tmp_path/'qa/success.json').exists()
