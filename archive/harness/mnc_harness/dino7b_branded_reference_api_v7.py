"""Display wording layer around frozen v6/v5; no model or store rebinding."""
from pathlib import Path
import hashlib,json

from .company_branding_v3 import install_report_wording
from .dino7b_branded_reference_api_v6 import create_app as frozen_app,ROOT,MODEL_FREEZE_SHA,_read

BASE_FREEZE_SHA='330177983797004e399ed5a3cf282ccf0bbeff3728646b489d344dbc7e6b1a42'


def validate_registration(source_freeze,presentation_freeze):
    if hashlib.sha256(_read(source_freeze)).hexdigest()!=MODEL_FREEZE_SHA:
        raise ValueError('presentation_v7_original_model_freeze_required')
    document=json.loads(_read(presentation_freeze))
    if (document.get('review_state')!='presentation_frozen_for_display_checks'
            or document.get('role')!='fixed_report_wording_only_not_model_registration'
            or document.get('base_presentation_freeze',{}).get('sha256')!=BASE_FREEZE_SHA
            or document.get('model_execution_source_freeze',{}).get('sha256')!=MODEL_FREEZE_SHA
            or document.get('new_model_forwards')!=0 or document.get('new_optimizer_updates')!=0):
        raise ValueError('presentation_v7_separate_registration_required')
    base=document['base_presentation_freeze'];base_path=ROOT/base['path']
    raw=_read(base_path)
    if len(raw)!=base['bytes'] or hashlib.sha256(raw).hexdigest()!=BASE_FREEZE_SHA:
        raise ValueError('presentation_v7_base_presentation_changed')
    expected={'mnc_harness/company_branding_v3.py','mnc_harness/dino7b_branded_reference_api_v7.py',
              'tools/run-dino7b-branded-development-api-v7.py'}
    pins=document.get('presentation_source_pins',[])
    if len(pins)!=3 or {p.get('path') for p in pins}!=expected:
        raise ValueError('presentation_v7_exact_source_allowlist_required')
    for pin in pins:
        raw=_read(pin['path'])
        if len(raw)!=pin['bytes'] or hashlib.sha256(raw).hexdigest()!=pin['sha256']:
            raise ValueError('presentation_v7_frozen_source_changed')
    return document


def create_app(data_dir,*,source_freeze,presentation_freeze,display_only=False):
    document=validate_registration(source_freeze,presentation_freeze)
    app=frozen_app(data_dir,source_freeze=source_freeze,
        presentation_freeze=ROOT/document['base_presentation_freeze']['path'],display_only=display_only)
    install_report_wording(app,validate_presentation=lambda:validate_registration(source_freeze,presentation_freeze))
    return app
