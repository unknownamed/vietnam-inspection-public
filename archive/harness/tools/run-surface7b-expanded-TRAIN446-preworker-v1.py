"""One protected re-entry after proven zero-worker failure; no retransmission."""
from pathlib import Path
from types import ModuleType
import json
import os
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from mnc_harness.process_runner import _WindowsJob
from mnc_harness.reviewed_phase_handoff_v1 import pin
from mnc_harness.surface7b_expansion446_v1 import canonical
from mnc_harness.surface7b_expansion446_sources_v1 import OUT


def save(path, value):
    with path.open("xb") as handle:
        handle.write(canonical(value))
    return pin(path)


def main():
    folder = ROOT / OUT
    claim = folder / "preworker-reentry-once-claim-v1.json"
    freeze_path = folder / "Root-source-freeze-v5.json"
    freeze = json.loads(freeze_path.read_bytes())
    path = folder / freeze["qualified_owned_parent"]
    ref = next(r for r in freeze["source_pins"] if Path(r["path"]).name == path.name)
    if pin(path)["sha256"] != ref["sha256"]:
        raise ValueError("new_exact_parent_changed")
    parent = ModuleType("_qualified446_preworker_parent")
    parent.__file__ = str(path)
    exec(compile(path.read_bytes(), str(path), "exec"), parent.__dict__)
    environment = parent.environment(str(freeze_path))
    if claim.exists():
        raise FileExistsError("one_preworker_reentry_already_claimed_do_not_retry")
    save(claim, {"pid": os.getpid(), "freeze": pin(freeze_path),
        "state": "waiting_current_stable_resources_no_ML", "staged446_inputs_reused": True,
        "original_failure_preserved": freeze["preworker_original_failure"],
        "zero_original_optimizer_updates": freeze["preworker_qualification"]["original_optimizer_updates"]})
    b = environment["b"]
    import logging
    logging.disable(logging.CRITICAL)
    observations, ready_since = [], None
    while True:
        if (folder / "STOP").exists() or (ROOT / "runtime/surface7b-expanded-lastnorm446-v1/STOP").exists():
            result = {"state": "STOP_before_preworker_reentry", "actual_ML_started": False}
            save(folder / "preworker-reentry-completion-v1.json", result)
            print(json.dumps(result)); return 0
        client = None
        try:
            client = b.connect()
            a = parent.protected_snapshot(b, client)
            time.sleep(.5)
            z = parent.protected_snapshot(b, client, a)
            low_io = max(a["CPU_IO_pressure"]["io"]["full"]["avg10"],
                         z["CPU_IO_pressure"]["io"]["full"]["avg10"]) <= .1
            observations.append({"ready": low_io, "samples": [a,z]})
            ready_since = (ready_since or time.monotonic()) if low_io else None
        except ValueError as error:
            observations.append({"ready": False,"reason": str(error)[:160]})
            ready_since = None
        finally:
            if client is not None:client.close()
        observations = observations[-8:]
        progress = folder / "preworker-current-resource-wait-v1.json"
        pending = progress.with_suffix(".tmp")
        pending.write_bytes(canonical({"state":"stable_resource_wait_not_ML",
            "samples":observations,"stable_low_IO_seconds":time.monotonic()-ready_since if ready_since else 0}))
        os.replace(pending, progress)
        if ready_since is not None and time.monotonic() - ready_since >= 8:
            break
        time.sleep(4)
    started = time.monotonic()
    job = _WindowsJob()
    report = {"state":"owned_new_preworker_reentry", "freeze":pin(freeze_path),
        "resource_observations":observations, "staged_input_retransmission_bytes":0}
    try:
        env={k:os.environ[k] for k in ("SystemRoot","WINDIR","TEMP","TMP","PATH") if k in os.environ}
        env.update(PYTHONDONTWRITEBYTECODE="1",CUDA_VISIBLE_DEVICES="",OMP_NUM_THREADS="1")
        job.start([sys.executable,"-B",str(path),"--freeze",str(freeze_path),"--execute"],env,ROOT,2048)
        report["private_job"]=dict(job.evidence)
        save(folder / "preworker-reentry-owned-start-v1.json", report)
        job.resume()
        while job.poll() is None:time.sleep(.1)
        report["exit_code"]=job.poll()
    finally:
        report["cleanup"]=job.cleanup()
        report["elapsed_seconds"]=time.monotonic()-started
        prepared=json.loads((ROOT/"runtime/surface7b-expanded-lastnorm446-v1/prepared.json").read_bytes())
        actual=folder/(prepared["job_id"]+"-preworker-reentry-v1.json")
        report["actual_receipt"]=pin(actual) if actual.exists() else None
        report["actual_worker_completion_claimed"]=False
        save(folder / "preworker-reentry-completion-v1.json",report)
    print(json.dumps(report));return 0


if __name__=="__main__":
    raise SystemExit(main())
