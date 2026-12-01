"""Explicit fixture adapter/executor only; no ML, real process or SSH."""

import io
import json
from pathlib import Path
from types import SimpleNamespace
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from mnc_harness import operational_release as release_module
from mnc_harness.adapters import rtdetr
from mnc_harness.api import create_app
from mnc_harness.dfine_training import digest, file_hash
from mnc_harness.development_data import DevelopmentDataset, DevelopmentDataPolicy
from mnc_harness.evaluation import FilePin
from mnc_harness.model_port import AnalysisOutput, ExecutionPolicy, ModelRegistration
from mnc_harness.operational_release import OperationalRelease, OperationalReleaseManifest, PUBLIC_FAMILY, SOURCE_FAMILY
from mnc_harness.process_runner import CpuWorkerExecutor, _json_bytes
from mnc_harness.qualification import JsonPart, ModelBinding, ReleaseModel
from mnc_harness.qualification import ExpectedCohort, RoleEvidence


def pin(path, value):
    path.write_bytes(value if isinstance(value, bytes) else json.dumps(value, ensure_ascii=False).encode())
    return FilePin(path=path.resolve(), sha256=file_hash(path))


def photo():
    stream = io.BytesIO()
    Image.new("RGB", (512, 512), "gray").save(stream, format="PNG")
    return stream.getvalue()


