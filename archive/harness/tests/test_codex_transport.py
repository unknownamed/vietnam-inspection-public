"""Explicit standard-library fake native processes/workers only; no AI calls."""

import io
import hashlib
import json
import os
from pathlib import Path
import subprocess
import time
from uuid import uuid4

import pytest

from mnc_harness.codex_transport import CodexCliTransport, DISABLED_FEATURES, NATIVE_VERSION, valid_usage
from mnc_harness.codex_worker import MAX_LINE_BYTES, MAX_STREAM_BYTES, NativeEvents, _drain, native_command, run
from mnc_harness.process_runner import CpuWorkerExecutor, WorkerExecutionError


USAGE = {"input_tokens": 31, "cached_input_tokens": 7, "output_tokens": 19, "reasoning_output_tokens": None}
PROPOSAL = {"action": "review"}
SCHEMA = {"type": "object", "properties": {"action": {"type": "string", "enum": ["review"]}},
          "required": ["action"], "additionalProperties": False}
REQUEST = {"prompt": "Explicit fake planning request", "schema": SCHEMA}


@pytest.fixture
def native_bundle(tmp_path):
    bundle = tmp_path / "explicit_fake_native_bundle"
    executable = bundle / "vendor" / "x86_64-pc-windows-msvc" / "bin" / "codex.exe"
    executable.parent.mkdir(parents=True)
    executable.write_bytes(b"MZ_EXPLICIT_TEST_FIXTURE_NEVER_EXECUTED")
    (bundle / "package.json").write_text(json.dumps({"name": "@openai/codex", "version": NATIVE_VERSION + "-win32-x64"}), encoding="utf-8")
    auth = tmp_path / "explicit_empty_test_auth_home"
    auth.mkdir()
    return executable, auth


def transport(tmp_path, native_bundle, **kwargs):
    executable, auth = native_bundle
    return CodexCliTransport(tmp_path / "runtime", executable, auth_home=auth, execution_enabled=True, **kwargs)


class FakeExecutor:
    def __init__(self, root, *, payload=None, error=None, cleaned=True, usage=USAGE):
        self.root, self.payload, self.error, self.cleaned, self.usage = root, payload, error, cleaned, usage
        self.last_receipt_path = None
        self.calls = []

    def __call__(self, request, manifest):
        self.calls.append((request, manifest))
        folder = self.root / str(uuid4())
        folder.mkdir(parents=True)
        self.last_receipt_path = folder / "receipt.json"
        evidence = {"schema_version": 1, "cwd": str(folder.resolve()), "cleanup_verified": self.cleaned,
                    "payload_cleanup_verified": self.cleaned, "remaining_processes": 0,
                    "process_group": "private_windows_job", "job_assigned_before_resume": True,
                    "breakaway_allowed": False, "observed_usage": self.usage,
                    "worker_module": "mnc_harness.codex_worker",
                    "request_sha256": hashlib.sha256(json.dumps(request, ensure_ascii=False, allow_nan=False, separators=(",", ":")).encode()).hexdigest(),
                    "manifest_sha256": hashlib.sha256(json.dumps(manifest, ensure_ascii=False, allow_nan=False, separators=(",", ":")).encode()).hexdigest()}
        self.last_receipt_path.write_text(json.dumps(evidence), encoding="utf-8")
        if self.error:
            raise WorkerExecutionError(self.error, self.last_receipt_path)
        return self.payload or {"schema_version": 1, "ok": True, "proposal": PROPOSAL,
                                "usage": self.usage, "error_code": None}


def encoded_events(*events):
    return b"".join(json.dumps(value).encode() + b"\n" for value in events)


def completed(usage=USAGE):
    return {"type": "turn.completed", "usage": usage}


