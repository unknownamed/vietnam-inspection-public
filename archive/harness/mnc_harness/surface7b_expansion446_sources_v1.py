"""Exact finite specialization of preserved Surface64 runners to TRAIN446.

Only count/namespace/content pins and qualified teacher reuse change. Original
guard/runtime/ownership/PSI/STOP code stays intact. This compiler materializes
new source files; it never imports a worker, connects to a server or trains.
"""
import ast
from copy import deepcopy
import hashlib
import json
from pathlib import Path

from .reviewed_phase_handoff_v1 import pin
from .surface7b_expansion446_v1 import canonical, checked, OUTPUT


OUT = "qa-output/surface7b-expanded-lastnorm446-v1"
BASE = {
    "core": "qa-output/surface7b-unlabeled-lastnorm64-v1/lastnorm64-core-v1.py",
    "view": "qa-output/surface7b-unlabeled-lastnorm64-v1/view-contract-v1.py",
    "worker": "qa-output/surface7b-unlabeled-lastnorm64-v1/lastnorm64-worker-v1.py",
    "guard": "qa-output/surface7b-unlabeled-lastnorm64-v2/lastnorm64-guard-v2.py",
    "parent": "qa-output/surface7b-unlabeled-lastnorm64-v2/run-owned-lastnorm64-v2.py",
    "plan": "qa-output/surface7b-unlabeled-lastnorm64-v1/plan-v1.json",
}
EXPECTED = {
    "core": "0d4a0baa3817555e8acc87ad9a8cbc5fbd55fddf1d6ac317870f8034729de043",
    "view": "4c97c8ec90e00a1d09e28af22418648ddd857dadf17f003eb50642f0417dba2f",
    "worker": "33aa3c5dce1a0c47d8d7656e57016192723c2e8c4c464401a67eb6a63ab3467c",
    "plan": "0ce03db24249be0c507a08010ba9d033ce7aea49243d13aff41e74bb8e1eead7",
}


def once(source, old, new):
    if source.count(old) != 1:
        raise ValueError("frozen_specialization_site_changed:" + old[:60])
    return source.replace(old, new, 1)


def counts(source, kind):
    """Change AST count literals; never PRNG 2**64, SHA length, RAM or IO caps."""
    tree, lines = ast.parse(source), source.splitlines(keepends=True)
    parents = {id(child): node for node in ast.walk(tree) for child in ast.iter_child_nodes(node)}
    edits = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.Constant) or type(node.value) is not int:
            continue
        line = lines[node.lineno - 1]
        value = None
        if node.value == 64:
            parent = parents.get(id(node))
            if kind == "core" and isinstance(parent, ast.BinOp) and isinstance(parent.op, ast.Pow):
                continue
            if kind == "parent" and "old[(x['pid']" in line:
                continue  # foreign-process VRAM growth bound remains 64 MiB
            value = 446
        elif node.value == 128:
            if kind == "view" or "maximum_model_forwards" in line or "total_model_forwards_completed" in line:
                value = 828
        elif node.value == 32 and "step in (1,32,64)" in line:
            value = 223
        if value is not None:
            edits.append((node.lineno - 1, node.col_offset, node.end_col_offset, str(value)))
    for row, start, end, text in sorted(edits, reverse=True):
        lines[row] = lines[row][:start] + text + lines[row][end:]
    return "".join(lines)


def names(source):
    for a, b in (("Surface64", "Surface446"), ("TRAIN64", "TRAIN446"),
                 ("teacher64", "teacher446"), ("student64", "student446"),
                 ("final64", "final446"), ("actual64", "actual446"),
                 ("exact64", "exact446"), ("unique64", "unique446"),
                 ("adapt64", "adapt446"), ("_SSL64_", "_SSL446_"),
                 ("_LASTNORM64_", "_LASTNORM446_"), ("lastnorm64_contract", "lastnorm446_contract")):
        source = source.replace(a, b)
    return source