@pytest.fixture
def configured(tmp_path, monkeypatch):
    """Official asset/data preflight/scoring uses marked synthetic pins.

    Actual adapter projection, wire capture, file hashes, private-Job receipt
    validation, API pre/post validation and SQLite commit code remain active.
    CpuWorkerExecutor.__call__ is replaced; no worker process can start.
    """
    project = Path(__file__).resolve().parents[1]
    product = tmp_path / "product"
    checkpoint = pin(tmp_path / "synthetic-never-deserialized.pth", b"explicit-synthetic-not-a-model")
    policy = {"policy_version": rtdetr.POLICY_VERSION, "image_threshold": .5, "region_threshold": .1,
        "geometric_nms_iou": None, "visible_cap": 5, "region_role": rtdetr.REGION_ROLE}
    manifest = {"model_id": "synthetic-release-test", "model_version": "v1", "display_name": "Fixture only",
        "runtime": {"device": "cpu", "max_pixels": 20_000_000}, "policy": policy,
        "provenance": {"explicit_fixture_only": True, "comparison_implementation": {
            key: {"path": str(path), "sha256": file_hash(path)} for key, path in {
                "rtdetr_bridge": project / "mnc_harness/adapters/rtdetr.py",
                "rtdetr_worker": project / "mnc_harness/adapters/rtdetr_worker.py",
                "process_runner": project / "mnc_harness/process_runner.py"}.items()}},
        "artifacts": {"checkpoint": {"path": str(checkpoint.path), "sha256": checkpoint.sha256, "bytes": checkpoint.path.stat().st_size}}}
    adapter_pin = pin(tmp_path / "adapter-manifest.json", manifest)
    candidate = pin(tmp_path / "comparison-candidate.json", {"kind": "rtdetr_r18",
        "artifacts": {"baseline_manifest": {"path": str(adapter_pin.path), "sha256": adapter_pin.sha256}},
        "runtime": manifest["runtime"], "policy": policy, "provenance": manifest["provenance"]})
    binding = ModelBinding(model_id=manifest["model_id"], model_version="v1", model_sha256=checkpoint.sha256,
        runtime_sha256=digest(manifest["runtime"]), inference_policy_sha256=digest(policy),
        provenance_sha256=digest(manifest["provenance"]))
    model = ReleaseModel(binding=binding, checkpoint=checkpoint, runtime=JsonPart(file=candidate, selector=("runtime",)),
        inference_policy=JsonPart(file=candidate, selector=("policy",)), provenance=JsonPart(file=candidate, selector=("provenance",)))
    dataset_pin = pin(tmp_path / "dataset.json", {"explicit_synthetic_fixture": True})
    dataset = DevelopmentDataset.model_construct(manifest_path=dataset_pin.path, manifest_sha256=dataset_pin.sha256,
        manifest=SimpleNamespace(product_family=SOURCE_FAMILY), records=(), files_checked=True,
        policy=DevelopmentDataPolicy(allow_provisional_grouping=True))
    monkeypatch.setattr(release_module, "load_development_dataset", lambda *a, **k: dataset)
    monkeypatch.setattr(rtdetr, "validate_manifest", lambda value: value)
    monkeypatch.setattr(rtdetr, "verify_assets", lambda value: {"artifacts": {"checkpoint": checkpoint.path}})
    monkeypatch.setattr(release_module, "assess_comparison_development", lambda *a, **k:
        {"complete": True, "binding": binding.model_dump(), "development_targets_met": False})
    executor = CpuWorkerExecutor(product / "model-jobs", execution_enabled=True,
        module_search_paths=(project,), timeout_seconds=5, memory_limit_mb=512)
    adapter = rtdetr.RtdetrAdapter(manifest, executor=executor)
    code_pins = {name: FilePin(path=path.resolve(), sha256=file_hash(path)) for name, path in {
        "adapter_source": project / "mnc_harness/adapters/rtdetr.py",
        "worker_source": project / "mnc_harness/adapters/rtdetr_worker.py",
        "executor_source": project / "mnc_harness/process_runner.py",
        "python_executable": executor.python_executable}.items()}
    registration = OperationalReleaseManifest(schema_version=1, release_id="explicit-fixture-v1",
        backend="reviewed_rtdetr_r18_private_windows_job_v1", model=model,
        comparison_candidate=candidate, comparison_report=pin(tmp_path / "comparison.json", {"explicit_fixture_only": True}),
        comparison_view="clean_native_policy", dataset_manifest=dataset_pin,
        source_product_family=SOURCE_FAMILY, operator_product_family=PUBLIC_FAMILY, adapter_manifest=adapter_pin,
        executor_runtime_root=executor.runtime_root, module_search_paths=(project,), timeout_seconds=5,
        memory_limit_mb=512, max_output_bytes=executor.max_output_bytes, **code_pins)
    registration_pin = pin(tmp_path / "release.json", registration.model_dump(mode="json"))
    state = SimpleNamespace(calls=0, fault=None, after_execute=None, last_receipt_path=None)

    def explicit_fixture_execute(worker, request, worker_manifest):
        state.calls += 1
        if state.fault == "stale":
            worker.last_receipt_path = state.last_receipt_path
            return state.last_result
        root = worker.runtime_root / str(uuid4())
        root.mkdir(parents=True)
        path = root / "receipt.json"
        worker.last_receipt_path = path
        result = {"schema_version": 1, "model_id": manifest["model_id"], "model_version": "v1",
            "image_sha256": request["image_sha256"], "image_width": request["image_width"],
            "image_height": request["image_height"], "device": "cpu", "fixed_tile_count": 1,
            "detections": [{"bbox": [.1, .1, .2, .2], "score": .8, "model_class": 1}]}
        if state.fault == "model_version": result["model_version"] = "wrong-model"
        receipt = {"schema_version": 1, "run_id": root.name, "cwd": str(root), "device": "cpu",
            "python_executable": str(worker.python_executable), "worker_module": worker.worker_module,
            "request_sha256": release_module.hashlib.sha256(_json_bytes(request)).hexdigest(),
            "manifest_sha256": release_module.hashlib.sha256(_json_bytes(worker_manifest)).hexdigest(),
            "output_sha256": release_module.hashlib.sha256(json.dumps(result, ensure_ascii=False, allow_nan=False).encode()).hexdigest(),
            "max_cpu_threads": 4, "memory_limit_mb": 512, "timeout_seconds": 5., "state": "succeeded", "exit_code": 0,
            "pid": 1234, "process_created_filetime": 123456789, "owner_sid": "S-1-5-21-fixture",
            "breakaway_allowed": False, "stdout_stderr": "discarded", "job_assigned_before_resume": True,
            "process_group": "private_windows_job", "cleanup_verified": True, "payload_cleanup_verified": True,
            "remaining_processes": 0, "explicit_fixture_only": True}
        if state.fault == "cleanup": receipt["remaining_processes"] = 1
        if state.fault == "result_pin": receipt["output_sha256"] = "0" * 64
        path.write_text(json.dumps(receipt), encoding="utf-8")
        state.last_receipt_path, state.last_result = path, result
        if state.after_execute: state.after_execute()
        return result
    monkeypatch.setattr(CpuWorkerExecutor, "__call__", explicit_fixture_execute)
    release = OperationalRelease(registration_pin, adapter=adapter, dataset=dataset)
    app = create_app(product, execution_policy=ExecutionPolicy(inference_enabled=True), adapter=adapter,
        model_registration=ModelRegistration(binding.model_id, binding.model_version, "Fixture only"), operational_release=release)
    with TestClient(app) as client:
        yield SimpleNamespace(client=client, release=release, app=app, state=state, checkpoint=checkpoint,
            registration_pin=registration_pin, candidate=candidate, executor=executor, product=product)


