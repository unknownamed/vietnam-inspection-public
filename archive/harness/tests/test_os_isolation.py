"""Unit contracts plus explicitly opted-in live Linux boundary checks."""

import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time
from types import SimpleNamespace
from uuid import uuid4

import pytest
from test_development_data import registry

from mnc_harness.candidates import canonical
from mnc_harness.os_isolation import WslBubblewrapExecutor, _hash, _plain
from mnc_harness.research import ProviderFailure


ROOT = Path(__file__).resolve().parent.parent
BWRAP = ROOT / "runtime/os-isolation/toolchain/extracted/usr/bin/bwrap"


def _provider(**overrides):
    values = dict(distribution="Ubuntu-24.04", bubblewrap_path=BWRAP,
                  bubblewrap_sha256="a" * 64, supervisor_sha256="b" * 64,
                  linux_python_sha256="c" * 64, seccomp_library_sha256="d" * 64,
                  evidence_ref="tests:owned-wsl-boundary")
    values.update(overrides)
    return WslBubblewrapExecutor(**values)


def test_construction_is_inert(monkeypatch):
    def forbidden(*args, **kwargs):
        raise AssertionError("constructor performed I/O")
    monkeypatch.setattr(subprocess, "run", forbidden)
    monkeypatch.setattr(subprocess, "Popen", forbidden)
    monkeypatch.setattr(Path, "open", forbidden)
    provider = _provider()
    assert provider.boundary.mechanism == "external_os_isolation"
    assert len(provider.configuration_fingerprint) == 64


@pytest.mark.parametrize("change", [{"distribution": "Ubuntu;id"}, {"linux_python": "/tmp/python"},
                                   {"linux_python_sha256": "bad"}, {"supervisor_sha256": ""}])
def test_invalid_configuration_rejected(change):
    with pytest.raises(ValueError):
        _provider(**change)


def test_configuration_pins_change_identity():
    assert _provider().configuration_fingerprint != _provider(linux_python_sha256="e" * 64).configuration_fingerprint
    assert _provider().configuration_fingerprint != _provider(seccomp_library_sha256="e" * 64).configuration_fingerprint


def test_receipt_other_path_cannot_prove_cleanup(tmp_path):
    executor = SimpleNamespace(last_receipt_path=tmp_path / "expected.json", runtime_root=tmp_path)
    path = tmp_path / "other.json"
    path.write_text("{}")
    assert _provider().verify_cleanup_receipt(path, request_sha256="a" * 64,
                                            manifest_sha256="b" * 64, cpu_executor=executor) is None


def test_missing_actual_enforcement_receipt_cannot_prove_cleanup(tmp_path):
    run = tmp_path / "workers" / "00000000-0000-4000-8000-ff4c3810aae3"
    run.mkdir(parents=True)
    path = run / "receipt.json"
    path.write_text(json.dumps({"cleanup_verified": True, "payload_cleanup_verified": True}))
    executor = SimpleNamespace(last_receipt_path=path, runtime_root=run.parent,
                               max_cpu_threads=4, memory_limit_mb=512, timeout_seconds=5)
    assert _provider().verify_cleanup_receipt(path, request_sha256="a" * 64,
                                            manifest_sha256="b" * 64, cpu_executor=executor) is None


LIVE = pytest.mark.skipif(os.name != "nt" or os.environ.get("MNC_WSL_ISOLATION_TEST") != "1",
                          reason="explicit local WSL boundary execution opt-in required")


@pytest.fixture
def live_provider():
    if not BWRAP.is_file():
        pytest.skip("owned bubblewrap toolchain not prepared")
    pins = subprocess.run(["wsl.exe", "-d", "Ubuntu-24.04", "--exec", "sha256sum", "/usr/bin/python3",
                           "/usr/lib/x86_64-linux-gnu/libseccomp.so.2"], check=True,
                          stdout=subprocess.PIPE, stderr=subprocess.DEVNULL).stdout.decode().splitlines()
    return _provider(bubblewrap_sha256=_hash(BWRAP), supervisor_sha256=_hash(ROOT / "mnc_harness/os_isolation.py"),
                     linux_python_sha256=pins[0].split()[0], seccomp_library_sha256=pins[1].split()[0])


