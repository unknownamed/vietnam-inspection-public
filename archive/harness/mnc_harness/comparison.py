"""Frozen candidate comparison on registered exposed DEV, never final TEST.

This module imports no ML runtime. Only an explicitly enabled CPU executor runs
models. Ground truth stays in the trusted parent; workers receive neutral images.
"""

from __future__ import annotations

from collections import Counter
from copy import deepcopy
from datetime import datetime, timezone
import json
from pathlib import Path
import time
from types import SimpleNamespace

from .adapters.rtdetr import artifact_path, file_sha256, number, project_review_regions, verify_assets, xyxy
from .development_data import DevelopmentDataset
from .evaluation import EvaluationPrediction, NormalizedBox, match_boxes


def canonical_sha(value):
    import hashlib
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False, allow_nan=False,
                                     separators=(",", ":")).encode("utf-8")).hexdigest()


def load_candidate(path: Path):
    value = json.loads(Path(path).read_text(encoding="utf-8"))
    verify_candidate(value)
    return value


def verify_candidate(candidate):
    """Hash reviewed read-only assets without deserializing any checkpoint."""
    fields = {"schema_version", "candidate_id", "kind", "source_project_root", "runtime", "artifacts", "policy", "provenance"}
    if type(candidate) is not dict or set(candidate) != fields or type(candidate["schema_version"]) is not int or candidate["schema_version"] != 1:
        raise ValueError("Exact reviewed comparison candidate required")
    if type(candidate["candidate_id"]) is not str or not candidate["candidate_id"] or len(candidate["candidate_id"]) > 120:
        raise ValueError("Bounded candidate identity required")
    runtime = candidate["runtime"]
    if runtime != {"device": "cpu", "cpu_threads": 4, "weights_only": True, "network_allowed": False,
                   "package_versions": runtime.get("package_versions")} or not runtime["package_versions"]:
        raise ValueError("Frozen CPU-only runtime required")
    project = Path(candidate["source_project_root"]).resolve(strict=True)
    paths = {name: artifact_path(spec) for name, spec in candidate["artifacts"].items()}
    if candidate["kind"] != "rtdetr_r18" and any(not path.is_relative_to(project) for path in paths.values()):
        raise ValueError("Candidate assets escape their read-only source project")
    provenance = candidate["provenance"]
    if provenance.get("factory_accuracy_verified") is not False or provenance.get("confidence_is_factory_probability") is not False:
        raise ValueError("Unsupported factory performance/probability claim")
    implementation = provenance.get("comparison_implementation")
    if type(implementation) is not dict or set(implementation) != {"comparison", "worker", "rtdetr_bridge", "rtdetr_worker", "process_runner"}:
        raise ValueError("Pinned reviewed runtime implementation required")
    for spec in implementation.values():
        artifact_path(spec)
    for key in ("training_membership_audit", "common_clean_cohort"):
        if key not in provenance:
            raise ValueError("Pinned training overlap audit and shared clean cohort required")
        artifact_path(provenance[key])
    if candidate["kind"] == "rtdetr_r18":
        if set(paths) != {"baseline_manifest"}:
            raise ValueError("Pinned existing RT-DETR manifest required")
        baseline = json.loads(paths["baseline_manifest"].read_text(encoding="utf-8"))
        verified = verify_assets(baseline)
        if baseline["policy"] != candidate["policy"] or Path(baseline["source_project_root"]).resolve() != project:
            raise ValueError("RT-DETR frozen policy/source differs")
        return {"paths": paths, "baseline": baseline, "verified": verified}
    if candidate["kind"] != "fasterrcnn_r50_fpn_v2" or set(paths) != {"checkpoint", "source_manifest", "source_worker"}:
        raise ValueError("Unsupported reviewed comparison architecture")
    source = json.loads(paths["source_manifest"].read_text(encoding="utf-8"))
    expected = {"feature_version": "mc-fasterrcnn-public-grid-v1", "architecture": "fasterrcnn_resnet50_fpn_v2",
                "tile_size": 1024, "stride": 820, "min_size": 800, "max_size": 1024,
                "nms_iou": .5, "min_raw_score": .005, "max_global_detections": 100,
                "best_epoch": 3, "training_images": 360, "epochs": 3, "threshold": .1}
    if any(type(source.get(key)) is not type(value) or source[key] != value for key, value in expected.items()):
        raise ValueError("Faster R-CNN trained source geometry/policy differs")
    if source.get("checkpoint", {}).get("sha256") != candidate["artifacts"]["checkpoint"]["sha256"]:
        raise ValueError("Faster R-CNN source/checkpoint binding differs")
    if candidate["policy"] != {"image_threshold": .1, "region_threshold": .1, "visible_cap": 12,
                                "comparison": "score_greater_than_or_equal", "region_role": "suspected_review_region_not_confirmed_defect"}:
        raise ValueError("Existing Faster R-CNN threshold and source display policy required")
    return {"paths": paths, "source": source}


