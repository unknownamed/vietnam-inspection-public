"""Synthetic retained records + real pins/NMS/product Store, no ML or SSH."""
from copy import deepcopy
from dataclasses import replace
import hashlib
import io
import json
from pathlib import Path
from types import SimpleNamespace
from uuid import uuid4

from PIL import Image
import pytest

from mnc_harness import dfine_evaluation as evaluation
from mnc_harness.adapters import dfine
from mnc_harness.dfine_training import TRAIN_CONTRACT_SHA256, canonical, digest, fixed_tiles, global_nms
from mnc_harness.evaluation import FilePin
from mnc_harness.model_port import CalibrationRegistry, ModelRegistration
from mnc_harness.reports import render_report
from mnc_harness.storage import RevisionConflict, Store


def pin(path, value):
    raw = value if isinstance(value, bytes) else canonical(value).encode()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(raw)
    return FilePin(path=path.resolve(), sha256=hashlib.sha256(raw).hexdigest())


def spec(pin):
    return {"path": "checkpoints/" + pin.path.name, "sha256": pin.sha256, "bytes": pin.path.stat().st_size}


def policy():
    return {"schema_version": 1, "policy_version": "dfine_native1024_stride512_global100_v1",
        "tile_size": 1024, "stride": 512, "score_floor": .005, "global_nms_iou": .5,
        "global_top_k": 100, "common_top_k": 5, "source_class": 0,
        "comparison": "score_greater_than_or_equal", "scores_are_calibrated_probabilities": False,
        "image_threshold": .5, "region_threshold": .1}


