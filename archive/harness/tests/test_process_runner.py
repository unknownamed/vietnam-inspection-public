"""Only explicit standard-library fake workers run here; no model is imported."""

import ctypes
from ctypes import wintypes
import json
import os
from pathlib import Path
import sys

import pytest

from mnc_harness.process_runner import CpuWorkerExecutor, WorkerExecutionError


@pytest.fixture
def fake_worker(tmp_path):
    modules = tmp_path / "explicit_test_modules"
    modules.mkdir()
    (modules / "fake_cpu_worker.py").write_text('''
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import time

parser = argparse.ArgumentParser()
for name in ("request", "manifest", "output"):
    parser.add_argument("--" + name, required=True)
args = parser.parse_args()
request = json.loads(Path(args.request).read_text(encoding="utf-8"))
manifest = json.loads(Path(args.manifest).read_text(encoding="utf-8"))
output = Path(args.output)
action = request.get("action", "ok")
if action in ("usagefail", "invalid_usage"):
    usage = {"input_tokens": 100, "cached_input_tokens": 40, "output_tokens": 20, "reasoning_output_tokens": None}
    if action == "invalid_usage":
        usage["private_text"] = "SENSITIVE_TEST_SENTINEL"
    (output.parent / "usage-checkpoint.json").write_text(json.dumps(usage), encoding="utf-8")
    sys.exit(7)
if action == "fail":
    sys.stderr.write("SENSITIVE_TEST_SENTINEL" * 10000)
    sys.exit(7)
if action == "sleep":
    time.sleep(10)
if action == "memory":
    allocation = bytearray(512 * 1024 * 1024)
if action in ("array", "nan", "malformed", "oversize"):
    output.write_bytes({"array": b"[]", "nan": b'{"x":NaN}', "malformed": b"\\xff",
                       "oversize": b"x" * 4096}[action])
    sys.exit(0)
result = {"value": manifest.get("value"), "cwd": os.getcwd(),
          "cuda_visible_devices": os.environ.get("CUDA_VISIBLE_DEVICES"),
          "threads": os.environ.get("OMP_NUM_THREADS"),
          "bytecode_disabled": sys.dont_write_bytecode,
          "parent_secret_inherited": "OPENAI_API_KEY" in os.environ}
(output.parent / "upstream-source" / "nested").mkdir(parents=True)
(output.parent / "upstream-source" / "nested" / "fake_source.py").write_text("# Explicit fake source")
if action in ("descendant", "timeout_descendant"):
    descendant = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(20)"],
                                  stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                  stderr=subprocess.DEVNULL)
    result["descendant_pid"] = descendant.pid
    if request.get("owned_pid_marker"):
        Path(request["owned_pid_marker"]).write_text(str(descendant.pid))
sys.stdout.write("SENSITIVE_TEST_SENTINEL")
sys.stderr.write("SENSITIVE_TEST_SENTINEL")
output.write_text(json.dumps(result), encoding="utf-8")
if action == "timeout_descendant":
    time.sleep(10)
''', encoding="utf-8")
    return modules


def executor(tmp_path, fake_worker, **kwargs):
    return CpuWorkerExecutor(
        tmp_path / "runtime", execution_enabled=True,
        worker_module="fake_cpu_worker", module_search_paths=(fake_worker,),
        timeout_seconds=kwargs.pop("timeout_seconds", 3),
        memory_limit_mb=kwargs.pop("memory_limit_mb", 256), **kwargs,
    )


def receipt(executor):
    assert executor.last_receipt_path is not None
    return json.loads(executor.last_receipt_path.read_text(encoding="utf-8"))


def assert_stopped(pid):
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    kernel.OpenProcess.restype = wintypes.HANDLE
    kernel.WaitForSingleObject.argtypes = [wintypes.HANDLE, wintypes.DWORD]
    kernel.CloseHandle.argtypes = [wintypes.HANDLE]
    handle = kernel.OpenProcess(0x100000, False, pid)  # SYNCHRONIZE, no termination rights
    if handle:
        try:
            assert kernel.WaitForSingleObject(handle, 0) == 0
        finally:
            kernel.CloseHandle(handle)


def test_disabled_does_not_create_files_or_processes(tmp_path, monkeypatch):
    def forbidden(*args, **kwargs):
        pytest.fail("disabled executor created a child")
    monkeypatch.setattr("mnc_harness.process_runner._WindowsJob", forbidden)
    run = CpuWorkerExecutor(tmp_path / "runtime")
    with pytest.raises(WorkerExecutionError, match="execution_disabled"):
        run({}, {})
    assert not run.runtime_root.exists()
    assert run.last_receipt_path is None
    assert run.python_executable == Path(sys.executable).resolve()