def register(fixture, family=PUBLIC_FAMILY):
    response = fixture.client.post("/api/inspections", files={"file": ("fixture.png", photo(), "image/png")},
        data={"product_family": family})
    assert response.status_code == 201, response.text
    return response.json()


def test_default_catalog_and_candidate_api_remain_unchanged(tmp_path):
    with TestClient(create_app(tmp_path)) as client:
        config = client.get("/api/config").json()
        assert "operational_release" not in config
        assert PUBLIC_FAMILY not in {row["id"] for row in config["product_families"]}


def test_public_scope_metadata_never_turns_software_registration_into_targets_or_factory(configured):
    config = configured.client.get("/api/config").json()
    release = config["operational_release"]
    assert release["software_operation_registered"] is True
    assert release["development_targets_met"] is False and release["public_benchmark_qualified"] is False
    assert release["factory_qualified"] is False and release["confidence"] is None
    assert PUBLIC_FAMILY in {row["id"] for row in config["product_families"]}


def test_actual_adapter_wire_receipt_and_history_commit_are_bound_atomically(configured):
    f = configured
    initial = register(f)
    response = f.client.post(f"/api/inspections/{initial['id']}/analyze")
    assert response.status_code == 200, response.text
    updated = response.json()
    assert updated["revision"] == 2 and updated["model_id"] == "synthetic-release-test"
    history = f.client.get(f"/api/inspections/{initial['id']}/history").json()["items"]
    receipt = history[-1]["operational_release"]
    assert receipt["snapshot_sha256"] == digest(updated)
    assert receipt["binding"] == f.release.manifest.model.binding.model_dump(mode="json")
    assert receipt["execution"]["cleanup_verified"] is True and receipt["image_sha256"]
    assert receipt["confidence"] is None and receipt["factory_qualified"] is False
    for language, label in (("ko", "알루미늄 다이캐스팅"), ("vi", "Nhôm đúc áp lực")):
        report = f.client.get(f"/api/inspections/{initial['id']}/report", params={"lang": language})
        assert report.status_code == 200 and label in report.text and PUBLIC_FAMILY not in report.text


def test_bracket_housing_cover_frame_do_not_inherit_public_surface_validation(configured):
    f = configured
    initial = register(f, "bracket")
    assert f.client.post(f"/api/inspections/{initial['id']}/analyze").status_code == 502
    assert f.state.calls == 0
    assert len(f.client.get(f"/api/inspections/{initial['id']}/history").json()["items"]) == 1


def test_changed_model_artifact_stops_before_inference(configured):
    f = configured
    initial = register(f)
    f.checkpoint.path.write_bytes(b"changed")
    assert f.client.post(f"/api/inspections/{initial['id']}/analyze").status_code == 502
    assert f.state.calls == 0


def test_history_does_not_republish_cached_cleanup_when_actual_receipt_changed(configured):
    f = configured
    initial = register(f)
    assert f.client.post(f"/api/inspections/{initial['id']}/analyze").status_code == 200
    f.state.last_receipt_path.write_text('{"changed": true}', encoding="utf-8")
    with pytest.raises(ValueError, match="artifact_changed"):
        f.release.history_receipts(initial["id"])


@pytest.mark.parametrize("fault", ["cleanup", "result_pin", "model_version"])
def test_failed_receipt_or_result_never_commits_analysis(configured, fault):
    f = configured
    initial = register(f)
    f.state.fault = fault
    assert f.client.post(f"/api/inspections/{initial['id']}/analyze").status_code == 502
    current = f.client.get(f"/api/inspections/{initial['id']}").json()
    assert current["revision"] == 1 and current["status"] == "registered"
    with f.app.state.store._connection() as connection:
        assert connection.execute("SELECT count(*) FROM operational_analysis_receipts").fetchone()[0] == 0
        assert connection.execute("SELECT count(*) FROM operational_analysis_attempts").fetchone()[0] == 1
    if fault == "cleanup":
        f.state.fault = None
        assert f.client.post(f"/api/inspections/{initial['id']}/analyze").status_code == 502
        assert f.state.calls == 1  # Persistent safety hold before any new execution.