@pytest.fixture
def configured(tmp_path, monkeypatch):
    """Official asset preflight only is replaced by an explicit synthetic registry.

    Actual FilePins, V5 publication/count checks, raw FP32 metadata, every query,
    native global NMS, typed cleanup verifier, image bytes and Store stay active.
    """
    photo = io.BytesIO()
    Image.new("RGB", (128, 96), "gray").save(photo, format="PNG")
    photo = photo.getvalue()
    image = pin(tmp_path / "retained-photo.png", photo)
    placeholder = pin(tmp_path / "explicit-test-only-assets.json", {"fixture_only": True})
    source = {"settings_sha256": digest(["explicit", "settings"]), "test_binding": "synthetic-only"}
    generation = "checkpoint-u00000630-" + "b" * 32
    checkpoint = pin(tmp_path / "model" / (generation + ".pth"), b"explicit synthetic checkpoint never deserialized")
    receipt_value = {**dfine.PRECISION, "schema_version": 1, "path": checkpoint.path.name,
        "sha256": checkpoint.sha256, "bytes": checkpoint.path.stat().st_size, "binding": source,
        "settings_sha256": source["settings_sha256"], "purpose": "training", "cursor": {"epoch": 10, "index": 0},
        "updates": 630, "committed_exposures": 9980, "gradients_pending": False,
        "checkpoint_protocol": dfine.CHECKPOINT_PROTOCOL, "generation_id": generation,
        "publication_source_sha256": dfine.WORKER_SHA256, "migration_attestation_sha256": None}
    receipt = pin(checkpoint.path.with_suffix(".receipt.json"), receipt_value)
    commit_value = {**dfine.PRECISION, "schema_version": 1, "purpose": "dfine_training_checkpoint_commit_v1",
        "checkpoint_protocol": dfine.CHECKPOINT_PROTOCOL, "generation_id": generation, "payload": spec(checkpoint),
        "receipt": spec(receipt), "previous_commit": None, "binding_sha256": digest(source),
        **{key: receipt_value[key] for key in ("settings_sha256", "cursor", "updates", "committed_exposures",
           "gradients_pending", "publication_source_sha256", "migration_attestation_sha256")}}
    commit = pin(checkpoint.path.with_suffix(".commit.json"), commit_value)
    pointer_value = {"schema_version": 1, "purpose": "dfine_training_checkpoint_pointer_v1",
        "checkpoint_protocol": dfine.CHECKPOINT_PROTOCOL, "selection": "epoch-10", "generation_id": generation,
        "commit": spec(commit)}
    pointer = pin(tmp_path / "model" / "epoch-10.checkpoint.json", pointer_value)
    model = ModelRegistration("explicit-synthetic-dfine", "generation-v5-fixture", "Explicit fixture candidate")
    worker_path = Path(__file__).resolve().parents[1] / "mnc_harness/adapters/dfine_worker_v5.py"
    assert hashlib.sha256(worker_path.read_bytes()).hexdigest() == dfine.WORKER_SHA256
    values = {name: placeholder for name in evaluation.DfineEvaluationRegistration.model_fields
              if name not in ("schema_version", "model_id", "model_version")}
    values.update(checkpoint=checkpoint, checkpoint_receipt=receipt,
        worker=FilePin(path=worker_path, sha256=dfine.WORKER_SHA256),
        inference_policy=pin(tmp_path / "policy.json", policy()))
    registration = evaluation.DfineEvaluationRegistration(schema_version=1, model_id=model.model_id,
        model_version=model.model_version, **values)
    registered = pin(tmp_path / "registration.json", registration.model_dump(mode="json"))
    binding = dfine.DfineInspectionBinding(model, registered, pointer, commit)
    def preflight(checked):
        evaluation._verify_pin(checked)
        for name in evaluation.DfineEvaluationRegistration.model_fields:
            value = getattr(registration, name)
            if isinstance(value, FilePin): evaluation._verify_pin(value)
        return registration, evaluation._policy(evaluation._read_json(registration.inference_policy)), {}, source
    monkeypatch.setattr(evaluation, "verify_evaluation_registration", preflight)
    requested = {"schema_version": 1, "role": "DEV_INPUTS_ONLY", "samples": [{"sample_id": digest("opaque-test-only"),
        "image_path": str(tmp_path / (digest("opaque-test-only") + ".image")), "image_sha256": image.sha256,
        "decoded_pixel_sha256": hashlib.sha256(b"RGB:128x96:" + Image.open(io.BytesIO(photo)).tobytes()).hexdigest(),
        "width": 128, "height": 96}]}
    identity = requested["samples"][0]["sample_id"]
    raw = [{"bbox": [.1, .2, .3, .4], "score": .8, "source_class": 0, "tile_index": 0, "query_index": 0}]
    output = {**dfine.PRECISION, "schema_version": 1, "checkpoint_sha256": checkpoint.sha256,
        "contract_sha256": TRAIN_CONTRACT_SHA256, "score_floor": .005, "global_nms_iou": .5, "global_top_k": 100,
        "coordinate_system": "normalized_original_xyxy", "scores_are_calibrated_probabilities": False,
        "samples": {identity: {"raw_detections": raw, "detections": global_nms(raw), "tile_count": 1, "image_sha256": image.sha256}}}
    root = tmp_path / str(uuid4()); root.mkdir()
    batch = evaluation.DfineBatchEvidence(root, pin(root / "request.json", requested), pin(root / "predictions.json", output),
        pin(root / "guard.json", {"explicit_fixture": True}), pin(root / "post.json", {"explicit_fixture": True}),
        pin(root / "runtime.json", {"explicit_fixture": True}))
    class ExplicitFixtureVerifier:
        fault = None
        calls = 0
        def verify_execution(self, evidence, *, expected):
            self.calls += 1
            fields = dict(expectation_sha256=expected.fingerprint, verifier_id="explicit-inert-fixture-not-actual-kernel-proof",
                job_id=evidence.owned_root.name, own_uid=1015, worker_pid=200, worker_start_ticks=1001, worker_pgid=200,
                remote_cwd="/tmp/mnc-harness-1015/" + evidence.owned_root.name, worker_exit_code=0,
                remaining_worker_processes=0, remaining_cgroup_processes=0, remaining_owned_gpu_processes=0,
                unit_inactive=True, guardian_identity_absent=True, source_pins_unchanged=True,
                input_pins_unchanged=True, runtime_tree_reverified=True)
            if self.fault == "untyped": return True
            if self.fault: fields[self.fault[0]] = self.fault[1]
            return evaluation.VerifiedDfineExecution(**fields)
    verifier = ExplicitFixtureVerifier()
    executor = dfine.RetainedDfineExecutor((batch,), verifier=verifier)
    journal = dfine.DfineProjectionJournal(tmp_path / "projections")
    adapter = dfine.DfineRecordLookupAdapter(binding, executor=executor, journal=journal)
    store = Store(tmp_path / "product")
    inspection = store.create_inspection({"product_family": dfine.SOURCE_FAMILY}, photo, "public.png", 128, 96)
    def repin_result(value):
        updated = replace(batch, result=pin(batch.result.path, value))
        executor.batches = (updated,)
        return updated
    return SimpleNamespace(adapter=adapter, binding=binding, registration=registration, model=model, image=image,
        photo=photo, request=requested, identity=identity, result=output, batch=batch, verifier=verifier, executor=executor,
        journal=journal, store=store, inspection=inspection, repin_result=repin_result, pointer=pointer_value, commit=commit_value,
        receipt=receipt_value, source=source)


