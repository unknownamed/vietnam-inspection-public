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
PLAN = PROJECT / "runtime/dfine-development/fp32-v5/patch-plan.json"
PLAN_SHA = "42bb81d3a2d6b420087b96f1413ffc053da52d222648fb6843ceeb18bdf97874"
HELPER_SHA = "bc6096711164b58042da997aee9fac4d529609f42ab8d919d1ee704c851376d9"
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
def stage():return load("_dfine_patch_stage_", "stage-dfine-fp32-patch.py")


@pytest.fixture
def client():return load("_dfine_patch_parent_", "check-lab-guardian.py")


@pytest.fixture
def tree(tmp_path, monkeypatch, stage):
    base = tmp_path / "lab";assets = base / "assets";assets.mkdir(parents=True)
    cwd = base / str(uuid4());cwd.mkdir();root = assets / "dfine-fp32-v5"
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
    assert sum(row["bytes"] for row in plan["files"]) == 75795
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
    assert result["state"] == "dfine_fp32_patch_sha256_verified"
    assert result["file_count"] == 5 and result["total_bytes"] == 75795
    assert result["model_imported"] is result["gpu_used"] is False
    assert result["original_images_copied"] == 0 and result["original_labels_or_splits_modified"] is False
    receipt_path = tree.root / ".fp32-receipt.json"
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
    if change == "unknown_owner":path = tree.root / ".fp32-owner.json"
    elif change == "unknown_member":path = tree.root / tree.stage.MEMBERS[0]
    elif change == "known_partial":path = tree.root / ".fp32-owner.json.new"
    else:path = tree.root / "unknown.bin"
    path.parent.mkdir(parents=True, exist_ok=True);path.write_bytes(b"unknown preserve me")
    before = path.read_bytes()
    with pytest.raises((ValueError, FileExistsError)):tree.stage.execute(tree.args)
    assert path.read_bytes() == before and not (tree.root / ".fp32-receipt.json").exists()
    old_preserved(tree)


def test_dependency_exact_bytes_are_loaded_without_any_package_import(tree, monkeypatch):
    actual = load("_dfine_patch_dependency_loader_", "stage-dfine-fp32-patch.py")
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


@pytest.fixture
def completion(client,monkeypatch):
    job=str(uuid4());cwd='/tmp/mnc-harness-1015/'+job
    extra,pins,args=client.fp32_patch_job_files(cwd,{'python_sha256':PYTHON_SHA})
    spec=client.JobSpec(job_id=job,approved_root='/tmp/mnc-harness-1015',cwd=cwd,own_uid=1015,
        guardian_path=cwd+'/lab_guard.py',guardian_sha256='3a7e2ba6cc694620ab6cd3c712ff5301a22ca15197e46cad21d7597c36a20659',
        command=client.ReviewedCommand(python_executable='/usr/bin/python3.10',python_sha256=PYTHON_SHA,
            entrypoint=cwd+'/stage-dfine-fp32-patch.py',entrypoint_sha256=HELPER_SHA,
            arguments=args,readonly_file_pins=pins,review_ref='explicit-pure-fixture'),
        policy=client.GuardPolicy(shared_authorized_ref='explicit-pure-fixture',mode='cpu',max_runtime_seconds=120,lease_ttl_seconds=15))
    plan=json.loads(PLAN.read_bytes())
    result=dict(schema_version=1,purpose=plan['purpose'],owner_uid=1015,root=plan['root'],plan_sha256=PLAN_SHA,
        source_sha256=HELPER_SHA,original_asset_receipt_sha256='c5685ea2756167fbeb47cf10952f7841d28620f7467bb3df906ce8fdfcf307c6',
        state='dfine_fp32_patch_sha256_verified',guard_job_id=job,
        files={r['relative_path']:{'sha256':r['sha256'],'bytes':r['bytes']} for r in plan['files']},
        file_count=5,total_bytes=75795,worker_sha256=plan['worker_sha256'],python_sha256=PYTHON_SHA,
        model_imported=False,gpu_used=False,original_images_copied=0,original_labels_or_splits_modified=False,io_priority={'fixture':True})
    published=deepcopy(result);sha=pin(canonical(published));result['published_receipt_sha256']=sha
    # Explicit synthetic current-job proof using an actual retained typed shape.
    prior=json.loads((PROJECT/'qa-output/lab-guard/00000000-0000-4000-8000-f59f65babf16.json').read_bytes())
    audit=deepcopy(prior['post_exit_audit']);audit.update(fp32_patch_result=result,fp32_patch_receipt=published,
        fp32_patch_receipt_sha256=sha)
    audit['receipt'].update(job_id=job,gpu_uuid=None,guardian_sha256=spec.guardian_sha256,policy_sha256=spec.policy.fingerprint)
    report=dict(scenario='stage_dfine_fp32_patch',job_id=job,exit_code=0,cleanup_verified=True,ssh_connection_closed=True,
        spec=asdict(spec),post_exit_audit=audit)
    reviewed=client.reviewed_cuda_client();monkeypatch.setattr(client,'reviewed_cuda_client',lambda:reviewed)
    return SimpleNamespace(client=client,report=report,result=result,published=published,audit=audit,spec=spec,
        extra=extra,pins=pins,args=args,reviewed=reviewed)