TEACHER_LOOP = '''            memory_stage='original_clean_teacher446_optimizer0'
            cache=json.loads(read(out/'teacher-cache.json',pins[str(out/'teacher-cache.json')]))
            require(cache['count']==64 and len(cache['samples'])==64
                    and cache['original_model_bundle_sha256']==view_contract.BUNDLE_SHA
                    and cache['original_selected_SHA256']==original_sha
                    and cache['view_policy']==view_contract.VIEW_POLICY,'qualified_old64_original_teacher_identity')
            cached={t['sample_id']:t for t in cache['samples']}
            require(len(cached)==64 and set(cached)<=set(by_id),'old64_teacher_subset')
            base['reused_teacher_count']=0
            for index,r in enumerate(rows,1):
                boundary('training')
                if r['sample_id'] in cached:
                    t=cached[r['sample_id']]
                    require(all(r[k]==t[k] for k in ('sample_id','source_image_sha256','image_sha256','decoded_pixel_sha256','width','height')),'same_source_teacher_cache')
                    target_pin=t['mean_feature']
                    require(target_pin['path']==str(out/('cachedteacher-'+r['sample_id']+'.f32'))
                            and pins.get(target_pin['path'])==target_pin['sha256'] and target_pin['bytes']==16384,'pinned_old64_teacher')
                    raw=read(target_pin['path'],target_pin['sha256'],limit=16384)
                    view_sha=t['view_decoded_pixel_sha256'];base['reused_teacher_count']+=1
                else:
                    rgb,view_sha=read_whole_view(r)
                    base['teacher_forward_attempts_saved_lower_bound']+=1;training_progress()
                    with torch.no_grad():
                        pixels=((rgb-mean)/std).to(torch.bfloat16)
                        hidden,position=helper.prefix39(torch,model,pixels)
                        target=helper.mean_l2(torch,model,hidden,position)
                        raw=target.detach().cpu().contiguous().numpy().astype('<f4',copy=False).tobytes()
                    base['teacher_forwards']+=1
                    del rgb,pixels,hidden,position,target;torch.cuda.synchronize()
                require(len(raw)==16384,'clean_teacher4096_FP32')
                pin=write_raw(out/('teacher-'+r['sample_id']+'.f32'),raw)
                base['teachers'].append({k:r[k] for k in ('sample_id','source_image_sha256','image_sha256','decoded_pixel_sha256','width','height')}|
                    {'view_decoded_pixel_sha256':view_sha,'mean_feature':pin})
                training_progress();boundary('training')
            require(base['teacher_forwards']==382 and base['reused_teacher_count']==64,'exact_teacher_reuse_and_new_calls')
'''