def test_record_lookup_keeps_original_raw_and_complete_projection_provenance(configured):
    f = configured
    raw = f.batch.result.path.read_bytes()
    result = f.adapter.analyze_record(f.inspection, f.store.image_path(f.inspection.id))
    assert f.verifier.calls == 1 and f.batch.result.path.read_bytes() == raw
    finding = result.output.findings[0]
    assert finding.box.model_dump() == pytest.approx({"x": .1, "y": .2, "width": .2, "height": .2})
    assert finding.origin == "model" and finding.defect_type == "other" and finding.confidence is None
    assert finding.observation is None and not finding.cause_candidates and not finding.recommended_actions
    value = evaluation._read_json(result.projection_receipt)
    assert value["state"] == "projected_not_committed" and value["mode"] == dfine.RECORD_MODE
    assert value["fresh_inference"] is value["operational_release_qualified"] is value["factory_qualified"] is False
    assert value["analysis_sha256"] == digest(result.output.model_dump(mode="json"))
    assert value["evidence"]["result"]["sha256"] == f.batch.result.sha256
    assert value["checkpoint_pointer"]["sha256"] == f.binding.checkpoint_pointer.sha256
    assert value["source_label"] == "surface_defect" and value["source_class"] == 0
    assert value["confidence"] is value["calibration"] is None
    assert f.store.history(f.inspection.id)[-1]["snapshot"]["status"] == "registered"
    assert f.adapter.readiness()["operator_inference_ready"] is False


def test_native100_projection_never_silently_uses_common_top5_or_display_cap(configured):
    f = configured
    raw = [{"bbox": [i / 20, .1, i / 20 + .01, .12], "score": .8 - i / 100,
        "source_class": 0, "tile_index": 0, "query_index": i} for i in range(12)]
    f.result["samples"][f.identity].update(raw_detections=raw, detections=global_nms(raw))
    f.repin_result(f.result)
    assert len(f.adapter.analyze(f.inspection, f.image.path).findings) == 12


@pytest.mark.parametrize("empty", [False, True])
def test_existing_store_and_bilingual_report_flow_remains_pending_without_fake_confidence(configured, empty):
    f = configured
    if empty:
        f.result["samples"][f.identity].update(raw_detections=[], detections=[])
        f.repin_result(f.result)
    projected = f.adapter.analyze_record(f.inspection, f.store.image_path(f.inspection.id))
    CalibrationRegistry().validate(projected.output, f.inspection)
    out = projected.output
    record = f.store.replace_analysis(f.inspection.id, f.inspection.revision, out.findings, out.model_id, out.model_version)
    assert record.status == "analyzed" and record.review_decision == "pending" and record.reviewer is None
    assert record.revision == 2 and record.model_id == f.model.model_id
    assert len(record.findings) == (0 if empty else 1)
    for language, pending in (("ko", "검토 대기"), ("vi", "Chờ xem xét")):
        report = dfine.render_verified_record_report(record, f.photo, projected.projection_receipt, language)
        assert pending in report and f.model.model_id in report and dfine.SCOPE_NOTES[language] in report
        assert 'class="confidence"' not in report and ">0%<" not in report
        assert "scratch" not in report and "crack" not in report and "burr" not in report
        if empty: assert dfine.NO_REGIONS[language] in report
    # A projected receipt never pretends the Store commit itself was certified.
    assert evaluation._read_json(projected.projection_receipt)["state"] == "projected_not_committed"
    with pytest.raises(RevisionConflict):
        f.store.replace_analysis(record.id, 1, out.findings, out.model_id, out.model_version)
    with pytest.raises(ValueError):
        dfine.render_verified_record_report(record.model_copy(update={"revision": 3}), f.photo, projected.projection_receipt, "ko")
    with pytest.raises(ValueError):
        dfine.render_verified_record_report(record, f.photo + b"changed", projected.projection_receipt, "ko")