class FakeNative:
    def __init__(self, args, *, events=None, last=None, code=0, timeout=False, **kwargs):
        self.stdout = io.BytesIO(events if events is not None else encoded_events(
            {"type": "item.completed", "item": {"type": "reasoning", "text": "PRIVATE_REASONING_SENTINEL"}},
            {"type": "item.completed", "item": {"type": "agent_message", "text": json.dumps(PROPOSAL)}}, completed()))
        self.code, self.timeout = code, timeout
        path = Path(args[args.index("--output-last-message") + 1])
        path.write_bytes(last if last is not None else json.dumps(PROPOSAL).encode())
        assert kwargs["stdin"].read().decode() == REQUEST["prompt"]
        assert kwargs["stderr"] == subprocess.DEVNULL
        assert kwargs["stdout"] == subprocess.PIPE
        assert kwargs["shell"] is False
        assert "OPENAI_API_KEY" not in kwargs["env"]
        assert "PRIVATE_REASONING_SENTINEL" not in str(kwargs)
        assert Path(kwargs["cwd"]).name.startswith("agent-")
        self.options = kwargs

    def wait(self, timeout):
        if self.timeout:
            raise subprocess.TimeoutExpired("explicit_fake_native", timeout)
        return self.code

    def poll(self):
        return None if self.timeout else self.code


def fake_worker_run(tmp_path, native_bundle, **native_kwargs):
    value = transport(tmp_path, native_bundle, timeout_seconds=0.1)
    runtime = tmp_path / ("worker-" + str(uuid4()))
    runtime.mkdir()
    calls = []
    def popen(args, **kwargs):
        child = FakeNative(args, **native_kwargs, **kwargs)
        calls.append(child)
        return child
    result = run(REQUEST, value._snapshot, runtime, popen=popen)
    return result, runtime, calls


def test_default_off_creates_no_files_or_workers(tmp_path, native_bundle, monkeypatch):
    executable, auth = native_bundle
    def forbidden(*args, **kwargs):
        pytest.fail("Default-off transport attempted to create a worker")
    monkeypatch.setattr("mnc_harness.codex_transport.CpuWorkerExecutor", forbidden)
    value = CodexCliTransport(tmp_path / "never_created", executable, auth_home=auth, executor=forbidden)
    result = value(REQUEST)
    assert result == {"schema_version": 1, "ok": False, "proposal": None, "usage": None,
                      "cleanup_verified": True, "error_code": "execution_disabled", "receipt_path": None}
    assert not value.root.exists()
    assert len(value.fingerprint) == 64


@pytest.mark.parametrize("kwargs", [{"timeout_seconds": 0}, {"timeout_seconds": float("nan")},
    {"timeout_seconds": 3601}, {"memory_limit_mb": 63}, {"memory_limit_mb": 16385},
    {"execution_enabled": "true"}, {"reasoning_effort": "high;command"}, {"model": ""}])
def test_configuration_limits(tmp_path, native_bundle, kwargs):
    executable, auth = native_bundle
    with pytest.raises(ValueError):
        CodexCliTransport(tmp_path, executable, auth_home=auth, **kwargs)


def test_fingerprint_covers_executable_version_code_and_configuration(tmp_path, native_bundle):
    a = transport(tmp_path, native_bundle)
    b = transport(tmp_path, native_bundle)
    assert a.fingerprint == b.fingerprint
    assert a.fingerprint != transport(tmp_path, native_bundle, model="explicit-test-model").fingerprint
    assert a._snapshot["actual_model"] is None
    assert a._snapshot["requested_model"] is None
    native_bundle[0].write_bytes(b"MZ_CHANGED_EXPLICIT_FIXTURE")
    assert a(REQUEST)["error_code"] == "codex_fingerprint_changed"
    assert not a.root.exists()


@pytest.mark.parametrize("suffix", [".cmd", ".ps1", ".bat", ".py"])
def test_shell_wrappers_rejected_without_executor(tmp_path, native_bundle, suffix):
    executable, auth = native_bundle
    value = CodexCliTransport(tmp_path / "runtime", executable.with_suffix(suffix), auth_home=auth, execution_enabled=True)
    assert value(REQUEST)["error_code"] == "codex_native_executable_required"
    assert not value.root.exists()