def test_new_parent_gate_requires_exact_eight_pins_and_real_typed_cleanup(completion):
    t=completion;assert len(t.extra)==7 and len(t.pins)==8
    assert t.client.validate_fp32_patch_completion(t.report)


@pytest.mark.parametrize('fault',['source','plan','worker','schema_bool','count_bool','images_bool','label_change',
    'file_bytes','published_body','published_sha','unit_active','guardian_present','nvml_incomplete','proc_unknown',
    'source_pins','wrong_scope','wrong_args','missing_pin','wrong_policy','exit_bool','ssh','audit_only'])
def test_fp32_parent_rejects_false_publication_or_cleanup_or_relabelled_inputs(completion,fault):
    t=completion;r=t.result;a=t.audit
    if fault=='source':r['source_sha256']='0'*64
    if fault=='plan':r['plan_sha256']='0'*64
    if fault=='worker':r['worker_sha256']='0'*64
    if fault=='schema_bool':r['schema_version']=True
    if fault=='count_bool':r['file_count']=True
    if fault=='images_bool':r['original_images_copied']=False
    if fault=='label_change':r['original_labels_or_splits_modified']=True
    if fault=='file_bytes':next(iter(r['files'].values()))['bytes']+=1
    if fault=='published_body':t.published['worker_sha256']='0'*64
    if fault=='published_sha':a['fp32_patch_receipt_sha256']='0'*64
    if fault=='unit_active':a['unit_inactive']=False
    if fault=='guardian_present':a['guardian_identity_absent']=False
    if fault=='nvml_incomplete':a['snapshot']['gpu_telemetry_complete']=False
    if fault=='proc_unknown':a['proc_scan_complete']=False
    if fault=='source_pins':a['source_pins_unchanged']=False
    if fault=='wrong_scope':t.report['spec']['command']['entrypoint']='/tmp/not-owned.py'
    if fault=='wrong_args':t.report['spec']['command']['arguments']=['--other']
    if fault=='missing_pin':t.report['spec']['command']['readonly_file_pins']=t.pins[:-1]
    if fault=='wrong_policy':t.report['spec']['policy']['max_runtime_seconds']=300
    if fault=='exit_bool':t.report['exit_code']=False
    if fault=='ssh':t.report['ssh_connection_closed']=False
    if fault=='audit_only':t.report['audit_only']=True
    with pytest.raises(ValueError):t.client.validate_fp32_patch_completion(t.report)


def test_fp32_post_audit_reads_exact_body_then_real_fresh_nvml_protocol(client,monkeypatch):
    calls=[];constants={'explicit_fixture':True}
    module=SimpleNamespace(COMMON='fixed-common',POST_AUDIT='fixed-post-audit',audit_constants=lambda spec:constants)
    def remote(connection,source,value,**kwargs):
        calls.append(source);return {'fp32_patch_receipt':{}} if len(calls)==1 else {'snapshot':{'gpu_telemetry_complete':True}}
    module.remote_json=remote;monkeypatch.setattr(client,'reviewed_cuda_client',lambda:module)
    result=client.fp32_patch_post_audit(object(),object())
    assert 'fp32-patch-result.json' in calls[0] and '.fp32-receipt.json' in calls[0] and 'json.loads(raw)' in calls[0]
    assert calls[1]==module.POST_AUDIT and result['snapshot']['gpu_telemetry_complete'] is True