@pytest.mark.parametrize("fault", ["untyped", ("remaining_owned_gpu_processes", 1), ("worker_exit_code", 1),
    ("source_pins_unchanged", False), ("runtime_tree_reverified", False), ("remaining_worker_processes", False)])
def test_missing_or_false_actual_execution_cleanup_cannot_create_an_analysis(configured, fault):
    f = configured; f.verifier.fault = fault
    with pytest.raises(ValueError): f.adapter.analyze(f.inspection, f.image.path)
    assert not list(f.journal.root.iterdir()) and len(f.store.history(f.inspection.id)) == 1


@pytest.mark.parametrize("mutation", [lambda x: x.update(precision_policy="mixed_fp16"),
    lambda x: x.update(effective_grad_scaler_scale=True), lambda x: x.update(autocast_enabled=True),
    lambda x: x.update(checkpoint_sha256="0" * 64), lambda x: x.update(global_top_k=5),
    lambda x: x.update(confidence=.9), lambda x: x["samples"].clear(),
    lambda x: next(iter(x["samples"].values())).update(detections=[]),
    lambda x: next(iter(x["samples"].values()))["raw_detections"][0].update(source_class=True),
    lambda x: next(iter(x["samples"].values()))["raw_detections"][0].update(score=float("nan"))])
def test_invalid_raw_schema_precision_policy_or_partial_batch_never_means_normal(configured, mutation):
    f = configured; value = deepcopy(f.result); mutation(value)
    if any(isinstance(item, float) and item != item for item in value["samples"].get(f.identity, {}).get("raw_detections", [{}])[0].values()):
        # Invalid JSON itself is rejected by the actual duplicate/nonfinite reader.
        raw = json.dumps(value).encode(); f.repin_result(raw)
    else: f.repin_result(value)
    with pytest.raises(ValueError): f.adapter.analyze(f.inspection, f.image.path)
    assert not list(f.journal.root.iterdir())


@pytest.mark.parametrize("kind", ["other_family", "different_encoding", "different_pixels", "duplicate_record", "label_request", "changed_bytes"])
def test_scope_input_identity_ambiguity_labels_or_pin_changes_fail_closed(configured, kind):
    f = configured; image = f.image.path; inspection = f.inspection
    if kind == "other_family": inspection = inspection.model_copy(update={"product_family": "bracket"})
    elif kind in ("different_encoding", "different_pixels"):
        stream = io.BytesIO()
        Image.new("RGB", (128, 96), "white" if kind == "different_pixels" else "gray").save(stream, format="PNG", compress_level=0)
        image = pin(image.with_name("different.png"), stream.getvalue()).path
    elif kind == "duplicate_record": f.executor.batches = (f.batch, f.batch)
    elif kind == "label_request":
        request = deepcopy(f.request); request["samples"][0]["ground_truth"] = []
        f.executor.batches = (replace(f.batch, request=pin(f.batch.request.path, request)),)
    else: f.batch.result.path.write_bytes(b"changed retained bytes")
    with pytest.raises(ValueError): f.adapter.analyze(inspection, image)
    assert not list(f.journal.root.iterdir())


@pytest.mark.parametrize("mutation", [lambda x: x.update(updates=629), lambda x: x.update(gradients_pending=True),
    lambda x: x.update(previous_commit={"path": "../uncommitted.json", "sha256": "0" * 64, "bytes": 2}),
    lambda x: x.update(publication_source_sha256="0" * 64), lambda x: x.update(precision_policy="fp16")])
