"""Team15 typed34 presentation with same-Rn authored R01/R02 and navigation.

The old source authority, controller, claims, model and Rn documents remain intact.
An extra Root registration binds only this presentation; no query permissions added.
"""
import json
import sys
from types import ModuleType
import hashlib
from html import escape
from uuid import UUID
from fastapi.responses import HTMLResponse, Response
from .team_amf_anmf_contract_v4 import ROOT, path, read, require
from .Team_named_ROI_local_delegate_v11 import Authority
from .Team_named_ROI_local_factory_v21 import create_app as base_app, SCRIPT as BASE_NAMED_SCRIPT
from .product_operator_summary_api_v9 import install_operator_summary, FILES
from .product_operator_summary_v1 import project_summary, render_summary
from .product_multi_roi_v1 import map_original
from .manual_roi import digest
from .product_capture_advisory_api_v3 import install_capture_advisory, FILES as CAPTURE_FILES

from .Team_photo_registration_api_v5 import install_registration_page, FILES as REGISTRATION_FILES

SELF='mnc_harness/Team_named_ROI_operator_factory_v34.py'
CLI='tools/run-Team-named-ROI-operator-v34.py'
OWNER='profiles/reviewed-Team-named-ROI-local-session-v34/run-owned-Team-named-ROI-local-session-v34.py'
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
        body=_capture_report_revision(response.body)
        require(body==pointer+b'\n'+_capture_report_revision(base)+suffix and body.endswith(b'\n'+r01),
            'history_unchanged_summary_R01_suffix')
        return Response(body,media_type='text/javascript',headers={'Cache-Control':'no-store'})
    new=inner.router.routes.pop();inner.router.routes.remove(old);inner.router.routes.insert(index,new)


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


def install_current_report_fragment(inner,qualified):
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
        body=response.body+value['html'].encode('utf-8')
        if expected_report_revision is not None and expected_report_revision!=revision:body=b''
        qualified()
        if not operator_snapshot_current(inner,photo,expected_mapping_id,value,latest=True):body=b''
        return HTMLResponse(body,headers={'Cache-Control':'no-store','X-Team-Report-Revision':str(revision)})
    new=inner.router.routes.pop();inner.router.routes.remove(old);inner.router.routes.insert(index,new)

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
    rows=value['source_pins']
    require(a.data.get('Team_R01_R02_operator_observation_v1_reviewed')is True,'R01_same_typed_Root_authority')
    r01_r02_sources(value)
    require(value.get('Team_registration_metadata_v1_reviewed')is True and value.get('Team_reference_version_save_v1_reviewed')is True,'registration_new_explicit_local_metadata_authority')
    component_enabled=value.get('Team_component_projection_v1_reviewed')is True
    require(a.data.get('Team_component_projection_v1_reviewed',False)is component_enabled,
            'component_same_explicit_Root_presentation_authority')
    names=SOURCES|({COMPONENT}if component_enabled else set())
    require(len(rows)==len(names) and {str(path(r['path']))for r in rows}=={str(ROOT/n)for n in names},'summary_exact_presentation_sources')
    existing={str(path(r['path'])):r for r in a.rows}
    require(all(existing.get(str(path(r['path'])))==r for r in rows),'summary_same_registered_source_union')
    def verify():
        a.verify(); require(read(ref)==raw,'summary_registration_unchanged')
        for row in rows:read(row)
        require(a.data.get('Team_R01_R02_operator_observation_v1_reviewed')is True,'R01_same_typed_Root_authority')
        r01_r02_sources(value)
    verify()
    return value, verify


def create_app(*, registration, owner):
    extra, verify=summary_authority(registration,owner)
    outer=base_app(registration=registration,owner=owner); inner=outer.app
    def qualified(): verify(); outer.cached.verify()
    outer.verify=qualified
    component_fragment=None
    if extra.get('Team_component_projection_v1_reviewed')is True:
        row=next(r for r in extra['source_pins']if path(r['path'])==ROOT/COMPONENT)
        raw=read(row);module=ModuleType('_Team15_reviewed_component_projection')
        module.__file__=str(ROOT/COMPONENT)
        exec(compile(raw,module.__file__,'exec',dont_inherit=True),module.__dict__)
        def component_fragment(photo,mapping,bundle,context,current,language):
            # retained() invokes engine15's original request/worker/quiescence seal.
            retained=inner.state.team_product_journal.retained(photo,mapping['source_analysis_id'])
            result=retained['record']['result']
            projected=module.project_detected_components(retained,
                declared_assessment_digest=result['component_type_assessment_sha256'],
                bundle=bundle,mapping=mapping,declared_mapping_digest=digest(mapping),
                current_bundle=bundle,current_context=context,current=current,language=language)
            chunks=[]
            for region in projected['regions']:
                predictions=[c for c in region['components']if c['type']is not None]
                if predictions:
                    chunks.append('<h4>'+escape(str(region['number'])+' · '+region['name'])+'</h4>')
                    for item in predictions:
                        chunks.append('<p>'+escape(item['type'])+' · '+escape(item['type_provenance'])+
                                      '<br>'+escape(item['scope_note'])+'</p>')
            remaining=projected['unprocessed_detected_component_count']
            if remaining:
                label='유형 모델 미처리 검출 부위: 'if language=='ko'else'Vùng phát hiện chưa được mô hình loại xử lý: '
                chunks.append('<p>'+label+str(remaining)+'</p>')
            return '<section class="Team15-detected-components">'+''.join(chunks)+'</section>'if chunks else ''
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
    install_current_report_fragment(inner,qualified)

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
        return HTMLResponse(body.replace(b'</body>','<style media="print">#reportNotes>.print-notes:last-child{margin-bottom:0}#reportNotes>.print-notes:last-child>p:last-child{margin-bottom:0}</style>'.encode()+('<script src="'+SCRIPT+'"></script><script src="/product-capture-advisory-v1.js"></script><script src="/product-capture-advisory-binding-v1.js"></script><style>#productCaptureAdvisoryV1{background:#fff;border-left:4px solid #e35929;padding:12px 16px;margin:12px 0}@media print{#productCaptureAdvisoryV1{display:none!important}}</style><script src="'+NAV_SCRIPT+'"></script></body>').encode()),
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
    return install_registration_page(CaptureAdmissionASGI(outer),verify=qualified,
        source_pins=registrationpins,authorized=extra.get('Team_registration_metadata_v1_reviewed'))
