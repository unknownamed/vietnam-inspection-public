"""Contract tests use an explicit stub executor; no model runtime is loaded."""

from copy import deepcopy
from collections import OrderedDict
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import subprocess
import sys

from PIL import Image
import pytest

from mnc_harness.adapters.rtdetr import (
    FEATURE_VERSION, POLICY_VERSION, REGION_ROLE, RtdetrAdapter,
    fixed_tiles, project_review_regions, verify_assets,
)
from mnc_harness.adapters.rtdetr_worker import global_nms, require_cpu_environment, stage_upstream, validate_checkpoint_payload, validate_request
from mnc_harness.contracts import Inspection


def artifact(path, content):
    path.parent.mkdir(parents=True, exist_ok=True)
    body = content if isinstance(content, bytes) else json.dumps(content).encode()
    path.write_bytes(body)
    return {"path": str(path), "sha256": hashlib.sha256(body).hexdigest(), "bytes": len(body)}


@pytest.fixture
def fixture(tmp_path):
    source = tmp_path / "read-only-source"
    upstream = source / "upstream"
    checkpoint = artifact(source / "checkpoint.pt", b"unit-test-placeholder-not-a-model")
    archive = artifact(source / "source.zip", b"unit-test-placeholder-not-an-archive")
    code = artifact(upstream / "rtdetrv2_pytorch/src/__init__.py", b"# Test source. Never executed.\n")
    implementation = artifact(source / "source_policy.py", b"# Source provenance fixture.\n")
    policy = {"policy_version": POLICY_VERSION, "image_threshold": 0.6, "region_threshold": 0.2,
              "geometric_nms_iou": 0.5, "visible_cap": 2, "region_role": REGION_ROLE}
    selected = artifact(source / "selected-policy.json", {"policy": policy, "checkpoint": checkpoint,
                        "confidence_is_factory_probability": False, "regions_require_human_review": True})
    parameters = {"tile_size": 512, "stride": 410, "inference_top_queries_per_tile": 100,
                  "inference_score_floor": 0.005, "global_class_aware_NMS_iou": 0.5, "global_detection_cap": 100}
    metadata = artifact(source / "checkpoint.json", {"feature_version": FEATURE_VERSION,
                        "architecture": "official_rtdetrv2_r18vd", "completed_steps": 3600,
                        "checkpoint": checkpoint, "parameters": parameters})
    upstream_manifest = artifact(source / "upstream.json", {"commit": "unit-commit", "source_archive": archive,
                        "files": [{**code, "path": "rtdetrv2_pytorch/src/__init__.py"}]})
    manifest = {"schema_version": 1, "model_id": "explicit-stub-baseline", "model_version": "stub-v1",
                "display_name": "Unit-test baseline", "source_project_root": str(source), "source_root": str(upstream),
                "source_file_count": 1, "artifacts": {"checkpoint": checkpoint, "checkpoint_metadata": metadata,
                "selected_policy": selected, "upstream_manifest": upstream_manifest, "upstream_archive": archive},
                "runtime": {"device": "cpu", "weights_only": True, "network_allowed": False, "cpu_threads": 4,
                "tile_size": 512, "stride": 410, "max_pixels": 20_000_000, "max_tiles": 200,
                "package_versions": {"not-installed-test-only-package": "1"}}, "policy": policy,
                "provenance": {"upstream_commit": "unit-commit", "confidence_is_factory_probability": False,
                "supports_factory_defect_subtypes": False, "factory_accuracy_verified": False,
                "source_implementation": [implementation]}}
    image = tmp_path / "inspection.png"
    Image.new("RGB", (1024, 600), (80, 100, 120)).save(image)
    return manifest, image


class ExplicitStubExecutor:
    def __init__(self, detections=None, mutation=None):
        self.calls = []
        self.detections = detections if detections is not None else [
            {"bbox": [0.1, 0.2, 0.4, 0.5], "score": 0.8, "model_class": 1},
            {"bbox": [0.11, 0.21, 0.41, 0.51], "score": 0.7, "model_class": 2},
            {"bbox": [0.7, 0.6, 0.9, 0.8], "score": 0.3, "model_class": 3},
        ]
        self.mutation = mutation

    def __call__(self, request, manifest):
        self.calls.append((deepcopy(request), deepcopy(manifest)))
        result = {"schema_version": 1, "model_id": manifest["model_id"], "model_version": manifest["model_version"],
                  "image_sha256": request["image_sha256"], "image_width": request["image_width"],
                  "image_height": request["image_height"], "device": "cpu", "detections": deepcopy(self.detections),
                  "fixed_tile_count": len(fixed_tiles(request["image_width"], request["image_height"]))}
        if self.mutation:
            self.mutation(request, manifest, result)
        return result


