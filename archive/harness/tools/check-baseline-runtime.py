"""Explicit authorized CPU inference smoke; never publishes cohort metrics."""

import argparse
import hashlib
import json
from pathlib import Path
import sys
from time import perf_counter
from uuid import uuid4

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--execute", action="store_true")
    args = parser.parse_args()
    if not args.execute:
        print(json.dumps({"execution": False, "purpose": "one exposed DEV image; no cohort metrics"}))
        return 0
    from mnc_harness.adapters.rtdetr import RtdetrAdapter
    from mnc_harness.development_data import DevelopmentDataPolicy, load_development_dataset
    from mnc_harness.integration import DEFAULT_MODEL_MANIFEST, DEFAULT_MODEL_PYTHON
    from mnc_harness.process_runner import CpuWorkerExecutor, WorkerExecutionError

    dataset = load_development_dataset(ROOT / "configs/data/solidair-surface-v1.manifest.json",
                                      policy=DevelopmentDataPolicy(allow_provisional_grouping=True))
    descriptor = sorted(dataset.model_inputs("DEV"), key=lambda value: value.sample_id)[0]
    run = ROOT / "runtime" / "authorized-smoke" / str(uuid4())
    run.mkdir(parents=True, exist_ok=False)
    image = run / "input.image"
    image.write_bytes(dataset.read_model_image(descriptor.sample_id))
    executor = CpuWorkerExecutor(run / "workers", python_executable=DEFAULT_MODEL_PYTHON,
                                 execution_enabled=True, timeout_seconds=300, memory_limit_mb=8192)
    adapter = RtdetrAdapter(DEFAULT_MODEL_MANIFEST, executor=executor)
    report = {"schema_version": 1, "check": "authorized_cpu_baseline_inference",
              "sample_id": descriptor.sample_id, "image_sha256": descriptor.image_sha256,
              "model_id": adapter.model_id, "model_version": adapter.model_version,
              "device": "cpu", "cohort_metrics": None, "qualified_for_final": False,
              "gpu_used": False, "lab_used": False, "output_path": str(run / "result.json")}
    started = perf_counter()
    try:
        report["prediction"] = adapter.predict(image, expected_size=(descriptor.width, descriptor.height))
        report["state"] = "succeeded"
    except WorkerExecutionError as error:
        report.update(state="failed", error_code=error.code)
    except Exception as error:
        report.update(state="failed", error_code=type(error).__name__)
    finally:
        report["elapsed_seconds"] = perf_counter() - started
        if executor.last_receipt_path is not None:
            receipt = json.loads(executor.last_receipt_path.read_bytes())
            report["receipt_path"] = str(executor.last_receipt_path)
            report["receipt_sha256"] = hashlib.sha256(executor.last_receipt_path.read_bytes()).hexdigest()
            report["cleanup_verified"] = (receipt.get("cleanup_verified") is True
                                           and receipt.get("remaining_processes") == 0
                                           and receipt.get("payload_cleanup_verified") is True)
        else:
            report["cleanup_verified"] = None
        image.unlink()
        (run / "result.json").write_text(json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False) + "\n",
                                          encoding="utf-8")
    print(json.dumps({key: report.get(key) for key in ("state", "elapsed_seconds", "cleanup_verified", "error_code", "output_path")},
                     ensure_ascii=False))
    return 0 if report["state"] == "succeeded" and report["cleanup_verified"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
