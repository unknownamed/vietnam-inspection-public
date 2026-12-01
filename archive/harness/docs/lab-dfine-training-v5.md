# Transaction worker training controller

V5 continues the existing run `00000000-0000-4000-8000-9b15371571e9`.
It preserves chunk 0's failed report, elapsed cost and original cleanup state.
The new worker's fresh actual FP32 fit and separate protected CPU migration are
independently revalidated before credentials or any remote execution.

The old sidecar is retained as historical evidence. It is not reused as a
50-update resume proof. The inspected legacy payload and migrated immutable
generation are at 63 committed updates, 998 exposures and cursor `(1,0)`.
Only the separately verified migrated generation is an eligible initial input.

Admission retains the original local OS-lock identity and remote claim key.
The first successor pins the original immutable claim, its original approval
and the CPU migration report. It compares the active claim's actual bytes to
that immutable claim before appending a new claim. The new claim retains the
old raw pin and both bindings. The old claim/report/payload/sidecar are untouched.

Every normal resume uses a payload selected by its atomic pointer and immutable
commit. Post-exit collection retains raw pointer, commit and adjacent receipt,
all existing registered latest/named pointer metadata and immediate prior
commits, plus stat-only facts for other selected payloads. Only the selected
payload receives the whole-byte readback. Complete unselected generations and
partial artifacts do not qualify.

The shared training caps remain 8 GiB host RAM, zero swap, four CPU affinity,
nice 19, OOM score 1000, GPU allocator at most 12000 MiB / fraction .25,
1024 MiB context reserve and 16 GiB free GPU headroom. Other jobs retain priority.
The 180-second CPU runtime verification reserve is inside the chunk time bound.
The worker is reaped before that protected CPU scan, while lease, pressure and
kernel monitoring continue. Known-Popen reaping accepts no live/zombie process
as retired: it waits only the authenticated handle and then requires the
original repeated positive absence proof.

Small own failure/numeric metadata is retained before expanded checkpoint
readback. Expanded readback failure retains basic cleanup evidence and cannot
manufacture full runtime/checkpoint verification or a completed result.

Default invocation is inert. `--execute --continue-until-complete` continues
only admitted owned chunks. Scheduled deadline continuation requires a strictly
advancing committed checkpoint. Performance, calibrated confidence and factory
qualification remain separate from training completion.

Known resource pressure follows the registered persistent recipe automatically:
retain the original raw stop report and independently verified basic cleanup,
wait at least the recorded backoff, obtain fresh complete resource telemetry,
reserve and journal the protected CPU UUID, then verify the full runtime and
published generation before fresh GPU admission. The GPU claim predecessor is
the stopped TRAIN job, even when its initial generation belongs to an earlier
chunk. A missing current pointer can fall back only to its exact initial input;
an invalid current pointer cannot. Equal committed progress is allowed for this
resource-yield path with unchanged binding/cursor/exposures; scheduled deadline
continuation still requires advancement. Engine, integrity, ownership, unknown
cleanup and unknown in-flight CPU execution remain holds.

The same ledger retains workflow references, CPU ownership and resource-recovery
costs. It labels costs already included in the original GPU attempt and keeps
unknown costs unknown. It does not create a new run or increase resource caps.

Final source registration:

- TRAIN parent: `1462272b3f213ef49d8da08b855b55b7f66cdc05d66167c274e95395a99f75c5`
- TRAIN guardian: `ca1b7c9a2cbb077a5948c2f0f9348ca0b9f41ee3bf519e3564e3a79c71b6885a`
- Resource coordinator: `7e90ce41374486bb0e92cfcbbeb1bf83ec83b155a1c26d87ace4fb9b44d295c6`

The final focused suite passed 385 tests, including the real pinned CPU validator
to TRAIN admission seam, complete fake SSH upload/specification checks, raw
origin mutations and retained original claim/approval checks. No remote or ML
execution was performed by these tests. Actual retained f906 fit and 5acc CPU
migration evidence passed the local read-only preconnect; this is admission
evidence and does not establish training completion or defect performance.
