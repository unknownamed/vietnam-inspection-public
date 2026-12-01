"""Team15 typed54 product Codex report presentation with same-Rn authored R01/R02 and navigation.

The old source authority, controller, claims, model and Rn documents remain intact.
An extra Root registration binds only this presentation; no query permissions added.
"""
import json
import sys
from types import ModuleType
import hashlib
import re
from pathlib import Path
from html import escape
from uuid import UUID
from fastapi.responses import HTMLResponse, Response
from .team_amf_anmf_contract_v4 import ROOT, path, read, require
from .Team_named_ROI_local_delegate_v13 import Authority
from .Team_named_ROI_local_factory_v23 import create_app as base_app, SCRIPT as BASE_NAMED_SCRIPT
from .product_operator_summary_api_v9 import install_operator_summary, FILES
from .product_operator_summary_v1 import project_summary, render_summary
from .product_multi_roi_v1 import map_original
from .manual_roi import digest
from .product_capture_advisory_api_v3 import install_capture_advisory, FILES as CAPTURE_FILES

from .Team_photo_registration_api_v6 import install_registration_page, FILES as REGISTRATION_FILES

SELF='mnc_harness/Team_named_ROI_operator_factory_v58.py'
CLI='tools/run-Team-named-ROI-operator-v58.py'
OWNER='profiles/reviewed-Team-named-ROI-local-session-v58/run-owned-Team-named-ROI-local-session-v58.py'
JS='mnc_harness/roi_inspection_static/Team-operator-summary-report-v5.js'
SCRIPT='/Team-operator-summary-report-v5.js'
NAMED_JS='mnc_harness/roi_inspection_static/Team-named-ROI-operator-v9.js'
NAMED_SCRIPT='/Team-named-ROI-operator-v9.js'
NAV_JS='mnc_harness/roi_inspection_static/Team-product-navigation-v1.js'
NAV_SCRIPT='/Team-product-navigation-v1.js'
COMPONENT='mnc_harness/team_detected_component_presentation_v1.py'
SOURCES=set(FILES)|{SELF,CLI,OWNER,JS,NAMED_JS,NAV_JS}|set(CAPTURE_FILES)|set(REGISTRATION_FILES)

R01_R02_PINS={'mnc_harness/operator_r01_r02_report_api_v2.py': ('97b0e5418d8d60d5679d83c7e7a701488fbd8d490082fbae195e56b6c5bb51a7', 30704), 'mnc_harness/operator_r01_observation_v2.py': ('8897b0eef8c41814bd41a6e7ea6bd954f7a90f9f447245f8f2fc2fbfd615680b', 10617), 'mnc_harness/roi_inspection_static/operator-r01-r02-report-v2.js': ('7833e588211a80d194e259ffe37e821b0afabfe7279dbf0e59d6b734193c4e13', 31957), 'qa-output/AMF-ANMF-primary-applicability-research-v1/evidence-bundle-proposal-v1.json': ('31b82282e4d104cf2f67dc932ef2c7583f76d907a9aacd545820ffd94c2e04ec', 18950), 'mnc_harness/operator_r02_observation_v1.py': ('55a63bee3ae86cf4b9677416464df84f11c250db4907a5e61102eab4c7c25377', 9828), 'mnc_harness/team_detected_component_presentation_v1.py': ('db4dc3388b9095306b98c63658c0c79d048ce7bf0789c001ffa49ebbb760658d', 17211), 'qa-output/AMF-ANMF-summary-source-applicability-v1/general-contact-wear-source-v2.json': ('f236481a97027c98f3be4ce6438262a2504cb7e33262cf5c65d7f454bf105ce0', 3421), 'qa-output/AMF-ANMF-summary-source-applicability-v1/conditional-ko-vi-linkage-v1.json': ('ee4fac92d41126d349d906b8ccd7a94786a58e623c12511c2f4b3c3774098e8b', 19501)}
SOURCES.update(R01_R02_PINS)
PDF_PINS={'mnc_harness/operator_saved_report_pdf_v2.py': ('8610cdb4548b086b55bb4cea6caa75c1baa80e9092f77256109d1cb7153fd5d3', 18149), 'mnc_harness/operator_concise_display_v1.py': ('66b91aa03f0be717ff4e24f2026bc217e28d125277e67c4cff589324621f3288', 5095), 'mnc_harness/roi_inspection_static/operator-saved-report-pdf-v1.js': ('56e7f2961d0c2f60e831a72a8efbe243627f3075a538d3b7d0a6a3d8f4e29335', 4078), 'mnc_harness/roi_inspection_static/product-multi-roi-v2.css': ('7eb2e5f5a65a9fd4d5827f1cc754cc5f900eca33455cf54ea7f4ca1847c7da6d', 3977), 'mnc_harness/roi_inspection_static/product-operator-roi-v1.css': ('9e47142ee1f30fdd5c184b247aeb6114bcc1dc86fb20bcc12e7998b8e30f67bb', 2180), 'mnc_harness/process_runner.py': ('320e9d40174fde5062920100ad7a49206dc35ad654323da05d08a379f8d55fe6', 25348), 'profiles/reviewed-product-session-v7/ownership_v1.py': ('e2acbd825d7b3db60903f8d8c71b9272755365bda07f74b3a8a01ddf9d0ae8e7', 6973), 'mnc_harness/branding_static/mnc-electronics-logo.png': ('cc2a5ce58254bcd1431fb7a7b401870e5c85d5ee710f4f9dd1bbf0b42b9beddf', 3911), 'mnc_harness/original_saved_report_downloads_v6.py': ('1c7fa0c3c6f6f25458bbf9d1267939231856ae564c829be0cc51c83e80378227', 29937), 'mnc_harness/roi_inspection_static/original-saved-report-downloads-v4.js': ('624dc70681a313bc4ffefecb439e4deb22a9431309487f6821b5e4f860592c17', 4674), 'mnc_harness/roi_inspection_static/editable_report_v3.css': ('f533c090bf6169bf1e85950e03a055ef2964b0ac6e8b0a283ec588972872e975', 4537), 'mnc_harness/editable_report_v5.py': ('e72412fc74f788fa710d695b94c840d208c24836fe37df1dffa6a517aff8f8d9', 29253)}
SOURCES.update(PDF_PINS)
REUSE_API='mnc_harness/operator_roi_reuse_v2.py'
REUSE_JS='mnc_harness/roi_inspection_static/team-multi-roi-v4.js'
SOURCES.update((REUSE_API,REUSE_JS))
FROZEN_ASSETS='mnc_harness/frozen_operator_assets_v2.py'
SOURCES.add(FROZEN_ASSETS)
PRODUCT_START='mnc_harness/product_start_v1.py'
PRODUCT_START_FILES=(PRODUCT_START,'mnc_harness/roi_inspection_static/product-start-v1.html','mnc_harness/roi_inspection_static/product-start-v1.js')
SOURCES.update(PRODUCT_START_FILES)
REGISTERED_PRODUCT_SCOPE={
 'AMF':{'original':'Aluminum Middle Frame','ko':'알루미늄 중간 프레임','vi':'Khung giữa nhôm'},
 'ANMF':{'original':'Aluminum New Middle Frame','ko':'알루미늄 신형 중간 프레임','vi':'Khung giữa nhôm kiểu mới'},
 'is_company_part_number':False,'automatic_photo_identification':False,
 'registration_scope':'original_3CAD_public_development_products_only'}

def pdf_modules(extra):
    modules={}
    for filename in ('mnc_harness/operator_saved_report_pdf_v2.py','mnc_harness/operator_concise_display_v1.py','mnc_harness/process_runner.py','profiles/reviewed-product-session-v7/ownership_v1.py','mnc_harness/original_saved_report_downloads_v6.py'):
        sha,size=PDF_PINS[filename];raw=read({'path':filename,'sha256':sha,'bytes':size})
        require(hashlib.sha256(raw).hexdigest()==sha and len(raw)==size,'PDF_exact_raw_execution')
        m=ModuleType('_reviewed_saved_PDF_'+filename.replace('/','_').replace('.','_'));m.__file__=str(ROOT/filename)
        exec(compile(raw,m.__file__,'exec',dont_inherit=True),m.__dict__);modules[filename]=m
    return modules