def test_postresult_pin_change_rejects_commit_preserves_attempt_and_image_revision(configured):
    f = configured
    initial = register(f)
    f.state.after_execute = lambda: f.checkpoint.path.write_bytes(b"changed-after-result")
    assert f.client.post(f"/api/inspections/{initial['id']}/analyze").status_code == 502
    assert f.state.calls == 1
    assert f.client.get(f"/api/inspections/{initial['id']}").json()["revision"] == 1


def test_revision_conflict_rolls_back_receipt_and_result_together(configured):
    f = configured
    initial = register(f)
    def concurrent_review():
        payload = {"expected_revision": 1, "reviewer": "fixture-operator", "decision": "hold", "findings": [], "note": "synthetic concurrent review"}
        assert f.client.patch(f"/api/inspections/{initial['id']}/review", json=payload).status_code == 200
    f.state.after_execute = concurrent_review
    assert f.client.post(f"/api/inspections/{initial['id']}/analyze").status_code == 409
    history = f.client.get(f"/api/inspections/{initial['id']}/history").json()["items"]
    assert len(history) == 2 and all("operational_release" not in item for item in history)


def test_existing_candidate_registration_cannot_claim_production():
    with pytest.raises(ValueError, match="Production"):
        ModelRegistration("fixture", "v1", "Fixture", role="production")


def test_same_bytes_at_unregistered_path_cannot_substitute_owned_input(configured):
    f = configured
    current = f.app.state.store.get_inspection(register(f)["id"])
    image = f.app.state.store.image_path(current.id)
    other = f.product / "same-bytes-another-path.png"
    other.write_bytes(image.read_bytes())
    token = f.release.begin_analysis(current, image)
    try:
        with pytest.raises(ValueError, match="wire_binding_changed"):
            f.release.adapter.analyze(current, other)
        assert f.state.calls == 0
    finally:
        f.release.abort_analysis(token)


def test_stale_successful_receipt_cannot_back_new_revision_and_holds_execution(configured):
    f = configured
    initial = register(f)
    path = f"/api/inspections/{initial['id']}/analyze"
    assert f.client.post(path).status_code == 200
    f.state.fault = "stale"
    assert f.client.post(path).status_code == 502
    assert f.client.get(f"/api/inspections/{initial['id']}").json()["revision"] == 2
    f.state.fault = None
    assert f.client.post(path).status_code == 502
    assert f.state.calls == 2


def test_unknown_previous_release_cannot_be_bypassed_by_new_release_id(configured):
    f = configured
    initial = register(f)
    with f.app.state.store._connection() as connection:
        connection.execute("INSERT INTO operational_release_state VALUES('previous-release','blocked','old-token','unknown')")
    assert f.client.post(f"/api/inspections/{initial['id']}/analyze").status_code == 502
    assert f.state.calls == 0


def test_receipt_missing_on_restart_does_not_erase_durable_pending_hold(configured):
    f = configured
    initial = register(f)
    current = f.app.state.store.get_inspection(initial["id"])
    token = f.release.begin_analysis(current, f.app.state.store.image_path(current.id))
    # A second application process would attach to this same durable table; it
    # must not reset it even though no in-memory token/receipt can be recovered.
    f.release.attach_store(f.app.state.store)
    with f.app.state.store._connection() as connection:
        assert connection.execute("SELECT state FROM operational_release_state WHERE release_id=?", (f.release.manifest.release_id,)).fetchone()[0] == "pending"
    f.release.abort_analysis(token)  # Fixture knows it has not started a resource.


def test_reviewed_executor_subclass_does_not_inherit_unpinned_code_registration(configured):
    f = configured
    class UnregisteredSubclass(CpuWorkerExecutor):
        pass
    original_type = type(f.executor)
    f.executor.__class__ = UnregisteredSubclass
    try:
        with pytest.raises(ValueError, match="concrete_adapter_required"):
            f.release._verify_backend()
    finally:
        f.executor.__class__ = original_type


