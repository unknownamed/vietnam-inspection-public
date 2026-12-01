Named checkpoint recovery profile V2 is a source-only draft. It does not run SSH,
import model packages, deserialize checkpoints, create a CUDA context or qualify
a model. The original protected CPU recovery attempt365 failed; no successful
recovery or completed40-epoch lineage is assumed. A replacement reviewed recovery
recipe will need an explicit versioned registration before this profile can run.

The contract and CPU helper are `mnc_harness/dfine_named_checkpoints_v2.py` and
`tools/verify-dfine-named-checkpoints-v2.py`. Frozen V1 remains unchanged. The V2
bundle retains original raw report/ledger bytes and their SHA-256 values. Its
first row must be the unchanged failed dd7713d4 report577cd779, including unknown
self-cleanup and553.0417819023132seconds. It requires the original9d756575 audit,
an independently successful protected CPU report under frozen8f3e58e4/d1c7704f/
b920db3f, its full runtime/checkpoint proof and actual typed external cleanup.
The recovery's exact50updates/800exposures/cursor(0,800) initialize the next chunk;
the discarded fit checkpoint cannot initialize training.

The completed same72403f40 run ledger must contain exactly one explicit CPU
recovery link, then d130a62d guardian/9d0ea5d1 parent chunks beginning at index1.
The first resumed chunk pins retained original report, metadata audit, CPU report,
source contract and the original published CPU receipt. Each subsequent chunk
starts from the previous fully verified durable pair. Failed original cleanup is
never relabeled, and the old elapsed cost is not removed or reset.

Each fixed epoch10/20/40 is assigned to the one normal chunk whose durable update
interval contains630/1260/2520. The helper checks that source UUID's owned private
training directory. It independently reads the named checkpoint's complete bytes
and its sidecar, checking SHA, inode/FD/type/UID1015/mode0600/nlink1, purpose,
binding, all eight FP32 fields, cursor and9980/19960/39920committed exposures.
Both before and after hashing, the source units and the CPU recovery unit must
be inactive with empty cgroups and retired recorded identities. The original
published CPU receipt is reread and compared before and after the named scan.

Saving latest and then a named checkpoint is not atomic as a pair. An absent
member is reported as `missing`; the helper never substitutes latest, retrains,
or creates a missing artifact. This inventory does not block the separately
reviewed latest-checkpoint DEV path. It does not claim performance or factory
qualification.

The intended parent uses the existing private CPU guardian recipe with4CPUs,
8GiB RAM, swap0, nice19, OOM score1000, idle I/O,300seconds total and15second
lease. The helper is independently bounded to180seconds,64MiB/s payload reads,
1MiB buffers,32GiB free host memory and memory PSI full avg10 at most0.5. It
requires root-owned, non-writable fixed Python3.10, no-site isolated startup,
private cgroup memory/swap/OOM-group controls and cache advice. There is no
standalone unguarded activation path. Default invocation prints `not_executed`.

The future fixed parent must supply only these exact owned-job arguments:

```
/usr/bin/python3.10 -I -S -B <UUID>/verify-dfine-named-checkpoints-v2.py --execute \
  --bundle <UUID>/named-checkpoint-lineage-v2.json --bundle-sha256 <canonical SHA> \
  --contract-sha256 <reviewed V2 contract SHA> --source-sha256 <reviewed V2 helper SHA> \
  --python-sha256 a2f33a6e006989270f4340528eb61f8f97366e00a5d1b602ac8672ea44fc56ae
```

Readonly command pins include the bundle, V2 contract, d130 guardian module,
8f3e recovery contract and the actual prior CPU receipt. Published inventory is
accepted only through `validate_inventory_evidence`, which verifies exact CPU
policy, typed fresh NVML/process cleanup, source pins and retained inventory bytes.
Tests use actual retained public JSON plus explicit synthetic process fixtures;
they perform no lab or ML work.
