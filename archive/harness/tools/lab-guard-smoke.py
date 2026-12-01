"""Reviewed stdlib CPU fixture for the lab guardian. No model, CUDA or network."""

import argparse
import json
import os
from pathlib import Path
import time


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--seconds", type=float, default=1)
    args = parser.parse_args()
    if not 0 <= args.seconds <= 15:
        return 2
    assert os.environ.get("CUDA_VISIBLE_DEVICES") == "-1"
    assert len(os.sched_getaffinity(0)) <= 4
    assert os.getpriority(os.PRIO_PROCESS, 0) == 19
    assert Path("/proc/self/oom_score_adj").read_text().strip() == "1000"
    group = next(line.split(":", 2)[2] for line in Path("/proc/self/cgroup").read_text().splitlines()
                 if line.startswith("0::"))
    cgroup = Path("/sys/fs/cgroup") / group.lstrip("/")
    assert int((cgroup / "memory.max").read_text()) <= 8 * 1024 ** 3
    assert int((cgroup / "memory.swap.max").read_text()) == 0
    assert int((cgroup / "memory.oom.group").read_text()) == 1
    proof = {"fixture": "stdlib_cpu_guard_smoke", "models_loaded": False, "gpu_used": False,
             "pid": os.getpid(), "uid": os.getuid(), "pgid": os.getpgrp(), "cwd": str(Path.cwd()),
             "cpu_affinity": sorted(os.sched_getaffinity(0)), "nice": os.getpriority(os.PRIO_PROCESS, 0),
             "cpu_max": (cgroup / "cpu.max").read_text().strip() if (cgroup / "cpu.max").is_file() else None,
             "memory_max": int((cgroup / "memory.max").read_text()), "memory_swap_max": 0,
             "oom_score_adjust": 1000}
    Path("smoke-result.json").write_text(json.dumps(proof, sort_keys=True), encoding="utf-8")
    time.sleep(args.seconds)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