def materialize(root: Path):
    root = Path(root).resolve()
    folder, preparation = root / OUT, root / OUTPUT
    if folder.exists():
        raise FileExistsError("expanded_sources_preserved_no_regeneration")
    source_pins = {k: pin(root / v) for k, v in BASE.items()}
    for name, digest in EXPECTED.items():
        if source_pins[name]["sha256"] != digest:
            raise ValueError("preserved_64_source_changed:" + name)
    # Guard/parent are additionally pinned to their original execution freeze.
    freeze = json.loads((root / "qa-output/surface7b-unlabeled-lastnorm64-v2/Root-source-freeze-v2.json").read_bytes())
    frozen = {Path(r["path"]).name: r["sha256"] for r in freeze["source_pins"]}
    for name in ("guard", "parent"):
        if frozen.get(Path(BASE[name]).name) != source_pins[name]["sha256"]:
            raise ValueError("executed_64_guard_or_parent_not_same_frozen_source")
    entry = json.loads((preparation / "execution-entry-v1.json").read_bytes())
    refs = {k: entry[k] for k in ("inputs", "cohort", "local_stat", "teacher_reuse")}
    documents = {k: checked(root, v) for k, v in refs.items()}
    if len(documents["inputs"]["samples"]) != 446 or documents["teacher_reuse"]["count"] != 64:
        raise ValueError("prepared446_and_closed64_required")
    folder.mkdir()
    built = {}

    def save(name, raw):
        path = folder / name
        with path.open("xb") as handle:
            handle.write(raw if isinstance(raw, bytes) else raw.encode("utf8"))
        built[name] = pin(path)
        return built[name]

    def raw(name):
        return (root / BASE[name]).read_text(encoding="utf8")

    def rel(ref):
        return str(Path(ref["path"]).relative_to(root)).replace("\\", "/")

    plan = deepcopy(json.loads(raw("plan")))
    plan.update(purpose="Surface_TRAIN446_whole512_lastnorm4_label_free_onepass446_v1",
                cohort=refs["cohort"], inputs=refs["inputs"], teacher_reuse=refs["teacher_reuse"],
                review_state="source_reviewed_count_expansion_no_resource_or_execution_claim",
                evaluation_UI_publication_dependencies=[])
    plan["phase_protocol"].update(maximum_model_forwards=828, optimizer_updates=446,
                                 teacher_forwards=382, reused_teacher_targets=64, student_forwards=446)
    plan["student"].update(photos=446, onepass_updates=446, new_forwards=446, checkpoints=[1,223,446])
    plan["frozen_teacher"].update(photos=446, new_forwards=382, reused_targets=64,
                                 FP32_bytes=446*16384, vectors_shape=[446,4096])
    plan["roles"]["adaptation_REF_CAL_DEV_TEST"] = False
    plan["compute_confound"] = entry["compute_confound"]
    plan_ref = save("plan-v1.json", canonical(plan))
    core = names(counts(raw("core"), "core"))
    core_ref = save("lastnorm446-core-v1.py", core)
    view = raw("view")
    view = once(view, '"teacher_forwards":64', '"teacher_forwards":382')
    view = once(view, "binding['new_teacher_forwards']==64", "binding['new_teacher_forwards']==382 and binding['reused_teacher_count']==64")
    # The reuse count is not a source-photo count; insert it after specializing.
    view = once(view, "binding['reused_teacher_count']==64", "binding['reused_teacher_count']==REUSED_TARGETS")
    view = names(counts(view, "view")) + "\nREUSED_TARGETS=64\n"
    view = once(view, "INPUT_SHA='39be6d9e7c3be928afe4db88f01a56f1bae250a0bee5cfcb4922a190f36fdba6'", "INPUT_SHA=" + repr(refs["inputs"]["sha256"]))
    view = once(view, "COHORT_SHA='d63048e7a87059c43b136405c9a50ca6009b619187e9db53afba382a0294962c'", "COHORT_SHA=" + repr(refs["cohort"]["sha256"]))
    view_ref = save("view-contract-v1.py", view)
    worker = raw("worker")
    worker = once(worker, "p['teacher_forwards']==64", "p['teacher_forwards']==382")
    worker = once(worker, "'new_teacher_forwards':64", "'new_teacher_forwards':382")
    worker = names(counts(worker, "worker"))
    start = worker.index("            memory_stage='original_clean_teacher446_optimizer0'")
    end = worker.index("            teacher_unchanged=", start)
    worker = worker[:start] + TEACHER_LOOP + worker[end:]
    worker = once(worker, "'labels_or_head_parameters_included':False,'new_teacher_forwards':382,", "'labels_or_head_parameters_included':False,'new_teacher_forwards':382,'reused_teacher_count':64,")
    for label, old, new in (("COHORT_SHA", EXPECTED.get("cohort", "d63048e7a87059c43b136405c9a50ca6009b619187e9db53afba382a0294962c"), refs["cohort"]["sha256"]),
                            ("HELPER_SHA", EXPECTED["core"], core_ref["sha256"]),
                            ("VIEW_SHA", EXPECTED["view"], view_ref["sha256"])):
        worker = once(worker, label + "=" + repr(old), label + "=" + repr(new))
    worker_ref = save("lastnorm446-worker-v1.py", worker)
    guard = names(raw("guard"))
    guard = once(guard, "WORKER_SHA256=" + repr(EXPECTED["worker"]), "WORKER_SHA256=" + repr(worker_ref["sha256"]))
    guard_ref = save("lastnorm446-guard-v1.py", guard)
    parent = raw("parent")
    parent = once(parent, "'teacher_forwards':64", "'teacher_forwards':382")
    parent = names(counts(parent, "parent"))
    for old, new in (("qa-output/surface7b-unlabeled-lastnorm64-v2", OUT),
                     ("runtime/surface7b-unlabeled-lastnorm64-v2", "runtime/surface7b-expanded-lastnorm446-v1")):
        parent = parent.replace(old, new)
    assignments = {"GUARD": repr(rel(guard_ref)), "WORKER": repr(rel(worker_ref)), "PLAN": repr(rel(plan_ref)),
        "PLAN_SHA": repr(plan_ref["sha256"]), "INPUTS": repr((rel(refs["inputs"]), refs["inputs"]["sha256"])),
        "COHORT": repr((rel(refs["cohort"]), refs["cohort"]["sha256"])),
        "INPUT_STAT": repr((rel(refs["local_stat"]), refs["local_stat"]["sha256"])),
        "HELPER": repr((rel(core_ref), core_ref["sha256"])), "VIEW": repr((rel(view_ref), view_ref["sha256"]))}
    lines = parent.splitlines(keepends=True)
    for key, expression in assignments.items():
        positions = [i for i, line in enumerate(lines) if line.startswith(key + "=")]
        if len(positions) != 1:
            raise ValueError("parent_binding_assignment_changed:" + key)
        lines[positions[0]] = key + "=" + expression + "\n"
    parent = "".join(lines)
    parent = once(parent, "    teacher_plan=contract.teacher_plan()", "    teacher_plan=contract.teacher_plan()\n    teacher_cache=json.loads(read(*TEACHER_CACHE))")
    parent = once(parent, "'teacher_plan_sha256':sha(encoded(teacher_plan))", "'teacher_cache':teacher_cache,'teacher_plan_sha256':sha(encoded(teacher_plan))")
    parent = once(parent, "        request={'schema_version':1", """        cache=dict(e['teacher_cache'],samples=[])
        for old in e['teacher_cache']['samples']:
            target=old['mean_feature'];name='cachedteacher-'+old['sample_id']+'.f32'
            docs[name]=read(target['path'],target['sha256'],limit=16384)
            require(len(docs[name])==16384,'exact_qualified_teacher_cache_bytes')
            cache['samples'].append(dict(old,mean_feature=dict(target,path=cwd+'/'+name)))
        docs['teacher-cache.json']=encoded(cache)
        request={'schema_version':1""")
    parent = once(parent, "constants=b.audit_constants(spec)", "constants=b.audit_constants(spec)\n            constants['gpu']=GPU")
    parent = once(parent, "require(len(result['teachers'])<=result['teacher_forwards']<=446,'closed_teacher_prefix_count')", "require(len(result['teachers'])<=result['teacher_forwards']+result.get('reused_teacher_count',0)<=446 and result['teacher_forwards']<=382 and 0<=result.get('reused_teacher_count',0)<=64,'closed_teacher_prefix_count')")
    parent = once(parent, "0<=result['teacher_forwards']<=446", "0<=result['teacher_forwards']<=382")
    parent = once(parent, "result['teacher_forwards']==446", "result['teacher_forwards']==382 and result['reused_teacher_count']==64")
    parent = once(parent, "'teacher-binding.json',262144", "'teacher-binding.json',1048576")
    parent += "\nTEACHER_CACHE=" + repr((rel(refs["teacher_reuse"]), refs["teacher_reuse"]["sha256"])) + "\n"
    # Must be defined before __main__ calls environment().
    parent = once(parent, "\nTEACHER_CACHE=" + repr((rel(refs["teacher_reuse"]), refs["teacher_reuse"]["sha256"])) + "\n", "")
    parent = once(parent, "GPU=None", "TEACHER_CACHE=" + repr((rel(refs["teacher_reuse"]), refs["teacher_reuse"]["sha256"])) + "\nGPU=None")
    parent_ref = save("run-owned-lastnorm446-v1.py", parent)
    for name, ref in built.items():
        if name.endswith(".py"):
            compile(Path(ref["path"]).read_text(encoding="utf8"), name, "exec")
    result = {"state": "materialized_finite446_existing_runner_sources_not_launched",
        "source_pins": list(built.values()), "preserved64_source_pins": list(source_pins.values()),
        "entry": pin(preparation / "execution-entry-v1.json"),
        "parent": parent_ref, "new_optimizer_updates_budget": 446,
        "new_teacher_forwards_budget": 382, "reused_teacher_targets": 64,
        "new_model_forwards_budget": 828, "new_ML_started": False,
        "current_IO_and_common_owner_gate_required": True,
        "old64_evaluation_UI_publication_are_not_dependencies": True}
    return save("source-materialization-v1.json", canonical(result))
