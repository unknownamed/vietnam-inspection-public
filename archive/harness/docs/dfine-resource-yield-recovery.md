# Same-run resource pressure recovery

The fixed D-FINE recipe retains a stopped attempt and its measured cost. A positive, observed resource-pressure stop with actual process, unit, cgroup and complete external NVML cleanup can wait for a new resource observation. Unknown errors, missing cleanup, identity changes, source changes, numerical failures and malformed checkpoint transactions stay on coordinator hold.

The wait schedule is 60, 120, 240, 480 and then 900 seconds. A fresh observation must keep the same run, binding, runtime, source profile and per-chunk policy. An unavailable resource observation extends the wait. It does not start a model or modify another job. The original run has no registered whole-run wall-time budget; the workflow preserves measured costs and does not claim that such a budget existed.

An interrupted extended audit does not establish that the checkpoint or failure artifacts are absent. The recipe selects independently retained, typed basic cleanup evidence for the known pressure cause. It marks failure-artifact verification pending until a protected CPU job reads the files itself.

The CPU verifier uses the actual-validated production guardian `lab_owned_worker_reap_guard.py` and its live owned-Popen proof. Its policy remains four CPU cores, 8 GiB memory, no swap, nice19, OOM score1000, 32 GiB host reserve, memory PSI at most0.5, a 15-second lease and a 900-second scope. It imports no Torch, constructs no model or optimizer, and never deserializes a checkpoint.

Before any resume qualification, the CPU helper:

- Reconstructs the plan from the exact retained pressure report and the trusted fixed source registration. TRAIN source bytes are hashed as evidence and are never executed by this helper.
- Checks that the old unit is inactive and all recorded identities have retired, before and after verification.
- Hashes the exact private runtime inventory before and after, and checks the registered input and source inventory with bounded64 MiB/s reads and `SEQUENTIAL`/`DONTNEED` cache advice.
- Reads fixed `training` and `fit-probe` failure receipts and numeric diagnostics directly. A failure receipt, recorded gradient failure, invalid precision, unreadable artifact or malformed data holds the run even when pressure was also observed.
- Resolves only the stopped job's published `training/latest.checkpoint.json`. If that pointer is absent, it may use only the exact declared initial durable pointer. An invalid current pointer cannot fall back to an older one. Orphan payloads are never selected.
- Checks all existing latest/epoch10/epoch20/epoch40 pointers, commits, sidecars and their immediate previous commits. The metadata closure is bounded to20 records. Other selected generation payloads receive identity/size checks; only the resume payload receives full hashes before and after.
- Preserves binding, settings, FP32 policy, committed cursor and transaction protocol. Equal progress is allowed only with an initial durable state at the same binding/settings/cursor/protocol; a new generation at that counter is not called byte-identical to the initial payload.

A pressure stop during CPU verification is a separate outcome. It needs an independently observed CPU pressure cause and fresh complete external cleanup. It never asserts that the unfinished runtime or payload verification completed. Internal CPU-only snapshots retain `gpu_telemetry_complete=False`; the external cleanup snapshot still requires complete actual NVML data.

The persistent workflow reserves the CPU UUID before any connection. The owning TRAIN controller records that UUID and workflow reference before calling `run_protected`. Interrupting the local parent closes its lease; cleanup must still be established from actual retained evidence. A restarted in-flight or unknown CPU job is never blindly replayed. The workflow returns only a successor intent; the TRAIN ledger and guardian exclusively claim and admit the next GPU job.

The source registration is trusted application configuration, never HTTP or model output. It permits only the fixed TRAINv5 basenames, transaction workerV5, assets.v6, FP32 policy and generation protocol. Binding the data record after source freezes avoids a cyclic source-hash dependency. The registration SHA is part of the workflow fingerprint and the protected receipt.

The frozen CPU contract/helper/parent/core pins and local verification are recorded in `qa-output/dfine-generation-recovery-source-freeze.json`. The final post-registration check passed110 tests with zero skips, including a real local WSL stdlib execution of small checkpoint publications and both real parent upload/spec boundaries with fake SSH/SFTP stopped before dispatch. These checks did not run lab work or ML. They establish the source recipe boundaries; they are not a measured model result or factory qualification.