def test_only_the_registered_atomic_training_generation_can_be_projected(configured, mutation):
    f = configured; commit = deepcopy(f.commit); mutation(commit)
    cp = pin(f.binding.checkpoint_commit.path, commit)
    pointer = deepcopy(f.pointer); pointer["commit"] = spec(cp)
    pp = pin(f.binding.checkpoint_pointer.path, pointer)
    f.adapter.binding = replace(f.binding, checkpoint_commit=cp, checkpoint_pointer=pp)
    with pytest.raises(ValueError): f.adapter.analyze(f.inspection, f.image.path)
    assert f.verifier.calls == 0 and not list(f.journal.root.iterdir())


def test_independent_verifier_and_journal_required_no_live_callback_autodiscovery(configured):
    f = configured
    with pytest.raises(ValueError): dfine.RetainedDfineExecutor((f.batch,), verifier=None)
    with pytest.raises(ValueError): dfine.DfineRecordLookupAdapter(f.binding, executor=lambda _: f.result, journal=f.journal)
    with pytest.raises(ValueError): dfine.DfineRecordLookupAdapter(f.binding, executor=f.executor, journal=None)
    with pytest.raises(ValueError): ModelRegistration("test", "test", "test", role="production")
    f.adapter.binding = replace(f.binding, model=ModelRegistration("wrong", "v1", "Other candidate"))
    with pytest.raises(ValueError): f.adapter.analyze(f.inspection, f.image.path)


def test_projection_journal_publish_error_cannot_return_success_or_modify_store(configured, monkeypatch):
    f = configured
    def failed(value): raise OSError("explicit inert disk failure")
    monkeypatch.setattr(f.journal, "publish", failed)
    with pytest.raises(OSError): f.adapter.analyze(f.inspection, f.image.path)
    assert len(f.store.history(f.inspection.id)) == 1


def test_retained_raw_bridge_uses_existing_projected_verifier_and_keeps_both_pins(configured):
    f = configured
    projection = pin(f.batch.owned_root / "predictions-scoring-projection.json",
        {key: value for key, value in f.result.items() if key not in dfine.PRECISION})
    seen = []
    class ExistingProjectedVerifier:
        def verify_execution(self, evidence, *, expected):
            # Same file contract as the fixed DEV parent's actual verifier.
            assert evidence.result == projection and expected.result_sha256 == projection.sha256
            seen.append(expected)
            return f.verifier.verify_execution(evidence, expected=expected)
    bridge = dfine.RetainedRawDfineVerifier(f.binding.evaluation_registration, (projection,),
        verifier=ExistingProjectedVerifier())
    f.executor.verifier = bridge
    before = f.batch.result.path.read_bytes()
    result = f.adapter.analyze_record(f.inspection, f.image.path)
    receipt = evaluation._read_json(result.projection_receipt)
    assert len(seen) == 1 and f.batch.result.path.read_bytes() == before
    assert receipt["evidence"]["result"]["sha256"] == f.batch.result.sha256
    assert receipt["verification_scoring_projection"]["sha256"] == projection.sha256
    assert receipt["execution_verification"]["verifier_id"].startswith("retained_raw_strip8_bridge_v1:")
    assert result.output.findings[0].confidence is None


@pytest.mark.parametrize("kind", ["different_score", "missing_field", "unregistered_projection", "mutated_bytes"])
def test_retained_projection_bridge_cannot_relabel_changed_or_unbound_raw_evidence(configured, kind):
    f = configured
    projected = {key: deepcopy(value) for key, value in f.result.items() if key not in dfine.PRECISION}
    if kind == "different_score": projected["samples"][f.identity]["raw_detections"][0]["score"] = .99
    if kind == "missing_field": projected.pop("global_top_k")
    projection = pin(f.batch.owned_root / "predictions-scoring-projection.json", projected)
    if kind == "unregistered_projection": projection = pin(f.journal.root / projection.path.name, projected)
    bridge = dfine.RetainedRawDfineVerifier(f.binding.evaluation_registration, (projection,), verifier=f.verifier)
    f.executor.verifier = bridge
    if kind == "mutated_bytes": projection.path.write_bytes(b"changed")
    with pytest.raises(ValueError): f.adapter.analyze(f.inspection, f.image.path)
    assert f.verifier.calls == 0
    # In the unrelated-root fixture the preexisting projection is retained;
    # successful product projection receipts must still be absent.
    assert not list(f.journal.root.glob("????????-????-????-????-????????????.json"))
