"""Fixed CPU plugin worker. Import is inert; only explicit run imports a candidate.

Python audits below restrict ordinary Python I/O. This module is not a hostile
native-code sandbox; its caller must provide independently enforced isolation.
"""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import math
import os
from pathlib import Path
import re
import stat
import sys
import sysconfig
from types import MappingProxyType


ENTRYPOINT = "src/diagnostic.py"


class CandidateFailure(Exception):
    def __init__(self, code):
        self.code = code
        super().__init__(code)


def _canonical(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False)


def _hash(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def _plain(path):
    for current in (path, *path.parents):
        if current.is_symlink() or (current.exists() and getattr(current.lstat(), "st_file_attributes", 0)
                                   & getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0x400)):
            raise ValueError("candidate_worker_link_forbidden")


def _path(value):
    if not isinstance(value, (str, bytes, os.PathLike)):
        raise PermissionError("candidate_io_denied")
    path = Path(os.fsdecode(value)).absolute()
    _plain(path)
    return path.resolve()


def _under(path, roots):
    return any(path == root or path.is_relative_to(root) for root in roots)


def _install_audit(*, source_root, source_files, input_files, readonly_files, output_root, runtime_root,
                   trusted_library_roots=()):
    library_roots = {Path(value).resolve() for key, value in sysconfig.get_paths().items()
                     if key in {"stdlib", "platstdlib", "purelib", "platlib"}}
    library_roots.add((Path(sys.base_prefix) / "DLLs").resolve())
    # Only the trusted OS bootstrap supplies this tuple after verifying the
    # parent's whole read-only wheel tree. Candidate request/config cannot do so.
    library_roots.update(path.resolve() for path in trusted_library_roots)
    read_files = {path.resolve() for path in (*source_files, *input_files, *readonly_files)}
    write_roots = {output_root.resolve(), runtime_root.resolve()}
    read_roots = library_roots | write_roots
    list_roots = read_roots | {source_root.resolve(), *[path.parent for path in read_files]}
    denied_events = {"subprocess.Popen", "os.system", "os.fork", "os.forkpty", "os.posix_spawn",
                     "os.spawn", "os.exec", "os.startfile", "os.kill", "os.killpg",
                     "os.link", "os.symlink", "sys.settrace", "sys.setprofile"}

    def readable(value):
        path = _path(value)
        return path in read_files or _under(path, read_roots)

    def writable(value):
        return _under(_path(value), write_roots)

    def audit(event, args):
        if (event in denied_events or event.startswith(("socket.", "ctypes.", "winreg.", "os.exec", "os.spawn"))):
            raise PermissionError("candidate_authority_denied")
        if event == "open":
            filename, mode, flags = args
            writing = (isinstance(mode, str) and any(char in mode for char in "wax+")) or (
                isinstance(flags, int) and flags & (os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC | os.O_APPEND))
            if not (writable(filename) if writing else readable(filename)):
                raise PermissionError("candidate_io_denied")
        if event in {"os.listdir", "os.scandir"} and not _under(_path(args[0] or os.curdir), list_roots):
            raise PermissionError("candidate_directory_denied")
        if event in {"os.remove", "os.rmdir", "os.mkdir", "os.chmod", "os.utime", "os.truncate", "os.chdir"}:
            if not writable(args[0]):
                raise PermissionError("candidate_write_denied")
        if event in {"os.rename", "os.replace"} and (not writable(args[0]) or not writable(args[1])):
            raise PermissionError("candidate_write_denied")

    sys.addaudithook(audit)


def _verify_source(manifest):
    source = _path(manifest["source_root"])
    expected = manifest["file_hashes"]
    if manifest.get("entrypoint") != ENTRYPOINT or type(expected) is not dict or ENTRYPOINT not in expected:
        raise ValueError("candidate_entrypoint_invalid")
    actual = {}
    for path in source.rglob("*"):
        _plain(path)
        if path.is_file():
            actual[path.relative_to(source).as_posix()] = _hash(path)
    if actual != expected:
        raise ValueError("candidate_source_changed")
    fingerprint = hashlib.sha256(_canonical(actual).encode()).hexdigest()
    if fingerprint != manifest["candidate_fingerprint"]:
        raise ValueError("candidate_source_changed")
    return source, tuple(source / relative for relative in expected)


