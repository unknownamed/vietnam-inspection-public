"""Retained actual fit/migration through real controller; fake SSH only.

No credentials, remote process, model imports, checkpoint reads or GPU calls.
The local same-run journal is copied into pytest's private temporary directory.
"""
import base64
import hashlib
import importlib.util
import io
import json
from pathlib import Path
import sys
from types import SimpleNamespace

import pytest

PROJECT = Path(__file__).resolve().parents[1]


@pytest.fixture
def actual_context(monkeypatch):
    path = PROJECT / "tools/run-lab-dfine-train-v5.py"
    loader = importlib.util.spec_from_file_location("_train_v5_peer_actual", path)
    module = importlib.util.module_from_spec(loader)
    sys.modules[loader.name] = module
    loader.loader.exec_module(module)
    # Draft registration only in this module instance; never edit a source pin.
    monkeypatch.setattr(module, "GUARD_SHA", module.cuda.hash_file(module.GUARD_SOURCE))
    context = module.parent_evidence()
    guard = module.guard_module()
    assert context["fit_evidence"]["fit_job_id"] == "00000000-0000-4000-8000-f6f4fa38f2ec"
    recovery = context["recovery"]
    assert recovery["report"]["job_id"] == "00000000-0000-4000-8000-14c82b8192d2"
    assert recovery["durable_checkpoint"]["updates"] == 63
    assert recovery["durable_checkpoint"]["committed_exposures"] == 998
    identity = module.training_identity(context["fit_evidence"])
    original_ledger = module.QA / "runs" / identity / "run.json"
    return module, guard, context, original_ledger