def inspection(image):
    return Inspection(id="test-only", filename=image.name, image_width=1024, image_height=600,
                      image_url="/test-only", created_at=datetime.now(timezone.utc), updated_at=datetime.now(timezone.utc), revision=1)


def test_stub_prediction_preserves_geometry_without_confidence_or_factory_subtype(fixture):
    manifest, image = fixture
    executor = ExplicitStubExecutor()
    adapter = RtdetrAdapter(manifest, executor=executor)
    result = adapter.analyze(inspection(image), image)
    assert result.model_id == manifest["model_id"] and result.model_version == manifest["model_version"]
    assert len(result.findings) == 2
    finding = result.findings[0]
    assert finding.defect_type == "other" and finding.confidence is None and finding.observation is None
    assert finding.box.x == 0.1 and finding.box.y == 0.2 and finding.box.width == pytest.approx(0.3)
    assert finding.origin == "model" and not finding.cause_candidates and not finding.recommended_actions
    assert executor.calls[0][0]["device"] == "cpu"


def test_image_gate_uses_image_threshold_and_regions_use_separate_threshold(fixture):
    manifest, image = fixture
    low = [{"bbox": [0, 0, 0.2, 0.2], "score": 0.5, "model_class": 1}]
    result = RtdetrAdapter(manifest, executor=ExplicitStubExecutor(low)).predict(image)
    assert result["image_score"] == 0.5 and result["image_defective"] is False and result["findings"] == []
    positive = RtdetrAdapter(manifest, executor=ExplicitStubExecutor()).predict(image)
    assert positive["image_defective"] is True and positive["findings"][-1]["score"] == 0.3


def test_empty_detection_score_is_internal_ranking_zero_not_a_confidence(fixture):
    manifest, image = fixture
    adapter = RtdetrAdapter(manifest, executor=ExplicitStubExecutor([]))
    assert adapter.predict(image)["image_score"] == 0
    assert adapter.analyze(inspection(image), image).findings == []


@pytest.mark.parametrize("key", ["checkpoint", "checkpoint_metadata", "selected_policy", "upstream_manifest", "upstream_archive"])
def test_changed_pinned_artifact_fails_before_executor(fixture, key):
    manifest, image = fixture
    Path(manifest["artifacts"][key]["path"]).write_bytes(b"changed")
    executor = ExplicitStubExecutor()
    with pytest.raises(ValueError, match="changed"):
        RtdetrAdapter(manifest, executor=executor).predict(image)
    assert executor.calls == []


def test_changed_upstream_or_implementation_source_is_blocked(fixture):
    manifest, _ = fixture
    source = Path(manifest["provenance"]["source_implementation"][0]["path"])
    source.write_bytes(b"changed source")
    with pytest.raises(ValueError, match="changed"):
        verify_assets(manifest)


@pytest.mark.parametrize("key,value", [("device", "cuda"), ("weights_only", False), ("network_allowed", True), ("tile_size", 640), ("cpu_threads", True)])
def test_runtime_mutations_are_rejected(fixture, key, value):
    manifest, _ = fixture
    manifest["runtime"][key] = value
    with pytest.raises(ValueError, match="CPU-only"):
        RtdetrAdapter(manifest, executor=ExplicitStubExecutor())


@pytest.mark.parametrize("mutation", [
    lambda q, m, r: r.update(device="cuda"),
    lambda q, m, r: r.update(image_width=512),
    lambda q, m, r: r.update(image_sha256="0" * 64),
    lambda q, m, r: r.update(fixed_tile_count=1),
    lambda q, m, r: r.update(model_version="different"),
    lambda q, m, r: r["detections"][0].update(confidence=0.99),
    lambda q, m, r: r["detections"][0].update(bbox=[0.4, 0.2, 0.1, 0.5]),
    lambda q, m, r: r["detections"][0].update(score=float("nan")),
    lambda q, m, r: r["detections"].reverse(),
])
def test_malformed_worker_results_fail_closed(fixture, mutation):
    manifest, image = fixture
    with pytest.raises(ValueError):
        RtdetrAdapter(manifest, executor=ExplicitStubExecutor(mutation=mutation)).predict(image)


def test_changed_image_during_execution_is_not_published(fixture):
    manifest, image = fixture
    def mutate(q, m, r):
        Image.new("RGB", (1024, 600), (0, 0, 0)).save(image)
    with pytest.raises(ValueError, match="image changed"):
        RtdetrAdapter(manifest, executor=ExplicitStubExecutor(mutation=mutate)).predict(image)