def _verify_saved_rows(output,groups,contract,summary):
    """Independent metadata-only reconciliation; no model or feature reread."""
    mismatches=[];count=0;stats={step:{'positive':0,'negative':0,'positive_min':float('inf'),'positive_max':-float('inf'),'negative_max':-float('inf')} for step in ('200','400')}
    with (output/contract['outputs'][0]).open('r',encoding='utf-8') as stream:
        for group_index,g in enumerate(groups):
            for within,(label,sample,gt) in enumerate(zip(g['labels'],g['source_sample_ids'],g['original_GT_indices'])):
                line=stream.readline()
                if not line or len(line)>16384:raise ValueError('diagnostic_saved_row_bound')
                row=json.loads(line)
                expected={'global_row_index':count,'group_index':group_index,'feature_alias':g['feature_alias'],'within_group_index':within,
                    'source_sample_id':sample,'original_role':g['original_role'],'original_GT_index':gt,'original_weak_label':label}
                if any(row.get(k)!=v for k,v in expected.items()):raise ValueError('diagnostic_saved_row_identity')
                for step in ('200','400'):
                    value=row['logits'+step];cut=contract['heads'][step]['cal_cut']
                    if type(value) not in (int,float) or not math.isfinite(value):raise ValueError('diagnostic_saved_logit_finite')
                    if type(row['above_cut'+step]) is not bool or row['above_cut'+step]!=(value>cut) or abs(row['margins'+step]-(value-cut))>1e-9:raise ValueError('diagnostic_saved_fixed_cut_margin')
                    key='positive' if label else 'negative';stats[step][key]+=int(value>0)
                    if label:
                        stats[step]['positive_min']=min(stats[step]['positive_min'],value);stats[step]['positive_max']=max(stats[step]['positive_max'],value)
                    else:stats[step]['negative_max']=max(stats[step]['negative_max'],value)
                count+=1
        if stream.readline():raise ValueError('diagnostic_extra_saved_rows')
    for step,observed in stats.items():
        for kind,wanted in contract['heads'][step]['expected_logit0_counts'].items():
            if observed[kind]!=wanted:mismatches.append({'head':step,'check':'logit0_'+kind,'expected':wanted,'observed':observed[kind]})
        for key,wanted in contract['heads'][step]['expected_available_extrema'].items():
            if abs(observed[key]-wanted)>0.001:mismatches.append({'head':step,'check':key,'expected':wanted,'observed':observed[key],'absolute_tolerance':0.001})
    if (count!=33259 or summary.get('rows_per_head')!={'200':33259,'400':33259} or summary.get('row_head_views')!=66518
            or summary.get('feature_read_bytes')!=544915456 or summary.get('midpoint',{}).get('rows_per_head')!={'200':16630,'400':16630}
            or any(summary.get(k)!=0 for k in ('new_optimizer_updates','new_7B_loads','new_backbone_forwards','DEV_model_inference_rows'))):raise ValueError('diagnostic_saved_budget_midpoint')
    if json.loads((output/'diagnostic-result.json').read_text(encoding='utf-8'))!=summary:raise ValueError('diagnostic_saved_summary_binding')
    return {'state':'verified_saved_rows' if not mismatches else 'preserved_numerical_mismatch_no_interpretation','rows':count,'observed':stats,'mismatch_details':mismatches,'model_or_feature_rereads':0}


