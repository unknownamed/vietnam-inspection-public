# Transaction checkpoint DEV inference guardian

`mnc_harness/lab_dfine_inference_guard_v4.py` is a new, inert profile of the
frozen inference V3 guardian (`17a500a8…`). It binds the reviewed transaction
worker `a5f63712…` and `dfine-transaction-v6/assets.v6.json`. TRAIN guardian and
parent registration pins remain `None` until their new profiles are reviewed.
No missing registration is replaced with an earlier training receipt.

The existing fixed DEV protocol, input-only batch checks, FP32 declarations,
600-second total limit, 180-second CPU postexit reserve, CPU/RAM/GPU limits,
short SSH lease, pressure-first stop and actual typed cleanup requirements are
retained. The main worker is stopped and reaped before the guardian performs
the complete, monitored CPU runtime verification. Failure or missing evidence
remains unverified.

The kernel member capture and exact main-child reaper match production guardian
`3aa7ee2b…`. A registered `Popen` handle, original UID/start key, parent guardian,
zombie state and exact cgroup are required before `wait(timeout=0)`. Reaping is
followed by two fresh process-absence and cgroup-absence observations. A live,
reused, unknown or inaccessible PID is never accepted as retired. The complete
inference lifecycle remains the inference implementation; the CPU/training
guardian loop was not substituted.

The approved payload must be an immutable `checkpoints/checkpoint-u########-<uuid>.pth`
generation selected by an actual latest or named pointer. Its adjacent receipt
and commit retain raw bytes, SHA, parsed value and private file identity from the
trusted TRAIN post-audit. The normalized checkpoint has `receipt`, `commit` and
`pointer` pins plus `checkpoint_protocol=immutable_generation_commit_pointer_v1`.
Its payload still requires the separately recorded full byte readback.

`post_exit_audit.checkpoint_related_metadata` supplies at most 20 metadata records.
The guardian derives the exact files that the worker resolver reads: every
existing latest/epoch-10/epoch-20/epoch-40 pointer, its commit and receipt, and its
one immediate previous commit. Identical copies of the main three records are
deduplicated. Missing links, conflicts, unrelated records, unsafe identities or
a named generation ahead of latest reject admission. Production verification
also compares the actual pointer inventory.

`checkpoint_related_payloads` contains exactly one `{path, bytes, identity}`
stat-only fact per generation selected by those pointers, with private regular
0600, UID 1015 and one-link identity. Production checks actual size/device/inode.
This covers resolver stat reads without claiming that every retained payload
was hashed. It does not qualify a different named epoch using a latest-checkpoint
training receipt. A separate named-checkpoint proof is needed for that profile.

The versioned pure tests run the inherited DEV/lifecycle checks against the new
namespace, actual copied retirement functions against fake proc/cgroup files,
and raw publication/closure mutations. They do not import Torch, start a model,
connect to a server or create a GPU context. Source/test success does not imply
actual inference readiness, final qualification or factory performance.