def stage_development_inputs(dataset: DevelopmentDataset, folder: Path):
    """Verify bytes in the trusted parent and remove source filename/path cues."""
    folder = Path(folder).resolve()
    if folder.exists():
        raise FileExistsError("Preserve previous neutral comparison inputs")
    for source in (dataset.manifest.image_root.resolve(), dataset.manifest_path.parent.resolve()):
        if folder.is_relative_to(source):
            raise ValueError("Neutral staging must be separate from data/config sources")
    folder.mkdir(parents=True)
    result = []
    for descriptor in sorted(dataset.model_inputs("DEV"), key=lambda item: item.sample_id):
        raw = dataset.read_model_image(descriptor.sample_id)
        target = folder / (descriptor.sample_id + ".png")
        target.write_bytes(raw)  # Original bytes; no image recompression or resize.
        result.append({"sample_id": descriptor.sample_id, "image_path": str(target),
                       "image_sha256": descriptor.image_sha256, "image_width": descriptor.width,
                       "image_height": descriptor.height})
    return {"schema_version": 1, "device": "cpu", "samples": result}


def predictions_from_result(result, candidate, request, *, common_cap=None):
    """Validate exact identities and turn native frozen policies into scoring data."""
    expected = {row["sample_id"]: row for row in request["samples"]}
    fields = {"schema_version", "candidate_id", "candidate_sha256", "device", "source_labels_supplied_to_model",
              "runtime_versions", "worker_code_sha256", "samples", "elapsed_seconds"}
    if type(result) is not dict or set(result) != fields or result["schema_version"] != 1 or result["candidate_id"] != candidate["candidate_id"] or result["candidate_sha256"] != canonical_sha(candidate) or result["device"] != "cpu" or result["source_labels_supplied_to_model"] is not False:
        raise ValueError("Completed frozen comparison worker result required")
    if result["worker_code_sha256"] != candidate["provenance"]["comparison_implementation"]["worker"]["sha256"] or any(
        result["runtime_versions"].get(package, "").split("+")[0] != version
        for package, version in candidate["runtime"]["package_versions"].items()
    ):
        raise ValueError("Worker implementation or installed runtime versions differ")
    rows = result["samples"]
    if type(rows) is not list or len(rows) != len(expected) or len({row.get("sample_id") for row in rows}) != len(rows):
        raise ValueError("Exact once-only batch membership required")
    if common_cap is not None and (type(common_cap) is not int or not 1 <= common_cap <= 100):
        raise ValueError("Positive bounded common region cap required")
    predictions = {}
    for row in rows:
        identity = row.get("sample_id")
        if identity not in expected or any(row.get(key) != expected[identity][key] for key in ("image_sha256", "image_width", "image_height")):
            raise ValueError("Worker sample differs from its neutral request")
        if row.get("error") is not None:
            if row.get("detections") is not None:
                raise ValueError("A failed image cannot also carry a prediction")
            predictions[identity] = EvaluationPrediction(error="comparison_image_failed")
            continue
        detected = row.get("detections")
        if type(detected) is not list or len(detected) > 100:
            raise ValueError("Bounded native raw100 detections required")
        if candidate["kind"] == "rtdetr_r18":
            _, positive, _, selected = project_review_regions(detected, candidate["policy"])
        else:
            previous = float("inf")
            for item in detected:
                if set(item) != {"bbox", "score", "model_class"} or type(item["model_class"]) is not int or item["model_class"] != 1:
                    raise ValueError("Exact Faster R-CNN foreground output required")
                xyxy(item["bbox"])
                score = number(item["score"], .005, 1)
                if score > previous:
                    raise ValueError("Native score order changed")
                previous = score
            chosen = [item for item in detected if item["score"] >= candidate["policy"]["region_threshold"]]
            positive = bool(detected and detected[0]["score"] >= candidate["policy"]["image_threshold"])
            selected = chosen[:candidate["policy"]["visible_cap"]] if positive else []
        if common_cap is not None:
            selected = selected[:common_cap]
        boxes = tuple(NormalizedBox(x=item["bbox"][0], y=item["bbox"][1], width=item["bbox"][2] - item["bbox"][0],
                                    height=item["bbox"][3] - item["bbox"][1]) for item in selected)
        predictions[identity] = EvaluationPrediction(image_defective=positive, boxes=boxes)
    return predictions


