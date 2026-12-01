# Windows normal continuation V8

V7's first normal attempt failed at the unchanged 5-second GPU observation guard: the first admitted baseline preceded a 5.806-second immutable-history replay while the owned child was suspended. The retained actual gap was 6.031 seconds, with sampled free memory above the unchanged admission floor. This is not evidence of OOM or of no CUDA use.

V8 keeps the complete source/history replay and writes the owner/header/manifest while the child is suspended. It starts the original read-only native sampler, then records two fresh actual GPU admission snapshots and the telemetry chain before the only resume call. The proof binds setup completion, both sample times and resume ordering. Active native/GPU gaps over 5 seconds, unknown observations, and the 4096 MiB live floor still stop our Job. No telemetry reset after resume is allowed.

Only the exact original V7 attempt d2584e31, GPU stage f2cee8b2, seven-row snapshot 0fbaa3ad and Root RCA 645dc6cc qualify for this source-ordering recovery. Frozen V7 native cleanup/publication and provenance are independently replayed. The failed row and its 12.281-second cost remain. The new recovery link is appended only upon a new reservation; another failure blocks. Current backend selection, inactive owner and qualified700 tip remain separate mandatory execution checks under both original locks. No ledger reset, model/optimizer/RNG change or rollback occurs.

A5, IO25, 12 GiB Job, 6 GiB allocator, CPU4, host/disk limits, admission9512 MiB/live4096 MiB, normal1620/1800 seconds, peak-reset delegation and fixed DEV remain unchanged. The registration supports qualified normal chunks and restart/CAS reconciliation through2520/39920. Same report/row after-CAS-response-loss cannot duplicate training or cost. Unknown cleanup keeps ownership held.

Source-only validation uses fake native Jobs, explicit fake clocks/results and metadata-only actual retained proofs. This does not qualify a V8 GPU run, whole training safety, display stability, DEV performance or factory release. Root alone chooses one backend and may execute:

`.venv/Scripts/python.exe -B tools/run-dfine-windows-training-activated-v8.py --execute --continue-until-complete`

The default CLI performs no execution. Existing V7 and original histories are immutable.
