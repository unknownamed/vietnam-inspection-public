"""Opt-in CPU candidate bridge; candidate Python is never imported here.

The private Windows Job bounds resources/lifetime. The child's Python audit
policy is a defense against accidental authority expansion, not a malicious
native-code sandbox. Real candidate use requires an externally enforced isolation
provider; explicit standard-library test candidates use the test-only scope.
"""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
import hashlib
import json
from pathlib import Path
import re
import shutil
from typing import Literal, Mapping, Protocol
from uuid import uuid4

from .candidates import CandidateSnapshot, CandidateStore, _plain, canonical, sha256
from .development_data import DevelopmentDataPolicy, DevelopmentDataset, load_development_dataset
from .evaluation import EvaluationPrediction, ExpectedCounts, NormalizedBox, match_boxes
from .experiments import (ArtifactFile, EvaluationOutcome, FrozenEvaluationBinding, PhaseOutcome,
                          TokenUsage, TrainingArtifact, TrainingOutcome)
from .process_runner import CpuWorkerExecutor, WorkerExecutionError, _json_bytes
from .research import ExecutionPaused, ProviderFailure


ENTRYPOINT = "src/algorithm.py"
WORKER_MODULE = "mnc_harness.candidate_worker"
# Updated only alongside reviewed worker source; construction performs no I/O.
WORKER_SOURCE_SHA256 = "8ede9799bae395aa40f4310d177759e1b5b2e19279da97bedcd6a175a0386f19"
IMPLEMENTATION_FILES = frozenset({"candidate_runtime.py", "candidate_worker.py", "candidates.py", "experiments.py",
                                  "evaluation.py", "development_data.py", "process_runner.py"})
EVALUATION_CONTRACT_FINGERPRINT = sha256(canonical({
    "contract": "registered_exposed_dev_v1", "coordinate_system": "normalized_xywh",
    "iou_threshold": .5, "matching": "maximum_cardinality_one_to_one_class_agnostic_v1",
    "incomplete_metrics": None, "candidate_controls_scoring": False,
}).encode())
ZERO_LOCAL_TOKEN_USAGE = TokenUsage(input_tokens=0, output_tokens=0)


@dataclass(frozen=True)
class _ScoringRegion:
    # Diagnostic GroundTruthBox has positive-only source IDs; SoliDAIR's native
    # class 0 must stay 0. The shared class-agnostic matcher only needs .box.
    box: NormalizedBox


@dataclass(frozen=True, kw_only=True)
class CandidateIsolationBoundary:
    """Static capability of a server-owned enforcement provider, not approval."""

    mechanism: Literal["external_os_isolation", "explicit_stdlib_test_boundary"]
    evidence_ref: str

    def __post_init__(self):
        if self.mechanism not in ("external_os_isolation", "explicit_stdlib_test_boundary") or not self.evidence_ref:
            raise ValueError("candidate_isolation_boundary_invalid")


@dataclass(frozen=True, kw_only=True)
class IsolatedWorkerOutcome:
    result: dict
    cleanup_verified: bool | None
    receipt_path: Path | None


class CandidateIsolatingExecutor(Protocol):
    """Trusted OS enforcement extension, separate from resource accounting.

    The provider validates fixed worker/paths and enforces a filesystem allowlist,
    read-only source/input/assets, no credentials/network/process creation, and
    cleanup. ``cpu_executor`` alone supplies resource/lifecycle limits only.
    Test providers explicitly declare the synthetic stdlib mechanism.
    """

    boundary: CandidateIsolationBoundary
    configuration_fingerprint: str

    def execute(self, request: dict, manifest: dict, *, cpu_executor: CpuWorkerExecutor) -> IsolatedWorkerOutcome: ...

    def verify_cleanup_receipt(self, path: Path, *, request_sha256: str,
                               manifest_sha256: str, cpu_executor: CpuWorkerExecutor) -> bool | None: ...


class CandidateRuntimeFailure(ProviderFailure):
    """Sanitized failure with an optional parent-produced incomplete DEV report."""

    def __init__(self, code, *, consumed_tokens=0, cleanup_verified=None, receipt_path=None, report=None):
        super().__init__(code, consumed_tokens=consumed_tokens, cleanup_verified=cleanup_verified, receipt_path=receipt_path)
        self.report = json.loads(canonical(report)) if report is not None else None


def _combined_cleanup(*values):
    if any(value is False for value in values):
        return False
    return True if all(value is True for value in values) else None


def _role_fingerprint(dataset: DevelopmentDataset, role: str) -> str:
    inputs = dataset.model_inputs(role)
    return sha256(canonical({"manifest_sha256": dataset.manifest_sha256, "role": role,
                             "samples": [item.model_dump(mode="json") for item in inputs]}).encode())