def evaluate_development_predictions(dataset: DevelopmentDataset, predictions, *, iou_threshold=.5):
    """Score the complete registered DEV; missing/error images suppress metrics."""
    labels = dataset.trusted_labels("DEV")
    expected = {label.sample_id for label in labels}
    if set(predictions) - expected:
        raise ValueError("Unknown DEV prediction identity")
    parsed = {key: EvaluationPrediction.model_validate(value) for key, value in predictions.items()}
    missing = sorted(expected - set(parsed))
    errors = {key: value.error for key, value in parsed.items() if value.error is not None}
    counts = {"expected_samples": len(labels), "completed_samples": len(parsed) - len(errors),
              "positive_images": sum(label.is_defect for label in labels), "negative_images": sum(not label.is_defect for label in labels),
              "candidate_groups": len({label.group_id for label in labels}), "ground_truth_instances": sum(len(label.boxes) for label in labels)}
    report = {"complete": not missing and not errors, "dataset_id": dataset.manifest.dataset_id,
              "manifest_sha256": dataset.manifest_sha256, "role": "DEV", "exposure": "previously_used_validation",
              "physical_identity_verified": dataset.manifest.physical_identity_verified, "qualified_for_final": False,
              "matching": "maximum_cardinality_one_to_one_class_agnostic_v1", "iou_threshold": iou_threshold,
              "coordinate_system": "normalized_xywh", "missing_sample_ids": missing, "engine_errors": errors,
              "counts": counts, "metrics": None}
    if missing or errors:
        return report
    if not 0 < iou_threshold <= 1:
        raise ValueError("Valid IoU threshold required")
    tp = fn = fp = tn = matched = boxes = located = 0
    totals, hits = Counter(), Counter()
    for label in labels:
        prediction = parsed[label.sample_id]
        tp += int(label.is_defect and prediction.image_defective)
        fn += int(label.is_defect and not prediction.image_defective)
        fp += int(not label.is_defect and prediction.image_defective)
        tn += int(not label.is_defect and not prediction.image_defective)
        targets = tuple(SimpleNamespace(box=box.normalized_box()) for box in label.boxes)
        matches = match_boxes(prediction.boxes, targets, iou_threshold)
        matched += len(matches)
        boxes += len(prediction.boxes)
        located += int(label.is_defect and bool(matches))
        totals.update(box.source_class for box in label.boxes)
        hits.update(label.boxes[index].source_class for _, index in matches)
    ratio = lambda n, d: n / d if d else None
    recall, fpr = ratio(tp, tp + fn), ratio(fp, fp + tn)
    counts.update(tp=tp, fn=fn, fp=fp, tn=tn, matched_instances=matched, predicted_boxes=boxes)
    report["metrics"] = {"image_recall": recall, "normal_image_fpr": fpr, "image_precision": ratio(tp, tp + fp),
                         "image_f1": ratio(2 * tp, 2 * tp + fp + fn),
                         "balanced_accuracy": (recall + 1 - fpr) / 2 if recall is not None and fpr is not None else None,
                         "location_recall": ratio(matched, counts["ground_truth_instances"]), "box_precision": ratio(matched, boxes),
                         "image_location_hit_recall": ratio(located, counts["positive_images"]),
                         "per_source_class_location_recall": [{"source_class": key, "matched": hits[key], "total": totals[key],
                                                                 "recall": ratio(hits[key], totals[key])} for key in sorted(totals)]}
    return report


