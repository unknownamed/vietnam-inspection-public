"""Finalize new TRAIN446 sources without editing any materialized v1 byte.

Applies the already diagnosed exact GPU audit binding and preserves admission
failures separately from successful prepared.json. Performs no remote work.
"""
from pathlib import Path
import ast
import hashlib
import json

from .reviewed_phase_handoff_v1 import pin
from .surface7b_expansion446_v1 import canonical, checked, OUTPUT
from .surface7b_expansion446_sources_v1 import OUT, once


def finalize(root: Path):
    root = Path(root).resolve()
    folder = root / OUT
    manifest = json.loads((folder / "source-materialization-v1.json").read_bytes())
    for reference in manifest["source_pins"]:
        observed = pin(reference["path"])
        if observed != reference:
            raise ValueError("materialized_v1_source_changed")
    old = folder / "run-owned-lastnorm446-v1.py"
    text = old.read_text(encoding="utf8")
    text = once(text, "constants['gpu']=GPU", """require(b.POST_AUDIT.count('    return module\\n')==1,'exact_POST_AUDIT_GPU_binding_site')
            fixed_audit_script=b.POST_AUDIT.replace('    return module\\n',"    module.GPU_UUID=c['gpu_uuid']\\n    return module\\n",1)""")
    text = once(text, "b.remote_json(client,b.POST_AUDIT,constants", "b.remote_json(client,fixed_audit_script,constants")
    text = once(text, "receipt=save(LOCAL/'prepared.json',report);save(QA/(job+'-preparation.json'),report)",
                "receipt=save(LOCAL/('prepared.json' if report['state']=='prepared_no_compute' else job+'-preparation-failed.json'),report);save(QA/(job+'-preparation.json'),report)")
    # A qualified cache file is a registered readonly dependency, not an input
    # with an invented role. Bind every target before any server staging.
    text = once(text, "teacher_cache=json.loads(read(*TEACHER_CACHE))", """teacher_cache=json.loads(read(*TEACHER_CACHE))
    require(teacher_cache['count']==64 and len(teacher_cache['samples'])==64,'exact_qualified_cache64')
    for target in teacher_cache['samples']:
        item=target['mean_feature'];require(pin(item['path'])==item['sha256'] and item['bytes']==16384,'frozen_teacher_cache64')""")
    compile(text, "run-owned-lastnorm446-v2.py", "exec")
    new = folder / "run-owned-lastnorm446-v2.py"
    with new.open("xb") as handle:
        handle.write(text.encode("utf8"))
    manifest["source_pins"] = [r for r in manifest["source_pins"] if Path(r["path"]).name != old.name] + [pin(new)]
    manifest.update(state="finite446_runner_materialized_GPU_audit_and_admission_preservation_fixed",
                    parent=pin(new), historical_parent_v1=pin(old), automatic_actual_ML_retry=False)
    target = folder / "source-materialization-v2.json"
    with target.open("xb") as handle:
        handle.write(canonical(manifest))
    return pin(target)


def qualify(root: Path):
    """Bounded CPU source/metadata checks; no torch, images, SSH or model load."""
    root = Path(root).resolve()
    folder, prep = root / OUT, root / OUTPUT
    manifest = json.loads((folder / "source-materialization-v2.json").read_bytes())
    for reference in manifest["source_pins"]:
        if pin(reference["path"]) != reference:
            raise ValueError("expanded_source_changed_before_qualification")
    data = json.loads((prep / "label-free-inputs-v1.json").read_bytes())
    sources = {Path(r["path"]).name: Path(r["path"]).read_text(encoding="utf8")
               for r in manifest["source_pins"] if Path(r["path"]).suffix == ".py"}
    for name, source in sources.items():
        compile(source, name, "exec")
    # The view module is reviewed pure preprocessing-contract code; no model or
    # dependency import occurs until make_view is explicitly called (not here).
    scope = {}
    exec(compile(sources["view-contract-v1.py"], "view-contract-v1.py", "exec"), scope)
    normalized, plan = scope["normalize_inputs"](data), scope["teacher_plan"]()
    if (len(normalized["samples"]) != 446 or plan["teacher_forwards"] != 382
            or plan["student_forwards"] != 446 or plan["maximum_model_forwards"] != 828):
        raise ValueError("expanded_count_and_reuse_contract_invalid")
    core = ast.parse(sources["lastnorm446-core-v1.py"])
    updates = [ast.literal_eval(n.value) for n in core.body if isinstance(n, ast.Assign)
               and any(isinstance(x, ast.Name) and x.id == "UPDATES" for x in n.targets)]
    powers = [n for n in ast.walk(core) if isinstance(n, ast.BinOp) and isinstance(n.op, ast.Pow)
              and isinstance(n.left, ast.Constant) and n.left.value == 2
              and isinstance(n.right, ast.Constant) and n.right.value == 64]
    if updates != [446] or len(powers) != 1:
        raise ValueError("training_count_or_original_PRNG_precision_changed")
    parent = sources["run-owned-lastnorm446-v2.py"]
    for unchanged in ("memory_max_bytes=40*1024**3,host_memory_reserve_bytes=32*1024**3",
                      "gpu_budget_mib=20480", "lease_ttl_seconds=5", "'scope_IO_PSI_full_avg10'",
                      "time.sleep(.5)", "current_shared_resources", "current_scoped_CPU_IO_PSI",
                      "'one_attempt_no_blind_retry'", "'owned_exit_not_verified'", "for number in range(2)"):
        if unchanged not in parent:
            raise ValueError("existing_shared_protection_or_ownership_boundary_changed")
    if "module.GPU_UUID=c['gpu_uuid']" not in parent or "fixed_audit_script,constants" not in parent:
        raise ValueError("known_GPU_post_audit_fix_not_bound")
    cache = json.loads((prep / "teacher-reuse-v1.json").read_bytes())
    for record in cache["samples"]:
        if pin(record["mean_feature"]["path"]) != record["mean_feature"]:
            raise ValueError("qualified_teacher_target_changed")
    worker = sources["lastnorm446-worker-v1.py"]
    if "read_whole_view(r)" not in worker or "same_original_teacher_student_whole512_view" not in worker:
        raise ValueError("student_source_view_pairing_changed")
    result = {"state": "qualified446_source_and_metadata_only_not_resource_or_ML_execution",
        "code_qualified": True, "input_photos": 446, "old_teacher_reused": 64,
        "finite_student_optimizer_updates": 446, "finite_new_teacher_forwards": 382,
        "finite_new_model_forwards": 828, "resource_protection_relaxed": False,
        "old_downstream_UI_publication_dependencies": [], "source_manifest": pin(folder / "source-materialization-v2.json"),
        "source_pins": manifest["source_pins"], "new_optimizer_updates": 0,
        "new_backbone_forwards": 0, "new_agents": 0, "SSH": 0}
    output = folder / "source-qualification-v2.json"
    with output.open("xb") as handle:
        handle.write(canonical(result))
    return pin(output)