def run(request, manifest, runtime_folder, *, trusted_library_roots=()):
    """Child only, after namespace/native/seccomp proof; never invoked by parent."""
    if (os.environ.get("CUDA_VISIBLE_DEVICES") != "-1" or not sys.dont_write_bytecode
            or request.get("phase") != "diagnostic" or request.get("device") != "cpu"
            or manifest.get("isolation_scope") != "external_os_isolation"):
        raise ValueError("diagnostic_CPU_OS_boundary_required")
    runtime,stage,output = (_path(runtime_folder),_path(manifest["stage_root"]),_path(manifest["output_dir"]))
    source,source_files = _verify_source(manifest)
    if set(manifest["file_hashes"]) != {ENTRYPOINT} or source != stage / "source" or runtime == stage or _under(runtime,{source,output}):
        raise ValueError("diagnostic_layout_invalid")
    if not output.is_dir() or any(output.iterdir()):raise ValueError("diagnostic_output_not_fresh")
    assets={};readonly=[];pins={}
    for ref in manifest["readonly_assets"]:
        path=_path(ref["path"])
        if ref["name"] in assets or not path.is_file() or path.stat().st_size != ref["bytes"]:raise ValueError("diagnostic_exact_asset")
        if not ref["name"].startswith("feature_") and _hash(path) != ref["sha256"]:raise ValueError("diagnostic_small_asset_SHA")
        assets[ref["name"]]=str(path);readonly.append(path);pins[ref["name"]]=ref
    if set(assets) != {"normalized_metadata","checkpoint200","checkpoint400",*[f"feature_{i:03d}" for i in range(56)]}:raise ValueError("diagnostic_exact59_assets")
    metadata=json.loads(Path(assets.pop("normalized_metadata")).read_text(encoding="utf-8"))
    contract=request["contract"]
    groups=metadata["feature_rows"]
    if metadata["contract_SHA"] != hashlib.sha256(_canonical(contract).encode()).hexdigest():raise ValueError("diagnostic_contract_metadata_binding")
    count=positive=0;GT=set()
    for i,group in enumerate(groups):
        required={"feature_alias","global_row_start","row_count","labels","source_sample_ids","original_role","original_GT_indices"}
        if (set(group)!=required or group["feature_alias"]!=f"feature_{i:03d}" or group["global_row_start"]!=count
                or group["row_count"]!=len(group["labels"]) or group["row_count"]*16384!=pins[group["feature_alias"]]["bytes"]
                or group["original_role"]!=("REF" if i==0 else "TRAIN")
                or any(len(group[k])!=group["row_count"] for k in ("source_sample_ids","original_GT_indices"))):raise ValueError("diagnostic_normalized_group")
        for label,sample,gt in zip(group["labels"],group["source_sample_ids"],group["original_GT_indices"]):
            if type(label) is not bool or not re.fullmatch(r"[a-f0-9]{64}",sample) or (label and (type(gt) is not int or not 0<=gt<=3)) or (not label and gt is not None):raise ValueError("diagnostic_original_identity")
            if label:positive+=1;GT.add((sample,gt))
        count+=group["row_count"]
    if len(groups)!=56 or count!=33259 or positive!=2795 or len(GT)!=56:raise ValueError("diagnostic_original_counts")
    if sum(pins[f"feature_{i:03d}"]["bytes"] for i in range(56))!=544915456:raise ValueError("diagnostic_feature_byte_budget")
    _install_audit(source_root=source,source_files=source_files,input_files=(),readonly_files=tuple(readonly),output_root=output,runtime_root=runtime,trusted_library_roots=trusted_library_roots)
    spec=importlib.util.spec_from_file_location("isolated_originalTRAIN_diagnostic",source/ENTRYPOINT)
    module=importlib.util.module_from_spec(spec);sys.modules[spec.name]=module
    spec.loader.exec_module(module)
    if not callable(getattr(module,"run_diagnostic",None)):raise CandidateFailure("diagnostic_interface_invalid")
    error=None;summary=None
    try:summary=module.run_diagnostic({"contract":contract,"asset_paths":assets,"feature_rows":groups},output)
    except Exception as exc:error=type(exc).__name__
    files={};total=0
    allowed=set(contract["outputs"])
    for file in output.rglob("*"):
        _plain(file)
        if file.is_file():
            if file.parent!=output or file.name not in allowed:raise CandidateFailure("diagnostic_unregistered_output")
            total+=file.stat().st_size
            if total>contract["output_total_bytes_max"]:raise CandidateFailure("diagnostic_output_bound")
            files[file.name]={"path":file.name,"sha256":_hash(file),"bytes":file.stat().st_size}
    ok=error is None and type(summary) is dict and summary.get("state")=="complete_verified_paired_TRAIN_response_diagnostic" and set(files)==allowed
    verification=None
    if error is None and type(summary) is dict and set(files)==allowed:
        try:verification=_verify_saved_rows(output,groups,contract,summary)
        except Exception as exc:error=type(exc).__name__;ok=False
        if verification is not None and verification['state']!='verified_saved_rows':ok=False
    value={"schema_version":1,"phase":"diagnostic","candidate_fingerprint":manifest["candidate_fingerprint"],"runtime_fingerprint":manifest["runtime_fingerprint"],"files":files,"summary":summary,"independent_saved_row_verification":verification,"error_type":error,"ok":ok}
    raw=_canonical(value).encode();mp=output/"output-manifest.json";mp.write_bytes(raw)
    return {"schema_version":1,"ok":ok,"phase":"diagnostic","candidate_fingerprint":manifest["candidate_fingerprint"],"runtime_fingerprint":manifest["runtime_fingerprint"],"output_manifest":{"path":str(mp),"sha256":hashlib.sha256(raw).hexdigest()},"error_code":None if ok else "diagnostic_preserved_failed_or_mismatch"}