def test_small_input_is_rejected_without_silent_resize(fixture):
    manifest, image = fixture
    Image.new("RGB", (511, 600)).save(image)
    executor = ExplicitStubExecutor()
    with pytest.raises(ValueError, match="512"):
        RtdetrAdapter(manifest, executor=executor).predict(image)
    assert executor.calls == []


def test_inspection_dimension_mismatch_is_rejected(fixture):
    manifest, image = fixture
    record = inspection(image).model_copy(update={"image_width": 512})
    with pytest.raises(ValueError, match="dimensions"):
        RtdetrAdapter(manifest, executor=ExplicitStubExecutor()).analyze(record, image)


def test_native_tiles_cover_rectangular_frame_without_scaling():
    assert fixed_tiles(1024, 600) == [(0, 0, 512, 512), (410, 0, 922, 512), (512, 0, 1024, 512),
                                     (0, 88, 512, 600), (410, 88, 922, 600), (512, 88, 1024, 600)]
    assert fixed_tiles(512, 512) == [(0, 0, 512, 512)]


def test_raw_nms_is_class_aware_but_review_policy_is_geometric(fixture):
    manifest, _ = fixture
    detections = [{"bbox": [0.1, 0.1, 0.5, 0.5], "score": 0.8, "model_class": 1, "tile_index": 0},
                  {"bbox": [0.1, 0.1, 0.5, 0.5], "score": 0.7, "model_class": 2, "tile_index": 1},
                  {"bbox": [0.1, 0.1, 0.5, 0.5], "score": 0.6, "model_class": 1, "tile_index": 2}]
    raw = global_nms(detections)
    assert len(raw) == 2
    _, positive, regions, _ = project_review_regions(raw, manifest["policy"])
    assert positive and len(regions) == 1


def test_verified_upstream_staging_copies_only_pinned_sources(fixture, tmp_path):
    manifest, _ = fixture
    verified = verify_assets(manifest)
    Path(manifest["source_root"], "untracked.pyc").write_bytes(b"untrusted bytecode")
    runtime = tmp_path / "owned-runtime"
    runtime.mkdir()
    staged = stage_upstream(manifest, verified, runtime / "upstream-source")
    assert (staged / "src/__init__.py").read_bytes() == b"# Test source. Never executed.\n"
    assert not list(staged.parent.rglob("*.pyc"))
    with pytest.raises(ValueError, match="outside"):
        stage_upstream(manifest, verified, Path(manifest["source_project_root"]) / "bad-runtime")


def test_worker_requires_cpu_hidden_and_bytecode_disabled(monkeypatch):
    monkeypatch.setenv("CUDA_VISIBLE_DEVICES", "0")
    with pytest.raises(ValueError, match="CPU-only"):
        require_cpu_environment()
    monkeypatch.setenv("CUDA_VISIBLE_DEVICES", "-1")
    monkeypatch.setattr(sys, "dont_write_bytecode", True)
    require_cpu_environment()


def test_worker_request_guard_does_not_accept_truth_or_gpu_fields(fixture):
    _, image = fixture
    request = {"schema_version": 1, "image_path": str(image), "image_sha256": hashlib.sha256(image.read_bytes()).hexdigest(),
               "image_width": 1024, "image_height": 600, "device": "cpu"}
    assert validate_request(request) == image
    request["truth"] = "ng"
    with pytest.raises(ValueError, match="exact CPU-only"):
        validate_request(request)


def test_importing_adapter_and_worker_does_not_load_ml_runtime():
    script = "import sys; import mnc_harness.adapters.rtdetr; import mnc_harness.adapters.rtdetr_worker; assert 'torch' not in sys.modules; assert 'torchvision' not in sys.modules; assert 'src' not in sys.modules"
    result = subprocess.run([sys.executable, "-B", "-c", script], check=False, capture_output=True, timeout=10)
    assert result.returncode == 0, result.stderr.decode()


def test_checkpoint_accepts_original_ordered_state_dict_without_loading_weights():
    metadata = {"completed_steps": 3600, "worker_sha256": "stub-worker-sha", "parameters": {"test_only": True}}
    state = OrderedDict([("unit_test_parameter", "not-a-tensor")])
    loaded = {**metadata, "model": state}
    assert validate_checkpoint_payload(loaded, metadata) is state
    loaded["completed_steps"] = 3599
    with pytest.raises(ValueError, match="checkpoint content"):
        validate_checkpoint_payload(loaded, metadata)
