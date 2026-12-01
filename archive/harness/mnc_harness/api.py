"""Local product API. Use the app factory; imports do not start services or jobs."""

import io
import warnings
from contextlib import asynccontextmanager
from pathlib import Path
from threading import Lock
from typing import Annotated, Literal
from urllib.parse import urlsplit

from fastapi import FastAPI, File, Form, HTTPException, Query, Request, UploadFile
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from PIL import Image, ImageOps, UnidentifiedImageError
from pydantic import BaseModel, ConfigDict
from starlette.middleware.trustedhost import TrustedHostMiddleware

from .catalog import DEFECT_TYPES, PRODUCT_FAMILIES, MATERIALS, PROCESSES
from .contracts import ReviewUpdate
from .knowledge import KnowledgeBase
from .model_port import AnalysisOutput, CalibrationRegistry, ExecutionPolicy, InspectionAdapter, ModelRegistration
from .operational_release import OperationalRelease, SCOPE_NOTES
from .reports import render_report
from .research import ExecutionPaused, ResearchController
from .research_service import ResearchService, ResearchServiceUnavailable
from .storage import RevisionConflict, Store, WorkflowError

MAX_UPLOAD_BYTES = 40 * 1024 * 1024
MAX_IMAGE_PIXELS = 40_000_000
STATIC_ROOT = Path(__file__).parent / "static"
KNOWLEDGE_MANIFEST = Path(__file__).resolve().parent.parent / "configs" / "knowledge" / "manifest.json"


class ResearchControl(BaseModel):
    model_config = ConfigDict(extra="forbid")
    action: Literal["start", "resume", "pause", "cancel"]


def normalize_image(content: bytes) -> tuple[bytes, int, int]:
    if not content or len(content) > MAX_UPLOAD_BYTES:
        raise HTTPException(413, {"code": "image_size", "message": "사진 용량을 확인하십시오."})
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            with Image.open(io.BytesIO(content)) as raw:
                if raw.format not in {"PNG", "JPEG"}:
                    raise HTTPException(415, {"code": "image_format", "message": "PNG 또는 JPEG 사진을 선택하십시오."})
                if raw.width * raw.height > MAX_IMAGE_PIXELS:
                    raise HTTPException(413, {"code": "image_dimensions", "message": "사진 해상도를 확인하십시오."})
                raw.load()
                image = ImageOps.exif_transpose(raw).convert("RGB")
                target = io.BytesIO()
                image.save(target, format="PNG")
                return target.getvalue(), image.width, image.height
    except HTTPException:
        raise
    except (UnidentifiedImageError, OSError, ValueError, Image.DecompressionBombWarning, Image.DecompressionBombError):
        raise HTTPException(415, {"code": "invalid_image", "message": "사진 파일을 읽을 수 없습니다."}) from None