# This frozen base script is already covered by the original source union.
# It is not a new presentation asset and is never edited on disk.
BASE_REPORT_SOURCE={'path':'mnc_harness/roi_inspection_static/team-multi-roi-v1.js',
    'sha256':'087101617c8caa40e6db45962a9975f2b8b9d3d2ec745614935c86581c52ae56','bytes':18186}
BASE_POINTER_SOURCE={'path':'mnc_harness/roi_inspection_static/product-operator-roi-v1.js',
    'sha256':'23d4b6e22b40b8504da6cd366c249fc5f83786ceaf9dd26c221d1ee9242bb823','bytes':6147}
SUMMARY_REPORT_SOURCE={'path': 'mnc_harness/roi_inspection_static/product-operator-summary-v5.js', 'sha256': '3a60cd028d1b920ba017f2c66ee35f2fe7cd3a3d4ad2cd47dfbef62986422fe2', 'bytes': 10312}
REPORT_HISTORY_OLD=b"versions.onchange=()=>act(async()=>{if(reportDirty){versions.value=String(report.operator_report.revision);return;}report=await api('/report/'+report.mapping.mapping_id+'?report_revision='+versions.value);notes=structuredClone(report.operator_report.regions);});"
REPORT_HISTORY_NEW=b"versions.onchange=()=>{const selectedRevision=versions.value;return act(async()=>{if(reportDirty){versions.value=String(report.operator_report.revision);return;}report=await api('/report/'+report.mapping.mapping_id+'?report_revision='+selectedRevision);notes=structuredClone(report.operator_report.regions);});};"


def _capture_report_revision(body):
    require(type(body)is bytes and body.count(REPORT_HISTORY_OLD)==1
        and body.count(REPORT_HISTORY_NEW)==0,'history_exact_one_old_handler')
    patched=body.replace(REPORT_HISTORY_OLD,REPORT_HISTORY_NEW,1)
    require(patched.count(REPORT_HISTORY_OLD)==0 and patched.count(REPORT_HISTORY_NEW)==1,
        'history_exact_one_captured_handler')
    return patched


def install_report_history_capture(inner, qualified):
    route='/operator-multi-roi/team-multi-roi-v1.js'
    matches=[r for r in inner.routes if getattr(r,'path','')==route and getattr(r,'methods',None)=={'GET'}]
    require(len(matches)==1,'history_exact_existing_report_script')
    old=matches[0];index=inner.router.routes.index(old);previous=old.endpoint
    @inner.get(route)
    def script():
        qualified();response=previous()
        require(response.status_code==200 and type(response.body)is bytes,'history_script_response')
        base=read(BASE_REPORT_SOURCE)
        require(len(base)==BASE_REPORT_SOURCE['bytes'] and hashlib.sha256(base).hexdigest()==BASE_REPORT_SOURCE['sha256']
            ,'history_exact_original_base')
        pointer=read(BASE_POINTER_SOURCE)
        prefix=pointer+b'\n'+base
        require(response.body.startswith(prefix),'history_exact_original_prefix')
        suffix=response.body[len(prefix):]
        r01name='mnc_harness/roi_inspection_static/operator-r01-r02-report-v2.js'
        r01sha,r01bytes=R01_R02_PINS[r01name]
        r01=read({'path':r01name,'sha256':r01sha,'bytes':r01bytes})
        summary=read(SUMMARY_REPORT_SOURCE)
        require(suffix==b'\n'+summary+b'\n'+r01,'history_exact_summary_R01_suffix')
        replacement=next(r for r in inner.state._Team40_presentation_sources if path(r['path'])==ROOT/REUSE_JS)
        replacement_raw=read(replacement)
        require(replacement_raw.count(REPORT_HISTORY_OLD)==1 and replacement_raw.count(REPORT_HISTORY_NEW)==0,'reuse_exact_history_capture_input')
        body=_capture_report_revision(pointer+b'\n'+replacement_raw+suffix)
        require(body==pointer+b'\n'+_capture_report_revision(replacement_raw)+suffix and body.endswith(b'\n'+r01),
            'history_unchanged_summary_R01_suffix')
        return Response(body,media_type='text/javascript',headers={'Cache-Control':'no-store'})
    new=inner.router.routes.pop();inner.router.routes.remove(old);inner.router.routes.insert(index,new)



PRODUCT_CODEX_FILES=(
 'mnc_harness/product_codex_report_v5.py','mnc_harness/product_codex_store_v5.py',
 'mnc_harness/product_codex_transport_v3.py','mnc_harness/product_codex_worker_v3.py',
 'mnc_harness/product_codex_requests_v3.py','mnc_harness/product_codex_report_api_v7.py',
 'mnc_harness/roi_inspection_static/product-codex-report-v4.js',
 'qa-output/AMF-ANMF-summary-source-applicability-v1/general-contact-wear-source-v2.json')
SOURCES.update(PRODUCT_CODEX_FILES)

PROFILE_FILES=(
 'mnc_harness/product_original_profile_report_v2.py',
 'mnc_harness/product_original_profile_handoff_v5.py',
 'mnc_harness/product_original_profile_index_v2.py',
 'mnc_harness/product_original_profile_binder_v3.py',
 'mnc_harness/product_profile_read_phase_v1.py',
 'mnc_harness/product_codex_profile_api_v12.py',
 'mnc_harness/product_profile_document_v1.py',
 'mnc_harness/roi_inspection_static/product-codex-profile-v7.js')
SOURCES.update(PROFILE_FILES)
ORIGINAL_MODULES={
 'storage':'storage.py','manual':'manual_roi.py','reviews':'roi_reference_review_v1.py',
 'surface_api':'dino7b_surface_location_api_v1.py','multi':'product_multi_roi_v1.py',
 'multi_api':'product_multi_roi_api_v1.py','thread_journal':'thread_type_journal_v1.py',
 'thread_core':'thread_context25_type_v1.py','thread_api':'thread_type_api_v3.py',
 'editable':'editable_report_v5.py','branding1':'company_branding_v1.py',
 'branding2':'company_branding_v2.py','branding3':'company_branding_v3.py','thread_engine':'thread_context25_type_engine_v4.py',
 'surface_cold':'dino7b_surface_location_engine_v1.py','surface_warm':'Surface_resident_engine_v5.py'}


def checked_profile_modules(extra,all_sources,codex):
    """New candidate modules use only checked raw bytes and closed import slots.

    The retained native modules keep their original qualified dependencies.
    Their selected entry modules are also compiled from registered raw bytes;
    no original model/Store/Session constructor is invoked by this loader.
    """
    rows={str(path(row['path'])):row for row in all_sources}
    required=['mnc_harness/'+name for name in ORIGINAL_MODULES.values()]
    required+=list(PROFILE_FILES[:-1])
    missing=object();previous={};loaded={}
    try:
        # Bind the SAME already checked operating modules for candidate imports.
        for filename,module in codex.items():
            name='mnc_harness.'+filename.rsplit('/',1)[1][:-3]
            previous[name]=sys.modules.get(name,missing);sys.modules[name]=module
        for filename in required:
            name='mnc_harness.'+filename.rsplit('/',1)[1][:-3]
            row=rows.get(str(ROOT/filename));require(row is not None,'profile_registered_raw_module')
            raw=read(row);module=ModuleType(name);module.__file__=str(ROOT/filename);module.__package__='mnc_harness'
            previous.setdefault(name,sys.modules.get(name,missing));sys.modules[name]=module
            exec(compile(raw,module.__file__,'exec',dont_inherit=True),module.__dict__)
            loaded[filename]=module
        return loaded
    finally:
        for name,value in previous.items():
            if value is missing:sys.modules.pop(name,None)
            else:sys.modules[name]=value


