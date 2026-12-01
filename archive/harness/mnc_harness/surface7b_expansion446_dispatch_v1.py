"""Dedicated expansion dispatch through the reviewed existing owned lab runner.

The application registers one finite TRAIN446 job, independently of UI,
publication and the previous64 comparison. No generic shell/plugin scheduler,
agent creation, blind retry or in-place modification of any old run exists here.
"""
from pathlib import Path
from threading import Event
from types import ModuleType
import hashlib
import json
import os
import sys
import time

from .process_runner import _WindowsJob
from .reviewed_phase_handoff_v1 import pin
from .surface7b_expansion446_v1 import OUTPUT, canonical, dispatch_decision
from .surface7b_expansion446_sources_v1 import OUT, BASE


def read(path):
    return json.loads(Path(path).read_bytes())


def write(path, value):
    path = Path(path)
    with path.open("xb") as handle:
        handle.write(canonical(value))
        handle.flush()
        os.fsync(handle.fileno())
    return pin(path)


def bind(root: Path, gpu_uuid: str):
    """Seal an exact source/input/GPU binding. This alone starts no job."""
    from uuid import UUID
    root = Path(root).resolve()
    if not gpu_uuid.startswith("GPU-") or str(UUID(gpu_uuid[4:])) != gpu_uuid[4:]:
        raise ValueError("explicit_observed_canonical_GPU_required")
    folder = root / OUT
    proof = read(folder / "source-qualification-v2.json")
    if proof.get("code_qualified") is not True:
        raise ValueError("qualified_new_446_runner_required")
    for ref in proof["source_pins"]:
        if pin(ref["path"]) != ref:
            raise ValueError("expanded_sources_changed")
    old = read(root / "qa-output/surface7b-unlabeled-lastnorm64-v2/Root-source-freeze-v2.json")
    replaced = set(BASE.values()) | {
        "qa-output/surface7b-unlabeled-lastnorm64-v1/local-input-stat-v1.json",
        "qa-output/surface7b-unlabeled-TRAIN64-preparation-v1/label-free-inputs-v1.json",
        "qa-output/surface7b-unlabeled-TRAIN64-preparation-v1/cohort-v1.json"}
    pins = []
    for ref in old["source_pins"]:
        path = Path(ref["path"])
        absolute = path if path.is_absolute() else root / path
        if str(absolute.relative_to(root)).replace("\\", "/") not in replaced:
            observed = pin(absolute)
            if any(observed[k] != ref[k] for k in ("sha256", "bytes")):
                raise ValueError("preserved_parent_dependency_changed")
            pins.append({**observed, "path": str(absolute.relative_to(root)).replace("\\", "/")})
    pins += [{**r, "path": str(Path(r["path"]).relative_to(root)).replace("\\", "/")}
             for r in proof["source_pins"]]
    entry = read(root / OUTPUT / "execution-entry-v1.json")
    for key in ("inputs", "cohort", "local_stat", "teacher_reuse"):
        p = Path(entry[key]["path"])
        pins.append({**pin(p), "path": str(p.relative_to(root)).replace("\\", "/")})
    cache = read(entry["teacher_reuse"]["path"])
    pins += [pin(row["mean_feature"]["path"]) for row in cache["samples"]]
    freeze = {**old, "review_state": "Root_reviewed_frozen",
        "Surface_lastnorm446_contract_reviewed": True, "Surface_lastnorm64_contract_reviewed": False,
        "execution_gpu_uuid": gpu_uuid, "source_pins": list({r["path"]: r for r in pins}.values()),
        "qualification": pin(folder / "source-qualification-v2.json"),
        "scope": "new446_source_qualified_not_a_resource_admission_or_launch_receipt",
        "historical64_freeze": pin(root / "qa-output/surface7b-unlabeled-lastnorm64-v2/Root-source-freeze-v2.json")}
    return write(folder / "Root-source-freeze-v3.json", freeze)