def test_version_auth_and_request_guards(tmp_path, native_bundle):
    executable, auth = native_bundle
    value = CodexCliTransport(tmp_path / "runtime", executable, execution_enabled=True)
    assert value(REQUEST)["error_code"] == "codex_auth_home_required"
    package = executable.parents[3] / "package.json"
    package.write_text(json.dumps({"name": "@openai/codex", "version": "0.1.0-win32-x64"}))
    value = transport(tmp_path, native_bundle)
    assert value(REQUEST)["error_code"] == "codex_version_mismatch"
    assert value(dict(REQUEST, executable="untrusted"))["error_code"] == "invalid_codex_request"
    assert not value.root.exists()


def test_success_requires_parent_job_and_payload_cleanup_evidence(tmp_path, native_bundle):
    fake = FakeExecutor(tmp_path / "runtime")
    result = transport(tmp_path, native_bundle, executor=fake)(REQUEST)
    assert result["ok"] is True
    assert result["usage"] == USAGE
    assert result["proposal"] == PROPOSAL
    assert result["cleanup_verified"] is True
    assert result["error_code"] is None
    assert fake.calls[0][0] == REQUEST
    assert fake.calls[0][1]["disabled_features"] == list(DISABLED_FEATURES)


@pytest.mark.parametrize("failure", ["worker_timeout", "worker_output_too_large", "worker_failed"])
def test_executor_failure_recovers_observed_usage_from_receipt(tmp_path, native_bundle, failure):
    result = transport(tmp_path, native_bundle, executor=FakeExecutor(tmp_path / "runtime", error=failure))(REQUEST)
    assert result["ok"] is False
    assert result["proposal"] is None
    assert result["usage"] == USAGE
    assert result["cleanup_verified"] is True
    assert result["error_code"] == failure


def test_missing_usage_or_uncertain_cleanup_never_reports_success(tmp_path, native_bundle):
    fake = FakeExecutor(tmp_path / "runtime", cleaned=False)
    result = transport(tmp_path, native_bundle, executor=fake)(REQUEST)
    assert result["error_code"] == "codex_cleanup_unverified"
    assert result["usage"] == USAGE
    result = transport(tmp_path, native_bundle, executor=FakeExecutor(tmp_path / "runtime", usage=None))(REQUEST)
    assert result["error_code"] == "codex_usage_unknown"
    assert result["usage"] is None


@pytest.mark.parametrize("mutation", ["same_path", "older_path", "other_request", "other_manifest", "other_worker"])
def test_previous_or_unbound_receipt_never_reuses_usage(tmp_path, native_bundle, mutation):
    fake = FakeExecutor(tmp_path / "runtime")
    value = transport(tmp_path, native_bundle, executor=fake)
    assert value(REQUEST)["ok"] is True
    original = fake.last_receipt_path
    if mutation == "older_path":
        assert value(REQUEST)["ok"] is True
    def second(request, manifest):
        if mutation == "same_path":
            raise RuntimeError("Explicit fake pre-start failure")
        if mutation == "older_path":
            fake.last_receipt_path = original
            raise WorkerExecutionError("worker_failed", original)
        payload = fake(request, manifest)
        evidence = json.loads(fake.last_receipt_path.read_text(encoding="utf-8"))
        key = {"other_request": "request_sha256", "other_manifest": "manifest_sha256", "other_worker": "worker_module"}[mutation]
        evidence[key] = "explicitly_wrong"
        fake.last_receipt_path.write_text(json.dumps(evidence), encoding="utf-8")
        return payload
    class SecondExecutor:
        @property
        def last_receipt_path(self):
            return fake.last_receipt_path
        def __call__(self, request, manifest):
            return second(request, manifest)
    value._executor = SecondExecutor()
    result = value(REQUEST)
    assert result["ok"] is False
    assert result["usage"] is None
    assert result["cleanup_verified"] is False
    assert result["receipt_path"] is None
    if mutation == "same_path":
        assert fake.last_receipt_path == original