def static_original_document(body,css):
    """Inline one original fixed stylesheet; never embed a private application."""
    require(type(body)is str and type(css)is str and '@import'not in css.lower()
        and 'url('not in css.lower() and '</style'not in css.lower(),'profile_fixed_document_CSS')
    link='<link rel="stylesheet" href="/editable-report-v3.css">'
    require(body.count(link)<=1 and body.count('</head>')==1 and body.count('</body>')==1,
        'profile_original_static_document_shape')
    body=body.replace(link,'')
    require(not re.search(r'<(?:script|iframe|form|base|link)\b|\bon\w+\s*=|javascript:',body,re.I),
        'profile_original_no_active_content')
    # Native renderer emits only inline PNG/SVG; source citations may remain
    # ordinary escaped text/anchors, but no subresource can access the network.
    for tag,attribute,value in re.findall(r'<(img|image|use)\b[^>]*?\b(src|href)=["\']([^"\']*)',body,re.I):
        require(value.startswith('data:image/png;base64,')or(value.startswith('#')and tag.lower()=='use'),
            'profile_inline_native_image_only')
    policy="default-src 'none'; img-src data:; style-src 'unsafe-inline'; font-src 'none'; base-uri 'none'; form-action 'none'"
    body=body.replace('</head>','<meta http-equiv="Content-Security-Policy" content="'+policy+'"><style>'+css+
        '\n@media print{h2,h3,h4,h5{break-after:avoid-page;page-break-after:avoid}}</style></head>',1)
    return body.encode('utf-8')


def install_common_profiles(final,inner,extra,qualified,codex,*,pdf,renderer,modules,project_components,owner):
    require(extra.get('Original_profile_product_Codex_v1_reviewed')is True,
        'common_profiles_new_explicit_Root_authority')
    reference=extra['original_profile_registration'];raw=read(reference);config=json.loads(raw)
    require(config.get('review_state')=='Root_reviewed_original_profile_Codex_v1'
        and config.get('service_owner')==owner and config.get('local_port')==8908
        and config.get('original_database_writes')is False and config.get('vision_calls')==0,
        'common_profiles_closed_same_owner_authority')
    require(set(config['grants'])=={'thread','surface','team-followup'},'common_profiles_exact_registered_scopes')
    all_sources=list(final.a.rows)
    registered={str(path(row['path'])):row for row in all_sources}
    require(registered.get(str(path(reference['path'])))==reference,'common_profile_configuration_in_source_union')
    def verify():
        qualified();require(read(reference)==raw,'common_profile_configuration_unchanged')
    loaded=checked_profile_modules(extra,all_sources,codex)
    binder=loaded['mnc_harness/product_original_profile_binder_v3.py']
    adapter=loaded[PROFILE_FILES[0]];handoff=loaded[PROFILE_FILES[1]];index=loaded[PROFILE_FILES[2]]
    api=loaded[PROFILE_FILES[5]]
    originals={key:loaded['mnc_harness/'+name]for key,name in ORIGINAL_MODULES.items()if key not in('thread_engine','surface_cold','surface_warm','branding1','branding2','branding3')}
    originals['adapter']=adapter
    engines=binder.build_verification_engines(
        engine_modules={'thread':loaded['mnc_harness/'+ORIGINAL_MODULES['thread_engine']],
            'surface_cold':loaded['mnc_harness/'+ORIGINAL_MODULES['surface_cold']],
            'surface_warm':loaded['mnc_harness/'+ORIGINAL_MODULES['surface_warm']]},
        original_bindings=config['original_bindings'],read_pin=read,source_pins=all_sources,
        authorized=True,**config['engine_bindings'])
    reader_module=modules['mnc_harness/original_saved_report_downloads_v6.py']
    check=reader_module.original_owner_verifier(read_source=read,
        helper=modules['profiles/reviewed-product-session-v7/ownership_v1.py'],
        windows_api=modules['mnc_harness/process_runner.py']._WindowsApi)
    def verify_owner(profile,binding):
        native={'thread':'thread-conditional','surface':'surface-native9'}[profile]
        row=config['original_owner_bindings'][native]
        require(binding==config['original_bindings'][profile]
            and binding['owner']==row['original_owner_session_id']
            and binding['registration']==row['registration'],'common_same_original_owner_registration')
        return check(native,row)
    repo=inner.state.operator_r01_r02_v1['store'].repo
    def handoff_factory(commit):
        return binder.build_handoff(repo,original_modules=originals,
            profile_modules={'handoff':handoff,'index':index},original_bindings=config['original_bindings'],
            engine_verifiers=engines,source_pins=all_sources,read_pin=read,verify_sources=verify,
            verify_owner=verify_owner,commit_generated=commit,evidence_revision=config['evidence_revision'],
            native_store_identities=config['native_store_identities'],authorized=True)
    css_name='mnc_harness/roi_inspection_static/editable_report_v3.css'
    css=read(registered[str(ROOT/css_name)]).decode('utf-8')
    def static_html(body):return static_original_document(body,css)
    def captured_team_document(photo,key,language,native):
        mapping=native['mapping'];report=native['operator_report']
        require(mapping['photo_id']==photo and mapping['mapping_id']==key,'captured_Team_native_identity')
        retained=inner.state.team_product_journal.retained(photo,mapping['source_analysis_id'])
        require(retained['record_sha256']==mapping['source_record_sha256'],'captured_Team_original_seal')
        image=pdf.stable_bytes(inner.state.store.image_path(photo),mapping['image']['image_sha256'])
        # The source-bound original readable template preserves native photo,
        # confirmed boxes and exact captured Rn notes, including R0 absence.
        fragment=historical_machine_summary(retained['record'],mapping,language)
        if native['current']is True:
            fragment=fragment.replace('과거 검사 저장본 · 현재 판정 아님','현재 원 검사 결과').replace('Bản lưu kiểm tra trước · không phải đánh giá hiện tại','Kết quả kiểm tra gốc hiện tại')
        # Original authored records remain in native_snapshot/CAS. Render them
        # with the original checked layer, never stringify raw private JSON.
        old_reader=inner.state._product_Codex_original_readers[1]
        authored=old_reader(photo,key,report['revision'],language)if report['revision']else None
        if authored is not None:
            require(authored['mapping']==mapping and authored['operator_report']['revision']==report['revision'],
                'captured_Team_authored_same_Rn')
            fragment+=authored['html']
        # Static PDF helper requires a saved Rn; R0 preview is rendered directly
        # by the original native named fragment and has no fabricated saved R1.
        named=binder.named_native_fragment(native,image,language)
        # Preserve original pixels/boxes; bound their shared print canvas only.
        width_mm=min(160.0,100.0*mapping['image']['width']/mapping['image']['height'])
        print_style='<style>@media print{.er-readable .er-photo{width:'+format(width_mm,'.6f')+'mm;max-width:100%;break-inside:avoid-page}.er-readable .er-photo img{width:100%;height:auto}.er-readable .er-photo svg{position:absolute;inset:0;width:100%;height:100%}.er-readable main>section:last-child{margin-bottom:0}}</style>'
        body='<!doctype html><html lang="'+language+'"><head><meta charset="utf-8">'+print_style+'</head><body class="er-readable"><main>'+fragment+named+'</main></body></html>'
        return {'html':body,'photo_png':image,'image_sha256':mapping['image']['image_sha256']}
    def team_factory(commit):
        def original_owner():final.a.live_upstream();return True
        resolve=binder.build_team_followup(inner,repo,adapter_module=adapter,verify=verify,
            project_components=project_components,map_original=map_original,commit_generated=commit,
            owner=final.a.warm_owner,store_id=final.a.store.name,registration=final.a.data['Team_registration'],
            verify_original_owner=original_owner,evidence_revision=config['evidence_revision'],
            read_native_document=captured_team_document,authorized=True)
        def selected(token,fixed):
            if fixed is not None:photo=fixed['selection']['photo_id']
            else:
                with repo.lock,repo.connect()as connection:
                    row=connection.execute('SELECT photo FROM bundle_mappings WHERE id=?',(token,)).fetchone()
                require(row is not None,'actual_Team_followup_mapping_exists');photo=row[0]
            cb=resolve(photo,token)
            require(fixed is None or cb['fixed_reader_identity']==fixed,'same_durable_Team_followup_identity')
            return cb
        return selected
    def document(cb,value,language,*,read_phase):
        require(read_phase.cb is cb and read_phase.language==language,'common_same_HTTP_profile_read_phase')
        checked=read_phase.native_document(static_document=static_html)
        return loaded['mnc_harness/product_profile_document_v1.py'].compose_profile_document(
            checked['document'],value['html'],native_profile=cb['native_profile'],language=language,
            fragment_class=pdf.Fragment,brand_html=loaded['mnc_harness/company_branding_v3.py'].brand_html)
    group=[registered[str(ROOT/name)]for name in api.FILES]
    mounted=api.install_profile_reports(final,grants=config['grants'],read_pin=read,verify=verify,
        source_pins=group,handoff_factory=handoff_factory,repo=repo,
        render_document=document,renderer=renderer,team_followup_factory=team_factory,authorized=True)
    brand=loaded['mnc_harness/company_branding_v3.py'].brand_html
    profile_css='<meta name="viewport" content="width=device-width,initial-scale=1"><style>'\
        'body{margin:0;color:#231F20;background:#F5F4F3;font:16px Arial,sans-serif;line-height:1.55}'\
        '*{box-sizing:border-box}main,body>header,body>a,body>ul{max-width:1180px;margin:16px auto;padding:16px}'\
        '.app-header{height:auto;min-height:76px;padding:16px;background:#fff}main{background:#fff;border:1px solid #E6E1DE;border-radius:8px}'\
        'button,input,select{font:inherit;min-height:46px;padding:10px;margin:5px;border:1px solid #CEC6C1;border-radius:5px}'\
        'button{cursor:pointer;background:#fff;color:#231F20}button:disabled{opacity:.55;cursor:default}a{color:#96330F;overflow-wrap:anywhere}'\
        'textarea{font:inherit;width:100%;min-height:120px;padding:12px;resize:vertical;overflow-wrap:anywhere}'\
        'p,section,label,h1,h2,h3{overflow-wrap:anywhere}h1{font-size:26px}#profileReport{display:flex;flex-wrap:wrap;gap:10px;align-items:center}'\
        '#profileReport>h1,#originalSummary,#editor,#content,#nativePreview,#message{flex-basis:100%;max-width:100%}'\
        '#content{order:1;background:#FAF9F8;border-left:4px solid #E35929;padding:16px}#editor{order:2}#nativePreview{order:3;min-height:540px}'\
        '@media(min-width:1000px){#content,#editor{flex-basis:calc(50% - 10px)}}@media(max-width:600px){main{margin:8px;padding:12px}button{flex:1}h1{font-size:22px}}'\
        '@media print{button,input,select,#editor{display:none!important}}</style>'
    for route in (api.PAGE+'/{profile}',api.PAGE+'/{profile}/{token}'):
        old=next(r for r in inner.routes if getattr(r,'path','')==route and getattr(r,'methods',None)=={'GET'})
        position=inner.router.routes.index(old);previous=old.endpoint
        def decorate(previous,selected):
            def response(profile,request,token=None):
                value=previous(profile,token,request)if selected else previous(profile,request)
                require(value.status_code==200 and type(value.body)is bytes,'profile_original_HTML_response')
                body=value.body.decode('utf-8')
                header='<header class="app-header"><div class="brand"><span class="brand-name">M&amp;C · 품질검사 / KIỂM TRA CHẤT LƯỢNG</span></div></header>'
                if '<head>'not in body:body='<!doctype html><html><head><meta charset="utf-8"></head><body>'+body+'</body></html>'
                require(body.count('</head>')==1 and body.count('<body>')==1,'profile_HTML_brand_boundary')
                body=body.replace('</head>',profile_css+'</head>',1).replace('<body>','<body>'+header,1)
                verify();return HTMLResponse(brand(body),headers={'Cache-Control':'no-store'})
            # FastAPI needs a real Request annotation, inherited without a new
            # candidate import or an HTTP-supplied callable.
            response.__annotations__={'profile':str,'request':api.Request,'token':str|None}
            return response
        inner.add_api_route(route,decorate(previous,route.endswith('/{token}')),methods=['GET'])
        new=inner.router.routes.pop();inner.router.routes.remove(old);inner.router.routes.insert(position,new)
    return mounted


