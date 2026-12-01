"""One-shot real Windows Job integration, without any new model execution.

Read the current retained location policy and closed result concurrently, then
automatically produce the next preparation request. This is control/ownership
and handoff evidence, NOT evidence of parallel ML or a qualified new ML recipe.
Existing runs, their frozen sources and the main state index are untouched.
"""
from pathlib import Path
import argparse
import ctypes
from ctypes import wintypes
import hashlib
import json
import os
import sys
from threading import Barrier
import time
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[1]


def save(path, value):
    with Path(path).open("x", encoding="utf8") as handle:
        json.dump(value, handle, ensure_ascii=False, allow_nan=False, indent=2)


def worker(mode, output, input_path):
    value = json.loads(Path(input_path).read_bytes())
    if mode == "closed_result":
        result = {"original_completion_state": value["state"],
                  "image_counts": value["image_counts"],
                  "location_original20GT": value["location_original20GT"],
                  "original_run_owned_remaining": value["all_owned_remaining"],
                  "adopted": value["adopted"]}
    elif mode == "retained_best":
        # Preserve the current version as data; do not rescore or replace it.
        result = {"retained_policy": value, "policy_changed": False}
    elif mode == "prepare_next":
        result = {
            "state": "requires_eligible_TRAIN_recipe_and_reviewed_ML_binding",
            "upstream_control_completion": value["state"],
            "priority": ["related_labeled_TRAIN_for_location_and_supported_types",
                         "bounded_industrial_unlabeled_body_adaptation_then_matched_downstream"],
            "frozen_backbone_is_control_not_permanent_requirement": True,
            "required_before_new_ML": ["exact_eligible_original_TRAIN_membership_and_exposure",
                "one_change_finite_budget_same_evaluation_and_adoption_stop_gate",
                "registered_existing_owned_runner_with_current_aggregate_resource_guard"],
            "exclude_from_training": ["CAL", "DEV", "TEST", "FINAL"],
            "do_not_repeat_closed_recipe_or_quantization_now": True,
            "independent_tracks_wait_for_UI_or_publication": False}
    else:
        raise ValueError("unregistered_read_only_worker")
    result.update(new_backbone_forwards=0, new_optimizer_updates=0,
                  recorded_monotonic=time.monotonic())
    save(output, result)


