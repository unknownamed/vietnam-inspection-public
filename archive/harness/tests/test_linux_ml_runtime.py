"""Pinned tree contracts and opt-in real CPU tensor fitting in the OS boundary."""

from dataclasses import replace
import hashlib
import json
import os
from pathlib import Path
import sys

import pytest

from mnc_harness.os_isolation import LinuxMlBundle, inspect_linux_ml_bundle, _verify_ml_bundle
from mnc_harness.candidate_runtime import CandidateCpuRuntime, inspect_runtime_implementation
from test_os_isolation import ROOT, _provider, _invocation, live_provider


def tiny_bundle(tmp_path):
    root = tmp_path / "ml-bundle"
    library = root / "site-packages"
    library.mkdir(parents=True)
    (library / "fixture.py").write_bytes(b"# Inert manifest fixture, never imported\n")
    files = {"fixture.py": {"sha256": hashlib.sha256((library / "fixture.py").read_bytes()).hexdigest(),
                             "bytes": (library / "fixture.py").stat().st_size}}
    tree = hashlib.sha256(json.dumps(files, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
    manifest = {"schema_version": 1, "kind": "pinned_linux_cpu_ml_wheel_tree", "python": "3.12",
                "platform": "linux_x86_64", "cpu_only": True, "files": files, "tree_sha256": tree,
                "pth_processing": "disabled_by_isolated_no_site_python_explicit_sys_path_only"}
    (root / "bundle.json").write_text(json.dumps(manifest), encoding="utf-8")
    return root


def test_parent_bundle_registration_and_configuration_pin(tmp_path):
    bundle = inspect_linux_ml_bundle(tiny_bundle(tmp_path))
    provider = _provider(ml_bundle=bundle)
    assert provider.readiness()["ml_runtime_registered"] is True
    assert provider.configuration_fingerprint != _provider().configuration_fingerprint
    assert provider.configuration_fingerprint != _provider(ml_bundle=replace(bundle, tree_sha256="a" * 64)).configuration_fingerprint


@pytest.mark.parametrize("change", ["modified", "extra", "deleted"])
def test_registered_ml_tree_changes_are_rejected(tmp_path, change):
    bundle = inspect_linux_ml_bundle(tiny_bundle(tmp_path))
    target = bundle.root / "site-packages/fixture.py"
    if change == "modified":
        target.write_bytes(b"changed")
    elif change == "extra":
        (target.parent / "unregistered.pth").write_text("import os", encoding="utf-8")
    else:
        target.unlink()
    with pytest.raises(ValueError, match="isolation_ml_tree_changed"):
        _verify_ml_bundle(bundle.root, bundle.manifest_sha256, bundle.tree_sha256)


def test_bundle_manifest_change_is_rejected(tmp_path):
    bundle = inspect_linux_ml_bundle(tiny_bundle(tmp_path))
    (bundle.root / "bundle.json").write_text("{}", encoding="utf-8")
    with pytest.raises(ValueError, match="isolation_ml_manifest_changed"):
        _verify_ml_bundle(bundle.root, bundle.manifest_sha256, bundle.tree_sha256)


def test_ml_requirement_is_pinned_and_stdlib_provider_is_not_promoted(tmp_path):
    common = dict(execution_enabled=True, implementation_pins=inspect_runtime_implementation(),
                  python_executable_sha256=hashlib.sha256(Path(sys.executable).read_bytes()).hexdigest())
    subject = CandidateCpuRuntime(tmp_path / "unread-registry.json", tmp_path / "runtime",
                                  isolating_executor=_provider(), require_ml=True, **common)
    assert subject.readiness()["ready"] is False
    assert subject.readiness()["reason"] == "ml_runtime_missing"
    assert subject.readiness()["ml_runtime_registered"] is False
    subject.require_ml = False
    assert subject.readiness()["reason"] == "runtime_configuration_changed"


TENSOR_SOURCE = '''
import json
from pathlib import Path
import numpy as np
from PIL import Image
import torch

def fit(samples, output_dir, config):
    # A real small autograd fit on explicit numerical fixtures, not defect data.
    x = torch.from_numpy(np.array([-2., -1., 1., 2.], dtype=np.float32))
    y = 3 * x - 2
    weight = torch.tensor(0., requires_grad=True)
    bias = torch.tensor(0., requires_grad=True)
    before = float(((weight * x + bias - y) ** 2).mean().detach())
    for _ in range(80):
        loss = ((weight * x + bias - y) ** 2).mean()
        loss.backward()
        with torch.no_grad():
            weight -= .1 * weight.grad
            bias -= .1 * bias.grad
            weight.grad = None
            bias.grad = None
    after = float(((weight * x + bias - y) ** 2).mean().detach())
    assert after < 1e-8 and after < before
    checkpoint = output_dir / 'tensor-fit.pt'
    torch.save({'weight': weight.detach(), 'bias': bias.detach()}, checkpoint)
    metrics = output_dir / 'tensor-fit.json'
    metrics.write_text(json.dumps({'before_mse': before, 'after_mse': after, 'steps':80,
                                  'torch':torch.__version__, 'device':str(weight.device)}))
    return {'checkpoint':checkpoint.name, 'fit_metrics':metrics.name}

def predict(image_path, artifact, config):
    fitted = torch.load(artifact['checkpoint'], map_location='cpu', weights_only=True)
    pixels = np.asarray(Image.new('RGB', (2, 2), (255, 255, 255)))
    x = torch.tensor(float(pixels.mean()) / 255)
    value = float(fitted['weight'] * x + fitted['bias'])
    assert abs(value - 1) < .001
    return {'image_defective': value > 0, 'boxes': []}
'''


@pytest.mark.skipif(os.name != "nt" or os.environ.get("MNC_WSL_ML_TEST") != "1",
                    reason="explicit local Linux CPU ML execution opt-in required")
def test_live_torch_fit_artifact_predict_readonly_bundle_and_cleanup(tmp_path, live_provider):
    bundle = inspect_linux_ml_bundle(ROOT / "runtime/os-isolation/linux-ml-cpu-v1")
    provider = _provider(bubblewrap_sha256=live_provider.bubblewrap_sha256,
                         supervisor_sha256=live_provider.supervisor_sha256,
                         linux_python_sha256=live_provider.linux_python_sha256,
                         seccomp_library_sha256=live_provider.seccomp_library_sha256,
                         ml_bundle=bundle)
    request, manifest, executor = _invocation(tmp_path / "fit", TENSOR_SOURCE, timeout=120)
    executor.memory_limit_mb = 4096
    request["phase"] = "fit"
    request["samples"][0].update(is_defect=False, boxes=[])
    outcome = provider.execute(request, manifest, cpu_executor=executor)
    assert outcome.result["ok"] is True and outcome.cleanup_verified is True
    training_manifest = json.loads(Path(outcome.result["output_manifest"]["path"]).read_bytes())
    output = Path(manifest["output_dir"])
    artifact = {name: {"path": str(output / pin["path"]), "sha256": pin["sha256"]}
                for name, pin in training_manifest["files"].items()}
    metrics = json.loads(Path(artifact["fit_metrics"]["path"]).read_bytes())
    assert metrics["before_mse"] > 1 and metrics["after_mse"] < 1e-8 and metrics["steps"] == 80
    request, manifest, executor = _invocation(tmp_path / "predict", TENSOR_SOURCE, timeout=120)
    executor.memory_limit_mb = 4096
    manifest["artifact"] = artifact
    predicted = provider.execute(request, manifest, cpu_executor=executor)
    assert predicted.result["ok"] is True and predicted.cleanup_verified is True
    predictions = json.loads((Path(manifest["output_dir"]) / "predictions.json").read_bytes())
    assert all(row["image_defective"] is True and row.get("error") is None for row in predictions.values())
    for result in (outcome, predicted):
        receipt = json.loads(result.receipt_path.read_bytes())
        evidence = receipt["linux_evidence"]
        assert evidence["ml_runtime_probe"]["tree_sha256"] == bundle.tree_sha256
        assert evidence["ml_runtime_probe"]["pth_processed"] is False
        assert evidence["ml_runtime_probe"]["torch"] == "2.9.1+cpu"
        assert all(evidence["native_boundary_probe"].values())
        assert evidence["native_boundary_probe"]["ml_runtime_write_denied"] is True
        assert evidence["remaining_processes"] == evidence["remaining_namespace_processes"] == 0
        assert list(result.receipt_path.parent.iterdir()) == [result.receipt_path]
    assert inspect_linux_ml_bundle(bundle.root) == bundle