def product_codex_modules(extra):
    # All candidate Python imports bind to SAME checked raw ModuleTypes here.
    # The native product worker has its own independent same-raw child bootstrap.
    order=('mnc_harness/process_runner.py',*PRODUCT_CODEX_FILES[:3],PRODUCT_CODEX_FILES[4],PRODUCT_CODEX_FILES[5])
    missing=object();previous={};loaded={}
    try:
        for filename in order:
            name='mnc_harness.'+filename.rsplit('/',1)[1][:-3]
            row=next(r for r in extra['source_pins']if path(r['path'])==ROOT/filename)
            data=read(row);module=ModuleType(name);module.__file__=str(ROOT/filename);module.__package__='mnc_harness'
            previous[name]=sys.modules.get(name,missing);sys.modules[name]=module
            exec(compile(data,module.__file__,'exec',dont_inherit=True),module.__dict__)
            loaded[filename]=module
        return loaded
    finally:
        for name,value in previous.items():
            if value is missing:sys.modules.pop(name,None)
            else:sys.modules[name]=value


def machine_component_types(projected,language):
    # Code-render original sealed type labels once per ROI, no legacy fixed
    # cause/action CONTENT strings as product-Codex fallback.
    heading='유형'if language=='ko'else'Loại lỗi';chunks=[]
    for region in projected['regions']:
        labels=list(dict.fromkeys(row['type']for row in region['components']if row['type']is not None))
        if labels:chunks.append('<section><h4>'+escape(region['name'])+'</h4><p><strong>'+heading+':</strong> '
            +escape(' · '.join(labels))+'</p></section>')
    return ''.join(chunks)




def r01_r02_sources(extra):
    require(extra.get('Team_R01_R02_operator_observation_v1_reviewed')is True,
            'R01_explicit_Root_review_required')
    rows=[dict(r,path=n) for n in R01_R02_PINS for r in extra['source_pins']if path(r['path'])==ROOT/n]
    require(len(R01_R02_PINS)==8 and len(rows)==8 and {r['path']for r in rows}==set(R01_R02_PINS),'R01_R02_exact_eight_sources')
    for row in rows:
        require((row['sha256'],row['bytes'])==R01_R02_PINS[row['path']],'R01_exact_reviewed_bytes')
        read(row)
    return rows


def install_r01_r02(inner, extra, qualified):
    """Execute checked raw candidates; restore all four canonical module slots."""
    qualified(); rows=r01_r02_sources(extra)
    raws={row['path']:read(row)for row in rows}
    # No source reopen or pyc loader may supply executable candidate bytes.
    for name,raw in raws.items():
        require((hashlib.sha256(raw).hexdigest(),len(raw))==R01_R02_PINS[name],'R01_raw_execution_pin')
    names=('mnc_harness.operator_r01_observation_v2','mnc_harness.team_detected_component_presentation_v1',
           'mnc_harness.operator_r02_observation_v1','mnc_harness.operator_r01_r02_report_api_v2')
    missing=object(); previous={name:sys.modules.get(name,missing)for name in names}
    modules={}
    try:
        for name in names:
            module=ModuleType(name);module.__file__=str(ROOT/(name.replace('.','/')+'.py'))
            module.__package__='mnc_harness';modules[name]=module;sys.modules[name]=module
        for name in names:
            filename=name.replace('.','/')+'.py'
            exec(compile(raws[filename],modules[name].__file__,'exec',dont_inherit=True),modules[name].__dict__)
        api=modules[names[3]]
        require(set(api.FILES)==set(R01_R02_PINS)and len(api.FILES)==8,'R01_R02_same_installer_sources')
        qualified()
        api.install_operator_r01_r02(inner,verify=qualified,source_pins=rows,
            authorized=extra.get('Team_R01_R02_operator_observation_v1_reviewed',False),local_port=8908)
    finally:
        for name in names:
            if previous[name]is missing:sys.modules.pop(name,None)
            else:sys.modules[name]=previous[name]


def operator_snapshot_current(inner,photo,key,snapshot,*,latest):
    """Final context first; no rendering/source scans after this snapshot join."""
    side=inner.state.product_multi_roi_v1;repo=side['store'];bridge=side['bridge']
    layer=inner.state.operator_r01_r02_v1['store']
    context=bridge.context(photo);bundle=repo.get(photo);mapping=repo.mapping(photo,key)
    revision=snapshot['operator_report']['revision']
    report=repo.report(key)if latest or revision==0 else repo.report(key,revision)
    evidence=layer.get(mapping,revision);r02=layer.get_r02(mapping,revision)
    history=repo.report_versions(key);last=repo.report(key)
    return bool(snapshot['current']is True and repo.current(bundle,mapping,context)
        and digest(context)==snapshot['context_sha256']
        and bundle['revision']==snapshot['bundle_revision']
        and digest(mapping)==digest(snapshot['mapping'])
        and digest(report)==digest(snapshot['operator_report'])
        and digest(history)==digest(snapshot['operator_report_history'])
        and last['revision']==snapshot['latest_report_revision']
        and (not latest or last['revision']==revision)
        and (digest(evidence)if evidence is not None else None)==snapshot['evidence_digest']
        and (digest(r02)if r02 is not None else None)==snapshot['r02_digest'])


