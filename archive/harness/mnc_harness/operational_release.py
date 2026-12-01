"""Server-owned software operation, distinct from benchmark/factory qualification.

This first concrete backend binds the existing reviewed RT-DETR CPU adapter and
its actual private-Job receipt. No model, application or process starts on import.
"""

from __future__ import annotations

from dataclasses import dataclass
import hashlib
import json
from pathlib import Path
from threading import Lock
from typing import Literal
from uuid import UUID, uuid4

from pydantic import Field, model_validator

from .adapters import rtdetr
from .development_data import DevelopmentDataset, load_development_dataset
from .dfine_training import digest, file_hash, plain
from .evaluation import FilePin, FrozenContract
from .model_port import AnalysisOutput
from .process_runner import CpuWorkerExecutor, _json_bytes
from .qualification import (
    ExposureAudit, ReleaseModel, RoleEvidence, assess_comparison_development,
    check_development_targets,
)
from .storage import RevisionConflict, Store, _now


PUBLIC_FAMILY = "public_aluminum_hpdc_validation"
SOURCE_FAMILY = "public_aluminum_hpdc_surface_proxy"
PUBLIC_LABELS = {"ko": "알루미늄 다이캐스팅 · 공개 데이터 검증",
                 "vi": "Nhôm đúc áp lực · Kiểm chứng bằng dữ liệu công khai"}
SCOPE_NOTES = {"ko": "공개 알루미늄 다이캐스팅 표면 검증 범위 · 공장 검증 대기",
               "vi": "Phạm vi kiểm chứng bề mặt nhôm đúc áp lực bằng dữ liệu công khai · Chờ kiểm chứng tại nhà máy"}


def _pin(pin):
    pin = FilePin.model_validate(pin)
    path = plain(pin.path)
    if not pin.path.is_absolute() or not path.is_file() or file_hash(path) != pin.sha256:
        raise ValueError("operational_release_artifact_changed")
    return path


def _json(pin, *, limit=16 * 1024 * 1024):
    path = _pin(pin)
    if path.stat().st_size > limit:
        raise ValueError("operational_release_metadata_too_large")
    def pairs(items):
        value = {}
        for key, item in items:
            if key in value: raise ValueError("operational_release_duplicate_json_key")
            value[key] = item
        return value
    return json.loads(path.read_bytes(), object_pairs_hook=pairs,
        parse_constant=lambda _: (_ for _ in ()).throw(ValueError("operational_release_nonfinite_json")))


class OperationalReleaseManifest(FrozenContract):
    schema_version: Literal[1]
    release_id: str = Field(min_length=1, max_length=120, pattern=r"^[A-Za-z0-9][A-Za-z0-9_.-]*$")
    backend: Literal["reviewed_rtdetr_r18_private_windows_job_v1"]
    model: ReleaseModel
    comparison_candidate: FilePin
    comparison_report: FilePin
    comparison_view: Literal["clean_native_policy", "clean_common_top5"]
    dataset_manifest: FilePin
    source_product_family: Literal["public_aluminum_hpdc_surface_proxy"]
    operator_product_family: Literal["public_aluminum_hpdc_validation"]
    adapter_manifest: FilePin
    adapter_source: FilePin
    worker_source: FilePin
    executor_source: FilePin
    python_executable: FilePin
    executor_runtime_root: Path
    module_search_paths: tuple[Path, ...] = Field(min_length=1)
    timeout_seconds: float = Field(gt=0, le=600)
    memory_limit_mb: int = Field(ge=64, le=8192, strict=True)
    max_output_bytes: int = Field(ge=2, le=16 * 1024 * 1024, strict=True)
    final_evidence: FilePin | None = None
    exposure_audit: FilePin | None = None

    @model_validator(mode="after")
    def final_metadata_pair(self):
        if (self.final_evidence is None) != (self.exposure_audit is None):
            raise ValueError("operational_release_final_exposure_pair_required")
        return self


@dataclass(frozen=True)
class OperationalAnalysisToken:
    token_id: str
    inspection_id: str
    expected_revision: int
    image_path: Path
    image_sha256: str
    image_width: int
    image_height: int


