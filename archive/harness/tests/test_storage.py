import base64
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

import pytest

from mnc_harness.contracts import Finding, ReviewUpdate
from mnc_harness.storage import RevisionConflict, Store, WorkflowError


PNG = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAusB9Wl6"
    "ZQAAAABJRU5ErkJggg=="
)


def make_inspection(store, **metadata):
    return store.create_inspection(metadata, PNG, "part.jpg", 1, 1)


def region(**changes):
    values = {
        "id": "region-1",
        "box": {"x": 0.1, "y": 0.2, "width": 0.2, "height": 0.3},
        "defect_type": "scratch",
    }
    values.update(changes)
    return Finding.model_validate(values)


def review(revision, decision="ng", reviewer="Kim", findings=None):
    return ReviewUpdate(
        expected_revision=revision,
        reviewer=reviewer,
        decision=decision,
        findings=[region()] if findings is None else findings,
    )


def test_image_paths_use_generated_id_and_never_the_input_filename(tmp_path):
    store = Store(tmp_path)
    item = store.create_inspection({}, PNG, "../../elsewhere.png", 1, 1)
    assert item.filename == "elsewhere.png"
    assert store.image_path(item.id).parent == (tmp_path / "images").resolve()
    assert store.image_path(item.id).name == f"{item.id}.png"
    assert store.image_path(item.id).read_bytes() == PNG
    assert not (tmp_path.parent / "elsewhere.png").exists()
    assert item.image_url == f"/api/inspections/{item.id}/image"


def test_inspection_and_revision_history_survive_store_recreation(tmp_path):
    store = Store(tmp_path)
    item = make_inspection(store, part_number="A176", product_family="bracket")
    finalized = store.review(item.id, review(1))
    recreated = Store(tmp_path)
    assert recreated.get_inspection(item.id) == finalized
    assert recreated.list_inspections() == [finalized]
    entries = recreated.history(item.id)
    assert [entry["revision"] for entry in entries] == [1, 2]
    assert entries[0]["snapshot"]["review_decision"] == "pending"
    assert entries[1]["snapshot"]["review_decision"] == "ng"
    entries[0]["snapshot"]["filename"] = "changed"
    assert recreated.history(item.id)[0]["snapshot"]["filename"] == "part.jpg"


def test_stale_review_cannot_overwrite_a_newer_review(tmp_path):
    store = Store(tmp_path)
    item = make_inspection(store)
    saved = store.review(item.id, review(1))
    with pytest.raises(RevisionConflict) as error:
        store.review(item.id, review(1, decision="hold"))
    assert error.value.expected_revision == 1
    assert error.value.actual_revision == 2
    assert store.get_inspection(item.id) == saved
    assert len(store.history(item.id)) == 2


def test_model_result_cannot_replace_a_concurrent_review(tmp_path):
    store = Store(tmp_path)
    item = make_inspection(store)
    saved = store.review(item.id, review(1))
    with pytest.raises(RevisionConflict):
        store.replace_analysis(item.id, 1, [], "test-adapter", "1")
    assert store.get_inspection(item.id) == saved


def test_new_analysis_invalidates_final_review_and_retains_history(tmp_path):
    store = Store(tmp_path)
    item = make_inspection(store)
    finalized = store.review(item.id, review(1))
    result = store.replace_analysis(item.id, finalized.revision, [], "test-adapter", "1")
    assert result.revision == 3
    assert result.status == "analyzed"
    assert result.review_decision == "pending"
    assert result.reviewer is None and result.review_note is None
    assert result.model_id == "test-adapter"
    assert result.part_number == item.part_number
    assert store.history(item.id)[1]["snapshot"]["review_decision"] == "ng"


def test_reopening_final_review_removes_finalized_status(tmp_path):
    store = Store(tmp_path)
    item = make_inspection(store)
    saved = store.review(item.id, review(1))
    held = store.review(item.id, review(saved.revision, decision="hold"))
    assert held.status == "registered"
    assert held.review_decision == "hold"


