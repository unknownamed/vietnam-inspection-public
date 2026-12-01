"""Derive independent recovery inventories from publisher-pinned LOCAL wheels."""

import hashlib
import importlib.util
import json
from pathlib import Path

PROJECT = Path(__file__).resolve().parent.parent
INSTALLER_SHA = "dfeb0eb638df85326dd4e6b2cb37ea93ac81f5b63c59418d8554076068931316"
LOCK_SHA = "58a21022c69d465c9569e8ffeb4cf0ba2920316b755291a08909d793cf4dda36"
INPUT_SHA = "e0d0072768ccc8890ce08fa945d0dae7be30eaf6c829165ab5c031aba98153c3"
PYTHON_SHA = "a2f33a6e006989270f4340528eb61f8f97366e00a5d1b602ac8672ea44fc56ae"
ATTEMPTS = ("00000000-0000-4000-8000-216fd883ec40", "00000000-0000-4000-8000-0b04bc99090f")


def sha(path):
    digest = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(1024 ** 2), b""):
            digest.update(block)
    return digest.hexdigest()


def main():
    source = PROJECT / "tools/lab-runtime-prepare.py"
    lock_path = PROJECT / "requirements/model-runtime-lab.lock.json"
    input_path = PROJECT / "requirements/model-runtime-lab.in"
    output = PROJECT / "qa-output/lab-runtime-recovery-plan-v1.json"
    if output.exists():
        raise ValueError("preserve_existing_recovery_plan")
    if sha(source) != INSTALLER_SHA or sha(lock_path) != LOCK_SHA or sha(input_path) != INPUT_SHA:
        raise ValueError("reviewed_parent_recovery_source_changed")
    loader = importlib.util.spec_from_file_location("reviewed_runtime_preparation", source)
    module = importlib.util.module_from_spec(loader)
    loader.loader.exec_module(module)  # stdlib-only, inert import; no main call.
    lock = module.read_json(lock_path)
    required = module.validate_lock(lock)
    plans, files, collisions = [], {}, []
    for row in required:
        plan = module.wheel_plan(PROJECT / "runtime/lab-gpu-wheels" / row["filename"], row)
        for entry in plan["entries"]:
            spec = {"bytes": entry["bytes"], "sha256": entry["record_sha256"], "mode": entry["mode"]}
            previous = files.get(entry["path"])
            if previous is not None:
                if previous != spec or not entry["path"].startswith("nvidia/") or spec["bytes"] != 0:
                    raise ValueError("unreviewed_wheel_path_collision")
                collisions.append(entry["path"])
            files[entry["path"]] = spec
        plans.append({"name": row["name"], "version": row["version"], "filename": row["filename"],
                      "wheel_sha256": row["sha256"], "plan_sha256": hashlib.sha256(module.canonical(plan)).hexdigest(),
                      "plan": plan})
    if len(files) != 21218 or sum(row["bytes"] for row in files.values()) != 7294966618:
        raise ValueError("independent_recovery_tree_denominator_changed")
    history = []
    for job in ATTEMPTS:
        path = PROJECT / "qa-output/lab-guard" / (job + ".json")
        prior = module.read_json(path)
        command = prior["spec"]["command"]
        receipt = prior["post_exit_audit"]["receipt"]
        if (prior["job_id"] != job or prior["cleanup_verified"] is not True
                or prior["exit_code"] == 0 or receipt["state"] != "resource_pressure_stop_ours_first"
                or command["entrypoint_sha256"] != INSTALLER_SHA or command["python_sha256"] != PYTHON_SHA
                or prior["post_exit_audit"]["owned_cwd_processes"] != []):
            raise ValueError("incomplete_prior_recovery_cleanup")
        history.append({"job_id": job, "report_sha256": sha(path)})
    result = {"schema_version": 1, "purpose": "independent_parent_completed56_wheel_inventory_recovery_v1",
              "target": "/tmp/mnc-harness-1015/environments/cuda-cp310-v1", "owner_uid": 1015,
              "installer_source_sha256": INSTALLER_SHA, "lock_sha256": LOCK_SHA,
              "input_sha256": INPUT_SHA, "python_sha256": PYTHON_SHA,
              "target_readback_sha256": lock["target_readback_sha256"], "prior_attempts": history,
              "plans": plans, "files": files, "file_count": len(files),
              "site_bytes": sum(row["bytes"] for row in files.values()),
              "tree_sha256": hashlib.sha256(module.canonical(files)).hexdigest(),
              "identical_empty_namespace_collisions": collisions,
              "model_loaded": False, "package_code_imported": False, "gpu_used": False}
    output.write_bytes(module.canonical(result))
    print(json.dumps({"state": "independent_local_recovery_plan_prepared", "packages": len(plans),
                      "files": len(files), "site_bytes": result["site_bytes"], "tree_sha256": result["tree_sha256"],
                      "plan_sha256": sha(output), "model_loaded": False, "gpu_used": False}))


if __name__ == "__main__":
    main()