class _CapturedExecutor:
    def __init__(self, owner, original):
        self.owner, self.original = owner, original

    def __call__(self, request, manifest):
        owner = self.owner
        token = owner._active
        if token is None or owner._captured is not None:
            raise ValueError("operational_release_execution_not_owned")
        owner._check_wire(request, manifest, token)
        owner._wire = {"request": request, "manifest": manifest}
        owner._started = True
        result = self.original(request, manifest)
        proof = owner._execution_receipt(request, manifest, result, successful=True)
        owner._captured = {"request": request, "result": result, "execution": proof}
        return result


class OperationalRelease:
    """Explicit trusted registration. It never changes ExecutionPolicy itself."""
    def __init__(self, manifest_pin: FilePin, *, adapter, dataset):
        self.manifest_pin = FilePin.model_validate(manifest_pin)
        self.manifest = OperationalReleaseManifest.model_validate(_json(self.manifest_pin))
        self.adapter, self.dataset = adapter, dataset
        self.original_executor = getattr(adapter, "executor", None)
        self._capturer = _CapturedExecutor(self, self.original_executor)
        self._active = self._captured = None
        self._wire = None
        self._started = False
        self._prior_receipt_path = None
        self._mutex = Lock()
        self._store = None
        self._assessment = None
        self._verify_backend(initial=True)
        adapter.executor = self._capturer

    def _verify_backend(self, *, initial=False):
        manifest = OperationalReleaseManifest.model_validate(_json(self.manifest_pin))
        if manifest != self.manifest:
            raise ValueError("operational_release_registration_changed")
        manifest.model.verify()
        for name in ("adapter_manifest", "adapter_source", "worker_source", "executor_source", "python_executable", "dataset_manifest"):
            _pin(getattr(manifest, name))
        from . import process_runner
        expected_files = {"adapter_source": Path(rtdetr.__file__).resolve(),
            "worker_source": Path(rtdetr.__file__).with_name("rtdetr_worker.py").resolve(),
            "executor_source": Path(process_runner.__file__).resolve()}
        if any(getattr(manifest, key).path.resolve() != path for key, path in expected_files.items()):
            raise ValueError("operational_release_adapter_origin_changed")
        executor = self.original_executor
        # A subclass adds executable code not covered by executor_source. It
        # needs its own reviewed backend and source pins, rather than inheriting
        # this backend's registration based only on receipt-shaped output.
        if (type(self.adapter) is not rtdetr.RtdetrAdapter or type(executor) is not CpuWorkerExecutor
                or self.adapter.executor is not (executor if initial else self._capturer)
                or self._capturer.original is not executor):
            raise ValueError("operational_release_concrete_adapter_required")
        actual_manifest = _json(manifest.adapter_manifest)
        if digest(self.adapter._manifest) != digest(actual_manifest):
            raise ValueError("operational_release_adapter_manifest_changed")
        verified = rtdetr.verify_assets(actual_manifest)
        binding = manifest.model.binding
        if (self.adapter.model_id != binding.model_id or self.adapter.model_version != binding.model_version
                or actual_manifest["artifacts"]["checkpoint"]["sha256"] != binding.model_sha256
                or verified["artifacts"]["checkpoint"].resolve() != manifest.model.checkpoint.path.resolve()
                or executor.python_executable != manifest.python_executable.path.resolve()
                or executor.worker_module != "mnc_harness.adapters.rtdetr_worker"
                or executor.runtime_root != manifest.executor_runtime_root.resolve()
                or tuple(executor.module_search_paths) != tuple(path.resolve() for path in manifest.module_search_paths)
                or executor.max_cpu_threads != 4 or executor.timeout_seconds != manifest.timeout_seconds
                or executor.memory_limit_mb != manifest.memory_limit_mb or executor.max_output_bytes != manifest.max_output_bytes):
            raise ValueError("operational_release_actual_execution_binding_changed")
        package_root = Path(__file__).resolve().parent.parent
        if tuple(path.resolve() for path in manifest.module_search_paths) != (package_root,):
            raise ValueError("operational_release_worker_import_origin_unverified")
        if (type(self.dataset) is not DevelopmentDataset or self.dataset.files_checked is not True
                or self.dataset.manifest_path.resolve() != manifest.dataset_manifest.path.resolve()
                or self.dataset.manifest_sha256 != manifest.dataset_manifest.sha256
                or self.dataset.manifest.product_family != SOURCE_FAMILY):
            raise ValueError("operational_release_coverage_source_changed")
        if load_development_dataset(manifest.dataset_manifest.path, policy=self.dataset.policy) != self.dataset:
            raise ValueError("operational_release_registered_labels_changed")
        assessment = assess_comparison_development(manifest.comparison_report, manifest.comparison_candidate,
            self.dataset, view=manifest.comparison_view)
        candidate = _json(manifest.comparison_candidate)
        baseline_pin = candidate.get("artifacts", {}).get("baseline_manifest", {})
        if (candidate.get("kind") != "rtdetr_r18" or baseline_pin.get("sha256") != manifest.adapter_manifest.sha256
                or Path(baseline_pin.get("path", "")).resolve() != manifest.adapter_manifest.path.resolve()):
            raise ValueError("operational_release_comparison_adapter_binding_changed")
        if (candidate.get("policy") != actual_manifest["policy"]
                or any(value != actual_manifest["runtime"].get(key) for key, value in candidate.get("runtime", {}).items())):
            raise ValueError("operational_release_comparison_runtime_or_policy_changed")
        implementation = candidate.get("provenance", {}).get("comparison_implementation", {})
        for key, name in (("rtdetr_bridge", "adapter_source"), ("rtdetr_worker", "worker_source"), ("process_runner", "executor_source")):
            declared = implementation.get(key, {})
            bound = getattr(manifest, name)
            if declared.get("sha256") != bound.sha256 or Path(declared.get("path", "")).resolve() != bound.path.resolve():
                raise ValueError("operational_release_comparison_source_changed")
        if assessment["binding"] != binding.model_dump() or assessment["complete"] is not True:
            raise ValueError("operational_release_real_target_evidence_required")
        self._assessment = assessment
        self._final_status()  # Validate even optional diagnostic artifact pins.
        return actual_manifest

    def _final_status(self):
        """Validate a parent's recorded FINAL contract without qualifying it.

        RoleEvidence pins declared membership and arithmetic. It does not replay
        actual FINAL predictions against registered GT or verify their execution
        receipts. This software backend therefore never promotes it to a passed
        public benchmark. A concrete FINAL scorer is a separate integration.
        """
        manifest = self.manifest
        if manifest.final_evidence is None or manifest.exposure_audit is None:
            return False
        role = RoleEvidence.model_validate(_json(manifest.final_evidence))
        audit = ExposureAudit.model_validate(_json(manifest.exposure_audit))
        report = _json(role.report)
        if (role.role != "final_test" or role.original_role != "final_test" or not role.complete
                or role.used_for_tuning or not role.physical_identity_verified or not audit.verified
                or role.binding != manifest.model.binding or role.product_families != (SOURCE_FAMILY,)
                or report.get("model_binding") != role.binding.model_dump()
                or report.get("product_families") != [SOURCE_FAMILY]
                or report.get("split_role") != "final_test" or report.get("split_fingerprint") != role.fingerprint()
                or type(report.get("sample_count")) is not int or report["sample_count"] != role.expected.samples):
            return False
        for member in role.members:
            rows = [row for row in audit.records if row.image_sha256 == member.image_sha256 or row.decoded_pixel_sha256 == member.decoded_pixel_sha256]
            if (not rows or any(row.prior_uses for row in rows)
                    or not any(row.image_sha256 == member.image_sha256 and row.decoded_pixel_sha256 == member.decoded_pixel_sha256 for row in rows)):
                return False
        return check_development_targets(report.get("evaluation"), role.expected)["development_targets_met"] is True

    def metadata(self):
        self._verify_backend()
        return {"release_id": self.manifest.release_id, "scope": "operational_public_data_validation",
            "software_operation_registered": True,
            "development_targets_met": self._assessment["development_targets_met"],
            "final_contract_recorded": self._final_status(),
            "public_benchmark_qualified": False, "factory_qualified": False, "confidence": None,
            "supported_product_families": [PUBLIC_FAMILY], "scope_note": SCOPE_NOTES,
            "binding": self.manifest.model.binding.model_dump(mode="json")}

    def catalog_entries(self):
        return [{"id": PUBLIC_FAMILY, "labels": PUBLIC_LABELS}]

    def attach_store(self, store: Store):
        if self._store is not None and self._store is not store:
            raise ValueError("operational_release_store_already_bound")
        runtime = self.original_executor.runtime_root
        if not runtime.is_relative_to(store.root) or runtime.is_relative_to(store.images):
            raise ValueError("operational_release_runtime_outside_owned_application")
        self._store = store
        with store._connection() as connection:
            connection.executescript("""
                CREATE TABLE IF NOT EXISTS operational_release_state (
                    release_id TEXT PRIMARY KEY, state TEXT NOT NULL, token_id TEXT, reason TEXT);
                CREATE TABLE IF NOT EXISTS operational_analysis_receipts (
                    inspection_id TEXT NOT NULL, revision INTEGER NOT NULL, token_id TEXT NOT NULL UNIQUE,
                    release_id TEXT NOT NULL, receipt TEXT NOT NULL, PRIMARY KEY(inspection_id, revision));
                CREATE TABLE IF NOT EXISTS operational_analysis_attempts (
                    token_id TEXT PRIMARY KEY, release_id TEXT NOT NULL, inspection_id TEXT NOT NULL,
                    expected_revision INTEGER NOT NULL, image_sha256 TEXT NOT NULL, state TEXT NOT NULL, evidence TEXT);
            """)
            connection.execute("INSERT OR IGNORE INTO operational_release_state(release_id,state) VALUES(?,'idle')", (self.manifest.release_id,))

    def begin_analysis(self, inspection, image_path):
        if self._store is None or not self._mutex.acquire(blocking=False):
            raise ValueError("operational_release_analysis_not_ready")
        try:
            self._verify_backend()
            if inspection.product_family != PUBLIC_FAMILY or self.original_executor.execution_enabled is not True:
                raise ValueError("operational_release_product_family_not_covered")
            token = OperationalAnalysisToken(uuid4().hex, inspection.id, inspection.revision,
                plain(image_path), file_hash(plain(image_path)), inspection.image_width, inspection.image_height)
            with self._store._connection() as connection:
                connection.execute("BEGIN IMMEDIATE")
                unresolved = connection.execute("SELECT release_id FROM operational_release_state WHERE state != 'idle' LIMIT 1").fetchone()
                if unresolved is not None: raise ValueError("operational_release_prior_execution_unverified")
                connection.execute("UPDATE operational_release_state SET state='pending',token_id=?,reason=NULL WHERE release_id=?",
                    (token.token_id, self.manifest.release_id))
                connection.execute("INSERT INTO operational_analysis_attempts VALUES(?,?,?,?,?,'pending',NULL)",
                    (token.token_id, self.manifest.release_id, token.inspection_id, token.expected_revision, token.image_sha256))
                connection.commit()
            self._active, self._captured, self._started = token, None, False
            self._wire = None
            self._prior_receipt_path = self.original_executor.last_receipt_path
            return token
        except BaseException:
            self._mutex.release()
            raise

    def _check_wire(self, request, manifest, token):
        if (set(request) != {"schema_version", "image_path", "image_sha256", "image_width", "image_height", "device"}
                or request["schema_version"] != 1 or request["device"] != "cpu"
                or plain(request["image_path"]) != token.image_path
                or request["image_sha256"] != token.image_sha256
                or (request["image_width"], request["image_height"]) != (token.image_width, token.image_height)
                or file_hash(plain(request["image_path"])) != token.image_sha256
                or digest(manifest) != digest(_json(self.manifest.adapter_manifest))):
            raise ValueError("operational_release_wire_binding_changed")

    def _execution_receipt(self, request, manifest, result, *, successful):
        path = self.original_executor.last_receipt_path
        if path is None:
            raise ValueError("operational_release_execution_receipt_missing")
        path = plain(path)
        if (path == self._prior_receipt_path or path.name != "receipt.json" or path.parent.parent != self.original_executor.runtime_root
                or str(UUID(path.parent.name)) != path.parent.name or path.stat().st_size > 65536):
            raise ValueError("operational_release_execution_receipt_not_owned")
        receipt = _json(FilePin(path=path, sha256=file_hash(path)), limit=65536)
        expected = {"run_id": path.parent.name, "cwd": str(path.parent), "device": "cpu",
            "python_executable": str(self.original_executor.python_executable),
            "worker_module": "mnc_harness.adapters.rtdetr_worker", "process_group": "private_windows_job",
            "request_sha256": hashlib.sha256(_json_bytes(request)).hexdigest(),
            "manifest_sha256": hashlib.sha256(_json_bytes(manifest)).hexdigest(),
            "max_cpu_threads": 4, "memory_limit_mb": self.manifest.memory_limit_mb,
            "timeout_seconds": self.manifest.timeout_seconds}
        if (type(receipt.get("schema_version")) is not int or receipt["schema_version"] != 1
                or any(receipt.get(key) != value for key, value in expected.items())
                or any(type(receipt.get(key)) is not int or receipt[key] <= 0 for key in ("pid", "process_created_filetime"))
                or type(receipt.get("owner_sid")) is not str or not receipt["owner_sid"].startswith("S-")
                or receipt.get("breakaway_allowed") is not False or receipt.get("stdout_stderr") != "discarded"
                or receipt.get("job_assigned_before_resume") is not True or receipt.get("cleanup_verified") is not True
                or receipt.get("payload_cleanup_verified") is not True or type(receipt.get("remaining_processes")) is not int
                or receipt["remaining_processes"] != 0 or {item.name for item in path.parent.iterdir()} != {"receipt.json"}):
            raise ValueError("operational_release_execution_cleanup_unverified")
        if successful and (receipt.get("state") != "succeeded" or type(receipt.get("exit_code")) is not int
                or receipt["exit_code"] != 0 or receipt.get("output_sha256") != hashlib.sha256(
                    json.dumps(result, ensure_ascii=False, allow_nan=False).encode()).hexdigest()):
            raise ValueError("operational_release_result_receipt_changed")
        return {"path": str(path), "sha256": file_hash(path), "run_id": path.parent.name,
                "request_sha256": receipt["request_sha256"], "manifest_sha256": receipt["manifest_sha256"],
                "output_sha256": receipt.get("output_sha256"), "cleanup_verified": True}

    def commit_analysis(self, token, result: AnalysisOutput, image_path):
        if token is not self._active or self._captured is None:
            raise ValueError("operational_release_owned_result_missing")
        self._verify_backend()
        if (plain(image_path) != token.image_path or file_hash(plain(image_path)) != token.image_sha256
                or result.model_id != self.manifest.model.binding.model_id
                or result.model_version != self.manifest.model.binding.model_version
                or any(finding.confidence is not None for finding in result.findings)):
            raise ValueError("operational_release_result_binding_or_calibration_invalid")
        captured = self._captured
        if self._execution_receipt(captured["request"], self.adapter._manifest, captured["result"], successful=True) != captured["execution"]:
            raise ValueError("operational_release_retained_receipt_changed")
        _, _, _, visible = rtdetr.project_review_regions(captured["result"]["detections"], self.adapter._manifest["policy"])
        expected_boxes = [(row["bbox"][0], row["bbox"][1], row["bbox"][2]-row["bbox"][0], row["bbox"][3]-row["bbox"][1]) for row in visible]
        if [(finding.box.x, finding.box.y, finding.box.width, finding.box.height) for finding in result.findings] != expected_boxes:
            raise ValueError("operational_release_projected_result_changed")
        receipt = {"schema_version": 1, "release_id": self.manifest.release_id,
            "release_manifest": self.manifest_pin.model_dump(mode="json"),
            "release_manifest_sha256": self.manifest_pin.sha256, "binding": self.manifest.model.binding.model_dump(mode="json"),
            "inspection_id": token.inspection_id, "expected_revision": token.expected_revision,
            "image_sha256": token.image_sha256, "analysis_sha256": digest(result.model_dump(mode="json")),
            "execution": captured["execution"], "confidence": None, "factory_qualified": False}
        store = self._store
        with store._connection() as connection:
            connection.execute("BEGIN IMMEDIATE")
            state = connection.execute("SELECT state,token_id FROM operational_release_state WHERE release_id=?", (self.manifest.release_id,)).fetchone()
            if state is None or tuple(state) != ("pending", token.token_id):
                raise ValueError("operational_release_owned_transaction_changed")
            row = store._row(connection, token.inspection_id)
            from .contracts import Inspection
            current = Inspection.model_validate_json(row["document"])
            if current.revision != token.expected_revision:
                raise RevisionConflict(token.expected_revision, current.revision)
            document = current.model_dump(mode="json")
            document.update(findings=[finding.model_dump(mode="json") for finding in result.findings],
                model_id=result.model_id, model_version=result.model_version, status="analyzed", review_decision="pending",
                reviewer=None, review_note=None, revision=current.revision+1, updated_at=_now())
            updated = Inspection.model_validate(document)
            receipt.update(revision=updated.revision, snapshot_sha256=digest(updated.model_dump(mode="json")), token_id=token.token_id)
            connection.execute("UPDATE inspections SET revision=?,document=? WHERE id=? AND revision=?",
                (updated.revision, updated.model_dump_json(), current.id, current.revision))
            store._history_entry(connection, updated, "analysis_replaced")
            connection.execute("INSERT INTO operational_analysis_receipts VALUES(?,?,?,?,?)",
                (current.id, updated.revision, token.token_id, self.manifest.release_id, json.dumps(receipt, ensure_ascii=False)))
            connection.execute("UPDATE operational_release_state SET state='idle',token_id=NULL WHERE release_id=? AND token_id=?",
                (self.manifest.release_id, token.token_id))
            connection.execute("UPDATE operational_analysis_attempts SET state='succeeded',evidence=? WHERE token_id=?",
                (json.dumps(receipt, ensure_ascii=False), token.token_id))
            connection.commit()
        self._active = self._captured = self._wire = None
        self._mutex.release()
        return updated

    def abort_analysis(self, token):
        if token is not self._active: return
        safe = not self._started
        proof = None
        if self._wire is not None:
            try:
                proof = self._execution_receipt(self._wire["request"], self._wire["manifest"], None, successful=False)
                safe = True
            except Exception: safe = False
        try:
            with self._store._connection() as connection:
                connection.execute("BEGIN IMMEDIATE")
                connection.execute("UPDATE operational_release_state SET state=?,reason=? WHERE release_id=? AND token_id=?",
                    ("idle" if safe else "blocked", "analysis_failed_cleanup_verified" if safe else "execution_cleanup_unverified",
                     self.manifest.release_id, token.token_id))
                connection.execute("UPDATE operational_analysis_attempts SET state=?,evidence=? WHERE token_id=?",
                    ("failed_cleanup_verified" if safe else "cleanup_unverified", json.dumps(proof, ensure_ascii=False), token.token_id))
                connection.commit()
        finally:
            self._active = self._captured = self._wire = None
            self._mutex.release()

    def history_receipts(self, inspection_id):
        with self._store._connection() as connection:
            rows = connection.execute("SELECT revision,receipt FROM operational_analysis_receipts WHERE inspection_id=? ORDER BY revision", (inspection_id,)).fetchall()
        retained = {}
        for row in rows:
            document = json.loads(row["receipt"])
            pin = FilePin.model_validate(document["release_manifest"])
            manifest = OperationalReleaseManifest.model_validate(_json(pin))
            execution = document["execution"]
            path = _pin(FilePin(path=execution["path"], sha256=execution["sha256"]))
            if (document["release_manifest_sha256"] != pin.sha256 or document["release_id"] != manifest.release_id
                    or document["binding"] != manifest.model.binding.model_dump(mode="json")
                    or document["inspection_id"] != inspection_id or document["revision"] != row["revision"]
                    or path.name != "receipt.json" or path.parent.parent != manifest.executor_runtime_root.resolve()
                    or not path.parent.is_relative_to(self._store.root)
                    or str(UUID(path.parent.name)) != path.parent.name or path.parent.name != execution["run_id"]):
                raise ValueError("operational_release_history_evidence_changed")
            retained[row["revision"]] = document
        return retained