def test_success_pointer_and_replay_preserve_prior_evidence(completion,tmp_path,monkeypatch):
    t=completion;original_validate=t.client.validate_fp32_patch_completion
    def validated(report):
        with monkeypatch.context() as local:
            local.setattr(t.client,'PROJECT',PROJECT)
            return original_validate(report)
    monkeypatch.setattr(t.client,'validate_fp32_patch_completion',validated)
    monkeypatch.setattr(t.client,'PROJECT',tmp_path)
    folder=tmp_path/'qa-output/lab-guard';folder.mkdir(parents=True)
    path=folder/(t.report['job_id']+'.json');oldhash=t.client.hash_file
    monkeypatch.setattr(t.client,'hash_file',lambda p:HELPER_SHA if Path(p)==tmp_path/'tools/stage-dfine-fp32-patch.py' else oldhash(p))
    path.write_bytes(canonical(t.report))
    assert t.client.recorded_stage('stage_dfine_fp32_patch')['successful'] is False
    with pytest.raises(ValueError):t.client.publish_fp32_patch_success(t.report,path)
    t.report['fp32_patch_verified']=True;path.write_bytes(canonical(t.report))
    assert t.client.recorded_stage('stage_dfine_fp32_patch')['successful'] is True
    pointer=t.client.publish_fp32_patch_success(t.report,path);raw=pointer.read_bytes()
    assert json.loads(raw)['original_report_sha256']==pin(path.read_bytes())
    t.report['changed_fact']=True;path.write_bytes(canonical(t.report))
    with pytest.raises(ValueError):t.client.publish_fp32_patch_success(t.report,path)
    assert pointer.read_bytes()==raw


def test_prior_7a_dev_train_and_numerics_handlers_remain_ast_identical(client):
    prior=json.loads((PROJECT/'qa-output/lab-guard/00000000-0000-4000-8000-d119567854c6.json').read_bytes())
    source=Path(prior['local_source_snapshot'])/'check-lab-guardian.py'
    assert pin(source.read_bytes())=='7a381e802b3ad52673738e3126ee76855db020efde57114f2773ddd0eeeb34da'
    defs=lambda raw:{n.name:n for n in ast.parse(raw).body if isinstance(n,ast.FunctionDef)}
    old=defs(source.read_text(encoding='utf-8'));new=defs(Path(client.__file__).read_text(encoding='utf-8'))
    for name in ('asset_transfer_evidence','asset_post_audit','validate_asset_completion','patch_post_audit','validate_patch_completion',
        'dev_input_transfer_evidence','dev_input_post_audit','dev_input_job_files','validate_dev_input_completion','publish_dev_input_success',
        'numerics_patch_post_audit','numerics_patch_job_files','validate_numerics_patch_completion','publish_numerics_patch_success'):
        assert ast.dump(old[name])==ast.dump(new[name]),name


def test_unregistered_fp32_profile_fails_before_paths_or_credentials(stage,client,monkeypatch):
    monkeypatch.setattr(stage,'PLAN_SHA',None)
    monkeypatch.setattr(stage,'Path',lambda *args:pytest.fail('must fail before file reads'))
    with pytest.raises(ValueError,match='fp32_profile_not_registered'):stage.execute(SimpleNamespace())
    monkeypatch.setattr(client,'FP32_HELPER_SHA',None)
    with pytest.raises(ValueError,match='profile is not registered'):client.fp32_patch_job_files('/no-read',{})
    monkeypatch.setattr(sys,'argv',[client.__file__,'--scenario','stage_dfine_fp32_patch'])
    monkeypatch.setattr(client,'recorded_stage',lambda *args:pytest.fail('must fail before ledger/network'))
    with pytest.raises(ValueError,match='profile is not registered'):client.main()