@pytest.mark.parametrize("kwargs", [
    {"timeout_seconds": 0}, {"timeout_seconds": float("nan")},
    {"memory_limit_mb": 1}, {"max_cpu_threads": 0},
    {"max_output_bytes": 0}, {"worker_module": "fake; command"},
    {"execution_enabled": "yes"},
])
def test_configuration_rejects_invalid_limits(tmp_path, kwargs):
    with pytest.raises(ValueError):
        CpuWorkerExecutor(tmp_path, **kwargs)


@pytest.mark.skipif(os.name != "nt", reason="Windows Job containment is required")
def test_success_isolated_cpu_environment_and_private_ownership(tmp_path, fake_worker, monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "SENSITIVE_TEST_SENTINEL")
    run = executor(tmp_path, fake_worker)
    result = run({}, {"value": 42})
    evidence = receipt(run)
    assert result["value"] == 42
    assert result["cwd"] == evidence["cwd"]
    assert result["cuda_visible_devices"] == "-1"
    assert result["threads"] == "4"
    assert result["bytecode_disabled"] is True
    assert result["parent_secret_inherited"] is False
    assert evidence["state"] == "succeeded"
    assert evidence["owner_sid"].startswith("S-")
    assert evidence["process_created_filetime"] > 0
    assert evidence["job_assigned_before_resume"] is True
    assert evidence["breakaway_allowed"] is False
    assert evidence["cleanup_verified"] is True
    assert evidence["remaining_processes"] == 0
    assert evidence["payload_cleanup_verified"] is True
    assert_stopped(evidence["pid"])
    folder = run.last_receipt_path.parent
    assert not any((folder / name).exists() for name in ("request.json", "manifest.json", "output.json"))
    assert not list(folder.rglob("*.pyc"))
    assert [path.name for path in folder.iterdir()] == ["receipt.json"]
    assert "SENSITIVE_TEST_SENTINEL" not in run.last_receipt_path.read_text(encoding="utf-8")
    first_folder = folder
    run({}, {})
    assert run.last_receipt_path.parent != first_folder


@pytest.mark.skipif(os.name != "nt", reason="Windows Job containment is required")
@pytest.mark.parametrize("action,code,kwargs", [
    ("fail", "worker_failed", {}),
    ("sleep", "worker_timeout", {"timeout_seconds": 0.2}),
    ("array", "invalid_worker_output", {}),
    ("nan", "invalid_worker_output", {}),
    ("malformed", "invalid_worker_output", {}),
    ("oversize", "worker_output_too_large", {"max_output_bytes": 512}),
    ("memory", "worker_failed", {"memory_limit_mb": 96}),
])
def test_failure_timeout_memory_and_output_limits_clean_up(tmp_path, fake_worker, action, code, kwargs):
    run = executor(tmp_path, fake_worker, **kwargs)
    with pytest.raises(WorkerExecutionError) as caught:
        run({"action": action}, {})
    assert caught.value.code == code
    assert str(caught.value) == code
    assert caught.value.receipt_path == run.last_receipt_path
    evidence = receipt(run)
    assert evidence["state"] == "failed"
    assert evidence["error_code"] == code
    assert evidence["cleanup_verified"] is True
    assert evidence["remaining_processes"] == 0
    assert_stopped(evidence["pid"])
    assert "SENSITIVE_TEST_SENTINEL" not in run.last_receipt_path.read_text(encoding="utf-8")


@pytest.mark.skipif(os.name != "nt", reason="Windows Job containment is required")
@pytest.mark.parametrize("action", ["descendant", "timeout_descendant"])
def test_descendants_end_on_success_and_timeout(tmp_path, fake_worker, action):
    marker = tmp_path / "owned_descendant_pid.txt"
    run = executor(tmp_path, fake_worker, timeout_seconds=0.4 if action == "timeout_descendant" else 3)
    if action == "timeout_descendant":
        with pytest.raises(WorkerExecutionError, match="worker_timeout"):
            run({"action": action, "owned_pid_marker": str(marker)}, {})
    else:
        result = run({"action": action, "owned_pid_marker": str(marker)}, {})
        assert result["descendant_pid"] == int(marker.read_text())
    assert marker.is_file()
    assert_stopped(int(marker.read_text()))
    assert receipt(run)["cleanup_verified"] is True
    assert receipt(run)["remaining_processes"] == 0


@pytest.mark.skipif(os.name != "nt", reason="Windows Job containment is required")
@pytest.mark.parametrize("payload,manifest,code", [
    ({"device": "cuda"}, {}, "cpu_worker_required"),
    ({"password": "test-only"}, {}, "invalid_worker_input"),
    ({}, {"nested": {"api-key": "test-only"}}, "invalid_worker_input"),
    ({"x": float("nan")}, {}, "invalid_worker_input"),
    ({"x": "x" * (2 * 1024 * 1024)}, {}, "worker_input_too_large"),
])
def test_input_rejected_before_creating_child(tmp_path, fake_worker, monkeypatch, payload, manifest, code):
    def forbidden(*args, **kwargs):
        pytest.fail("invalid input created a child")
    monkeypatch.setattr("mnc_harness.process_runner._WindowsJob", forbidden)
    run = executor(tmp_path, fake_worker)
    with pytest.raises(WorkerExecutionError, match=code):
        run(payload, manifest)
    assert not run.runtime_root.exists()