def _invocation(tmp_path, source, *, timeout=5):
    stage = tmp_path / "staging"
    (stage / "source/src").mkdir(parents=True)
    (stage / "inputs").mkdir()
    output = tmp_path / "output"
    output.mkdir()
    algorithm = stage / "source/src/algorithm.py"
    algorithm.write_text(source, encoding="utf-8")
    image = b"owned synthetic input"
    sample_id = "1" * 64
    image_path = stage / "inputs" / (sample_id + ".image")
    image_path.write_bytes(image)
    hashes = {"src/algorithm.py": _hash(algorithm)}
    fingerprint = hashlib.sha256(canonical(hashes).encode()).hexdigest()
    request = {"schema_version": 1, "phase": "predict", "device": "cpu", "samples": [{
        "sample_id": sample_id, "image_ref": hashlib.sha256(image).hexdigest(),
        "image_sha256": hashlib.sha256(image).hexdigest(), "width": 1, "height": 1,
        "image_path": str(image_path)}], "config": {}, "invocation_id": "2" * 32}
    manifest = {"schema_version": 1, "source_root": str(stage / "source"), "file_hashes": hashes,
                "candidate_fingerprint": fingerprint, "entrypoint": "src/algorithm.py", "output_dir": str(output),
                "stage_root": str(stage), "readonly_assets": [], "artifact": None,
                "isolation_scope": "external_os_isolation", "runtime_fingerprint": "3" * 64}
    executor = SimpleNamespace(runtime_root=tmp_path / "workers", execution_enabled=True,
                               worker_module="mnc_harness.candidate_worker", max_cpu_threads=4,
                               memory_limit_mb=512, timeout_seconds=timeout, max_output_bytes=2 * 1024 * 1024,
                               last_receipt_path=None)
    return request, manifest, executor


@LIVE
def test_live_namespace_native_boundary_and_cleanup(tmp_path, live_provider):
    request, manifest, executor = _invocation(tmp_path,
        "def predict(image_path, artifact, config):\n"
        "    assert image_path.read_bytes() == b'owned synthetic input'\n"
        "    return {'image_defective': False, 'boxes': []}\n")
    outcome = live_provider.execute(request, manifest, cpu_executor=executor)
    assert outcome.cleanup_verified is True and outcome.result["ok"] is True
    assert Path(outcome.result["output_manifest"]["path"]).is_file()
    receipt = json.loads(outcome.receipt_path.read_bytes())
    evidence = receipt["linux_evidence"]
    assert evidence["namespace_handshake_before_execution"] is True
    assert evidence["pid_namespace"] != evidence["supervisor_pid_namespace"]
    assert evidence["remaining_processes"] == evidence["remaining_namespace_processes"] == 0
    assert len(evidence["cpu_affinity"]) <= 4
    assert list(outcome.receipt_path.parent.iterdir()) == [outcome.receipt_path]


@LIVE
def test_live_timeout_reaps_owned_namespace(tmp_path, live_provider):
    request, manifest, executor = _invocation(tmp_path,
        "import time\ndef predict(image_path, artifact, config):\n    time.sleep(60)\n", timeout=.4)
    with pytest.raises(ProviderFailure) as caught:
        live_provider.execute(request, manifest, cpu_executor=executor)
    assert caught.value.code == "worker_timeout"
    assert caught.value.cleanup_verified is True
    receipt = json.loads(executor.last_receipt_path.read_bytes())
    assert receipt["linux_evidence"]["remaining_namespace_processes"] == 0
    assert list(executor.last_receipt_path.parent.iterdir()) == [executor.last_receipt_path]


@LIVE
def test_live_host_interruption_cancels_and_reaps_namespace(tmp_path, live_provider, monkeypatch):
    import mnc_harness.os_isolation as isolation
    request, manifest, executor = _invocation(tmp_path,
        "import time\ndef predict(image_path, artifact, config):\n    time.sleep(60)\n", timeout=10)
    original_sleep = time.sleep
    interrupted = False

    def stop_once(seconds):
        nonlocal interrupted
        if not interrupted and executor.last_receipt_path and (executor.last_receipt_path.parent / "plan.json").exists():
            interrupted = True
            raise KeyboardInterrupt()
        original_sleep(seconds)

    monkeypatch.setattr(isolation.time, "sleep", stop_once)
    with pytest.raises(KeyboardInterrupt):
        live_provider.execute(request, manifest, cpu_executor=executor)
    receipt = json.loads(executor.last_receipt_path.read_bytes())
    assert receipt["cleanup_verified"] is True
    assert receipt["linux_evidence"]["remaining_namespace_processes"] == 0
    assert list(executor.last_receipt_path.parent.iterdir()) == [executor.last_receipt_path]


