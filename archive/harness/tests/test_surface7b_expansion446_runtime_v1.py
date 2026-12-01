import ast
from pathlib import Path
import json

from mnc_harness.surface7b_expansion446_sources_v1 import counts, OUT

ROOT = Path(__file__).resolve().parents[1]


def test_count_specialization_preserves_hash_PRNG_and_resource_limits():
    core = counts("UPDATES=64\nx=2**64\n", "core")
    assert "UPDATES=446" in core and "2**64" in core
    parent = counts("teacher_forwards=64\nlimit=32*1024**3\ncap=128\n", "parent")
    assert "teacher_forwards=446" in parent and "limit=32*1024**3" in parent and "cap=128" in parent


def test_actual_materialized_contract_accepts446_only_and_binds_teacher_reuse():
    module = {}
    path = ROOT / OUT / "view-contract-v1.py"
    exec(compile(path.read_bytes(), str(path), "exec"), module)
    data = json.loads((ROOT / "qa-output/surface7b-expanded-TRAIN446-preparation-v1/label-free-inputs-v1.json").read_bytes())
    normalized = module["normalize_inputs"](data)
    assert len(normalized["samples"]) == 446
    assert module["teacher_plan"]()["teacher_forwards"] == 382
    assert module["teacher_plan"]()["maximum_model_forwards"] == 828
    try:
        module["normalize_inputs"]({**data, "samples": data["samples"][:64]})
    except ValueError:
        pass
    else:
        raise AssertionError("old64 must not be relabelled as expanded446")


def test_actual_worker_cache_count_bounds_and_same_student_RGB_pairing():
    source = (ROOT / OUT / "lastnorm446-worker-v1.py").read_text(encoding="utf8")
    assert "base['teacher_forwards']==382 and base['reused_teacher_count']==64" in source
    assert "same_original_teacher_student_whole512_view" in source
    assert "helper.adapt446" in source and "helper.adapt64" not in source
    assert "len(rows)==446" in source
    ast.parse(source)


def test_final_parent_preserves_existing_guard_and_fixes_exact_known_audit_binding():
    source = (ROOT / OUT / "run-owned-lastnorm446-v2.py").read_text(encoding="utf8")
    for token in ["module.GPU_UUID=c['gpu_uuid']", "current_scoped_CPU_IO_PSI", "source_post_verified",
                  "for number in range(2)", "lease_ttl_seconds=5", "gpu_budget_mib=20480",
                  "host_memory_reserve_bytes=32*1024**3", "private_memory_max_bytes",
                  "'one_attempt_no_blind_retry'", "'-preparation-failed.json'"]:
        assert token in source
    assert "'teacher_forwards':382" in source and "'student_forwards':446" in source
    assert "step in (1,223,446)" in source
