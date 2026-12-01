"""Re-score completed frozen comparisons; no inference, tuning or model load."""

from datetime import datetime
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from mnc_harness.comparison import pareto_candidates
from mnc_harness.development_data import DevelopmentDataPolicy, load_development_dataset
from mnc_harness.evaluation import FilePin
from mnc_harness.qualification import assess_comparison_development


RUNS = {
    "rtdetr-r18": "rtdetr-r18-00000000-0000-4000-8000-95281923dbc6",
    "fasterrcnn-r50-fpn-v2": "fasterrcnn-r50-fpn-v2-00000000-0000-4000-8000-f01bfee2527d",
}


def pin(path):
    with path.open("rb") as stream:
        digest = hashlib.file_digest(stream, "sha256").hexdigest()
    return FilePin(path=path, sha256=digest)


def main():
    dataset = load_development_dataset(ROOT / "configs/data/solidair-surface-v1.manifest.json",
                                      policy=DevelopmentDataPolicy(allow_provisional_grouping=True))
    reports, native, top5 = {}, {}, {}
    for name, run_id in RUNS.items():
        folder = ROOT / "runtime/model-comparison" / run_id
        status = json.loads((folder / "status.json").read_bytes())
        if status.get("state") != "succeeded" or status.get("cleanup_verified") is not True:
            raise ValueError("Both full cohorts must complete and clean before comparison")
        result_pin, candidate_pin = pin(folder / "result.json"), pin(ROOT / "configs/comparison" / (name + ".json"))
        result = json.loads(result_pin.path.read_bytes())
        assessments = {view: assess_comparison_development(result_pin, candidate_pin, dataset, view=view)
                       for view in ("native_policy", "common_top5", "clean_native_policy", "clean_common_top5")}
        batches = [json.loads(Path(entry["artifact"]).read_bytes()) for entry in result["receipts"]]
        started = min(datetime.fromisoformat(item["receipt"]["started_at"]) for item in batches)
        finished = max(datetime.fromisoformat(item["receipt"]["finished_at"]) for item in batches)
        reports[name] = {"result_pin": result_pin.model_dump(mode="json"), "candidate_pin": candidate_pin.model_dump(mode="json"),
                         "assessments": assessments, "cleanup_verified": True,
                         "worker_elapsed_seconds_sum": sum(item["result"]["elapsed_seconds"] for item in batches),
                         "cohort_wall_seconds_between_receipts": (finished - started).total_seconds(),
                         "device": "cpu", "max_threads_per_worker": 4, "inference_rerun": False}
        native[name] = result["common_clean_dev"]["native_policy"]
        top5[name] = result["common_clean_dev"]["common_top5"]
    report = {"schema_version": 1, "scope": "exposed_development_only", "models": reports,
              "primary_cohort": "common_exact_training_overlap_removed157",
              "native_policy_pareto": pareto_candidates(native), "common_top5_pareto": pareto_candidates(top5),
              "final_model_selected": False, "factory_qualified": False,
              "decision": "Neither existing candidate meets the fixed95% recall/2% normalFPR development targets; proceed to fresh clean training.",
              "qualification_implementation": pin(ROOT / "mnc_harness/qualification.py").model_dump(mode="json")}
    output = ROOT / "qa-output/model-comparison-2026-10-16.json"
    output.write_text(json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    lines = ["# 실제 기준 모델 비교: 2026-10-16", "",
             "원시 예측과 소유 실행 영수증을 다시 검증하고 GT로 재계산했다. 추론을 재실행하거나 임계값을 조정하지 않았다.", "",
             "주 비교는 두 모델의 기존 학습 자료와 바이트 중복된 18장을 결과 확인 전에 제외한 공통 DEV 157장이다. 불량 35장, 정상 122장, GT 59개다. 이미 노출된 개발 자료이며 실물 독립성과 공장 성능은 검증되지 않았다.", "",
             "| 모델 | 불량 검출 | 정상 오탐 | 위치 검출 IoU≥0.5 | 개발 목표 |", "|---|---:|---:|---:|---|" ]
    for name, item in reports.items():
        value = item["assessments"]["clean_native_policy"]
        count = value["counts"]
        lines.append(f"| {name} | {count['tp']}/35 ({100*value['image_recall']:.1f}%) | {count['fp']}/122 ({100*value['normal_image_fpr']:.1f}%) | {count['matched_instances']}/59 | 미달 |")
    lines += ["", "두 모델 모두 불량 검출률 95% 이상·정상 오탐률 2% 이하 목표에 미달했다. R18은 이 코호트의 세 비교 축에서 우세하지만 최종 주력 모델로 승격하지 않는다. 더 강한 후보를 깨끗한 TRAIN으로 새로 학습하고 같은 계약에서 비교한다.", "",
              "전체 175장 결과와 공통 top5 결과도 JSON에 별도로 보존한다. 전체 175장에는 R18 학습 불량 18장·GT 34개의 중복이 있으므로 해당 전체 점수를 독립 성능으로 제시하지 않는다.", "",
              "| 모델 | 실제 CPU 코호트 경과 시간 | worker 실행 시간 합 | 정리 |", "|---|---:|---:|---|" ]
    for name, item in reports.items():
        lines.append(f"| {name} | {item['cohort_wall_seconds_between_receipts']:.1f}초 | {item['worker_elapsed_seconds_sum']:.1f}초 | 7개 batch 전부 잔여 0 |")
    lines += ["", "코호트 시간은 첫 worker 영수증 시작부터 마지막 영수증 종료까지다. 다른 로컬 검증과 동시 실행했으므로 전용 환경의 지연시간 벤치마크가 아니다. 실제 CPU 시간이며 GPU 속도를 추정하지 않는다.", "",
              "근거: `qa-output/model-comparison-2026-10-16.json`과 각 원시 batch·영수증. 신뢰도 보정과 최종 시험은 별도 단계다.", ""]
    (ROOT / "docs/model-comparison-results.md").write_text("\n".join(lines), encoding="utf-8")
    print(json.dumps({name: {"recall": item["assessments"]["clean_native_policy"]["image_recall"],
                             "fpr": item["assessments"]["clean_native_policy"]["normal_image_fpr"],
                             "targets_met": item["assessments"]["clean_native_policy"]["development_targets_met"]}
                      for name, item in reports.items()}))


if __name__ == "__main__":
    main()