def test_command_has_fixed_guards_and_stdin_prompt(tmp_path, native_bundle):
    value = transport(tmp_path, native_bundle, model="explicit-test-model")
    args = native_command(value._snapshot, tmp_path / "schema.json", tmp_path / "last.json")
    assert args[0] == str(native_bundle[0])
    assert args[1:3] == ["exec", "--ignore-user-config"]
    assert args.count("exec") == 1
    for feature in DISABLED_FEATURES:
        assert args[args.index(feature) - 1] == "--disable"
    for required in ("--ignore-user-config", "--json", "--ephemeral", "--skip-git-repo-check"):
        assert required in args
    assert args[args.index("--sandbox") + 1] == "read-only"
    assert 'approval_policy="never"' in args
    assert 'web_search="disabled"' in args
    assert 'model_reasoning_effort="high"' in args
    assert "max_tokens" not in str(args)
    assert args[-1] == "-"
    assert REQUEST["prompt"] not in str(args)


def test_native_success_discards_reasoning_and_preserves_unknown_breakdown(tmp_path, native_bundle, monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "PARENT_SECRET_SENTINEL")
    result, runtime, calls = fake_worker_run(tmp_path, native_bundle)
    assert result["ok"] is True
    assert result["proposal"] == PROPOSAL
    assert result["usage"] == USAGE
    assert result["usage"]["reasoning_output_tokens"] is None
    assert json.loads((runtime / "usage-checkpoint.json").read_text()) == USAGE
    assert "PRIVATE_REASONING_SENTINEL" not in json.dumps(result)
    assert "PARENT_SECRET_SENTINEL" not in json.dumps(result)
    assert calls[0].options["env"]["CODEX_HOME"] == str(native_bundle[1])
    assert not (native_bundle[1] / "config.toml").exists()


@pytest.mark.parametrize("kwargs,code", [
    ({"code": 7}, "codex_native_failed"),
    ({"timeout": True}, "codex_timeout"),
    ({"last": b"{bad json"}, "codex_invalid_proposal_json"),
    ({"last": b"{}", "events": encoded_events(completed())}, "codex_proposal_schema_mismatch"),
    ({"events": encoded_events({"type": "turn.failed"}, completed())}, "codex_turn_failed"),
    ({"events": b"not json\n" + encoded_events(completed())}, "codex_invalid_event_json"),
])
def test_native_failures_preserve_actual_usage(tmp_path, native_bundle, kwargs, code):
    result, runtime, _ = fake_worker_run(tmp_path, native_bundle, **kwargs)
    assert result["ok"] is False
    assert result["error_code"] == code
    assert result["proposal"] is None
    assert result["usage"] == USAGE
    assert json.loads((runtime / "usage-checkpoint.json").read_text()) == USAGE


def test_usage_must_come_from_turn_completed_with_known_totals(tmp_path, native_bundle):
    result, _, _ = fake_worker_run(tmp_path, native_bundle, events=encoded_events(
        {"type": "item.completed", "item": {"type": "agent_message", "text": json.dumps(PROPOSAL), "usage": USAGE}}))
    assert result["error_code"] == "codex_usage_unknown"
    assert result["usage"] is None
    result, _, _ = fake_worker_run(tmp_path, native_bundle, events=encoded_events(completed({"input_tokens": 31, "output_tokens": 19})))
    assert result["ok"] is True
    assert result["usage"] == dict(USAGE, cached_input_tokens=None)
    for usage in ({"input_tokens": 31}, dict(USAGE, output_tokens=-1), dict(USAGE, input_tokens=True)):
        assert not valid_usage(usage)