def pareto_candidates(reports):
    """Show recall/FPR/localization tradeoffs; deliberately do not force a winner."""
    if not reports or any(not report.get("complete") or report.get("metrics") is None for report in reports.values()):
        return {"complete": False, "nondominated_candidate_ids": [], "selection": None}
    keys = ("image_recall", "normal_image_fpr", "location_recall")
    values = {identity: tuple(report["metrics"][key] * (-1 if key == "normal_image_fpr" else 1) for key in keys)
              for identity, report in reports.items()}
    survivors = [identity for identity, point in values.items() if not any(
        all(other[n] >= point[n] for n in range(3)) and any(other[n] > point[n] for n in range(3))
        for other_id, other in values.items() if other_id != identity)]
    return {"complete": True, "nondominated_candidate_ids": sorted(survivors), "selection": None,
            "axes": list(keys), "factory_qualified": False}


def evaluate_common_clean_subset(dataset, predictions, cohort_spec):
    """Use the shared membership frozen from TRAIN overlap before inference."""
    path = artifact_path(cohort_spec)
    cohort = json.loads(path.read_text(encoding="utf-8"))
    fields = {"schema_version", "cohort_id", "dataset_manifest_sha256", "selection_basis", "sample_ids",
              "excluded_sample_ids", "membership_sha256", "physical_identity_verified", "qualified_for_final"}
    if type(cohort) is not dict or set(cohort) != fields or cohort["schema_version"] != 1 or cohort["dataset_manifest_sha256"] != dataset.manifest_sha256 or cohort["physical_identity_verified"] is not False or cohort["qualified_for_final"] is not False:
        raise ValueError("Frozen exposed shared clean DEV membership required")
    selected, excluded = cohort["sample_ids"], cohort["excluded_sample_ids"]
    if type(selected) is not list or type(excluded) is not list or selected != sorted(set(selected)) or excluded != sorted(set(excluded)) or set(selected) & set(excluded) or canonical_sha(selected) != cohort["membership_sha256"]:
        raise ValueError("Exact sorted once-only shared cohort partition required")
    labels = dataset.trusted_labels("DEV")
    if set(selected) | set(excluded) != {label.sample_id for label in labels}:
        raise ValueError("Shared cohort must partition the entire registered DEV")
    view = SimpleNamespace(manifest=dataset.manifest, manifest_sha256=dataset.manifest_sha256,
                           trusted_labels=lambda role: tuple(label for label in labels if label.sample_id in set(selected)) if role == "DEV" else ())
    report = evaluate_development_predictions(view, {key: value for key, value in predictions.items() if key in set(selected)})
    report.update(cohort_id=cohort["cohort_id"], cohort_sha256=cohort_spec["sha256"],
                  selection_basis=cohort["selection_basis"], excluded_known_training_overlap=len(excluded),
                  physical_independence_verified=False, independent_final_test=False)
    return report


