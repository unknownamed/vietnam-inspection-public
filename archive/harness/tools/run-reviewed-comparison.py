"""Explicit real CPU comparison. No model execution without --execute."""

import argparse
import json
from pathlib import Path
import sys
from uuid import uuid4

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--candidate", required=True, choices=("rtdetr-r18", "fasterrcnn-r50-fpn-v2"))
    parser.add_argument("--execute", action="store_true")
    parser.add_argument("--smoke", action="store_true")
    args = parser.parse_args()
    if not args.execute:
        print(json.dumps({"execute": False, "candidate": args.candidate, "scope": "exposed DEV175 / shared clean157"}))
        return 0
    from mnc_harness.comparison import load_candidate, stage_development_inputs, run_candidate_batches
    from mnc_harness.development_data import DevelopmentDataPolicy, load_development_dataset
    from mnc_harness.integration import DEFAULT_MODEL_PYTHON
    from mnc_harness.process_runner import CpuWorkerExecutor, WorkerExecutionError

    dataset = load_development_dataset(ROOT / "configs/data/solidair-surface-v1.manifest.json",
                                      policy=DevelopmentDataPolicy(allow_provisional_grouping=True))
    candidate = load_candidate(ROOT / f"configs/comparison/{args.candidate}.json")
    run = ROOT / "runtime/model-comparison" / (args.candidate + "-" + str(uuid4()))
    run.mkdir(parents=True, exist_ok=False)
    (run / "status.json").write_text(json.dumps({"state": "preparing_inputs", "candidate": args.candidate}), encoding="utf-8")
    request = stage_development_inputs(dataset, run / "inputs")
    if args.smoke:
        request["samples"] = request["samples"][:1]
    executor = CpuWorkerExecutor(run / "workers", python_executable=DEFAULT_MODEL_PYTHON,
                                 execution_enabled=True, timeout_seconds=7200, memory_limit_mb=8192,
                                 max_output_bytes=8 * 1024 * 1024,
                                 worker_module="mnc_harness.adapters.comparison_worker",
                                 module_search_paths=(ROOT,), max_cpu_threads=4)
    status = {"state": "running", "candidate": args.candidate, "samples": len(request["samples"]),
              "real_execution": True, "smoke_only": args.smoke, "gpu_used": False, "lab_used": False}
    (run / "status.json").write_text(json.dumps(status), encoding="utf-8")
    print(json.dumps({"state": "running", "run": str(run), "candidate": args.candidate}), flush=True)
    try:
        if args.smoke:
            ordered = lambda value: json.loads(json.dumps(value, sort_keys=True))
            result = executor(ordered(request), ordered(candidate))
        else:
            result = run_candidate_batches(dataset, candidate, request, executor, run / "results", batch_size=25)
        (run / "result.json").write_text(json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False) + "\n", encoding="utf-8")
        status.update(state="succeeded", result_path=str(run / "result.json"))
    except Exception as error:
        status.update(state="failed", error_code=error.code if isinstance(error, WorkerExecutionError) else type(error).__name__)
    finally:
        if executor.last_receipt_path is not None:
            receipt = json.loads(executor.last_receipt_path.read_bytes())
            status["receipt_path"] = str(executor.last_receipt_path)
            status["cleanup_verified"] = receipt.get("cleanup_verified") is True and receipt.get("remaining_processes") == 0 and receipt.get("payload_cleanup_verified") is True
        else:
            status["cleanup_verified"] = None
        (run / "status.json").write_text(json.dumps(status, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(status, ensure_ascii=False), flush=True)
    return 0 if status["state"] == "succeeded" and status["cleanup_verified"] is True else 2


if __name__ == "__main__":
    raise SystemExit(main())
