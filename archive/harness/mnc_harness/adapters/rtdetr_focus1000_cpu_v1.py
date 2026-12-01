"""One truthful savedGPU1000 CPU profile; frozen inference mathematics reused.

No optimizer/RNG restoration, environment installation or model execution occurs
on import. Baseline3600 modules are not patched. Prior GPU qualification does
not establish CPU/GPU equivalence or factory accuracy.
"""
from __future__ import annotations
import json
from pathlib import Path
from types import FunctionType
from . import rtdetr as baseline, rtdetr_worker as worker
from .rtdetr import artifact_path
ROOT=Path(__file__).resolve().parents[2]
CP_SHA='35bdcda122e0d332d4cf641239d3c3c43e13c48fc01a413734238f3fdc444f42'
CP_BYTES=221135059
CP_PATH=ROOT/'runtime/rtdetr-r18-focus-phase2-v2/00000000-0000-4000-8000-2729a13e9cc3/checkpoint-step001000.pt'
POLICY_PATH=ROOT/'configs/models/rtdetr_r18_focus1000_development_policy_v1.json'
SOURCE_POLICY_SHA='a850df269151d37ce7c23f1bf160b2568f24a4a916fc9aa8eb07ed131efa89e5'
HEADER=('run_id','worker_sha256','plan_sha256','training_trajectory_id','initial_checkpoint_sha256','inherited_GPU_updates','inherited_CPU_updates')

def validate_manifest(manifest):
    baseline.validate_manifest(manifest)
    for path,expected in ((Path(baseline.__file__),'9f2c58ccdbbb60f54495fa2bc1f330abe1a2750cf08f3b92a0f0397e40b6f8dc'),
                          (Path(worker.__file__),'fee97c91ee47c22ad57440b5efb623550a0041e3c5fa4c09be5ed971c927e058')):
        if baseline.file_sha256(path)!=expected:raise ValueError('Reviewed CPU bridge source changed')
    if (manifest['model_id']!='rtdetrv2-r18-focused1000-development'
            or manifest['artifacts']['checkpoint']['sha256']!=CP_SHA
            or manifest['artifacts']['checkpoint']['bytes']!=CP_BYTES
            or manifest['provenance']['focused_training_provenance']['development_score']['sha256']!='2041fe52fda5d5565f6b26339c3b3a5feb3c7808bdbe24eef8cd36251665ee27'):
        raise ValueError('Exact saved1000 development profile required')
    return manifest

