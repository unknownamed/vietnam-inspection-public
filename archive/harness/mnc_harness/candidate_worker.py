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


ENTRYPOINT = "src/algorithm.py"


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


def _verify_samples(request, stage):
    if request.get("device") != "cpu" or request.get("phase") not in {"fit", "predict"}:
        raise ValueError("candidate_cpu_phase_invalid")
    samples = request.get("samples")
    if type(samples) is not list or not samples or len(samples) > 100_000:
        raise ValueError("candidate_samples_invalid")
    fields = {"sample_id", "image_ref", "image_sha256", "width", "height", "image_path"}
    if request["phase"] == "fit":
        fields |= {"is_defect", "boxes"}
    seen = set()
    paths = []
    for sample in samples:
        if type(sample) is not dict or set(sample) != fields or sample["sample_id"] in seen:
            raise ValueError("candidate_samples_invalid")
        seen.add(sample["sample_id"])
        if (not re.fullmatch(r"[0-9a-f]{64}", sample["sample_id"])
                or sample["image_ref"] != sample["image_sha256"]
                or not re.fullmatch(r"[0-9a-f]{64}", sample["image_sha256"])
                or type(sample["width"]) is not int or sample["width"] <= 0
                or type(sample["height"]) is not int or sample["height"] <= 0):
            raise ValueError("candidate_samples_invalid")
        path = _path(sample["image_path"])
        if path != stage / "inputs" / (sample["sample_id"] + ".image") or _hash(path) != sample["image_sha256"]:
            raise ValueError("candidate_staged_image_changed")
        if request["phase"] == "fit" and (type(sample["is_defect"]) is not bool or type(sample["boxes"]) is not list):
            raise ValueError("candidate_train_labels_invalid")
        paths.append(path)
    return tuple(paths)


def _prediction(value):
    if (type(value) is not dict or set(value) != {"image_defective", "boxes"}
            or type(value["image_defective"]) is not bool or type(value["boxes"]) is not list
            or len(value["boxes"]) > 200):
        raise ValueError("candidate_prediction_invalid")
    boxes = []
    for box in value["boxes"]:
        if type(box) is not dict or set(box) != {"x", "y", "width", "height"}:
            raise ValueError("candidate_prediction_invalid")
        if any(type(number) not in (int, float) or not math.isfinite(number) for number in box.values()):
            raise ValueError("candidate_prediction_invalid")
        x, y, width, height = (box[key] for key in ("x", "y", "width", "height"))
        if not (0 <= x < x + width <= 1 and 0 <= y < y + height <= 1):
            raise ValueError("candidate_prediction_invalid")
        boxes.append(dict(box))
    return {"image_defective": value["image_defective"], "boxes": boxes}


def _write_json(path, value):
    with path.open("x", encoding="utf-8") as stream:
        stream.write(_canonical(value))


def _artifact_files(value, output):
    if type(value) is not dict or not 0 < len(value) <= 64:
        raise ValueError("candidate_fit_artifacts_invalid")
    result = {}
    seen = set()
    for name, file in value.items():
        if not isinstance(name, str) or not re.fullmatch(r"[a-zA-Z][a-zA-Z0-9_]{0,63}", name):
            raise ValueError("candidate_fit_artifacts_invalid")
        if not isinstance(file, (str, os.PathLike)):
            raise ValueError("candidate_fit_artifacts_invalid")
        path = Path(file)
        path = _path(path if path.is_absolute() else output / path)
        if not path.is_relative_to(output):
            raise CandidateFailure("candidate_security_violation")
        if (not path.is_file() or path.name == "output-manifest.json" or path in seen):
            raise ValueError("candidate_fit_artifacts_invalid")
        seen.add(path)
        result[name] = {"path": path.relative_to(output).as_posix(), "sha256": _hash(path)}
    if {path.resolve() for path in output.rglob("*") if path.is_file()} != seen:
        raise ValueError("candidate_fit_unregistered_output")
    return result


