"""Separate presentation registration around the unchanged selected7B v5 API.

No model execution, source-registration rewrite or historical-store rebinding is
performed here. The original fifty model/ROI sources remain authoritative.
"""
from pathlib import Path
import hashlib,json

from fastapi.responses import JSONResponse,Response
from .company_branding_v2 import install_company_branding
from .dino7b_roi_reference_api_v5 import create_app as create_selected_app

ROOT=Path(__file__).resolve().parents[1]
MODEL_FREEZE_SHA='9c0ca25701260b2c421924b8e8d2ee73fc151a4dd02e9223776f1acf6b0308b0'
OVERLAY='mnc_harness/roi_inspection_static/company-display-overlay-v2.js'


def _read(path):
    path=Path(path);path=path if path.is_absolute() else ROOT/path
    before=path.lstat()
    if path.is_symlink() or not path.is_file() or not 0<before.st_size<=1024*1024:
        raise ValueError('presentation_bounded_plain_file_required')
    raw=path.read_bytes();after=path.lstat()
    if (before.st_ino,before.st_size,before.st_mtime_ns)!=(after.st_ino,after.st_size,after.st_mtime_ns):
        raise ValueError('presentation_source_changed_during_read')
    return raw


def validate_registration(source_freeze,presentation_freeze):
    """Check only the new presentation registration and original freeze link."""
    model_raw=_read(source_freeze)
    if hashlib.sha256(model_raw).hexdigest()!=MODEL_FREEZE_SHA:
        raise ValueError('presentation_original_model_freeze_required')
    model=json.loads(model_raw)
    if model.get('review_state')!='Root_reviewed_frozen' or len(model.get('source_pins',[]))!=50:
        raise ValueError('presentation_original_fifty_source_contract_required')
    document=json.loads(_read(presentation_freeze))
    if (document.get('review_state')!='presentation_frozen_for_display_checks'
            or document.get('role')!='HTML_presentation_only_not_model_registration'
            or document.get('model_execution_source_freeze',{}).get('sha256')!=MODEL_FREEZE_SHA
            or document.get('new_model_forwards')!=0
            or document.get('new_optimizer_updates')!=0):
        raise ValueError('presentation_separate_registration_required')
    expected={
        'mnc_harness/company_branding_v1.py','mnc_harness/company_branding_v2.py',
        'mnc_harness/branding_static/SOURCE.json','mnc_harness/branding_static/mnc-electronics-logo.png',
        'mnc_harness/dino7b_branded_reference_api_v6.py',OVERLAY,
        'tools/run-dino7b-branded-development-api-v6.py',
    }
    pins=document.get('presentation_source_pins',[])
    if len(pins)!=len(expected) or {p.get('path') for p in pins}!=expected:
        raise ValueError('presentation_exact_source_allowlist_required')
    for pin in pins:
        value=_read(pin['path'])
        if len(value)!=pin['bytes'] or hashlib.sha256(value).hexdigest()!=pin['sha256']:
            raise ValueError('presentation_frozen_source_changed')
    return document


def create_app(data_dir,*,source_freeze,presentation_freeze,display_only=False):
    validate_registration(source_freeze,presentation_freeze)
    # The original constructor verifies all fifty frozen source bytes. Its model
    # ownership, broker, ROI confirmation and replay checks are not replaced.
    app=create_selected_app(data_dir,source_freeze=source_freeze)
    original=next(r.endpoint for r in app.routes if getattr(r,'path',None)=='/roi-provider-ui.js')
    app.router.routes[:]=[r for r in app.routes if getattr(r,'path',None)!='/roi-provider-ui.js']

    @app.get('/roi-provider-ui.js')
    def display_script():
        validate_registration(source_freeze,presentation_freeze)
        return Response(original().body+b'\n'+_read(OVERLAY),media_type='text/javascript')

    install_company_branding(app,validate_presentation=lambda:validate_registration(source_freeze,presentation_freeze))
    if display_only:
        @app.middleware('http')
        async def preview_read_only(request,call_next):
            if request.method not in {'GET','HEAD','OPTIONS'}:
                return JSONResponse({'detail':'presentation_preview_read_only'},status_code=405)
            return await call_next(request)
    app.state.presentation_only_preview=bool(display_only)
    return app
