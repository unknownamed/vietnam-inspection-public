from pathlib import Path
import ast

from mnc_harness.surface7b_expansion446_resources_v2 import placement_source

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "qa-output/surface7b-expanded-lastnorm446-v1"


def test_move_both_worker_contract_and_actual_affinity_readback():
    source = (OUT / "lastnorm446-worker-v1.py").read_text(encoding="utf8")
    changed = placement_source(source, "worker")
    assert changed.count("[8,9,10,11]") == 2
    assert "[4,5,6,7]" not in changed
    ast.parse(changed)


def test_move_parent_entry_and_guard_cgroup_without_relaxing_limits():
    parent = (OUT / "run-owned-lastnorm446-v2.py").read_text(encoding="utf8")
    changed = placement_source(parent, "parent")
    assert changed.count("[8,9,10,11]") == 2
    for token in ["RAM_available']>=72*1024**3", "memory_max_bytes=40*1024**3",
                  "gpu_budget_mib=20480", "lease_ttl_seconds=5",
                  "'scope_IO_PSI_full_avg10'", "module.GPU_UUID=c['gpu_uuid']"]:
        assert token in changed
    guard = placement_source((OUT / "lastnorm446-guard-v1.py").read_text(encoding="utf8"), "guard")
    assert '"CPUAffinity": "8 9 10 11"' in guard
    assert '"CPUAffinity": "4 5 6 7"' not in guard
    ast.parse(changed)
    ast.parse(guard)