def create_app(
    data_dir: Path | None = None,
    *,
    execution_policy: ExecutionPolicy | None = None,
    adapter: InspectionAdapter | None = None,
    calibrations: CalibrationRegistry | None = None,
    research_controller: ResearchController | None = None,
    research_service: ResearchService | None = None,
    model_registration: ModelRegistration | None = None,
    operational_release: OperationalRelease | None = None,
    knowledge_base: KnowledgeBase | None = None,
) -> FastAPI:
    policy = execution_policy or ExecutionPolicy()
    if research_service is not None:
        if research_controller is not None and research_service.controller is not research_controller:
            raise ValueError("Research service and application controllers differ")
        research_controller = research_service.controller
    if research_controller is not None and research_controller.execution_enabled != policy.research_enabled:
        raise ValueError("Research controller and application execution policies differ")
    calibration_registry = calibrations or CalibrationRegistry()
    knowledge = knowledge_base or (KnowledgeBase.load(KNOWLEDGE_MANIFEST) if KNOWLEDGE_MANIFEST.is_file() else None)
    location = Path(data_dir) if data_dir is not None else Path.cwd() / "runtime" / "product"
    store = Store(location)
    if operational_release is not None:
        if (type(operational_release) is not OperationalRelease or operational_release.adapter is not adapter
                or model_registration is None
                or (model_registration.model_id, model_registration.model_version)
                != (operational_release.manifest.model.binding.model_id, operational_release.manifest.model.binding.model_version)):
            raise ValueError("Operational release differs from its actual application adapter")
        operational_release.attach_store(store)
    analysis_lock = Lock()
    research = research_controller or ResearchController(location / "research", execution_enabled=policy.research_enabled)
    @asynccontextmanager
    async def lifespan(app):
        try:
            yield
        finally:
            if research_service is not None:
                app.state.research_shutdown = research_service.shutdown()

    app = FastAPI(title="M&C Inspection", version="0.1.0", docs_url=None, redoc_url=None,
                  openapi_url="/api/openapi.json", lifespan=lifespan)
    app.state.store = store
    app.state.research = research
    app.state.research_service = research_service
    app.state.execution_policy = policy
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=["localhost", "127.0.0.1", "[::1]", "testserver"])

    @app.middleware("http")
    async def local_boundary(request: Request, call_next):
        origin = request.headers.get("origin")
        if request.method not in {"GET", "HEAD", "OPTIONS"} and origin:
            origin_parts = urlsplit(origin)
            request_parts = urlsplit(str(request.base_url))
            if origin_parts.scheme not in {"http", "https"} or origin_parts.netloc != request_parts.netloc:
                return JSONResponse({"detail": {"code": "origin_denied", "message": "요청 출처를 확인하십시오."}}, status_code=403)
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["Cache-Control"] = "no-store"
        response.headers["Content-Security-Policy"] = "default-src 'self'; img-src 'self' data: blob:; style-src 'self' 'unsafe-inline'; script-src 'self'; base-uri 'none'; frame-ancestors 'none'; object-src 'none'"
        return response

    @app.exception_handler(KeyError)
    async def not_found(_request, _error):
        return JSONResponse({"detail": {"code": "not_found", "message": "검사 기록을 찾을 수 없습니다."}}, status_code=404)

    @app.exception_handler(RevisionConflict)
    async def conflict(_request, error):
        return JSONResponse({"detail": {"code": "revision_conflict", "message": "검사 기록이 변경되었습니다. 최신 결과를 확인하십시오.", "actual_revision": error.actual_revision}}, status_code=409)

    @app.exception_handler(WorkflowError)
    async def invalid_workflow(_request, _error):
        return JSONResponse({"detail": {"code": "invalid_review", "message": "판정과 의심 영역, 검토자를 확인하십시오."}}, status_code=422)

    @app.exception_handler(RequestValidationError)
    async def invalid_request(_request, _error):
        return JSONResponse({"detail": {"code": "invalid_input", "message": "입력 항목을 확인하십시오."}}, status_code=422)

    def paused(code: str = "execution_paused"):
        return HTTPException(423, {"code": code, "message": "실행 보류 상태입니다."})

    @app.get("/api/health")
    def health():
        return {"status": "ready", "version": "0.1.0"}

    @app.get("/api/config")
    def config():
        family_entries = PRODUCT_FAMILIES + (operational_release.catalog_entries() if operational_release else [])
        return {
            "languages": ["ko", "vi"],
            "execution": {"inference": policy.inference_enabled and adapter is not None, "research": policy.research_enabled, "lab": False},
            "model": ({"id": model_registration.model_id, "version": model_registration.model_version,
                       "name": model_registration.display_name, "role": model_registration.role}
                      if model_registration else {"id": None, "name": None}),
            "defect_types": DEFECT_TYPES,
            "product_families": family_entries,
            "materials": MATERIALS,
            "processes": PROCESSES,
            "knowledge": {"available": knowledge is not None},
            **({"operational_release": operational_release.metadata()} if operational_release else {}),
        }

    @app.get("/api/inspections")
    def list_inspections():
        return {"items": store.list_inspections()}

    @app.post("/api/inspections", status_code=201)
    async def register(
        file: Annotated[UploadFile, File()],
        part_number: Annotated[str, Form(max_length=120)] = "",
        product_family: Annotated[str, Form(max_length=80)] = "unspecified",
        material: Annotated[str, Form(max_length=80)] = "unspecified",
        process: Annotated[str, Form(max_length=240)] = "",
        operator: Annotated[str, Form(max_length=120)] = "",
    ):
        try:
            content = await file.read(MAX_UPLOAD_BYTES + 1)
        finally:
            await file.close()
        normalized, width, height = normalize_image(content)
        filename = Path((file.filename or "inspection.png").replace("\\", "/")).name
        filename = "".join(char for char in filename if char.isprintable())[:160] or "inspection.png"
        families = {item["id"] for item in PRODUCT_FAMILIES + (operational_release.catalog_entries() if operational_release else [])}
        if product_family not in families:
            raise HTTPException(422, {"code": "product_family", "message": "제품 분류를 확인하십시오."})
        if material not in {item["id"] for item in MATERIALS}:
            raise HTTPException(422, {"code": "material", "message": "소재 분류를 확인하십시오."})
        return store.create_inspection(
            {"part_number": part_number.strip(), "product_family": product_family, "material": material,
             "process": process.strip(), "operator": operator.strip()},
            normalized, filename, width, height,
        )

    @app.get("/api/inspections/{inspection_id}")
    def inspection(inspection_id: str):
        return store.get_inspection(inspection_id)

    @app.get("/api/inspections/{inspection_id}/image")
    def image(inspection_id: str):
        return FileResponse(store.image_path(inspection_id), media_type="image/png")

    @app.get("/api/inspections/{inspection_id}/history")
    def history(inspection_id: str):
        items = store.history(inspection_id)
        if operational_release:
            from .dfine_training import digest
            receipts = operational_release.history_receipts(inspection_id)
            for item in items:
                receipt = receipts.get(item["revision"])
                if receipt is not None:
                    if receipt["snapshot_sha256"] != digest(item["snapshot"]):
                        raise ValueError("Operational analysis history binding changed")
                    item["operational_release"] = receipt
        return {"items": items}

    @app.patch("/api/inspections/{inspection_id}/review")
    def review(inspection_id: str, payload: ReviewUpdate):
        return store.review(inspection_id, payload, enricher=knowledge.enrich if knowledge else None)

    @app.post("/api/inspections/{inspection_id}/analyze")
    def analyze(inspection_id: str):
        store.get_inspection(inspection_id)
        if not policy.inference_enabled:
            raise paused()
        if adapter is None:
            raise paused("model_not_selected")
        if not analysis_lock.acquire(blocking=False):
            raise HTTPException(409, {"code": "analysis_in_progress", "message": "사진 분석이 진행 중입니다."})
        release_token = None
        try:
            current = store.get_inspection(inspection_id)
            if operational_release:
                release_token = operational_release.begin_analysis(current, store.image_path(inspection_id))
            result = AnalysisOutput.model_validate(adapter.analyze(current, store.image_path(inspection_id)))
            if model_registration and (result.model_id != model_registration.model_id
                                       or result.model_version != model_registration.model_version):
                raise ValueError("The result differs from its registered model")
            calibration_registry.validate(result, current)
            if knowledge:
                result = AnalysisOutput(model_id=result.model_id, model_version=result.model_version,
                                        findings=[knowledge.enrich(finding, current) for finding in result.findings])
            if operational_release:
                return operational_release.commit_analysis(release_token, result, store.image_path(inspection_id))
            return store.replace_analysis(inspection_id, current.revision, result.findings, result.model_id, result.model_version)
        except (RevisionConflict, WorkflowError):
            raise
        except Exception:
            raise HTTPException(502, {"code": "analysis_failed", "message": "분석을 완료하지 못했습니다. 다시 확인하십시오."}) from None
        finally:
            try:
                if operational_release and release_token is not None:
                    operational_release.abort_analysis(release_token)
            finally:
                analysis_lock.release()

    @app.get("/api/inspections/{inspection_id}/report", response_class=HTMLResponse)
    def report(inspection_id: str, lang: Literal["ko", "vi"] = "ko", revision: Annotated[int | None, Query(ge=1)] = None):
        current = store.get_inspection(inspection_id)
        if revision is not None and revision != current.revision:
            raise RevisionConflict(revision, current.revision)
        return HTMLResponse(render_report(current, store.image_path(inspection_id).read_bytes(), lang,
            family_labels={entry["id"]: entry["labels"][lang] for entry in operational_release.catalog_entries()} if operational_release else None,
            validation_note=SCOPE_NOTES[lang] if operational_release and current.product_family in {entry["id"] for entry in operational_release.catalog_entries()} else None))

    @app.get("/api/research/status")
    def research_status():
        if research_service is not None:
            return research_service.status()
        status = research.status()
        status["service"] = {"connected": False, "ready": False,
            "reason": "execution_paused" if not policy.research_enabled else "research_service_not_connected",
            "state": "unavailable", "worker_alive": False, "run_id": None,
            "cleanup_verified": None, "controls": {"start": False, "resume": False, "pause": False, "cancel": False}}
        return status

    @app.post("/api/research/control")
    def research_control(payload: ResearchControl):
        if payload.action in {"start", "resume"} and not policy.research_enabled:
            raise paused()
        try:
            if research_service is not None:
                return research_service.control(payload.action)
            if payload.action in {"start", "resume"}:
                raise paused("research_service_not_connected")
            research.control("pause")
            return research_status()
        except ExecutionPaused:
            raise paused() from None
        except ResearchServiceUnavailable as error:
            raise HTTPException(409 if error.code in {"research_reconciliation_required", "research_cancellation_timeout",
                                "research_service_cleanup_unverified"} else 423,
                                {"code": error.code, "message": "개선 실행 상태를 확인하십시오."}) from None

    @app.get("/", response_class=HTMLResponse)
    def index():
        return FileResponse(STATIC_ROOT / "index.html", media_type="text/html")

    app.mount("/static", StaticFiles(directory=STATIC_ROOT, check_dir=False), name="static")
    return app