def test_registered_confidence_metadata_cannot_invent_actual_calibration_transform(configured):
    f = configured
    current = f.app.state.store.get_inspection(register(f)["id"])
    image = f.app.state.store.image_path(current.id)
    token = f.release.begin_analysis(current, image)
    try:
        output = f.release.adapter.analyze(current, image).model_dump(mode="json")
        output["findings"][0]["confidence"] = {"value": .99, "calibration_id": "metadata-is-not-a-transform",
            "product_families": [PUBLIC_FAMILY]}
        with pytest.raises(ValueError, match="calibration_invalid"):
            f.release.commit_analysis(token, AnalysisOutput.model_validate(output), image)
        assert f.app.state.store.get_inspection(current.id).revision == 1
    finally:
        f.release.abort_analysis(token)


def test_image_changed_after_execution_never_commits_under_old_input_pin(configured):
    f = configured
    initial = register(f)
    image = f.app.state.store.image_path(initial["id"])
    f.state.after_execute = lambda: image.write_bytes(b"changed-after-execution")
    assert f.client.post(f"/api/inspections/{initial['id']}/analyze").status_code == 502
    assert f.client.get(f"/api/inspections/{initial['id']}").json()["revision"] == 1


def test_final_and_exposure_diagnostic_pins_must_be_paired(configured):
    manifest = configured.release.manifest.model_dump(mode="json")
    manifest["final_evidence"] = manifest["comparison_report"]
    with pytest.raises(ValueError, match="final_exposure_pair_required"):
        OperationalReleaseManifest.model_validate(manifest)


def recorded_final(f, tmp_path, *, original_role="final_test", prior_uses=(), family=SOURCE_FAMILY):
    """Declared synthetic FINAL only; never actual benchmark execution proof."""
    members = [{"image_sha256": str(i) * 64, "decoded_pixel_sha256": str(i+2) * 64} for i in (1, 2)]
    cohort = ExpectedCohort(samples=2, positive=1, negative=1, ground_truth_instances=1)
    evaluation = {"complete": True, "missing_sample_ids": [], "engine_errors": {},
        "counts": {"expected_samples": 2, "completed_samples": 2, "positive_images": 1, "negative_images": 1,
            "ground_truth_instances": 1, "tp": 1, "fn": 0, "fp": 0, "tn": 1, "matched_instances": 1, "predicted_boxes": 1},
        "metrics": {"image_recall": 1, "normal_image_fpr": 0, "image_precision": 1, "image_f1": 1,
            "balanced_accuracy": 1, "location_recall": 1, "box_precision": 1, "image_location_hit_recall": 1,
            "per_source_class_location_recall": [{"source_class": 0, "matched": 1, "total": 1, "recall": 1}]}}
    report = {"split_role": "final_test", "split_fingerprint": digest(sorted((r["image_sha256"], r["decoded_pixel_sha256"]) for r in members)),
        "sample_count": 2, "model_binding": f.release.manifest.model.binding.model_dump(),
        "product_families": [family], "evaluation": evaluation}
    evidence = RoleEvidence(role="final_test", original_role=original_role, binding=f.release.manifest.model.binding,
        product_families=(family,), members=members, expected=cohort, complete=True, used_for_tuning=False,
        physical_identity_verified=True, report=pin(tmp_path / "synthetic-final-report.json", report))
    final = pin(tmp_path / "synthetic-final-role.json", evidence.model_dump(mode="json"))
    audit = pin(tmp_path / "synthetic-exposure.json", {"schema_version": 1, "verified": True,
        "records": [r | {"prior_uses": list(prior_uses)} for r in members]})
    registration = f.release.manifest.model_copy(update={"final_evidence": final, "exposure_audit": audit})
    adapter = rtdetr.RtdetrAdapter(f.release.adapter._manifest, executor=f.executor)
    return OperationalRelease(pin(tmp_path / "release-with-final.json", registration.model_dump(mode="json")),
        adapter=adapter, dataset=f.release.dataset)


def test_declared_final_cannot_become_actual_benchmark_or_factory_or_confidence(configured, tmp_path):
    release = recorded_final(configured, tmp_path)
    metadata = release.metadata()
    assert metadata["final_contract_recorded"] is True
    assert metadata["public_benchmark_qualified"] is False and metadata["factory_qualified"] is False
    assert metadata["confidence"] is None


@pytest.mark.parametrize("settings", [{"original_role": "DEV"}, {"prior_uses": ("test_used_for_tuning",)}, {"family": "bracket"}])
def test_repurposed_exposed_or_wrong_family_final_cannot_even_record_valid_contract(configured, tmp_path, settings):
    assert recorded_final(configured, tmp_path, **settings).metadata()["final_contract_recorded"] is False