def verify_assets(manifest: dict):
    """Hash local files only, without importing Torch or deserializing weights."""
    validate_manifest(manifest)
    artifacts = {name: artifact_path(spec) for name, spec in manifest["artifacts"].items()}
    selected = json.loads(artifacts["selected_policy"].read_text(encoding="utf-8"))
    metadata = json.loads(artifacts["checkpoint_metadata"].read_text(encoding="utf-8"))
    if selected.get("policy") != manifest["policy"] or selected.get("checkpoint", {}).get("sha256") != manifest["artifacts"]["checkpoint"]["sha256"]:
        raise ValueError("Selected review policy and checkpoint differ")
    if selected.get("confidence_is_factory_probability") is not False or selected.get("regions_require_human_review") is not True:
        raise ValueError("Review-region interpretation is required")
    if (metadata.get("state") != "intermediate" or metadata.get("completed_updates") != 1000
            or metadata.get("next_cursor") != 1000 or metadata.get("phase_cursor") != 400
            or metadata.get("sha256") != CP_SHA or metadata.get("bytes") != CP_BYTES):
        raise ValueError("Only the qualified saved intermediate GPU1000 profile is supported")
    provenance = manifest["provenance"]["focused_training_provenance"]
    for key in HEADER:
        if metadata.get(key) != provenance.get(key):
            raise ValueError("Focused1000 training lineage differs")
    source_policy = json.loads(artifact_path(selected["source_policy"]).read_text(encoding="utf-8"))
    if selected["source_policy"]["sha256"] != SOURCE_POLICY_SHA or source_policy["policy"] != manifest["policy"]:
        raise ValueError("Existing policy values changed rather than being reused")
    score = json.loads(artifact_path(provenance["development_score"]).read_text(encoding="utf-8"))
    report = json.loads(artifact_path(provenance["development_execution"]).read_text(encoding="utf-8"))
    if (score["checkpoint"]["sha256"] != CP_SHA or score["evaluated_intermediate_checkpoint_updates"] != 1000
            or score["policy"] != manifest["policy"] or report["result.json"] != score["raw_result"]
            or report.get("exit_code") != 0 or report.get("cleanup_verified") is not True
            or report.get("remaining_processes") != 0 or report.get("gpu_cleanup_verified") is not True
            or report.get("source_pins_after_unchanged") is not True):
        raise ValueError("Retained actual development qualification changed")
    upstream = json.loads(artifacts["upstream_manifest"].read_text(encoding="utf-8"))
    entries = upstream.get("files")
    if type(entries) is not list or len(entries) != manifest["source_file_count"]:
        raise ValueError("The complete pinned upstream source is required")
    if upstream.get("commit") != manifest["provenance"].get("upstream_commit") or upstream.get("source_archive", {}).get("sha256") != manifest["artifacts"]["upstream_archive"]["sha256"]:
        raise ValueError("The upstream source commit and archive identity differ")
    root = Path(manifest["source_root"]).resolve(strict=True)
    project = Path(manifest["source_project_root"]).resolve(strict=True)
    if (not root.is_relative_to(project)
            or any(not artifacts[k].is_relative_to(project) for k in ("upstream_manifest", "upstream_archive"))
            or artifacts["checkpoint"] != CP_PATH or artifacts["checkpoint_metadata"] != CP_PATH.with_suffix(".json")
            or artifacts["selected_policy"] != POLICY_PATH):
        raise ValueError("Original source and dedicated focused artifacts must remain at their pinned paths")
    tracked = {str(path): manifest["artifacts"][name]["sha256"] for name, path in artifacts.items()}
    for spec in manifest["provenance"]["source_implementation"]:
        path = artifact_path(spec)
        if not path.is_relative_to(project):
            raise ValueError("Implementation provenance escapes the source project")
        tracked[str(path)] = spec["sha256"]
    names = set()
    for row in entries:
        if type(row) is not dict or set(row) != {"path", "bytes", "sha256"} or type(row["path"]) is not str:
            raise ValueError("Exact upstream source metadata is required")
        relative = Path(row["path"])
        if relative.is_absolute() or ".." in relative.parts or relative.as_posix() in names:
            raise ValueError("Unique relative upstream source names are required")
        names.add(relative.as_posix())
        path = root / relative
        if not path.resolve().is_relative_to(root):
            raise ValueError("Upstream source escapes its root")
        verified = artifact_path({**row, "path": str(path)})
        tracked[str(verified)] = row["sha256"]
    return {"artifacts": artifacts, "upstream": upstream, "tracked": tracked, "metadata": metadata}

def validate_checkpoint_payload(loaded, metadata):
    expected={'state':'intermediate','completed_updates':1000,'next_cursor':1000,'phase_cursor':400,
              **{k:metadata[k] for k in HEADER}}
    if (type(loaded) is not dict or any(type(loaded.get(k)) is not type(v) or loaded[k]!=v for k,v in expected.items())
            or not isinstance(loaded.get('model'),dict) or not loaded['model']):
        raise ValueError('Qualified fullstate1000 headers/model differ from pinned metadata')
    # The complete checkpoint stays intact; inference consumes model only.
    return loaded['model']

# Fixed, reviewed functions get private globals. Their model/preprocess/decode,
# output insertion order and worker main/lifetime stay bytecode-identical.
_worker_globals={**vars(worker),'verify_assets':verify_assets,'validate_checkpoint_payload':validate_checkpoint_payload}
run=FunctionType(worker.run.__code__,_worker_globals,'run')
main=FunctionType(worker.main.__code__,{**vars(worker),'run':run},'main')
class RtdetrAdapter(baseline.RtdetrAdapter):
    predict=FunctionType(baseline.RtdetrAdapter.predict.__code__,{**vars(baseline),'verify_assets':verify_assets},'predict',baseline.RtdetrAdapter.predict.__defaults__)
    predict.__kwdefaults__=dict(baseline.RtdetrAdapter.predict.__kwdefaults__)

fixed_tiles=baseline.fixed_tiles
project_review_regions=baseline.project_review_regions
if __name__=='__main__':raise SystemExit(main())