def test_review_rejects_confidence_from_another_product_family_atomically(tmp_path):
    store = Store(tmp_path)
    item = make_inspection(store, product_family="bracket")
    foreign = region(
        confidence={"value": 0.9, "calibration_id": "sheet-v1", "product_families": ["sheet"]}
    )
    with pytest.raises(WorkflowError):
        store.review(item.id, review(1, findings=[foreign]))
    assert store.get_inspection(item.id).revision == 1
    assert len(store.history(item.id)) == 1


def test_model_result_requires_calibration_for_current_family(tmp_path):
    store = Store(tmp_path)
    item = make_inspection(store)
    result = region(
        confidence={"value": 0.9, "calibration_id": "bracket-v1", "product_families": ["bracket"]}
    )
    with pytest.raises(WorkflowError):
        store.replace_analysis(item.id, 1, [result], "test-adapter", "1")
    assert store.get_inspection(item.id).findings == []
    assert store.get_inspection(item.id).revision == 1


def test_two_parallel_reviews_have_exactly_one_winner(tmp_path):
    store = Store(tmp_path)
    item = make_inspection(store)
    barrier = Barrier(2)

    def save(reviewer):
        barrier.wait(timeout=5)
        try:
            return store.review(item.id, review(1, reviewer=reviewer))
        except RevisionConflict as error:
            return error

    with ThreadPoolExecutor(max_workers=2) as pool:
        outcomes = list(pool.map(save, ["Kim", "Nguyen"]))
    assert sum(isinstance(result, RevisionConflict) for result in outcomes) == 1
    winner = next(result for result in outcomes if not isinstance(result, RevisionConflict))
    assert store.get_inspection(item.id) == winner
    assert len(store.history(item.id)) == 2


def test_failed_history_write_rolls_back_document_and_releases_connection(tmp_path, monkeypatch):
    store = Store(tmp_path)
    item = make_inspection(store)

    def fail_history(*args):
        raise RuntimeError("Injected audit write failure")

    with monkeypatch.context() as patched:
        patched.setattr(store, "_history_entry", fail_history)
        with pytest.raises(RuntimeError):
            store.review(item.id, review(1))
    assert store.get_inspection(item.id) == item
    assert len(store.history(item.id)) == 1
    assert store.review(item.id, review(1)).revision == 2


def test_failed_create_does_not_leave_an_image_or_partial_record(tmp_path, monkeypatch):
    store = Store(tmp_path)

    def fail_history(*args):
        raise RuntimeError("Injected audit write failure")

    with monkeypatch.context() as patched:
        patched.setattr(store, "_history_entry", fail_history)
        with pytest.raises(RuntimeError):
            make_inspection(store)
    assert store.list_inspections() == []
    assert list(store.images.iterdir()) == []
    assert make_inspection(store).revision == 1


@pytest.mark.parametrize("method", ["get_inspection", "history", "image_path"])
def test_missing_inspection_raises_key_error(tmp_path, method):
    with pytest.raises(KeyError):
        getattr(Store(tmp_path), method)("does-not-exist")


def model_region(**changes):
    return region(
        origin="model",
        confidence={"value": 0.91, "calibration_id": "bracket-v1", "product_families": ["bracket"]},
        evidence=[{"id": "e1", "title": "Surface damage guide", "source_url": "https://example.org/guide"}],
        cause_candidates=[{"text": "Contact damage is possible.", "evidence_ids": ["e1"]}],
        recommended_actions=[{"text": "Inspect contact surfaces.", "evidence_ids": ["e1"]}],
        **changes,
    )