def load_parent(root, freeze_ref):
    root = Path(root)
    if pin(freeze_ref["path"]) != freeze_ref:
        raise ValueError("expanded_freeze_changed")
    freeze = read(freeze_ref["path"])
    parent = root / OUT / "run-owned-lastnorm446-v2.py"
    expected = next(r for r in freeze["source_pins"] if Path(r["path"]).name == parent.name)
    if any(pin(parent)[k] != expected[k] for k in ("sha256", "bytes")):
        raise ValueError("expanded_parent_not_same_frozen_source")
    module = ModuleType("_reviewed_expanded446_parent")
    module.__file__ = str(parent)
    exec(compile(parent.read_bytes(), str(parent), "exec"), module.__dict__)
    return module


def current_gate(root, freeze_ref):
    """Read-only two-sample admission, no model/transfer/environment rescan."""
    parent = load_parent(root, freeze_ref)
    env = parent.environment(freeze_ref["path"])
    client, samples = None, []
    original_remote_json = env["b"].remote_json
    def observe_resources(client, script, *args, **kwargs):
        result = original_remote_json(client, script, *args, **kwargs)
        if script == parent.RESOURCES:
            samples.append(result)
        return result
    env["b"].remote_json = observe_resources
    try:
        client = env["b"].connect()
        first = parent.protected_snapshot(env["b"], client)
        time.sleep(.5)
        second = parent.protected_snapshot(env["b"], client, first)
        return {"ready": True, "samples": [first, second], "SSH_closed": True,
                "new_ML_started": False, "new_model_or_photo_payload_reads": 0}
    except Exception as error:
        # No secret-bearing raw SSH/transport errors are written here.
        code = str(error) if isinstance(error, ValueError) and str(error).startswith("7B_Surface_lastnorm64_parent_") else "current_resource_or_ownership_observation_failed"
        return {"ready": False, "reason": code, "samples": samples,
                "error_type": type(error).__name__, "new_ML_started": False}
    finally:
        if client is not None:
            client.close()