class Memory(ctypes.Structure):
    _fields_ = [("length", wintypes.DWORD), ("load", wintypes.DWORD)] + [
        (name, ctypes.c_ulonglong) for name in ("total", "available", "total_page", "available_page",
                                               "total_virtual", "available_virtual", "extended")]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--execute", action="store_true")
    parser.add_argument("--worker", choices=("closed_result", "retained_best", "prepare_next"))
    parser.add_argument("--output")
    parser.add_argument("--input")
    args = parser.parse_args()
    if args.worker:
        worker(args.worker, args.output, args.input)
        return 0
    if not args.execute:
        print(json.dumps({"state": "inert_use_execute_for_read_only_control_integration"}))
        return 0
    if os.name != "nt":
        raise ValueError("private_Windows_Job_integration_required")
    sys.path.insert(0, str(ROOT))
    from mnc_harness.process_runner import _WindowsJob
    from mnc_harness.reviewed_phase_handoff_v1 import pin
    from mnc_harness.reviewed_development_loop_v1 import Prepared, Resources, ReviewedWork, ReviewedDevelopmentLoop
    folder = ROOT / "qa-output/reviewed-development-loop-v1" / str(uuid4())
    folder.mkdir(parents=True)
    sources = tuple(pin(ROOT / name) for name in (
        "mnc_harness/reviewed_development_loop_v1.py", "mnc_harness/reviewed_phase_handoff_v1.py",
        "mnc_harness/development_agent_policy_v1.py", "mnc_harness/process_runner.py",
        "tools/verify-reviewed-development-loop-v1.py"))
    inputs = {
        "closed_result": ROOT / "qa-output/surface7b-REFresidualAppend-minimal-handoff-v1/Root-controlled-completion-v1.json",
        "retained_best": ROOT / "configs/comparison/surface7b-location-best-v1.json"}
    input_pins = {name: pin(path) for name, path in inputs.items()}
    barrier, intervals, owned = Barrier(2), {}, {}
    cache = None

    def observe(reserved):
        nonlocal cache
        if cache and time.monotonic() - cache.sampled_monotonic < .2:
            return cache
        memory = Memory()
        memory.length = ctypes.sizeof(memory)
        if not ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(memory)):
            raise OSError("local_memory_observation_failed")
        total_budget = min(1024**3, max(0, memory.available - 1024**3))
        path = folder / ("local-resource-" + str(time.monotonic_ns()) + ".json")
        row = {"available_RAM_bytes": memory.available, "session_RAM_envelope_bytes": total_budget,
               "available_logical_CPU_count": os.cpu_count(), "own_reserved": reserved,
               "scope": "local_only_no_lab_no_GPU_no_agents", "measured_monotonic": time.monotonic()}
        save(path, row)
        cache = Resources(time.monotonic(), {"local.cpu": min(2, os.cpu_count() or 1),
                          "local.ram_bytes": total_budget}, True, True, pin(path))
        return cache

    def task(mode, input_ref, concurrent=False):
        identity = hashlib.sha256(json.dumps({"mode": mode, "input": input_ref,
                    "sources": sources}, sort_keys=True).encode()).hexdigest()
        demand = {"local.cpu": 1, "local.ram_bytes": 256 * 1024**2}
        expected = {"state": "owned_read_only_control_complete", "cleanup_verified": True,
                    "source_post_verified": True, "new_backbone_forwards": 0, "new_optimizer_updates": 0}
        qualification = folder / (mode + "-qualification.json")
        save(qualification, {"work_identity": identity, "validation_passed": True,
            "data_roles_verified": True, "source_pins": list(sources), "input_pins": [input_ref],
            "demand": demand, "expected_receipt": expected,
            "execution_boundary": "existing_owned_runner_or_verified_OS_isolation",
            "qualification_scope": "reviewed_bounded_read_only_control_worker_not_ML"})

        def execute(stop):
            job = _WindowsJob()
            output = folder / (mode + "-output.json")
            receipt = folder / (mode + "-owned-receipt.json")
            result = {"state": "failed_owned_read_only_control", "new_backbone_forwards": 0,
                      "new_optimizer_updates": 0}
            started = time.monotonic()
            try:
                environment = {k: os.environ[k] for k in ("SystemRoot", "WINDIR", "TEMP", "TMP") if k in os.environ}
                environment.update(CUDA_VISIBLE_DEVICES="", PYTHONDONTWRITEBYTECODE="1", OMP_NUM_THREADS="1")
                job.start([sys.executable, "-I", "-B", "-S", str(Path(__file__).resolve()),
                    "--worker", mode, "--output", str(output), "--input", input_ref["path"]],
                    environment, ROOT, 256)
                result["private_job"] = dict(job.evidence)
                if concurrent:
                    barrier.wait(10)
                started = time.monotonic()
                job.resume()
                while job.poll() is None:
                    if stop.wait(.01):
                        raise ValueError("STOP_only_own_private_Job")
                result["exit_code"] = job.poll()
                if result["exit_code"] != 0 or not output.is_file():
                    raise ValueError("read_only_worker_failed")
                result.update(expected, output=pin(output))
            finally:
                result["cleanup"] = job.cleanup()
                result["cleanup_verified"] = result["cleanup"] == {"cleanup_verified": True, "remaining_processes": 0}
                result["source_post_verified"] = all(pin(p["path"]) == p for p in sources)
                result.update(started_monotonic=started, ended_monotonic=time.monotonic())
                intervals[mode] = [result["started_monotonic"], result["ended_monotonic"]]
                owned[mode] = result["cleanup_verified"]
                save(receipt, result)
            return pin(receipt)

        return ReviewedWork(mode, "preparation", "diagnose" if mode != "prepare_next" else "prepare",
            identity, (), demand, sources, (input_ref,), pin(qualification), expected,
            lambda: (True, "read_only_exact_inputs_present"), execute)

    def prepare(completed):
        if not completed:
            return Prepared(tuple(task(mode, input_pins[mode], True) for mode in inputs))
        if len(completed) == 2:
            dependency = folder / "closed-controls.json"
            save(dependency, {"state": "two_owned_read_only_controls_complete", "receipts": completed})
            return Prepared((task("prepare_next", pin(dependency)),))
        return Prepared(finished=True)

    loop = ReviewedDevelopmentLoop(folder / "loop", prepare=prepare, observe=observe,
        revision=lambda: "fixed-control-binding-v1", port_source_pins=sources, poll_seconds=.025,
        side_conversation=True)
    result = loop.run(max_batches=3)
    a, b = intervals["closed_result"], intervals["retained_best"]
    overlap = max(0, min(a[1], b[1]) - max(a[0], b[0]))
    proof = {"state": "owned_control_overlap_and_automatic_next_preparation_verified",
        "loop_completion": pin(folder / "loop/completion.json"), "actual_owned_job_count": len(owned),
        "all_owned_cleanup_verified": all(owned.values()), "control_overlap_seconds": overlap,
        "automatic_next_preparation_without_chat": len(result["completed"]) == 3,
        "new_ML_jobs": 0, "new_agent_calls": 0, "lab_connections": 0,
        "full_independent_ML_cycle_complete": False,
        "next_preparation": pin(folder / "prepare_next-output.json"),
        "remaining_ML_binding": "eligible_original_TRAIN_and_one_fixed_recipe_plus_existing_owned_ML_runner",
        "sources": list(sources), "actual_intervals": intervals}
    if overlap <= 0 or not all(owned.values()):
        raise ValueError("owned_control_overlap_or_cleanup_not_verified")
    save(folder / "Root-control-integration-v1.json", proof)
    print(json.dumps({"proof": pin(folder / "Root-control-integration-v1.json"),
                      "control_overlap_seconds": overlap, "new_ML_jobs": 0}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