def binding_from_development_manifest(
    manifest_path: str | Path, *, policy: DevelopmentDataPolicy | None = None,
    runtime_fingerprint: str | None = None,
) -> FrozenEvaluationBinding:
    """Explicit metadata registration; no source import/image read/process spawn."""
    dataset = load_development_dataset(manifest_path, policy=policy)
    dev = next(count for count in dataset.manifest.expected_counts if count.role == "DEV")
    return FrozenEvaluationBinding(
        data_fingerprint=_role_fingerprint(dataset, "DEV"),
        evaluation_contract_fingerprint=EVALUATION_CONTRACT_FINGERPRINT,
        expected_counts=ExpectedCounts(**dev.model_dump(exclude={"role"})),
        sample_ids=tuple(item.sample_id for item in dataset.model_inputs("DEV")),
        registration_ref=str(dataset.manifest_path),
        training_data_ref=str(dataset.manifest_path) + "#TRAIN",
        training_data_fingerprint=_role_fingerprint(dataset, "TRAIN"),
        runtime_fingerprint=runtime_fingerprint,
    )


def _hash_file(path: Path) -> str:
    _plain(path)
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def inspect_runtime_implementation() -> tuple[ArtifactFile, ...]:
    """Explicit read-only server-code registration; never imports candidates."""
    root = Path(__file__).absolute().parent
    return tuple(ArtifactFile(path=root / name, sha256=_hash_file(root / name)) for name in sorted(IMPLEMENTATION_FILES))


def _verify_snapshot(snapshot: CandidateSnapshot):
    CandidateStore(snapshot.manifest_path.parent.parent).verify(snapshot)
    if ENTRYPOINT not in snapshot.file_hashes:
        raise ValueError("candidate_entrypoint_missing")


def _clean_owned_directory(directory: Path, parent: Path, *, remove_root: bool):
    """Verify an exact parent-owned target before recursive deletion."""
    _plain(directory)
    if directory.absolute().parent != parent.absolute() or directory.resolve().parent != parent.resolve():
        raise ValueError("candidate_cleanup_ownership_changed")
    if not directory.exists():
        return
    for child in directory.rglob("*"):
        _plain(child)
        if not child.resolve().is_relative_to(directory.resolve()):
            raise ValueError("candidate_cleanup_ownership_changed")
    if remove_root:
        shutil.rmtree(directory)
    else:
        for child in directory.iterdir():
            if child.is_dir():
                shutil.rmtree(child)
            else:
                child.unlink()