def install_current_report_fragment(inner,qualified,concise_fragment):
    """Wrap only the fixed Team basic summary; previous has its own closure."""
    route='/api/operator-summary/{photo}'
    matches=[r for r in inner.routes if getattr(r,'path','')==route and getattr(r,'methods',None)=={'GET'}]
    require(len(matches)==1,'combined_exact_existing_basic_summary')
    old=matches[0];index=inner.router.routes.index(old);previous=old.endpoint
    @inner.get(route,response_class=HTMLResponse)
    def current_summary(photo:str,result_id:str|None=None,lang:str='ko',
                        expected_mapping_id:str|None=None,expected_bundle_revision:int|None=None,
                        expected_context_sha256:str|None=None,expected_report_revision:int|None=None):
        response=previous(photo,result_id,lang,expected_mapping_id,
                          expected_bundle_revision,expected_context_sha256)
        if response.status_code!=200 or not response.body:return response
        require(type(response.body)is bytes,'combined_basic_summary_body')
        reader=inner.state.operator_r01_r02_v1['read_current']
        value=reader(photo,expected_mapping_id,lang)
        require(value['mapping']['mapping_id']==expected_mapping_id
                and value['context_sha256']==expected_context_sha256
                and value['bundle_revision']==expected_bundle_revision,
                'combined_basic_same_requested_mapping_context')
        revision=value['operator_report']['revision']
        body=concise_fragment(response.body.decode('utf-8')+value['html'],lang).encode('utf-8')
        if expected_report_revision is not None and expected_report_revision!=revision:body=b''
        qualified()
        if not operator_snapshot_current(inner,photo,expected_mapping_id,value,latest=True):body=b''
        return HTMLResponse(body,headers={'Cache-Control':'no-store','X-Team-Report-Revision':str(revision)})
    new=inner.router.routes.pop();inner.router.routes.remove(old);inner.router.routes.insert(index,new)


def historical_machine_summary(record,mapping,language):
    """Exact saved machine result, explicitly historical; never current=True."""
    require(language in ('ko','vi'),'historical_summary_language')
    decision=record['result']['image_assessment']['is_defect']
    require(type(decision)is bool and mapping['coverage']=='whole_image_analysis_mapped'
        and mapping['independent_region_inference']is False,'historical_original_decision_scope')
    ko=language=='ko';e=lambda value:escape(str(value),quote=True)
    title='검사 요약'if ko else'Tóm tắt kiểm tra'
    status='과거 검사 저장본 · 현재 판정 아님'if ko else'Bản lưu kiểm tra trước · không phải đánh giá hiện tại'
    verdict=('불량 의심'if decision else'정상 기준 범위')if ko else('Nghi ngờ lỗi'if decision else'Trong ngưỡng bình thường')
    parts=['<section><h2>'+title+'</h2><p>'+status+'</p><p>'+('전체사진 판정: 'if ko else'Đánh giá toàn ảnh: ')+verdict+'</p>']
    for row in mapping['regions']:
        if mapping['source_kind']=='semantic_mask':
            count=sum(v['semantic_positive_pixels']for v in row['finding_refs'])
            label='표시 영역(픽셀): 'if ko else'Vùng hiển thị (pixel): '
        else:
            require(mapping['source_kind']=='native_locations','historical_source_kind')
            count=len(row['finding_refs']);label='검출 위치 수: 'if ko else'Số vị trí: '
        require(type(count)is int and count>=0,'historical_exact_original_observation')
        parts.append('<p>'+e(str(row['number'])+'. '+row['name'])+' · '+label+str(count)+'</p>')
    parts.append('<p>'+('전체사진 분석을 저장된 부위에 연결한 결과이며, 부위별 독립 판정이 아닙니다.'if ko else'Phân tích toàn ảnh được liên kết với các vùng đã lưu; không phải đánh giá độc lập từng vùng.')+'</p></section>')
    return ''.join(parts)

class CaptureAdmissionASGI:
    """Count only the exact canonical photo-advice GET in the existing drain.

    All other requests, including own drain, retain the original outer routing
    and source-failure/control behavior. No new gate, task registry or model
    authority is introduced; shielding uses the same original inner app.
    """
    def __init__(self, outer):
        self.outer=outer
        original=outer.cached.original
        require(outer.gate is original.gate and outer.tasks is original.tasks
                and outer.app is original.app,'capture_same_original_gate_tasks_app')

    def __getattr__(self, name):
        return getattr(self.outer,name)

    async def __call__(self,scope,receive,send):
        prefix='/api/product-capture-advisory/'
        route=scope.get('path','')
        exact=False
        if scope['type']=='http' and scope.get('method')=='GET' and route.startswith(prefix):
            photo=route[len(prefix):]
            try:exact=str(UUID(photo))==photo
            except (ValueError,AttributeError,TypeError):pass
        if not exact:
            return await self.outer(scope,receive,send)
        try:self.outer.verify()
        except BaseException:
            return await self.outer.reply(send,503,{'code':'Team_named_ROI_source_unqualified'})
        return await self.outer.cached.original._shield_team(scope,receive,send)


def summary_authority(registration, owner):
    """Inert metadata validation, also used before --check / owned child launch."""
    a=Authority(registration)
    ref=a.data['operator_summary_registration']; raw=read(ref); value=json.loads(raw)
    require(value.get('review_state')=='Root_reviewed_Team_named_ROI_operator_summary_v2'
        and value.get('scope')=='team-amf-anmf' and value.get('owner_session_id')==owner==a.data['owner_session_id']
        and path(value['data_dir'])==a.store and value['Team_registration']==a.data['Team_registration'],
        'summary_exact_existing_owner_store_and_model')
    require(value.get('new_model_authority')is False and value.get('writes_original_reports')is False
        and value.get('new_cause_or_type_inference')is False,'summary_presentation_only')
    require(value.get('Team_product_Codex_operation_v1_reviewed')is True
        and a.data.get('Team_product_Codex_operation_v1_reviewed')is True
        and value.get('product_codex_operation_registration')==a.data.get('product_codex_operation_registration'),
        'Codex_new_explicit_same_typed_summary_grant')
    product_ref=value['product_codex_operation_registration'];product_raw=read(product_ref)
    product=json.loads(product_raw)
    require(product.get('model')=='gpt-6.1-sol'and product.get('reasoning_effort')=='medium'
        and product.get('service_owner')==owner and product.get('local_port')==8908,
        'Codex_same_local_service_model_effort')
    require(product.get('review_state')=='Root_reviewed_product_Codex_operation_v1'
        and product.get('maximum_calls_per_binding')==1 and product.get('maximum_active_calls')==1
        and product.get('vision_calls')==0 and product.get('no_automatic_retry')is True,
        'new_closed_operation_not_finite_grant_reuse')
    require(value.get('Original_profile_product_Codex_v1_reviewed')is True
        and a.data.get('Original_profile_product_Codex_v1_reviewed')is True
        and value.get('original_profile_registration')==a.data.get('original_profile_registration'),
        'common_profiles_same_explicit_typed_summary_authority')
    rows=value['source_pins']
    require(a.data.get('Team_R01_R02_operator_observation_v1_reviewed')is True,'R01_same_typed_Root_authority')
    r01_r02_sources(value)
    require(value.get('Team_registration_metadata_v1_reviewed')is True and value.get('Team_reference_version_save_v1_reviewed')is True,'registration_new_explicit_local_metadata_authority')
    require(value.get('Team_saved_Rn_direct_PDF_v1_reviewed')is True and a.data.get('Team_saved_Rn_direct_PDF_v1_reviewed')is True,'PDF_explicit_new_presentation_authority')
    require(value.get('Team_concise_operator_display_v1_reviewed')is True and a.data.get('Team_concise_operator_display_v1_reviewed')is True,'concise_explicit_new_presentation_authority')
    require(value.get('Original_scope_saved_Rn_downloads_v1_reviewed',False)is a.data.get('Original_scope_saved_Rn_downloads_v1_reviewed',False),'same_optional_original_saved_reports_authority')
    require(value.get('Team_frozen_operator_assets_v2_reviewed',False)is a.data.get('Team_frozen_operator_assets_v2_reviewed',False),'same_optional_frozen_assets_authority')
    for flag in ('Team_readable_product_choice_v1_reviewed','Team_named_geometry_reuse_v2_reviewed','Team_named_geometry_reference_v1_reviewed','Team_product_start_v1_reviewed'):
        require(value.get(flag)is True and a.data.get(flag)is True,'reuse_same_explicit_Root_metadata_authority')
    component_enabled=value.get('Team_component_projection_v1_reviewed')is True
    require(a.data.get('Team_component_projection_v1_reviewed',False)is component_enabled,
            'component_same_explicit_Root_presentation_authority')
    names=SOURCES|({COMPONENT}if component_enabled else set())
    require(len(rows)==len(names) and {str(path(r['path']))for r in rows}=={str(ROOT/n)for n in names},'summary_exact_presentation_sources')
    existing={str(path(r['path'])):r for r in a.rows}
    require(all(existing.get(str(path(r['path'])))==r for r in rows),'summary_same_registered_source_union')
    def verify():
        a.verify(); require(read(ref)==raw,'summary_registration_unchanged')
        # a.verify() just read the complete registered source union.
        # Require the exact live subset; do not reopen the same 57 files here.
        live_sources={row['path']:row for row in a.rows}
        require(len(live_sources)==len(a.rows) and all(
            type(row['bytes'])is int and live_sources.get(row['path'])==row
            for row in rows),'summary_same_live_source_union')
        require(a.data.get('Team_R01_R02_operator_observation_v1_reviewed')is True,'R01_same_typed_Root_authority')
        r01_r02_sources(value)
        require(read(product_ref)==product_raw,'Codex_product_grant_unchanged')
    verify()
    return value, verify


