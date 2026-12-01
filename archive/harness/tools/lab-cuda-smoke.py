"""Reviewed tiny CUDA arithmetic probe; no model, data, network or subprocess."""

import json
import os
from pathlib import Path


def main():
    # The trusted guardian must initialize the pinned runtime and allocator first.
    allocator = json.loads(Path("allocator-receipt.json").read_text())
    if allocator.get("gpu_uuid") != os.environ.get("CUDA_VISIBLE_DEVICES"):
        raise ValueError("cuda_probe_allocator_binding_invalid")
    import torch
    if torch.__version__ != "2.9.1+cu128" or torch.version.cuda != "12.8" or not torch.cuda.is_available():
        raise ValueError("cuda_probe_runtime_not_matching")
    left = torch.ones((512, 512), device="cuda", dtype=torch.float32)
    right = torch.ones((512, 512), device="cuda", dtype=torch.float32)
    actual = left @ right
    torch.cuda.synchronize()
    if not bool((actual == 512).all().item()):
        raise ValueError("cuda_probe_arithmetic_failed")
    result = {"schema_version": 1, "state": "cuda_arithmetic_verified", "model_loaded": False,
              "training_performed": False, "cuda_math_passed": True,
              "torch": torch.__version__, "cuda_build": torch.version.cuda,
              "device_name": torch.cuda.get_device_name(0), "gpu_uuid": allocator["gpu_uuid"],
              "uid": os.getuid(), "pid": os.getpid(), "pgid": os.getpgrp(),
              "input_shape": [512, 512], "dtype": "float32",
              "peak_allocated_bytes": torch.cuda.max_memory_allocated(0),
              "peak_reserved_bytes": torch.cuda.max_memory_reserved(0),
              "allocator_fraction": allocator["fraction"]}
    del actual, left, right
    torch.cuda.empty_cache()
    temporary = Path("cuda-smoke-result.tmp")
    temporary.write_text(json.dumps(result, sort_keys=True), encoding="utf-8")
    temporary.replace("cuda-smoke-result.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