class CandidateCpuRuntime:
    """Application-owned providers for ExperimentPipeline; inert by default."""

    def __init__(
        self, manifest_path: str | Path, runtime_root: Path, *,
        policy: DevelopmentDataPolicy | None = None, execution_enabled: bool = False,
        isolating_executor: CandidateIsolatingExecutor | None = None, config: Mapping | None = None,
        readonly_assets: tuple[ArtifactFile, ...] = (), python_executable: Path | None = None,
        python_executable_sha256: str | None = None,
        implementation_pins: tuple[ArtifactFile, ...] = (),
        require_ml: bool = False,
        timeout_seconds: float = 180, memory_limit_mb: int = 8192,
    ):
        if type(execution_enabled) is not bool:
            raise ValueError("candidate_execution_enabled_invalid")
        self.manifest_path = Path(manifest_path).absolute()
        self.runtime_root = Path(runtime_root).absolute()
        self.policy = policy or DevelopmentDataPolicy()
        self.execution_enabled = execution_enabled
        self.isolating_executor = isolating_executor
        self.last_worker_receipt_path = None
        # A private canonical copy prevents caller mutation during a job.
        self._config_json = canonical(dict(config or {}))
        if len(self._config_json.encode()) > 128_000:
            raise ValueError("candidate_config_too_large")
        self.readonly_assets = tuple(readonly_assets)
        self.python_executable_sha256 = python_executable_sha256
        self.implementation_pins = tuple(implementation_pins)
        if type(require_ml) is not bool:
            raise ValueError("candidate_ml_requirement_invalid")
        self.require_ml = require_ml
        self._active_execution = None
        self.executor = CpuWorkerExecutor(
            self.runtime_root / "workers", python_executable=python_executable,
            execution_enabled=execution_enabled, timeout_seconds=timeout_seconds,
            memory_limit_mb=memory_limit_mb, worker_module=WORKER_MODULE, max_cpu_threads=4,
        )
        self._registered_configuration = self._configuration()
        self._fingerprint = sha256(self._registered_configuration.encode())

    def _configuration(self):
        provider = self.isolating_executor
        boundary = getattr(provider, "boundary", None)
        return canonical({
            "schema_version": 1, "worker_module": self.executor.worker_module,
            "runtime_root": str(self.runtime_root), "executor_root": str(self.executor.runtime_root),
            "worker_source_sha256": WORKER_SOURCE_SHA256,
            "python_executable": str(self.executor.python_executable),
            "python_executable_sha256": self.python_executable_sha256,
            "timeout_seconds": self.executor.timeout_seconds, "memory_limit_mb": self.executor.memory_limit_mb,
            "max_output_bytes": self.executor.max_output_bytes, "max_cpu_threads": self.executor.max_cpu_threads,
            "module_search_paths": list(map(str, self.executor.module_search_paths)),
            "config": self._config_json, "policy": self.policy.model_dump(mode="json"),
            "readonly_assets": [{"path": str(pin.path), "sha256": pin.sha256} for pin in self.readonly_assets],
            "implementation_pins": [{"path": str(pin.path), "sha256": pin.sha256} for pin in self.implementation_pins],
            "require_ml": self.require_ml,
            "isolation_provider": type(provider).__module__ + "." + type(provider).__qualname__,
            "isolation_mechanism": boundary.mechanism if isinstance(boundary, CandidateIsolationBoundary) else None,
            "isolation_evidence_ref": boundary.evidence_ref if isinstance(boundary, CandidateIsolationBoundary) else None,
            "isolation_configuration_fingerprint": getattr(provider, "configuration_fingerprint", None),
        })

    @property
    def fingerprint(self):
        """Cached runtime configuration identity; pure and safe in readiness."""
        return self._fingerprint

    def readiness(self) -> dict:
        """Inspect static wiring; no filesystem, process or provider execution."""
        provider = self.isolating_executor
        boundary = getattr(provider, "boundary", None)
        provider_pin = getattr(provider, "configuration_fingerprint", None)
        connected = (isinstance(boundary, CandidateIsolationBoundary) and callable(getattr(provider, "execute", None))
                     and isinstance(provider_pin, str) and re.fullmatch(r"[0-9a-f]{64}", provider_pin) is not None)
        if connected and boundary.mechanism == "external_os_isolation":
            connected = callable(getattr(provider, "verify_cleanup_receipt", None))
        unchanged = self._configuration() == self._registered_configuration
        interpreter_pinned = (connected and boundary.mechanism == "explicit_stdlib_test_boundary"
                              or isinstance(self.python_executable_sha256, str) and re.fullmatch(r"[0-9a-f]{64}", self.python_executable_sha256) is not None)
        implementation_pinned = ({pin.path.name for pin in self.implementation_pins} == IMPLEMENTATION_FILES
                                 and len(self.implementation_pins) == len(IMPLEMENTATION_FILES)
                                 and all(pin.path.parent == Path(__file__).absolute().parent for pin in self.implementation_pins))
        probe = getattr(provider, "readiness", None)
        provider_status = None
        if callable(probe):
            try:
                provider_status = probe()
            except Exception:
                provider_status = {}
            unchanged = unchanged and type(provider_status) is dict and provider_status.get("ready") is True
        ml_registered = (type(provider_status) is dict and provider_status.get("ready") is True
                         and provider_status.get("ml_runtime_registered") is True)
        ml_ready = not self.require_ml or ml_registered
        return {"ready": self.execution_enabled and connected and unchanged and interpreter_pinned and implementation_pinned and ml_ready,
                "execution_enabled": self.execution_enabled,
                "ml_required": self.require_ml, "ml_runtime_registered": ml_registered,
                "isolation_connected": connected,
                "isolation_mechanism": boundary.mechanism if connected else None,
                "reason": "execution_paused" if not self.execution_enabled else "isolation_missing" if not connected
                else "runtime_configuration_changed" if not unchanged else "interpreter_pin_missing" if not interpreter_pinned
                else "implementation_pins_missing" if not implementation_pinned
                else "ml_runtime_missing" if not ml_ready else "ready"}

    def _require_enabled(self):
        if not self.execution_enabled:
            raise ExecutionPaused("후보 CPU 실행이 보류되어 있습니다.")
        if not self.readiness()["isolation_connected"]:
            raise ProviderFailure("candidate_isolation_unregistered", consumed_tokens=0, cleanup_verified=True)
        if self.executor.worker_module != WORKER_MODULE or self.executor.max_cpu_threads != 4:
            raise ProviderFailure("candidate_worker_configuration_changed", consumed_tokens=0, cleanup_verified=True)
        if self.isolating_executor.boundary.mechanism == "explicit_stdlib_test_boundary" and self.readonly_assets:
            raise ProviderFailure("candidate_test_scope_assets_forbidden", consumed_tokens=0, cleanup_verified=True)
        if not self.readiness()["ready"]:
            raise ProviderFailure("candidate_runtime_configuration_changed", consumed_tokens=0, cleanup_verified=True)
        if _hash_file(Path(__file__).with_name("candidate_worker.py")) != WORKER_SOURCE_SHA256:
            raise ProviderFailure("candidate_worker_source_changed", consumed_tokens=0, cleanup_verified=True)
        if self.python_executable_sha256 is not None and _hash_file(self.executor.python_executable) != self.python_executable_sha256:
            raise ProviderFailure("candidate_python_executable_changed", consumed_tokens=0, cleanup_verified=True)
        if any(_hash_file(pin.path) != pin.sha256 for pin in self.implementation_pins):
            raise ProviderFailure("candidate_runtime_implementation_changed", consumed_tokens=0, cleanup_verified=True)

    def _dataset(self, binding: FrozenEvaluationBinding) -> DevelopmentDataset:
        dataset = load_development_dataset(self.manifest_path, policy=self.policy)
        expected = binding_from_development_manifest(self.manifest_path, policy=self.policy, runtime_fingerprint=self.fingerprint)
        if binding != expected:
            raise ValueError("candidate_development_binding_changed")
        return dataset

    def validator(self, snapshot: CandidateSnapshot, binding: FrozenEvaluationBinding) -> PhaseOutcome:
        """Only static pins/contracts; never executes candidate module top level."""
        self._require_enabled()
        try:
            _verify_snapshot(snapshot)
            self._dataset(binding)
        except (ValueError, OSError):
            raise ProviderFailure("candidate_static_validation_failed", consumed_tokens=0, cleanup_verified=True) from None
        return PhaseOutcome(usage=ZERO_LOCAL_TOKEN_USAGE, cleanup_verified=True)

    def _stage(self, dataset: DevelopmentDataset, snapshot: CandidateSnapshot, role: str) -> tuple[Path, list[dict]]:
        staging_parent = self.runtime_root / "staging"
        _plain(staging_parent)
        staging_parent.mkdir(parents=True, exist_ok=True)
        stage = staging_parent / str(uuid4())
        stage.mkdir(exist_ok=False)
        try:
            source = stage / "source"
            for relative, pin in snapshot.file_hashes.items():
                original = snapshot.workspace / relative
                raw = original.read_bytes()
                if sha256(raw) != pin:
                    raise ValueError("candidate_artifact_changed")
                destination = source / relative
                destination.parent.mkdir(parents=True, exist_ok=True)
                destination.write_bytes(raw)
            images = stage / "inputs"
            images.mkdir()
            samples = []
            labels = {label.sample_id: label for label in dataset.trusted_labels("TRAIN")} if role == "TRAIN" else {}
            for descriptor in sorted(dataset.model_inputs(role), key=lambda item: item.sample_id):
                destination = images / (descriptor.sample_id + ".image")
                destination.write_bytes(dataset.read_model_image(descriptor.sample_id))
                sample = descriptor.model_dump(mode="json")
                sample["image_path"] = str(destination)
                if role == "TRAIN":
                    label = labels[descriptor.sample_id]
                    # TRAIN labels only. Native filenames/annotations/group history
                    # are not needed by a trainer and never cross this boundary.
                    sample["is_defect"] = label.is_defect
                    sample["boxes"] = [{"source_class": box.source_class,
                                        "box": box.normalized_box().model_dump()} for box in label.boxes]
                samples.append(sample)
            return stage, samples
        except BaseException:
            try:
                _clean_owned_directory(stage, staging_parent, remove_root=True)
            except (OSError, ValueError):
                raise ProviderFailure("candidate_staging_cleanup_unverified", consumed_tokens=0, cleanup_verified=False) from None
            raise

    def _assets(self) -> list[dict]:
        result = []
        for index, pin in enumerate(self.readonly_assets):
            protected = {"test", "qualification", "final_test", "locked_test", "label", "labels", "ground_truth",
                         "credential", "credentials", "secret", "secrets", "password", "passwords", "tokens"}
            names = {part.casefold() for part in pin.path.parts} | {pin.path.stem.casefold()}
            if names & protected or pin.path.name.casefold() in {".env", "auth.json"}:
                raise ValueError("candidate_readonly_asset_protected")
            if _hash_file(pin.path) != pin.sha256:
                raise ValueError("candidate_readonly_asset_changed")
            result.append({"name": f"asset_{index}", "path": str(pin.path), "sha256": pin.sha256})
        return result

    def _cleanup_evidence(self) -> bool | None:
        path = self.last_worker_receipt_path or self.executor.last_receipt_path
        if path is None or self._active_execution is None or not path.is_file():
            return None
        try:
            _plain(path)
            if (self.executor.last_receipt_path is None or path != self.executor.last_receipt_path
                    or path.name != "receipt.json" or path.resolve().parent.parent != self.executor.runtime_root.resolve()
                    or path.stat().st_size > 65_536):
                return None
            provider = self.isolating_executor
            if provider.boundary.mechanism == "external_os_isolation":
                verify = getattr(provider, "verify_cleanup_receipt", None)
                if not callable(verify):
                    return None
                try:
                    verdict = verify(path, request_sha256=self._active_execution["request_sha256"],
                                     manifest_sha256=self._active_execution["manifest_sha256"],
                                     cpu_executor=self.executor)
                except Exception:
                    return None
                return verdict if type(verdict) is bool else None
            value = json.loads(path.read_bytes())
            if any(value.get(key) != expected for key, expected in (
                ("run_id", path.parent.name), ("cwd", str(path.parent)), ("worker_module", WORKER_MODULE),
                ("device", "cpu"), ("max_cpu_threads", 4), ("process_group", "private_windows_job"),
                ("breakaway_allowed", False),
                ("job_assigned_before_resume", True), ("request_sha256", self._active_execution["request_sha256"]),
                ("manifest_sha256", self._active_execution["manifest_sha256"]),
            )) or not isinstance(value.get("owner_sid"), str) or not value["owner_sid"].startswith("S-1-"):
                return None
            if (value.get("breakaway_allowed") is not False or value.get("job_assigned_before_resume") is not True
                    or type(value.get("pid")) is not int or value["pid"] <= 0
                    or type(value.get("process_created_filetime")) is not int or value["process_created_filetime"] <= 0):
                return None
            if value.get("cleanup_verified") is False or value.get("payload_cleanup_verified") is False:
                return False
            if type(value.get("remaining_processes")) is int and value["remaining_processes"] > 0:
                return False
            if (value.get("cleanup_verified") is True and type(value.get("remaining_processes")) is int and value.get("remaining_processes") == 0
                    and value.get("payload_cleanup_verified") is True):
                return True
            return None
        except (ValueError, OSError):
            return None

    def _run(self, snapshot, stage, samples, phase, output_dir, artifact):
        artifact_mapping = self._artifact_mapping(artifact, snapshot) if artifact is not None else None
        manifest = {"schema_version": 1, "source_root": str(stage / "source"),
                    "file_hashes": dict(snapshot.file_hashes), "candidate_fingerprint": snapshot.fingerprint,
                    "entrypoint": ENTRYPOINT, "output_dir": str(output_dir), "stage_root": str(stage),
                    "readonly_assets": self._assets(), "artifact": artifact_mapping,
                    "isolation_scope": self.isolating_executor.boundary.mechanism,
                    "runtime_fingerprint": self.fingerprint}
        request = {"schema_version": 1, "phase": phase, "device": "cpu", "samples": samples,
                   "config": json.loads(self._config_json), "invocation_id": uuid4().hex}
        self._active_execution = {"request_sha256": sha256(_json_bytes(request)), "manifest_sha256": sha256(_json_bytes(manifest))}
        self.last_worker_receipt_path = None
        self.executor.last_receipt_path = None
        try:
            outcome = self.isolating_executor.execute(request, manifest, cpu_executor=self.executor)
        except WorkerExecutionError as error:
            if self.isolating_executor.boundary.mechanism == "external_os_isolation":
                raise CandidateRuntimeFailure(error.code, cleanup_verified=None, receipt_path=error.receipt_path) from None
            raise
        except ProviderFailure as error:
            raise CandidateRuntimeFailure(error.code, consumed_tokens=error.consumed_tokens,
                                          cleanup_verified=_combined_cleanup(error.cleanup_verified, self._cleanup_evidence()),
                                          receipt_path=error.receipt_path, report=getattr(error, "report", None)) from None
        except Exception:
            raise ProviderFailure("candidate_isolation_exception", consumed_tokens=0, cleanup_verified=None) from None
        if not isinstance(outcome, IsolatedWorkerOutcome):
            raise ProviderFailure("candidate_isolation_response_invalid", consumed_tokens=0, cleanup_verified=None)
        self.last_worker_receipt_path = outcome.receipt_path
        result = outcome.result
        combined_cleanup = _combined_cleanup(outcome.cleanup_verified, self._cleanup_evidence())
        if combined_cleanup is not True:
            raise ProviderFailure("candidate_worker_cleanup_unverified", consumed_tokens=0,
                                  cleanup_verified=combined_cleanup)
        self._require_enabled()
        _verify_snapshot(snapshot)
        self._assets()
        if artifact is not None:
            artifact.verify()
        if (type(result) is not dict or set(result) != {"schema_version", "ok", "phase", "candidate_fingerprint", "runtime_fingerprint", "output_manifest", "error_code"}
                or result["schema_version"] != 1 or result["phase"] != phase
                or result["candidate_fingerprint"] != snapshot.fingerprint or result["runtime_fingerprint"] != self.fingerprint):
            raise ValueError("candidate_worker_response_invalid")
        if result["ok"] is not True:
            code = result["error_code"]
            allowed = {"candidate_fit_failed", "candidate_predict_failed", "candidate_interface_invalid", "candidate_import_failed",
                       "candidate_security_violation", "candidate_worker_contract_failed", "candidate_io_failure"}
            raise CandidateRuntimeFailure(code if code in allowed else "candidate_worker_response_invalid", cleanup_verified=True)
        pin = result["output_manifest"]
        if type(pin) is not dict or set(pin) != {"path", "sha256"}:
            raise ValueError("candidate_output_manifest_invalid")
        manifest_path = Path(pin["path"]).absolute()
        if manifest_path != output_dir / "output-manifest.json" or _hash_file(manifest_path) != pin["sha256"]:
            raise ValueError("candidate_output_manifest_changed")
        if manifest_path.stat().st_size > 2_000_000:
            raise ValueError("candidate_output_manifest_too_large")
        value = json.loads(manifest_path.read_bytes())
        if (type(value) is not dict or value.get("schema_version") != 1 or value.get("phase") != phase
                or value.get("candidate_fingerprint") != snapshot.fingerprint or value.get("runtime_fingerprint") != self.fingerprint):
            raise ValueError("candidate_output_manifest_invalid")
        return value

    def _artifact_mapping(self, artifact: TrainingArtifact, snapshot: CandidateSnapshot) -> dict:
        artifact.verify()
        manifests = [pin for pin in artifact.files if pin.path.name == "output-manifest.json"]
        if len(manifests) != 1 or manifests[0].path.stat().st_size > 2_000_000:
            raise ValueError("candidate_training_manifest_missing")
        value = json.loads(manifests[0].path.read_bytes())
        root = manifests[0].path.parent
        files = value.get("files")
        if (value.get("phase") != "fit" or type(files) is not dict or not files
                or value.get("runtime_fingerprint") != self.fingerprint
                or value.get("candidate_fingerprint") != snapshot.fingerprint):
            raise ValueError("candidate_training_manifest_invalid")
        mapping = {}
        for name, record in files.items():
            if type(name) is not str or type(record) is not dict or set(record) != {"path", "sha256"}:
                raise ValueError("candidate_training_manifest_invalid")
            path = (root / record["path"]).absolute()
            if not path.resolve().is_relative_to(root.resolve()) or _hash_file(path) != record["sha256"]:
                raise ValueError("candidate_training_artifact_changed")
            mapping[name] = {"path": str(path), "sha256": record["sha256"]}
        if {str(pin.path) for pin in artifact.files} != {str(root / "output-manifest.json"), *(entry["path"] for entry in mapping.values())}:
            raise ValueError("candidate_training_artifact_membership_changed")
        return mapping

    def trainer(self, snapshot: CandidateSnapshot, binding: FrozenEvaluationBinding, output_dir: Path) -> TrainingOutcome:
        self._require_enabled()
        stage = None
        output = Path(output_dir).absolute()
        cleanup = True
        succeeded = False
        observed_tokens = 0
        try:
            _verify_snapshot(snapshot)
            dataset = self._dataset(binding)
            _plain(output)
            if not output.is_dir() or any(output.iterdir()) or output.is_relative_to(self.runtime_root):
                raise ValueError("candidate_training_output_not_exclusive")
            if output.is_relative_to(snapshot.workspace) or snapshot.workspace.is_relative_to(output):
                raise ValueError("candidate_training_output_overlaps_source")
            image_root = dataset.manifest.image_root
            image_root = (image_root if image_root.is_absolute() else dataset.manifest_path.parent / image_root).resolve()
            if (output.resolve().is_relative_to(image_root)
                    or output.resolve().is_relative_to(snapshot.manifest_path.parent.parent.resolve())
                    or any(output.resolve().is_relative_to(pin.path.parent.resolve()) for pin in self.readonly_assets)):
                raise ValueError("candidate_training_output_overlaps_readonly_source")
            stage, samples = self._stage(dataset, snapshot, "TRAIN")
            value = self._run(snapshot, stage, samples, "fit", output, None)
            if set(value) != {"schema_version", "phase", "candidate_fingerprint", "runtime_fingerprint", "files"} or type(value["files"]) is not dict or not value["files"]:
                raise ValueError("candidate_training_manifest_invalid")
            pins = [ArtifactFile(path=output / "output-manifest.json", sha256=_hash_file(output / "output-manifest.json"))]
            for record in value["files"].values():
                path = (output / record["path"]).absolute()
                if not path.resolve().is_relative_to(output.resolve()) or _hash_file(path) != record["sha256"]:
                    raise ValueError("candidate_training_artifact_changed")
                pins.append(ArtifactFile(path=path, sha256=record["sha256"]))
            if {path.resolve() for path in output.rglob("*") if path.is_file()} != {pin.path.resolve() for pin in pins}:
                raise ValueError("candidate_training_unregistered_output")
            artifact = TrainingArtifact(files=tuple(pins), fingerprint=sha256(canonical(sorted(pin.sha256 for pin in pins)).encode()))
            artifact.verify()
            succeeded = True
        except BaseException as error:
            observed_tokens = error.consumed_tokens if isinstance(error, ProviderFailure) else 0
            if isinstance(error, WorkerExecutionError):
                cleanup = self._cleanup_evidence()
            elif isinstance(error, ProviderFailure):
                cleanup = error.cleanup_verified
            if not isinstance(error, Exception):
                raise
            code = error.code if isinstance(error, (WorkerExecutionError, ProviderFailure)) else (
                str(error) if isinstance(error, ValueError) and re.fullmatch(r"[a-z][a-z0-9_]{0,95}", str(error))
                else "candidate_training_infrastructure_failed")
            raise CandidateRuntimeFailure(code, consumed_tokens=observed_tokens, cleanup_verified=cleanup,
                                          receipt_path=self.last_worker_receipt_path or self.executor.last_receipt_path) from None
        finally:
            try:
                if stage is not None:
                    _clean_owned_directory(stage, self.runtime_root / "staging", remove_root=True)
                if not succeeded and output.is_dir() and not any(output == ancestor for ancestor in (self.runtime_root, snapshot.workspace)):
                    # Only a validated exclusive destination can be cleaned.
                    if stage is not None:
                        _clean_owned_directory(output, output.parent, remove_root=False)
            except (OSError, ValueError):
                raise ProviderFailure("candidate_staging_cleanup_unverified", consumed_tokens=observed_tokens, cleanup_verified=False) from None
        return TrainingOutcome(artifact=artifact, usage=ZERO_LOCAL_TOKEN_USAGE, cleanup_verified=True)

    def evaluator(self, snapshot: CandidateSnapshot, binding: FrozenEvaluationBinding, artifact: TrainingArtifact | None) -> EvaluationOutcome:
        self._require_enabled()
        stage = None
        observed_tokens = 0
        try:
            _verify_snapshot(snapshot)
            dataset = self._dataset(binding)
            if artifact is not None:
                artifact.verify()
            stage, samples = self._stage(dataset, snapshot, "DEV")
            output = stage / "results"
            output.mkdir()
            value = self._run(snapshot, stage, samples, "predict", output, artifact)
            if set(value) != {"schema_version", "phase", "candidate_fingerprint", "runtime_fingerprint", "predictions"}:
                raise ValueError("candidate_prediction_manifest_invalid")
            pin = value["predictions"]
            prediction_path = output / "predictions.json"
            if (type(pin) is not dict or pin.get("path") != prediction_path.name
                    or prediction_path.stat().st_size > 32_000_000 or _hash_file(prediction_path) != pin.get("sha256")):
                raise ValueError("candidate_predictions_changed")
            predictions = json.loads(prediction_path.read_bytes())
            report = score_development_predictions(dataset, snapshot, binding, artifact, predictions)
            if report["engine_errors"]:
                codes = set(report["engine_errors"].values())
                code = "candidate_interface_invalid" if "candidate_interface_invalid" in codes else "candidate_predict_failed"
                if not codes <= {"candidate_interface_invalid", "candidate_predict_failed"}:
                    code = "candidate_prediction_error_invalid"
                raise CandidateRuntimeFailure(code, cleanup_verified=True, report=report)
        except BaseException as error:
            observed_tokens = error.consumed_tokens if isinstance(error, ProviderFailure) else 0
            cleanup = self._cleanup_evidence() if isinstance(error, WorkerExecutionError) else error.cleanup_verified if isinstance(error, ProviderFailure) else True
            if not isinstance(error, Exception):
                raise
            code = error.code if isinstance(error, (WorkerExecutionError, ProviderFailure)) else (
                str(error) if isinstance(error, ValueError) and re.fullmatch(r"[a-z][a-z0-9_]{0,95}", str(error))
                else "candidate_evaluation_infrastructure_failed")
            raise CandidateRuntimeFailure(code, consumed_tokens=observed_tokens, cleanup_verified=cleanup,
                                          receipt_path=self.last_worker_receipt_path or self.executor.last_receipt_path,
                                          report=getattr(error, "report", None)) from None
        finally:
            if stage is not None:
                try:
                    _clean_owned_directory(stage, self.runtime_root / "staging", remove_root=True)
                except (OSError, ValueError):
                    raise ProviderFailure("candidate_staging_cleanup_unverified", consumed_tokens=observed_tokens, cleanup_verified=False) from None
        return EvaluationOutcome(report=report, usage=ZERO_LOCAL_TOKEN_USAGE, cleanup_verified=True)