@pytest.mark.parametrize(
    "fields",
    [
        {"origin": "model"},
        {"confidence": {"value": 0.99, "calibration_id": "claimed", "product_families": ["bracket"]}},
        {"evidence": [{"id": "client-e1", "title": "Client claim"}]},
        {
            "evidence": [{"id": "client-e1", "title": "Client claim"}],
            "cause_candidates": [{"text": "Client cause", "evidence_ids": ["client-e1"]}],
        },
        {
            "evidence": [{"id": "client-e1", "title": "Client claim"}],
            "recommended_actions": [{"text": "Client action", "evidence_ids": ["client-e1"]}],
        },
    ],
)
def test_manual_regions_cannot_fabricate_confidence_evidence_or_model_origin(tmp_path, fields):
    store = Store(tmp_path)
    item = make_inspection(store, product_family="bracket")
    with pytest.raises(WorkflowError):
        store.review(item.id, review(1, findings=[region(**fields)]))
    assert store.get_inspection(item.id) == item
    assert len(store.history(item.id)) == 1


@pytest.mark.parametrize(
    "fields",
    [
        {"origin": "operator"},
        {"confidence": {"value": 0.99, "calibration_id": "bracket-v1", "product_families": ["bracket"]}},
        {"confidence": None},
        {"evidence": [{"id": "e1", "title": "Rewritten evidence", "source_url": "https://example.org/changed"}]},
        {"cause_candidates": [{"text": "Rewritten cause", "evidence_ids": ["e1"]}]},
        {"recommended_actions": [{"text": "Rewritten action", "evidence_ids": ["e1"]}]},
    ],
)
def test_review_cannot_rewrite_saved_model_claims(tmp_path, fields):
    store = Store(tmp_path)
    item = make_inspection(store, product_family="bracket")
    original = store.replace_analysis(item.id, 1, [model_region()], "test-adapter", "1")
    submitted = original.findings[0].model_dump(mode="json")
    submitted.update(fields)
    with pytest.raises(WorkflowError):
        store.review(item.id, review(2, findings=[Finding.model_validate(submitted)]))
    assert store.get_inspection(item.id) == original
    assert len(store.history(item.id)) == 2


def test_unchanged_model_provenance_can_be_reviewed_and_observation_can_be_edited(tmp_path):
    store = Store(tmp_path)
    item = make_inspection(store, product_family="bracket")
    analyzed = store.replace_analysis(item.id, 1, [model_region()], "test-adapter", "1")
    submitted = analyzed.findings[0].model_dump(mode="json")
    submitted["observation"] = "Operator confirmed the visible surface mark."
    saved = store.review(item.id, review(2, findings=[Finding.model_validate(submitted)]))
    assert saved.status == "reviewed"
    assert saved.findings[0].confidence == analyzed.findings[0].confidence
    assert saved.findings[0].evidence == analyzed.findings[0].evidence
    assert saved.findings[0].origin == "model"
    assert saved.findings[0].observation == submitted["observation"]


@pytest.mark.parametrize(
    "changes",
    [
        {"box": {"x": 0.4, "y": 0.2, "width": 0.2, "height": 0.3}},
        {"defect_type": "dent"},
    ],
)
def test_region_or_type_correction_discards_old_calibration_and_claims(tmp_path, changes):
    store = Store(tmp_path)
    item = make_inspection(store, product_family="bracket")
    analyzed = store.replace_analysis(item.id, 1, [model_region()], "test-adapter", "1")
    submitted = analyzed.findings[0].model_dump(mode="json")
    submitted.update(changes)
    saved = store.review(item.id, review(2, findings=[Finding.model_validate(submitted)]))
    corrected = saved.findings[0]
    assert corrected.origin == "operator"
    assert corrected.confidence is None
    assert corrected.evidence == []
    assert corrected.cause_candidates == []
    assert corrected.recommended_actions == []
    # Historical provenance remains auditable, but is not carried to the correction.
    assert store.history(item.id)[1]["snapshot"]["findings"][0]["confidence"]["value"] == 0.91


def test_operator_can_remove_model_region_and_finalize_ok(tmp_path):
    store = Store(tmp_path)
    item = make_inspection(store, product_family="bracket")
    store.replace_analysis(item.id, 1, [model_region()], "test-adapter", "1")
    saved = store.review(item.id, review(2, decision="ok", findings=[]))
    assert saved.status == "reviewed" and saved.review_decision == "ok"
    assert saved.findings == []
