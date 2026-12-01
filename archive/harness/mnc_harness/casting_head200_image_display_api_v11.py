"""History report link language only, above the unchanged actual v10 authority."""
from pathlib import Path
import hashlib,json
from fastapi.responses import Response
from .casting_head200_image_api_v10 import create_app as base_app,ROOT,read_pin,require

MODEL_FREEZE_SHA='b714bf899329cf49c17600ee358d10c33cccffde9966b467afd0b8bbb7739f37'
SCRIPT='mnc_harness/roi_inspection_static/casting-head-history-language-v11.js'
PRESENTATION_SOURCES={'mnc_harness/casting_head200_image_display_api_v11.py',SCRIPT,'tools/run-casting-head200-image-display-api-v11.py'}

def validate_registration(source_freeze,presentation_freeze):
    raw=read_pin(source_freeze);require(hashlib.sha256(raw).hexdigest()==MODEL_FREEZE_SHA,'v11_original_v10_model_registration_required')
    value=json.loads(read_pin(presentation_freeze));reference=value['model_execution_source_freeze']
    require(value['schema_version']==1 and value['review_state']=='presentation_frozen_for_display_checks'
        and value['role']=='casting_head_history_report_language_only_no_model_registration'
        and value['new_model_forwards']==value['new_optimizer_updates']==0,'v11_separate_display_registration_required')
    path=Path(reference['path']);path=path if path.is_absolute() else ROOT/path
    require(path.resolve()==Path(source_freeze).resolve() and reference['sha256']==MODEL_FREEZE_SHA
        and reference['bytes']==len(raw),'v11_same_original_source_freeze_path_and_bytes')
    pins=value['presentation_source_pins']
    require(len(pins)==3 and {p['path'] for p in pins}==PRESENTATION_SOURCES,'v11_exact_three_display_sources')
    for pin in pins:require(len(read_pin(pin['path'],pin['sha256']))==pin['bytes'],'v11_display_source_bytes')
    return value

def create_app(data_dir,*,source_freeze,presentation_freeze):
    validate_registration(source_freeze,presentation_freeze)
    app=base_app(data_dir,source_freeze=source_freeze)
    path='/casting-head200-image-ui-v9.js'
    original=next(r.endpoint for r in app.routes if getattr(r,'path',None)==path)
    app.router.routes[:]=[r for r in app.routes if getattr(r,'path',None)!=path]
    @app.get(path)
    def script():
        validate_registration(source_freeze,presentation_freeze)
        response=original()
        return Response(response.body+b'\n'+read_pin(SCRIPT),media_type='text/javascript')
    return app