def score_development_predictions(dataset, snapshot, binding, artifact, predictions) -> dict:
    """Parent-owned fixed scoring; candidate has no access to DEV truth/metrics."""
    labels = {label.sample_id: label for label in dataset.trusted_labels("DEV")}
    actual_counts = ExpectedCounts(samples=len(labels), positive=sum(label.is_defect for label in labels.values()),
                                   negative=sum(not label.is_defect for label in labels.values()),
                                   groups=len({label.group_id for label in labels.values()}),
                                   target_instances=sum(len(label.boxes) for label in labels.values()))
    if (binding.data_fingerprint != _role_fingerprint(dataset, "DEV")
            or binding.evaluation_contract_fingerprint != EVALUATION_CONTRACT_FINGERPRINT
            or binding.expected_counts != actual_counts):
        raise ValueError("candidate_scoring_binding_changed")
    if (type(predictions) is not dict or set(predictions) - set(labels)
            or set(labels) != set(binding.sample_ids)):
        raise ValueError("candidate_prediction_membership_invalid")
    parsed = {identity: EvaluationPrediction.model_validate(value) for identity, value in predictions.items()}
    missing = sorted(set(labels) - set(parsed))
    errors = {identity: value.error for identity, value in parsed.items() if value.error is not None}
    expected = binding.expected_counts
    counts = {"expected_samples": expected.samples, "completed_samples": len(parsed) - len(errors),
              "positive_images": expected.positive, "negative_images": expected.negative,
              "physical_groups": expected.groups, "ground_truth_instances": expected.target_instances}
    report = {"artifact_fingerprint": snapshot.fingerprint, "data_fingerprint": binding.data_fingerprint,
              "evaluation_contract_fingerprint": binding.evaluation_contract_fingerprint,
              "trained_artifact_fingerprint": artifact.fingerprint if artifact else None,
              "runtime_fingerprint": binding.runtime_fingerprint,
              "sample_ids": list(binding.sample_ids), "complete": not missing and not errors,
              "missing_sample_ids": missing, "engine_errors": errors, "counts": counts, "metrics": None,
              "qualified_for_final": False, "physical_identity_verified": dataset.manifest.physical_identity_verified,
              "grouping_limitation": dataset.manifest.grouping_limitation}
    if missing or errors:
        return report
    totals = Counter(tp=0, fn=0, fp=0, tn=0, matched_instances=0, predicted_boxes=0)
    for identity, label in labels.items():
        prediction = parsed[identity]
        totals["tp" if prediction.image_defective else "fn"] += int(label.is_defect)
        totals["fp" if prediction.image_defective else "tn"] += int(not label.is_defect)
        targets = tuple(_ScoringRegion(box=box.normalized_box()) for box in label.boxes)
        totals["matched_instances"] += len(match_boxes(prediction.boxes, targets, .5))
        totals["predicted_boxes"] += len(prediction.boxes)
    counts.update(totals)
    ratio = lambda numerator, denominator: numerator / denominator if denominator else None
    tp, fn, fp, tn = (totals[key] for key in ("tp", "fn", "fp", "tn"))
    report["metrics"] = {"image_recall": ratio(tp, tp + fn), "normal_image_fpr": ratio(fp, fp + tn),
                         "image_precision": ratio(tp, tp + fp), "image_f1": ratio(2 * tp, 2 * tp + fp + fn),
                         "location_recall": ratio(totals["matched_instances"], expected.target_instances),
                         "box_precision": ratio(totals["matched_instances"], totals["predicted_boxes"])}
    return report