def registered_product_labels(body):
    """Root-approved 3CAD category descriptions, not company part numbers."""
    require(type(body)is bytes,'choice_exact_registered_response')
    pairs=(('알루미늄 프레임 · 신규형',REGISTERED_PRODUCT_SCOPE['ANMF']['ko']),
           ('알루미늄 프레임',REGISTERED_PRODUCT_SCOPE['AMF']['ko']),
           ('Khung nhôm · mẫu mới',REGISTERED_PRODUCT_SCOPE['ANMF']['vi']),
           ('Khung nhôm',REGISTERED_PRODUCT_SCOPE['AMF']['vi']))
    require(all(body.count(old.encode())>=1 for old,_ in pairs[:2]),'choice_exact_original_labels')
    for old,new in pairs: body=body.replace(old.encode(),new.encode())
    return body


def checked_presentation_module(extra, name):
    row=next(r for r in extra['source_pins']if path(r['path'])==ROOT/name)
    raw=read(row);module=ModuleType('_Team40_checked_'+name.replace('/','_').replace('.','_'))
    module.__file__=str(ROOT/name);module.__package__='mnc_harness'
    exec(compile(raw,module.__file__,'exec',dont_inherit=True),module.__dict__)
    return module


def frozen_assets(outer,extra,qualified):
    if extra.get('Team_frozen_operator_assets_v2_reviewed',False)is not True:return outer
    module=checked_presentation_module(extra,FROZEN_ASSETS)
    # The original-scope adapter script remains dynamic: frozen helper2
    # allows v2, so no alias/version assumption grants it cached admission.
    names={NAV_SCRIPT:NAV_JS,NAMED_SCRIPT:NAMED_JS,SCRIPT:JS,
        '/product-capture-advisory-v1.js':'mnc_harness/roi_inspection_static/product-capture-advisory-v1.js',
        '/product-capture-advisory-binding-v1.js':'mnc_harness/roi_inspection_static/product-capture-advisory-binding-v1.js',
        '/operator-saved-report-pdf-v1.js':'mnc_harness/roi_inspection_static/operator-saved-report-pdf-v1.js'}
    rows=[dict(route=route,source=next(r for r in extra['source_pins']if path(r['path'])==ROOT/name))
          for route,name in names.items()]
    original=outer.cached.original
    return module.FrozenOperatorAssets(outer,rows=rows,read_source=read,verify_startup=qualified,
        gate=original.gate,tasks=original.tasks,authorized=True)


def complete_presentation(outer,extra,qualified):
    module=checked_presentation_module(extra,PRODUCT_START)
    rows=[r for r in extra['source_pins']if str(path(r['path']))in{str(ROOT/n)for n in PRODUCT_START_FILES}]
    landing=module.install_product_start(outer,verify=qualified,source_pins=rows,
        authorized=extra.get('Team_product_start_v1_reviewed')is True)
    if hasattr(outer.app.state,'product_codex_profiles_v2'):
        inner=outer.app
        old=next(r for r in inner.routes if getattr(r,'path','')=='/product-start'
            and getattr(r,'methods',None)=={'GET'})
        index=inner.router.routes.index(old);previous=old.endpoint
        @inner.get('/product-start')
        def common_home():
            qualified();response=previous()
            require(response.status_code==200 and response.body.count(b'</main>')==1,'common_home_original_boundary')
            links=('<section><h2>저장 결과·보고서 / Kết quả và báo cáo</h2>'
                '<p><a href="/product-profile-reports/thread?lang=ko">나사산 보고서 · Báo cáo ren</a></p>'
                '<p><a href="/product-profile-reports/surface?lang=ko">표면 보고서 · Báo cáo bề mặt</a></p>'
                '<p>원 검사 화면에서 검사한 뒤 이 목록에서 결과를 선택하세요. '
                'Sau khi kiểm tra ở giao diện gốc, chọn kết quả trong danh sách này.</p></section>')
            return HTMLResponse(response.body.replace(b'</main>',links.encode()+b'</main>',1),headers={'Cache-Control':'no-store'})
        new=inner.router.routes.pop();inner.router.routes.remove(old);inner.router.routes.insert(index,new)
    return frozen_assets(landing,extra,qualified)


def install_registered_product_labels(inner,qualified):
    for route in ('/photo-registration','/Team-photo-registration-v5.js'):
        matches=[r for r in inner.routes if getattr(r,'path','')==route and getattr(r,'methods',None)=={'GET'}]
        require(len(matches)==1,'choice_exact_registered_route')
        old=matches[0];index=inner.router.routes.index(old);previous=old.endpoint
        def make_response(original,script):
            def response():
                qualified();value=original()
                require(value.status_code==200,'choice_original_response')
                return Response(registered_product_labels(value.body),
                    media_type='text/javascript'if script else'text/html',headers={'Cache-Control':'no-store'})
            return response
        inner.add_api_route(route,make_response(previous,route.endswith('.js')),methods=['GET'])
        new=inner.router.routes.pop();inner.router.routes.remove(old);inner.router.routes.insert(index,new)