@pytest.mark.skipif(os.name != "nt", reason="Windows Job containment is required")
def test_concurrent_call_rejected(tmp_path, fake_worker):
    run = executor(tmp_path, fake_worker)
    run._lock.acquire()
    try:
        with pytest.raises(WorkerExecutionError, match="worker_busy"):
            run({}, {})
    finally:
        run._lock.release()
    assert not run.runtime_root.exists()


@pytest.mark.skipif(os.name != "nt", reason="Windows Job containment is required")
def test_start_failure_has_no_ownership_guess_or_external_kill(tmp_path, fake_worker):
    fake_executable = tmp_path / "not_an_executable.exe"
    fake_executable.write_text("explicit fake fixture")
    run = CpuWorkerExecutor(tmp_path / "runtime", fake_executable, execution_enabled=True)
    with pytest.raises(WorkerExecutionError, match="worker_start_or_io_failed"):
        run({}, {})
    evidence = receipt(run)
    assert evidence["cleanup_verified"] is True
    assert evidence["remaining_processes"] == 0
    assert "pid" not in evidence


@pytest.mark.skipif(os.name != "nt", reason="Windows Job containment is required")
def test_ownership_mismatch_never_resumes_worker(tmp_path, fake_worker, monkeypatch):
    owners = iter(("S-explicit-fake-child", "S-explicit-fake-parent"))
    monkeypatch.setattr("mnc_harness.process_runner._WindowsApi.owner_sid", lambda *args: next(owners))
    run = executor(tmp_path, fake_worker)
    with pytest.raises(WorkerExecutionError, match="worker_ownership_unverified"):
        run({}, {})
    evidence = receipt(run)
    assert evidence["cleanup_verified"] is True
    assert evidence["remaining_processes"] == 0
    assert "output_sha256" not in evidence


@pytest.mark.skipif(os.name != "nt", reason="Windows Job containment is required")
def test_interruption_cleans_up_before_propagating(tmp_path, fake_worker, monkeypatch):
    def interrupt(*args):
        raise KeyboardInterrupt()
    monkeypatch.setattr("mnc_harness.process_runner._WindowsJob.poll", interrupt)
    run = executor(tmp_path, fake_worker)
    with pytest.raises(KeyboardInterrupt):
        run({"action": "sleep"}, {})
    evidence = receipt(run)
    assert evidence["error_code"] == "worker_interrupted"
    assert evidence["cleanup_verified"] is True
    assert evidence["remaining_processes"] == 0
    assert_stopped(evidence["pid"])


@pytest.mark.skipif(os.name != "nt", reason="Windows Job containment is required")
def test_cleanup_uncertainty_prevents_success_return(tmp_path, fake_worker, monkeypatch):
    from mnc_harness.process_runner import _WindowsJob
    real_cleanup = _WindowsJob.cleanup
    def uncertain_cleanup(child):
        real_cleanup(child)  # Test still really removes its own child.
        raise WorkerExecutionError("worker_cleanup_unverified")
    monkeypatch.setattr(_WindowsJob, "cleanup", uncertain_cleanup)
    run = executor(tmp_path, fake_worker)
    with pytest.raises(WorkerExecutionError, match="worker_cleanup_unverified"):
        run({}, {})
    evidence = receipt(run)
    assert evidence["cleanup_verified"] is False
    assert evidence["state"] == "failed"
    assert_stopped(evidence["pid"])


@pytest.mark.skipif(os.name != "nt", reason="Windows Job containment is required")
@pytest.mark.parametrize("action,valid", [("usagefail", True), ("invalid_usage", False)])
def test_failure_preserves_only_numeric_usage_before_discarding_payload(tmp_path, fake_worker, action, valid):
    subject = executor(tmp_path, fake_worker)
    with pytest.raises(WorkerExecutionError):
        subject({"action": action}, {})
    saved = receipt(subject)
    assert saved["cleanup_verified"] is True
    assert saved["usage_checkpoint_status"] == ("verified" if valid else "invalid")
    if valid:
        assert saved["observed_usage"] == {"input_tokens": 100, "cached_input_tokens": 40,
                                           "output_tokens": 20, "reasoning_output_tokens": None}
    else:
        assert "observed_usage" not in saved
    assert "SENSITIVE_TEST_SENTINEL" not in json.dumps(saved)
    assert not (subject.last_receipt_path.parent / "usage-checkpoint.json").exists()