def run(request, manifest, runtime_folder, *, trusted_library_roots=()):
    """Explicit child-only entry point. Never invoke this in the parent process."""
    if os.environ.get("CUDA_VISIBLE_DEVICES") != "-1" or not sys.dont_write_bytecode:
        raise ValueError("candidate_cpu_environment_required")
    if (type(request) is not dict or set(request) != {"schema_version", "phase", "device", "samples", "config", "invocation_id"}
            or request["schema_version"] != 1 or type(request["config"]) is not dict
            or not isinstance(request["invocation_id"], str) or not re.fullmatch(r"[0-9a-f]{32}", request["invocation_id"])
            or manifest.get("schema_version") != 1
            or manifest.get("isolation_scope") not in {"external_os_isolation", "explicit_stdlib_test_boundary"}):
        raise ValueError("candidate_worker_contract_invalid")
    runtime = _path(runtime_folder)
    stage = _path(manifest["stage_root"])
    output = _path(manifest["output_dir"])
    source, source_files = _verify_source(manifest)
    if source != stage / "source" or runtime == stage or _under(runtime, {source, output}):
        raise ValueError("candidate_worker_layout_invalid")
    if not output.is_dir() or any(output.iterdir()):
        raise ValueError("candidate_worker_output_not_fresh")
    input_files = _verify_samples(request, stage)
    readonly_files = []
    config = json.loads(_canonical(request["config"]))
    if "_readonly_assets" in config:
        raise ValueError("candidate_reserved_config_key")
    config["_readonly_assets"] = {}
    for pin in manifest["readonly_assets"]:
        path = _path(pin["path"])
        if _hash(path) != pin["sha256"]:
            raise ValueError("candidate_asset_changed")
        readonly_files.append(path)
        config["_readonly_assets"][pin["name"]] = str(path)
    artifact = manifest["artifact"]
    if request["phase"] == "fit" and artifact is not None:
        raise ValueError("candidate_fit_artifact_forbidden")
    if artifact is not None:
        if type(artifact) is not dict or not artifact:
            raise ValueError("candidate_artifact_invalid")
        converted = {}
        for name, pin in artifact.items():
            path = _path(pin["path"])
            if _hash(path) != pin["sha256"]:
                raise ValueError("candidate_artifact_changed")
            readonly_files.append(path)
            converted[name] = str(path)
        artifact = MappingProxyType(converted)
    _install_audit(source_root=source, source_files=source_files, input_files=input_files,
                   readonly_files=tuple(readonly_files), output_root=output, runtime_root=runtime,
                   trusted_library_roots=trusted_library_roots)
    # Audit is active before candidate module top-level code can run.
    sys.path[:0] = [str(source / "src"), str(source)]
    spec = importlib.util.spec_from_file_location("isolated_candidate_algorithm", source / ENTRYPOINT)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    try:
        spec.loader.exec_module(module)
    except PermissionError:
        raise CandidateFailure("candidate_security_violation") from None
    except OSError:
        raise CandidateFailure("candidate_io_failure") from None
    except Exception:
        raise CandidateFailure("candidate_import_failed") from None
    phase = request["phase"]
    if phase == "fit":
        if not callable(getattr(module, "fit", None)):
            raise CandidateFailure("candidate_interface_invalid")
        samples = tuple(MappingProxyType(dict(sample)) for sample in request["samples"])
        try:
            fitted = module.fit(samples, output, config)
        except PermissionError:
            raise CandidateFailure("candidate_security_violation") from None
        except OSError:
            raise CandidateFailure("candidate_io_failure") from None
        except Exception:
            raise CandidateFailure("candidate_fit_failed") from None
        try:
            files = _artifact_files(fitted, output)
        except (ValueError, TypeError):
            raise CandidateFailure("candidate_interface_invalid") from None
        value = {"schema_version": 1, "phase": phase, "candidate_fingerprint": manifest["candidate_fingerprint"],
                 "runtime_fingerprint": manifest["runtime_fingerprint"], "files": files}
    else:
        if not callable(getattr(module, "predict", None)):
            raise CandidateFailure("candidate_interface_invalid")
        predictions = {}
        for sample in request["samples"]:
            try:
                predicted = module.predict(Path(sample["image_path"]), artifact, config)
            except PermissionError:
                raise CandidateFailure("candidate_security_violation") from None
            except OSError:
                raise CandidateFailure("candidate_io_failure") from None
            except Exception:
                predictions[sample["sample_id"]] = {"image_defective": None, "boxes": [], "error": "candidate_predict_failed"}
                continue
            try:
                predictions[sample["sample_id"]] = _prediction(predicted)
            except (ValueError, TypeError):
                predictions[sample["sample_id"]] = {"image_defective": None, "boxes": [], "error": "candidate_interface_invalid"}
        predictions_path = output / "predictions.json"
        _write_json(predictions_path, predictions)
        value = {"schema_version": 1, "phase": phase, "candidate_fingerprint": manifest["candidate_fingerprint"],
                 "runtime_fingerprint": manifest["runtime_fingerprint"],
                 "predictions": {"path": predictions_path.name, "sha256": _hash(predictions_path)}}
    _verify_source(manifest)
    for path in input_files:
        expected = next(sample["image_sha256"] for sample in request["samples"] if Path(sample["image_path"]) == path)
        if _hash(path) != expected:
            raise ValueError("candidate_staged_image_changed")
    for pin in manifest["readonly_assets"]:
        if _hash(Path(pin["path"])) != pin["sha256"]:
            raise ValueError("candidate_asset_changed")
    if manifest["artifact"] is not None:
        for pin in manifest["artifact"].values():
            if _hash(Path(pin["path"])) != pin["sha256"]:
                raise ValueError("candidate_artifact_changed")
    output_manifest = output / "output-manifest.json"
    _write_json(output_manifest, value)
    return {"schema_version": 1, "ok": True, "phase": phase, "candidate_fingerprint": manifest["candidate_fingerprint"],
            "runtime_fingerprint": manifest["runtime_fingerprint"],
            "output_manifest": {"path": str(output_manifest), "sha256": _hash(output_manifest)}, "error_code": None}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("request", "manifest", "output"):
        parser.add_argument("--" + name, required=True, type=Path)
    args = parser.parse_args()
    request = manifest = None
    try:
        request = json.loads(args.request.read_bytes())
        manifest = json.loads(args.manifest.read_bytes())
        if args.output.exists():
            return 1
        result = run(request, manifest, args.output.parent)
        _write_json(args.output, result)
    except Exception as error:
        # Finite codes only; raw candidate exception text never leaves this child.
        if request is None or manifest is None:
            return 1
        code = error.code if isinstance(error, CandidateFailure) else "candidate_security_violation" if isinstance(error, PermissionError) else "candidate_worker_contract_failed"
        result = {"schema_version": 1, "ok": False, "phase": request.get("phase"),
                  "candidate_fingerprint": manifest.get("candidate_fingerprint"),
                  "runtime_fingerprint": manifest.get("runtime_fingerprint"),
                  "output_manifest": None, "error_code": code}
        try:
            _write_json(args.output, result)
        except Exception:
            return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