@pytest.mark.parametrize("body,code", [
    (b"x" * (MAX_LINE_BYTES + 1), "codex_event_line_too_large"),
    ((b'{"type":"ignored"}\n') * (MAX_STREAM_BYTES // 18 + 10), "codex_stream_too_large"),
], ids=["long-line", "large-stream"])
def test_event_limits_keep_prior_usage_and_never_store_event_text(tmp_path, body, code):
    state = NativeEvents(tmp_path / "usage-checkpoint.json")
    _drain(io.BytesIO(encoded_events(completed()) + body), state)
    assert state.failure == code
    assert state.usage == USAGE
    assert state.final_message is None
    assert [item.name for item in tmp_path.iterdir()] == ["usage-checkpoint.json"]


def test_local_schema_refs_and_strict_nested_properties(tmp_path, native_bundle):
    from mnc_harness.codex_worker import _matches
    schema = {"type": "object", "$defs": {"Action": SCHEMA}, "properties": {"item": {"$ref": "#/$defs/Action"}},
              "required": ["item"], "additionalProperties": False}
    assert _matches({"item": PROPOSAL}, schema)
    assert not _matches({"item": dict(PROPOSAL, extra=True)}, schema)
    assert not _matches(PROPOSAL, {"$ref": "https://example.invalid/schema.json"})


def test_oversize_last_message_fails_without_returning_proposal(tmp_path, native_bundle):
    result, _, _ = fake_worker_run(tmp_path, native_bundle, last=b"x" * (MAX_STREAM_BYTES + 1))
    assert result["ok"] is False
    assert result["error_code"] == "codex_final_message_too_large"
    assert result["proposal"] is None


@pytest.mark.skipif(os.name != "nt", reason="Private Windows Job containment is required")
@pytest.mark.parametrize("mode", ["ok", "timeout"])
def test_explicit_fake_subprocess_uses_existing_job_executor(tmp_path, native_bundle, mode):
    modules = tmp_path / "explicit_test_modules"
    modules.mkdir()
    package = modules / "mnc_harness"
    package.mkdir()
    (package / "__init__.py").write_text("# Explicit fake worker package", encoding="utf-8")
    (package / "codex_worker.py").write_text('''
import argparse
import json
import time
from pathlib import Path
parser = argparse.ArgumentParser()
for name in ("request", "manifest", "output"):
    parser.add_argument("--" + name, required=True)
args = parser.parse_args()
request = json.loads(Path(args.request).read_text(encoding="utf-8"))
output = Path(args.output)
usage = {"input_tokens":31,"cached_input_tokens":7,"output_tokens":19,"reasoning_output_tokens":None}
(output.parent / "usage-checkpoint.json").write_text(json.dumps(usage))
(output.parent / "prompt.txt").write_text("DISPOSABLE_FAKE_PROMPT")
if request["prompt"].endswith("timeout"):
    time.sleep(5)
output.write_text(json.dumps({"schema_version":1,"ok":True,"proposal":{"action":"review"},"usage":usage,"error_code":None}))
''', encoding="utf-8")
    executor = CpuWorkerExecutor(tmp_path / "runtime", execution_enabled=True, timeout_seconds=0.4 if mode == "timeout" else 3,
                                 memory_limit_mb=256, worker_module="mnc_harness.codex_worker", module_search_paths=(modules,))
    result = transport(tmp_path, native_bundle, executor=executor)(dict(REQUEST, prompt="Explicit fake " + mode))
    assert result["ok"] is (mode == "ok")
    assert result["cleanup_verified"] is True
    assert result["usage"] == USAGE
    if mode == "timeout":
        assert result["error_code"] == "worker_timeout"
    receipt = Path(result["receipt_path"])
    evidence = json.loads(receipt.read_text(encoding="utf-8"))
    assert evidence["observed_usage"] == USAGE
    assert [path.name for path in receipt.parent.iterdir()] == ["receipt.json"]
    assert "DISPOSABLE_FAKE_PROMPT" not in receipt.read_text(encoding="utf-8")