def create_app(*, registration, owner):
    extra, verify=summary_authority(registration,owner)
    outer=base_app(registration=registration,owner=owner); inner=outer.app
    def qualified(): verify(); outer.cached.verify()
    outer.verify=qualified
    inner.state._Team40_presentation_sources=extra['source_pins']
    reuse=checked_presentation_module(extra,REUSE_API)
    reuse.install_roi_reuse(inner,verify=qualified,authorized=extra.get('Team_named_geometry_reuse_v2_reviewed')is True and extra.get('Team_named_geometry_reference_v1_reviewed')is True)
    modules=pdf_modules(extra)
    pdf=modules['mnc_harness/operator_saved_report_pdf_v2.py'];concise=modules['mnc_harness/operator_concise_display_v1.py']
    component_fragment=None
    if extra.get('Team_component_projection_v1_reviewed')is True:
        row=next(r for r in extra['source_pins']if path(r['path'])==ROOT/COMPONENT)
        raw=read(row);module=ModuleType('_Team15_reviewed_component_projection')
        module.__file__=str(ROOT/COMPONENT)
        exec(compile(raw,module.__file__,'exec',dont_inherit=True),module.__dict__)
        def component_fragment(photo,mapping,bundle,context,current,language,*,current_bundle=None):
            # retained() invokes engine15's original request/worker/quiescence seal.
            retained=inner.state.team_product_journal.retained(photo,mapping['source_analysis_id'])
            result=retained['record']['result']
            projected=module.project_detected_components(retained,
                declared_assessment_digest=result['component_type_assessment_sha256'],
                bundle=bundle,mapping=mapping,declared_mapping_digest=digest(mapping),
                current_bundle=bundle if current_bundle is None else current_bundle,current_context=context,current=current,language=language)
            return machine_component_types(projected,language)
    # Replace only the inherited named-controller asset route. The base app,
    # model/delegate routes, source guards and saved documents remain intact.
    named_scripts=[r for r in inner.routes if getattr(r,'path','')==BASE_NAMED_SCRIPT
                   and 'GET'in getattr(r,'methods',set())]
    require(BASE_NAMED_SCRIPT=='/Team-named-ROI-operator-v6.js' and len(named_scripts)==1,
            'named_exact_inherited_script_route')
    inner.router.routes.remove(named_scripts[0])
    @inner.get(NAMED_SCRIPT)
    def named_script():
        qualified();row=next(r for r in extra['source_pins']if path(r['path'])==ROOT/NAMED_JS)
        return Response(read(row),media_type='text/javascript',headers={'Cache-Control':'no-store'})
    summarypins=[dict(r,path=next(n for n in FILES if path(r['path'])==ROOT/n))
                 for r in extra['source_pins']if str(path(r['path']))in{str(ROOT/n)for n in FILES}]
    install_operator_summary(inner,scope='team-amf-anmf',source_pins=summarypins,
        script_path='/operator-multi-roi/team-multi-roi-v1.js',component_fragment=component_fragment)
    install_r01_r02(inner,extra,qualified)
    install_report_history_capture(inner,qualified)
    install_current_report_fragment(inner,qualified,concise.concise_fragment)

    @inner.get('/api/operator-summary-report/{photo}/{key}',response_class=HTMLResponse)
    def report_summary(photo:str,key:str,report_revision:int,lang:str='ko'):
        """Current-only derived fragment, never writes or relabels a historical Rn."""
        qualified(); require(lang in('ko','vi')and str(UUID(photo))==photo and str(UUID(key))==key
            and type(report_revision)is int and report_revision>=0,'summary_report_identity')
        side=inner.state.product_multi_roi_v1; side['verify']()
        repo=side['store'];bridge=side['bridge'];mapping=repo.mapping(photo,key)
        # Retain original report revision existence/meaning and original source qualification.
        report=repo.report(key,report_revision)if report_revision else repo.report(key)
        require(report['revision']==report_revision,'summary_same_saved_report_revision')
        bundle=repo.get(photo);context=bridge.context(photo)
        if not repo.current(bundle,mapping,context):
            return HTMLResponse('',headers={'Cache-Control':'no-store'})
        original=bridge.source(photo,mapping['source_analysis_id'])
        fresh=map_original(repo.get(photo,mapping['bundle_revision']),original)
        require(all(mapping[k]==v for k,v in fresh.items()),'summary_report_original_mapping')
        record=inner.state.team_product_journal.retained(photo,mapping['source_analysis_id'])['record']
        current=repo.current(repo.get(photo),mapping,bridge.context(photo))
        value=project_summary(scope='team-amf-anmf',record=record,mapping=mapping,current=current,
                              language=lang,review_actions_available=True)
        expected=(digest(context),digest(bundle),digest(mapping),digest(report))
        fragment=render_summary(value,lang)
        if component_fragment is not None:
            fragment+=component_fragment(photo,mapping,repo.get(photo,mapping['bundle_revision']),
                                         context,current,lang)
        authored=inner.state.operator_r01_r02_v1['read_saved'](photo,key,report_revision,lang)
        require(digest(authored['mapping'])==digest(mapping)
            and digest(authored['operator_report'])==digest(report),
            'combined_summary_exact_requested_Rn')
        fragment+=authored['html']
        fragment=concise.concise_fragment(fragment,lang)
        qualified()
        # Final current/context/map/Rn read after source verification. No further
        # rendering or source validation follows this linearization point.
        final_context=bridge.context(photo)
        final_mapping=repo.mapping(photo,key);final_bundle=repo.get(photo)
        final_report=repo.report(key,report_revision)if report_revision else repo.report(key)
        same=(repo.current(final_bundle,final_mapping,final_context)
              and final_mapping['source_analysis_id']==mapping['source_analysis_id']
              and final_report['revision']==report_revision
              and (digest(final_context),digest(final_bundle),digest(final_mapping),digest(final_report))==expected)
        # The combined reader validates the private native seal and exact authored
        # Rn. This final context/map/Rn/evidence read joins its rendered fragment.
        same=same and operator_snapshot_current(inner,photo,key,authored,latest=False)
        if not same:fragment=''
        return HTMLResponse(fragment,headers={'Cache-Control':'no-store'})

    capturepins=[r for r in extra['source_pins']if str(path(r['path']))in{str(ROOT/n)for n in CAPTURE_FILES}]
    require(len(capturepins)==4 and len({str(path(r['path']))for r in capturepins})==4,'capture_exact_four_distinct_sources')
    install_capture_advisory(inner,store=inner.state.store,verify=qualified,source_pins=capturepins)
    @inner.get('/product-capture-advisory-v1.js')
    def capture_installer():
        qualified();row=next(r for r in capturepins if path(r['path'])==ROOT/'mnc_harness/roi_inspection_static/product-capture-advisory-v1.js')
        return Response(read(row),media_type='text/javascript',headers={'Cache-Control':'no-store'})
    @inner.get('/product-capture-advisory-binding-v1.js')
    def capture_binding():
        qualified();row=next(r for r in capturepins if path(r['path'])==ROOT/'mnc_harness/roi_inspection_static/product-capture-advisory-binding-v1.js')
        return Response(read(row),media_type='text/javascript',headers={'Cache-Control':'no-store'})

    # Append only to the new response. Original page, old scripts and saved Rn bytes stay fixed.
    routes=[r for r in inner.routes if getattr(r,'path','')=='/operator-multi-roi/{photo}'and'GET'in getattr(r,'methods',set())]
    require(len(routes)==1,'summary_existing_named_page'); old=routes[0];index=inner.router.routes.index(old);previous=old.endpoint
    @inner.get('/operator-multi-roi/{photo}')
    def page(photo:str):
        qualified();response=previous(photo)
        require(response.body.count(b'</body>')==1,'summary_page_boundary')
        old_named_tag=('<script src="'+BASE_NAMED_SCRIPT+'"></script>').encode()
        new_named_tag=('<script src="'+NAMED_SCRIPT+'"></script>').encode()
        require(response.body.count(old_named_tag)==1 and new_named_tag not in response.body,
                'named_exact_single_script_tag_replacement')
        body=response.body.replace(old_named_tag,new_named_tag)
        require(body.count(('<script src="'+NAV_SCRIPT+'"></script>').encode())==0,'navigation_not_already_mounted')
        return HTMLResponse(body.replace(b'</body>','<style media="print">h2,h3,h4,h5{break-after:avoid-page;page-break-after:avoid}#reportNotes>.print-notes:last-child{margin-bottom:0}#reportNotes>.print-notes:last-child>p:last-child{margin-bottom:0}</style>'.encode()+('<script src="'+SCRIPT+'"></script><script src="/product-capture-advisory-v1.js"></script><script src="/product-capture-advisory-binding-v1.js"></script><style>#productCaptureAdvisoryV1{background:#fff;border-left:4px solid #e35929;padding:12px 16px;margin:12px 0}@media print{#productCaptureAdvisoryV1{display:none!important}}</style><script src="'+NAV_SCRIPT+'"></script><script src="/operator-saved-report-pdf-v1.js"></script></body>').encode()),
                            headers={'Cache-Control':'no-store'})
    new=inner.router.routes.pop();inner.router.routes.remove(old);inner.router.routes.insert(index,new)
    @inner.get(SCRIPT)
    def script():
        qualified();row=next(r for r in extra['source_pins']if path(r['path'])==ROOT/JS)
        return Response(read(row),media_type='text/javascript',headers={'Cache-Control':'no-store'})
    @inner.get(NAV_SCRIPT)
    def navigation_script():
        qualified();row=next(r for r in extra['source_pins']if path(r['path'])==ROOT/NAV_JS)
        return Response(read(row),media_type='text/javascript',headers={'Cache-Control':'no-store'})
    registrationpins=[r for r in extra['source_pins']if str(path(r['path']))in{str(ROOT/n)for n in REGISTRATION_FILES}]
    @inner.get('/operator-saved-report-pdf-v1.js')
    def pdf_script():
        qualified();name='mnc_harness/roi_inspection_static/operator-saved-report-pdf-v1.js'
        sha,size=PDF_PINS[name]
        return Response(read({'path':name,'sha256':sha,'bytes':size}),media_type='text/javascript',headers={'Cache-Control':'no-store'})
    def pdf_snapshot(photo,key,revision,language):
        qualified()
        value=inner.state.operator_r01_r02_v1['read_saved'](photo,key,revision,language)
        require(value['mapping']['photo_id']==photo and value['mapping']['mapping_id']==key
                and value['operator_report']['revision']==revision,'PDF_exact_saved_snapshot')
        return value
    def pdf_build(value,language):
        mapping=value['mapping'];photo=mapping['photo_id'];key=mapping['mapping_id'];revision=value['operator_report']['revision']
        source=inner.state.product_multi_roi_v1['bridge'].source(photo,mapping['source_analysis_id'])
        require(source['record_sha256']==mapping['source_record_sha256'],'PDF_strict_original_source')
        image=pdf.stable_bytes(inner.state.store.image_path(photo),mapping['image']['image_sha256'])
        # The existing summary route provides the exact saved authored fragment
        # for a current map. Historical maps retain their original saved Rn with
        # the historical scope label, not a fabricated current summary.
        if value['current']:
            response=report_summary(photo,key,revision,language)
            require(response.status_code==200 and type(response.body)is bytes and len(response.body)>0,'PDF_same_saved_summary')
            fragment=response.body.decode('utf-8')
        else:
            side=inner.state.product_multi_roi_v1
            historical_bundle=side['store'].get(photo,mapping['bundle_revision'])
            context=side['bridge'].context(photo)
            retained=inner.state.team_product_journal.retained(photo,mapping['source_analysis_id'])
            require(retained['record_sha256']==mapping['source_record_sha256'],'PDF_historical_same_machine_record')
            fragment=historical_machine_summary(retained['record'],mapping,language)
            if component_fragment is not None:
                fragment+=component_fragment(photo,mapping,historical_bundle,context,False,language,
                    current_bundle=side['store'].get(photo))
            fragment+=concise.concise_fragment(value['html'],language)
        css=b'\n'.join(read({'path':name,'sha256':PDF_PINS[name][0],'bytes':PDF_PINS[name][1]})for name in (pdf.POINTER_STYLE,pdf.STYLE)).decode('utf-8')
        css+='\n@media print{h2,h3,h4,h5{break-after:avoid-page;page-break-after:avoid}#operatorReportSummaryV1 h2{font-size:11pt}#operatorReportSummaryV1 h3{font-size:10pt}#operatorReportSummaryV1 p,#operatorReportSummaryV1 li{font-size:9pt;line-height:1.25;margin:1mm 0}}'
        name='mnc_harness/branding_static/mnc-electronics-logo.png';sha,size=PDF_PINS[name]
        logo=read({'path':name,'sha256':sha,'bytes':size})
        return pdf.static_document(value,language=language,css=css,photo_png=image,
            semantic_png=source.get('semantic_png'),logo_png=logo,fragment=fragment)
    renderer=pdf.Renderer(ROOT/'runtime/local-saved-report-PDF-v1'/owner,
        job_type=modules['mnc_harness/process_runner.py']._WindowsJob,
        bind_cpu=modules['profiles/reviewed-product-session-v7/ownership_v1.py'].bind_owned_CPU_two_processors,verify=qualified)
    registered=install_registration_page(CaptureAdmissionASGI(outer),verify=qualified,
        source_pins=registrationpins,authorized=extra.get('Team_registration_metadata_v1_reviewed'))
    install_registered_product_labels(inner,qualified)
    registered=reuse.ReuseAdmissionASGI(registered,verify=qualified,authorized=extra.get('Team_named_geometry_reuse_v2_reviewed')is True)
    local=pdf.install(inner,outer=registered,renderer=renderer,snapshot=pdf_snapshot,build=pdf_build,verify=qualified)
    if extra.get('Original_scope_saved_Rn_downloads_v1_reviewed',False)is not True:return complete_presentation(local,extra,qualified)
    reader_module=modules['mnc_harness/original_saved_report_downloads_v6.py']
    grant_ref=extra.get('original_saved_reports_registration')
    require(type(grant_ref)is dict and set(grant_ref)=={'path','sha256','bytes'},'Root_original_saved_report_grant_pin')
    require(grant_ref in outer.a.rows,'original_saved_report_grant_in_same_source_union')
    grant_raw=read(grant_ref);grant=json.loads(grant_raw)
    def original_reports_qualified():
        qualified();require(read(grant_ref)==grant_raw,'original_saved_report_grant_unchanged')
    own_check=reader_module.original_owner_verifier(read_source=read,
        helper=modules['profiles/reviewed-product-session-v7/ownership_v1.py'],
        windows_api=modules['mnc_harness/process_runner.py']._WindowsApi)
    catalogue=reader_module.ReportCatalogue(grant,authorized=True,verify=original_reports_qualified,
        check_original_owner=own_check,read_source=read)
    def named_document(snapshot):
        require(snapshot.get('mode')=='surface-named'and snapshot['scope']=='surface-native9','Surface_named_saved_document_only')
        css=b'\n'.join(read({'path':name,'sha256':PDF_PINS[name][0],'bytes':PDF_PINS[name][1]})for name in (pdf.POINTER_STYLE,pdf.STYLE)).decode('utf-8')
        ko=snapshot['language']=='ko';fragment='<section><h2>'+('검사 요약'if ko else'Tóm tắt kiểm tra')+'</h2><p>'+escape(snapshot['machine_decision'])+'</p><p>'+('전체사진 분석의 의심 위치를 저장된 부위에 표시한 결과입니다. 부위별 독립 판정이 아닙니다.'if ko else'Vị trí nghi ngờ từ phân tích toàn ảnh được hiển thị trên các vùng đã lưu; không phải đánh giá độc lập từng vùng.')+'</p></section>'
        fragment+= '<section>'+''.join('<p><strong>'+escape(k)+':</strong> '+escape(v)+'</p>'for k,v in snapshot['machine_metadata'])+'</section>'
        name='mnc_harness/branding_static/mnc-electronics-logo.png';sha,size=PDF_PINS[name]
        return pdf.static_document(snapshot,language=snapshot['language'],css=css,
            photo_png=snapshot['photo_png'],semantic_png=None,logo_png=read({'path':name,'sha256':sha,'bytes':size}),fragment=fragment)
    names=(reader_module.SELF,reader_module.JS,reader_module.CSS,reader_module.ORIGINAL)
    readerpins=[{'path':name,'sha256':PDF_PINS[name][0],'bytes':PDF_PINS[name][1]}for name in names]
    final=reader_module.install(inner,outer=local,reports=catalogue,renderer=renderer,
        verify=original_reports_qualified,read_source=read,source_pins=readerpins,render_document=named_document)
    # Product Codex is a source-gated overlay on this same app. Its saved
    # callback is used by BOTH default summary and exact saved-Rn PDF paths above.
    require(component_enabled_for_Codex(extra),'Codex_original_component_capability_required')
    codex=product_codex_modules(extra)
    api=codex['mnc_harness/product_codex_report_api_v7.py']
    inner.state._product_Codex_original_readers=(inner.state.operator_r01_r02_v1['read_current'],
                                               inner.state.operator_r01_r02_v1['read_saved'])
    group=[next(r for r in extra['source_pins']if path(r['path'])==ROOT/name)for name in PRODUCT_CODEX_FILES]
    final=api.install_product_codex_report(final,registration=extra['product_codex_operation_registration'],
        read_pin=read,verify=qualified,source_pins=group,project_components=module.project_detected_components,
        authorized=extra.get('Team_product_Codex_operation_v1_reviewed')is True,local_port=8908)
    require(inner.state.product_codex_operation_v1['generated_primary_already_arranged']is True,
        'operation_same_Rn_primary_already_arranged')
    final=install_common_profiles(final,inner,extra,qualified,codex,pdf=pdf,renderer=renderer,
        modules=modules,project_components=module.project_detected_components,owner=owner)
    return complete_presentation(final,extra,qualified)


def component_enabled_for_Codex(extra):
    return extra.get("Team_component_projection_v1_reviewed")is True