def run_candidate_batches(dataset, candidate, request, executor, output_folder, *, batch_size=16):
    """Checkpoint immutable successful batches; an interrupted attempt is retained."""
    if type(batch_size) is not int or not 1 <= batch_size <= 175:
        raise ValueError("Batch size must be between one and the registered DEV size")
    verify_candidate(candidate)
    folder = Path(output_folder)
    folder.mkdir(parents=True, exist_ok=False)
    native, common, receipts = {}, {}, []
    for start in range(0, len(request["samples"]), batch_size):
        batch = {**request, "samples": request["samples"][start:start + batch_size]}
        # The executor hashes its exact compact wire JSON without sorting keys.
        # Sort recursively before dispatch so receipt digests equal canonical SHA.
        wire_batch = json.loads(json.dumps(batch, ensure_ascii=False, sort_keys=True, allow_nan=False))
        wire_candidate = json.loads(json.dumps(candidate, ensure_ascii=False, sort_keys=True, allow_nan=False))
        result = executor(wire_batch, wire_candidate)
        current = predictions_from_result(result, candidate, batch)
        capped = predictions_from_result(result, candidate, batch, common_cap=5)
        verify_candidate(candidate)
        receipt_path = getattr(executor, "last_receipt_path", None)
        receipt_file = Path(receipt_path).resolve(strict=True) if receipt_path else None
        owned_root = Path(executor.runtime_root).resolve(strict=True)
        if receipt_file is None or receipt_file.name != "receipt.json" or receipt_file.parent.parent != owned_root:
            raise ValueError("CPU receipt must belong to the configured executor runtime root")
        receipt = json.loads(receipt_file.read_text(encoding="utf-8"))
        if (receipt.get("state") != "succeeded" or receipt.get("cleanup_verified") is not True
                or receipt.get("payload_cleanup_verified") is not True or type(receipt.get("remaining_processes")) is not int
                or receipt["remaining_processes"] != 0 or receipt.get("request_sha256") != canonical_sha(batch)
                or receipt.get("manifest_sha256") != canonical_sha(candidate) or receipt.get("worker_module") != "mnc_harness.adapters.comparison_worker"
                or receipt.get("process_group") != "private_windows_job" or type(receipt.get("max_cpu_threads")) is not int
                or receipt["max_cpu_threads"] != 4 or Path(receipt.get("cwd", "")).resolve() != receipt_file.parent
                or receipt.get("run_id") != receipt_file.parent.name):
            raise ValueError("Verified successful owned CPU cleanup receipt required")
        artifact = {"candidate": candidate, "request_sha256": canonical_sha(batch), "result": result,
                    "receipt_path": str(receipt_path), "receipt": receipt}
        target = folder / f"batch-{start:04d}.json"
        with target.open("x", encoding="utf-8") as stream:
            json.dump(artifact, stream, ensure_ascii=False, indent=2, allow_nan=False)
        native.update(current)
        common.update(capped)
        receipts.append({"artifact": str(target.resolve()), "sha256": file_sha256(target), "receipt": str(receipt_path)})
        progress = {"completed": len(native), "expected": len(request["samples"]), "candidate_id": candidate["candidate_id"],
                    "updated_at": datetime.now(timezone.utc).isoformat(), "receipts": receipts}
        (folder / "progress.json").write_text(json.dumps(progress, indent=2), encoding="utf-8")
    return {"candidate_id": candidate["candidate_id"], "candidate_sha256": canonical_sha(candidate),
            "native_policy": evaluate_development_predictions(dataset, native),
            "common_top5": evaluate_development_predictions(dataset, common),
            "common_clean_dev": {
                "native_policy": evaluate_common_clean_subset(dataset, native, candidate["provenance"]["common_clean_cohort"]),
                "common_top5": evaluate_common_clean_subset(dataset, common, candidate["provenance"]["common_clean_cohort"])},
            "training_overlap": candidate["provenance"]["training_overlap"], "receipts": receipts}