def run(root: Path, freeze_ref: dict, *, stop: Event | None = None, wait_for_resources=False):
    """One expansion: admission→prepare→actual446→cleanup→next comparison entry.

    Runs existing server-owning parents in exact private Windows Jobs. The old
    feature1207 run is neither resumed nor touched. Protected admission failures
    do not consume a training claim; actual execution is never automatically
    retried. Callers must share this same namespace/claim for this exact recipe.
    """
    if os.name != "nt":
        raise ValueError("Windows_owned_parent_required")
    root, stop = Path(root).resolve(), stop or Event()
    folder, runtime = root / OUT, root / "runtime/surface7b-expanded-lastnorm446-v1"
    runtime.mkdir(parents=True, exist_ok=True)
    entry = read(root / OUTPUT / "execution-entry-v1.json")
    qualification = read(folder / "source-qualification-v2.json")
    if entry["finite_budget"] != {"unique_TRAIN_photos":446,"epochs":1,"optimizer_updates":446,
            "teacher_targets":446,"reused_teacher_targets":64,"new_teacher_forwards":382,
            "new_student_forwards":446,"maximum_new_model_forwards":828}:
        raise ValueError("registered446_budget_changed")
    if (folder / "dispatch-once-claim-v1.json").exists():
        raise FileExistsError("expansion_already_claimed_check_actual_receipt_no_retry")
    samples = []
    while True:
        if stop.is_set() or (folder / "STOP").exists() or (runtime / "STOP").exists():
            return {"state": "stopped_before_dispatch", "actual_ML_started": False}
        gate = current_gate(root, freeze_ref)
        samples.append(gate)
        decision = dispatch_decision(entry, prepared=len(read(entry["inputs"]["path"])["samples"])==446,
            code_qualified=qualification.get("code_qualified") is True,
            current_project_owner_free=not (folder / "dispatch-once-claim-v1.json").exists(),
            current_resource_protected=gate["ready"])
        if decision["ready"]:
            break
        if not wait_for_resources:
            return {"state": "blocked_current_gate", "gate": gate, "decision": decision, "actual_ML_started": False}
        # One dedicated pending job, not a scheduler; no full environment check.
        # Keep only bounded recent observations; parent persists actual attempts.
        samples = samples[-8:]
        if stop.wait(15):
            return {"state": "stopped_waiting_current_resources", "actual_ML_started": False}
    write(folder / "dispatch-once-claim-v1.json", {"pid": os.getpid(), "freeze": freeze_ref,
        "entry": pin(root / OUTPUT / "execution-entry-v1.json"), "resources": samples,
        "previous64_evaluation_required": False, "UI_required": False, "publication_required": False})
    parent = root / OUT / "run-owned-lastnorm446-v2.py"
    phases = []
    for mode in ("prepare", "execute"):
        job = _WindowsJob()
        started = time.monotonic()
        report = {"stage": mode, "state": "failed_owned_expansion_parent", "freeze": freeze_ref}
        try:
            env = {k: os.environ[k] for k in ("SystemRoot", "WINDIR", "TEMP", "TMP", "PATH") if k in os.environ}
            env.update(PYTHONDONTWRITEBYTECODE="1", CUDA_VISIBLE_DEVICES="", OMP_NUM_THREADS="1")
            job.start([sys.executable, "-B", str(parent), "--freeze", freeze_ref["path"], "--" + mode], env, root, 2048)
            report["private_job"] = dict(job.evidence)
            job.resume()
            while job.poll() is None:
                if stop.is_set() and not (folder / "STOP").exists():
                    write(folder / "STOP", {"reason": "only_our_expansion_stop_requested"})
                time.sleep(.1)
            report["exit_code"] = job.poll()
            report["state"] = "owned_parent_closed"
        finally:
            report["cleanup"] = job.cleanup()
            report["elapsed_seconds"] = time.monotonic() - started
            phases.append(write(folder / (mode + "-owned-parent-v1.json"), report))
        prepared = read(runtime / "prepared.json") if (runtime / "prepared.json").exists() else None
        if mode == "prepare":
            if report.get("exit_code") != 0 or not prepared or prepared["state"] != "prepared_no_compute":
                return {"state": "preparation_failed_preserved_no_automatic_retry", "phases": phases,
                        "actual_ML_started": False}
        else:
            actual_path = folder / (prepared["job_id"] + ".json")
            actual = read(actual_path)
            if (report.get("exit_code") != 0 or actual.get("state") != "complete_trained_final446_unscored"
                    or actual.get("cleanup_verified") is not True or actual.get("source_post_verified") is not True
                    or actual.get("ssh_connection_closed") is not True or len(actual.get("audits", [])) != 2):
                return {"state": "actual_attempt_incomplete_preserved_use_partial_inventory_not_full_retry",
                        "phases": phases, "actual_receipt": pin(actual_path), "actual_ML_started": True}
            delta = actual["closed_partial_or_final_checkpoint"]
            followup = {"id": "D_Surface446_same_downstream_comparison", "state": "new_delta_closed_next_preparation_ready",
                "depends_on": [], "source": pin(actual_path), "delta": delta,
                "same_geometry": "TRAIN55_crops_REF32native9_CAL64native9_DEV32native9_original20bbox",
                "fresh_head_updates": 200, "new_adapted_features": 1207,
                "reuse_original_or_64adapted_features_as446adapted": False,
                "next": "materialize_and_qualify_existing1207_runner_with_this_exact_closed446_delta",
                "UI_or_publication_required": False, "automatic_product_replacement": False}
            next_ref = write(folder / "next-downstream-entry-v1.json", followup)
            result = {"state": "actual446_adaptation_closed_next_preparation_registered",
                      "actual_receipt": pin(actual_path), "next": next_ref, "phases": phases,
                      "full_autonomous_development_cycle_claimed": False}
            write(folder / "dispatch-completion-v1.json", result)
            return result
