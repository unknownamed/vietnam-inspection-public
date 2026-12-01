"""Operator review API, independent of research and model qualification code.

Importing this module starts no work. This factory provides the existing manual
inspection workflow and offline references; it registers no inference backend.
"""

import io
import sqlite3
import warnings
from pathlib import Path
from typing import Annotated, Literal
from urllib.parse import urlsplit

from fastapi import FastAPI, File, Form, HTTPException, Query, Request, UploadFile
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse
from PIL import Image, ImageOps, UnidentifiedImageError
from starlette.middleware.trustedhost import TrustedHostMiddleware

from .catalog import DEFECT_TYPES, MATERIALS, PROCESSES, PRODUCT_FAMILIES
from .contracts import ReviewUpdate
from .knowledge import KnowledgeBase
from .reports import render_report
from .storage import RevisionConflict, Store, WorkflowError

MAX_UPLOAD_BYTES = 40 * 1024 * 1024
MAX_IMAGE_PIXELS = 40_000_000
PACKAGE_ROOT = Path(__file__).resolve().parent
KNOWLEDGE_MANIFEST = PACKAGE_ROOT.parent / "configs" / "knowledge" / "manifest.json"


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


def create_app(data_dir: Path | None = None, *, knowledge_manifest: Path | None = None) -> FastAPI:
    """Create a local, manual-review console. Missing reference assets fail startup.

    The model/research/release injection parameters of the development factory
    are deliberately outside this entrypoint's interface.
    """
    knowledge = KnowledgeBase.load(knowledge_manifest or KNOWLEDGE_MANIFEST)
    location = Path(data_dir) if data_dir is not None else Path.cwd() / "runtime" / "operator-review"
    # A qualified backend owns its receipt/history transaction semantics. This
    # smaller factory must not reopen that database and omit those semantics.
    existing = location.resolve() / "inspections.sqlite3"
    if existing.exists():
        connection = sqlite3.connect(existing.as_uri() + "?mode=ro", uri=True)
        try:
            release_tables = connection.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name IN "
                "('operational_release_state','operational_analysis_receipts','operational_analysis_attempts')"
            ).fetchall()
            if release_tables:
                raise ValueError("operator_review_requires_manual_store")
        finally:
            connection.close()
    store = Store(location)
    app = FastAPI(title="M&C Inspection", version="0.1.0", docs_url=None,
                  redoc_url=None, openapi_url="/api/openapi.json")
    app.state.store = store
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

    @app.get("/api/health")
    def health():
        return {"status": "ready", "version": "0.1.0"}

    @app.get("/api/config")
    def config():
        return {"languages": ["ko", "vi"],
                "execution": {"inference": False, "research": False, "lab": False},
                "model": {"id": None, "name": None}, "defect_types": DEFECT_TYPES,
                "product_families": PRODUCT_FAMILIES, "materials": MATERIALS,
                "processes": PROCESSES, "knowledge": {"available": True}}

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
        if product_family not in {item["id"] for item in PRODUCT_FAMILIES}:
            raise HTTPException(422, {"code": "product_family", "message": "제품 분류를 확인하십시오."})
        if material not in {item["id"] for item in MATERIALS}:
            raise HTTPException(422, {"code": "material", "message": "소재 분류를 확인하십시오."})
        return store.create_inspection(
            {"part_number": part_number.strip(), "product_family": product_family, "material": material,
             "process": process.strip(), "operator": operator.strip()}, normalized, filename, width, height)

    @app.get("/api/inspections/{inspection_id}")
    def inspection(inspection_id: str):
        return store.get_inspection(inspection_id)

    @app.get("/api/inspections/{inspection_id}/image")
    def image(inspection_id: str):
        return FileResponse(store.image_path(inspection_id), media_type="image/png")

    @app.get("/api/inspections/{inspection_id}/history")
    def history(inspection_id: str):
        return {"items": store.history(inspection_id)}

    @app.patch("/api/inspections/{inspection_id}/review")
    def review(inspection_id: str, payload: ReviewUpdate):
        return store.review(inspection_id, payload, enricher=knowledge.enrich)

    @app.post("/api/inspections/{inspection_id}/analyze")
    def analyze(inspection_id: str):
        store.get_inspection(inspection_id)
        raise HTTPException(423, {"code": "execution_paused", "message": "실행 보류 상태입니다."})

    @app.get("/api/inspections/{inspection_id}/report", response_class=HTMLResponse)
    def report(inspection_id: str, lang: Literal["ko", "vi"] = "ko", revision: Annotated[int | None, Query(ge=1)] = None):
        current = store.get_inspection(inspection_id)
        if revision is not None and revision != current.revision:
            raise RevisionConflict(revision, current.revision)
        return HTMLResponse(render_report(current, store.image_path(inspection_id).read_bytes(), lang))

    @app.get("/", response_class=HTMLResponse)
    def index():
        return FileResponse(PACKAGE_ROOT / "operator_static" / "index.html", media_type="text/html")

    @app.get("/static/{asset}")
    def static_asset(asset: str):
        files = {"app.js": (PACKAGE_ROOT / "operator_static" / "app.js", "text/javascript"),
                 "styles.css": (PACKAGE_ROOT / "static" / "styles.css", "text/css")}
        if asset not in files:
            raise HTTPException(404)
        path, media_type = files[asset]
        return FileResponse(path, media_type=media_type)

    return app