@LIVE
def test_live_supervisor_parent_death_removes_namespace(tmp_path, live_provider):
    """Kill only our verified supervisor; bwrap's parent-death kernel rule applies."""
    from mnc_harness.os_isolation import _bytes
    request, manifest, executor = _invocation(tmp_path,
        "import time\ndef predict(image_path, artifact, config):\n    time.sleep(60)\n", timeout=15)
    run_root = executor.runtime_root / str(uuid4())
    run_root.mkdir(parents=True)
    plan = live_provider._prepare_plan(request, manifest, run_root,
                                      ROOT / "mnc_harness/candidate_worker.py", executor)
    plan_path = run_root / "plan.json"
    plan_path.write_bytes(_bytes(plan))
    script = live_provider._linux_path(ROOT / "mnc_harness/os_isolation.py")
    linux_plan = live_provider._linux_path(plan_path)
    child = subprocess.Popen(["wsl.exe", "-d", live_provider.distribution, "--exec", "/usr/bin/python3",
                              "-I", "-S", "-B", script, "--linux-supervise", linux_plan],
                             stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    evidence_path = run_root / "linux-evidence.json"
    deadline = time.monotonic() + 8
    while not evidence_path.is_file() and time.monotonic() < deadline:
        time.sleep(.025)
    assert evidence_path.is_file()
    evidence = json.loads(evidence_path.read_bytes())
    assert evidence["namespace_handshake_before_execution"] is True
    # The helper validates UID, PID start time, exact owned cwd and sandbox
    # namespace before sending a signal to this one supervisor PID.
    helper = """import importlib.util,json,os,pathlib,signal,sys,time
spec=importlib.util.spec_from_file_location('owned_isolation',sys.argv[1])
module=importlib.util.module_from_spec(spec); sys.modules[spec.name]=module; spec.loader.exec_module(module)
path=pathlib.Path(sys.argv[2]); evidence=json.loads(path.read_bytes())
pid=evidence['supervisor_pid']; proc=pathlib.Path('/proc')/str(pid)
assert proc.stat().st_uid==os.getuid()==evidence['owner_uid']
assert module._start_ticks(pid)==evidence['supervisor_start_ticks']
assert os.readlink(proc/'cwd')==str(path.parent)
assert evidence['pid_namespace']!=os.readlink('/proc/self/ns/pid')
os.kill(pid,signal.SIGKILL)
deadline=time.monotonic()+8
while time.monotonic()<deadline:
    remaining=module._namespace_members(evidence['pid_namespace'],os.getuid())
    group=module._group_members(evidence['child_pgid'],os.getuid())
    if not remaining and not group:
        print(json.dumps({'namespace_remaining':0,'group_remaining':0,'verified':True})); break
    time.sleep(.025)
else: raise RuntimeError('owned_namespace_cleanup_unverified')
"""
    checked = live_provider._wsl(["/usr/bin/python3", "-I", "-S", "-B", "-c", helper,
                                  script, live_provider._linux_path(evidence_path)], timeout=12)
    child.wait(timeout=5)
    assert json.loads(checked) == {"namespace_remaining": 0, "group_remaining": 0, "verified": True}
    from mnc_harness.os_isolation import _clean_payload
    _clean_payload(run_root)
    run_root.rmdir()


@LIVE
def test_live_candidate_runtime_fit_and_parent_scoring(registry, tmp_path, live_provider):
    """The full runtime consumes Linux receipts and scores only synthetic DEV."""
    from test_candidate_runtime import runtime, snapshot
    subject, binding = runtime(registry, tmp_path, isolating_executor=live_provider,
                               python_executable_sha256=_hash(Path(sys.executable)))
    candidate = snapshot(tmp_path)
    assert subject.readiness()["ready"] is True
    assert subject.validator(candidate, binding).passed
    output = tmp_path / "pipeline-training"
    output.mkdir()
    trained = subject.trainer(candidate, binding, output)
    assert trained.cleanup_verified is True
    trained.artifact.verify()
    result = subject.evaluator(candidate, binding, trained.artifact)
    assert result.cleanup_verified is True
    assert result.report["qualified_for_final"] is False
    assert result.report["counts"]["tp"] == 1
    assert result.report["counts"]["tn"] == 1
    assert not list((subject.runtime_root / "staging").iterdir())