@pytest.mark.parametrize("stop", ["setup", "dispatch"])
def test_real_main_actual_migration_and_fit_upload_all_pinned_inputs_before_dispatch(
        actual_context, tmp_path, monkeypatch, stop):
    m, guard, context, original_ledger = actual_context
    original_bytes = original_ledger.read_bytes()
    original = json.loads(original_bytes)
    assert original["training_run_id"] == m.RECOVERY_RUN_ID and original["attempts"][0]["report_sha256"] == m.RECOVERY_REPORT_SHA
    qa = tmp_path / "qa"
    copied = qa / "runs" / original_ledger.parent.name / "run.json"
    copied.parent.mkdir(parents=True)
    copied.write_bytes(original_bytes)
    pressure = m.QA / (m.RECOVERY_ORIGINAL_JOB + ".json")
    (qa / pressure.name).write_bytes(pressure.read_bytes())
    monkeypatch.setattr(m, "QA", qa)
    monkeypatch.setattr(m, "parent_evidence", lambda: context)
    monkeypatch.setattr(m, "guard_module", lambda: guard)
    if getattr(m, "YIELD_COORDINATOR_SHA", None) is None:
        # This seam deliberately ends before any CPU-yield stage. Draft chain
        # registration is tested separately; no recovery callback is invoked.
        monkeypatch.setattr(m, "yield_modules", lambda: None)
    uploaded, closed, dispatch, sources = {}, [], [], []

    class Sink(io.BytesIO):
        def __init__(self, name): super().__init__(); self.name = name
        def __exit__(self, *args): uploaded[self.name] = self.getvalue(); self.close()

    class Sftp:
        def mkdir(self, name, mode): assert name.startswith(m.ROOT + "/") and mode == 0o700
        def file(self, name, mode): assert mode == "wx"; return Sink(name)
        def chmod(self, name, mode): assert mode == 0o600
        def close(self): closed.append("sftp")

    class Client:
        def open_sftp(self): return Sftp()
        def get_transport(self):
            def stopped(**kwargs):
                dispatch.append(False)
                raise RuntimeError("explicit inert fixture ends before guardian dispatch")
            return SimpleNamespace(is_active=lambda: True, open_session=stopped)
        def close(self): closed.append("ssh_fixture")

    preflight = context["fit_report"]["preflight"]
    def remote(client, source, *args, **kwargs):
        sources.append(source)
        if source == m.cuda.SETUP:
            if stop == "setup": raise RuntimeError("explicit inert setup failure")
            return {"own_uid": 1015, "root": m.ROOT, "python_sha256": m.PYTHON_SHA,
                "python_version": [3, 10, 12], "isolated": True, "no_site": True}
        if source == m.cuda.PREFLIGHT: return preflight
        if source == m.cuda.NO_LAUNCH_AUDIT: return {"explicit_no_launch_fixture": True}
        pytest.fail("No actual remote execution, model, GPU, or deserialization is allowed")
    monkeypatch.setattr(m.cuda, "connect", lambda: Client())
    monkeypatch.setattr(m.cuda, "remote_json", remote)
    monkeypatch.setattr(m.cuda, "evaluate_no_launch", lambda *a, **k: {"cleanup_verified": True})
    assert m.main(["--execute"]) == 2
    assert original_ledger.read_bytes() == original_bytes
    reports = [json.loads(path.read_bytes()) for path in qa.glob("*.json") if path.name != pressure.name]
    assert len(reports) == 1
    report = reports[0]
    assert report["state"] == "training_chunk_not_launched" and report["cleanup_verified"] is True
    assert report["ssh_connection_closed"] is True and report["execution_attempted"] is False
    assert report["initial_resume"]["updates"] == 63 and report["initial_resume"]["committed_exposures"] == 998
    current = json.loads(copied.read_bytes())
    assert current["attempts"][0] == original["attempts"][0]  # Original 553 s and unknown self-cleanup preserved.
    assert current["recoveries"][0]["resume_updates"] == 63
    if stop == "setup":
        assert not uploaded and not dispatch and closed == ["ssh_fixture"]
    else:
        assert dispatch == [False] and closed == ["sftp", "ssh_fixture"]
        spec = report["spec"]; cwd = spec["cwd"]
        assert json.loads(uploaded[cwd + "/spec.json"]) == spec
        assert hashlib.sha256(uploaded[spec["guardian_path"]]).hexdigest() == spec["guardian_sha256"] == m.GUARD_SHA
        pins = dict(spec["command"]["readonly_file_pins"])
        for path, sha in pins.items():
            if path.startswith(cwd + "/"):
                assert hashlib.sha256(uploaded[path]).hexdigest() == sha, path
        assert pins[m.LEGACY_CLAIM["path"]] == m.LEGACY_CLAIM["sha256"]
        assert pins[m.LEGACY_APPROVAL["path"]] == m.LEGACY_APPROVAL["sha256"]
        for name in ("training-recovery-contract.py", "training-recovery-cpu-guard.py", "tiny-retirement-validator.py",
                     "migration-inspection-contract.py", "migration-historical-guard.py", "migration-historical-validator.py", "migration-fit-guard.py"):
            assert cwd + "/" + name in pins
        assert uploaded[cwd + "/protected-cpu-recovery-report.json"] == context["recovery"]["report_raw"]
        assert uploaded[cwd + "/original-pressure-stopped-report.json"] == context["recovery"]["original_raw"]
        approval = json.loads(uploaded[cwd + "/training-approval.json"])
        assert approval["training_mode"] == "resume_recovered_training_checkpoint"
        rebuilt = m.reconstruct_spec(spec, guard)
        assert rebuilt.command.runtime_registration.root == context["fit_evidence"]["registration"]["root"]
        # Production admission logic with explicit local retained-metadata reader.
        # This is not a private Linux-FD/kernel/old-claim execution proof.
        available = dict(uploaded)
        for plan_path in (PROJECT / "runtime/dfine-development/lab-stage-v2/transfer-plan.json",
                          PROJECT / "runtime/dfine-development/transaction-v6/patch-plan.json"):
            plan = json.loads(plan_path.read_bytes())
            for row in plan["files"]:
                local = Path(row["local_path"])
                if local.suffix == ".json":
                    available[row.get("remote_path", plan.get("root", "") + "/" + row["relative_path"])] = local.read_bytes()
        def records(value):
            if isinstance(value, dict):
                if {"path", "sha256", "raw_base64"} <= set(value):
                    raw = base64.b64decode(value["raw_base64"], validate=True)
                    assert hashlib.sha256(raw).hexdigest() == value["sha256"]
                    available[value["path"]] = raw
                for item in value.values(): records(item)
            elif isinstance(value, list):
                for item in value: records(item)
        records(context["fit_report"]); records(context["recovery"]["report"])
        old_path = PROJECT / "tools/run-lab-dfine-train-v3.py"
        old_loader = importlib.util.spec_from_file_location("_train_peer_retained_original_v3", old_path)
        old = importlib.util.module_from_spec(old_loader)
        sys.modules[old_loader.name] = old
        old_loader.loader.exec_module(old)
        old_context = old.parent_evidence()
        stopped = context["recovery"]["original_report"]
        old_spec = old.reconstruct_spec(stopped["spec"], old.guard_module())
        old_approval = old.approval(stopped["job_id"], stopped["training_run_id"], 0, old_spec.gpu_uuid,
            old_spec.policy, old_context["fit_evidence"], old_context["plan"], old.cuda.fingerprint(old_context["fit_report"]))
        old_raw = old.canonical_bytes(old_approval)
        assert hashlib.sha256(old_raw).hexdigest() == m.LEGACY_APPROVAL["sha256"]
        available[m.LEGACY_APPROVAL["path"]] = old_raw
        fit_root = m.ROOT + "/" + context["fit_evidence"]["fit_job_id"] + "/fit-probe/"
        for name, basename in (("fit_receipt", "fit-probe-receipt.json"),
                               ("checkpoint_receipt", "probe-roundtrip.receipt.json"),
                               ("numeric_diagnostics", "numeric-diagnostics.json")):
            retained = context["fit_report"]["post_exit_audit"][name]
            raw = m.canonical_bytes(retained["value"])
            assert hashlib.sha256(raw).hexdigest() == retained["sha256"]
            available[fit_root + basename] = raw
        def read_json(spec, pin):
            guard._training_pin(spec, pin)
            raw = available[pin["path"]]
            assert hashlib.sha256(raw).hexdigest() == pin["sha256"], pin["path"]
            return json.loads(raw)
        def runtime_bytes(path, uid, *, limit, expected_sha256):
            remote = str(path).replace("\\", "/")
            remote = remote[remote.index(m.ROOT):]
            raw = available[remote]
            assert uid == 1015 and len(raw) <= limit and hashlib.sha256(raw).hexdigest() == expected_sha256
            return raw
        monkeypatch.setattr(guard, "_runtime_bytes", runtime_bytes)
        assert guard.validate_training_approval(rebuilt, read_json=read_json) == approval
    assert not any(name in sys.modules for name in ("torch", "torchvision", "transformers"))
