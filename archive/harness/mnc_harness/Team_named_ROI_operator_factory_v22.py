"""Optional Team10 basic summary on the unchanged named/delegate v5 app.

The old source authority, controller, claims, model and Rn documents remain intact.
An extra Root registration binds only this presentation; no query permissions added.
"""
import json
from uuid import UUID
from fastapi.responses import HTMLResponse, Response
from .team_amf_anmf_contract_v3 import ROOT, path, read, require
from .Team_named_ROI_local_delegate_v7 import Authority
from .Team_named_ROI_local_factory_v17 import create_app as original_app
from .product_operator_summary_api_v7 import install_operator_summary, FILES
from .product_operator_summary_v1 import project_summary, render_summary
from .product_multi_roi_v1 import map_original
from .manual_roi import digest
from .product_capture_advisory_api_v3 import install_capture_advisory, FILES as CAPTURE_FILES

SELF='mnc_harness/Team_named_ROI_operator_factory_v22.py'
CLI='tools/run-Team-named-ROI-operator-v22.py'
OWNER='profiles/reviewed-Team-named-ROI-local-session-v22/run-owned-Team-named-ROI-local-session-v22.py'
JS='mnc_harness/roi_inspection_static/Team-operator-summary-report-v3.js'
SCRIPT='/Team-operator-summary-report-v3.js'
SOURCES=set(FILES)|{SELF,CLI,OWNER,JS}|set(CAPTURE_FILES)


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
    require(len(rows)==11 and {str(path(r['path']))for r in rows}=={str(ROOT/n)for n in SOURCES},'summary_exact_presentation_sources')
    existing={str(path(r['path'])):r for r in a.rows}
    require(all(existing.get(str(path(r['path'])))==r for r in rows),'summary_same_registered_source_union')
    def verify():
        a.verify(); require(read(ref)==raw,'summary_registration_unchanged')
        for row in rows:read(row)
    verify()
    return value, verify


def create_app(*, registration, owner):
    extra, verify=summary_authority(registration,owner)
    outer=original_app(registration=registration,owner=owner); inner=outer.app
    original_verify=outer.verify
    def qualified(): original_verify(); verify()
    outer.verify=qualified
    summarypins=[dict(r,path=next(n for n in FILES if path(r['path'])==ROOT/n))
                 for r in extra['source_pins']if str(path(r['path']))in{str(ROOT/n)for n in FILES}]
    install_operator_summary(inner,scope='team-amf-anmf',source_pins=summarypins,
        script_path='/operator-multi-roi/team-multi-roi-v1.js')

    @inner.get('/api/operator-summary-report/{photo}/{key}',response_class=HTMLResponse)
    def report_summary(photo:str,key:str,report_revision:int,lang:str='ko'):
        """Current-only derived fragment, never writes or relabels a historical Rn."""
        qualified(); require(lang in('ko','vi')and str(UUID(photo))==photo and str(UUID(key))==key
            and type(report_revision)is int and report_revision>=0,'summary_report_identity')
        side=inner.state.product_multi_roi_v1; side['verify']()
        repo=side['store'];bridge=side['bridge'];mapping=repo.mapping(photo,key)
        # Retain original report revision existence/meaning and original source qualification.
        report=repo.report(key,report_revision)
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
        qualified()
        # Final current/context/map/Rn read after source verification. No further
        # rendering or source validation follows this linearization point.
        final_context=bridge.context(photo)
        final_mapping=repo.mapping(photo,key);final_bundle=repo.get(photo)
        final_report=repo.report(key,report_revision)
        same=(repo.current(final_bundle,final_mapping,final_context)
              and final_mapping['source_analysis_id']==mapping['source_analysis_id']
              and final_report['revision']==report_revision
              and (digest(final_context),digest(final_bundle),digest(final_mapping),digest(final_report))==expected)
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
        return HTMLResponse(response.body.replace(b'</body>','<style media="print">#reportNotes>.print-notes:last-child{margin-bottom:0}#reportNotes>.print-notes:last-child>p:last-child{margin-bottom:0}</style>'.encode()+('<script src="'+SCRIPT+'"></script><script src="/product-capture-advisory-v1.js"></script><script src="/product-capture-advisory-binding-v1.js"></script><style>#productCaptureAdvisoryV1{background:#fff;border-left:4px solid #e35929;padding:12px 16px;margin:12px 0}@media print{#productCaptureAdvisoryV1{display:none!important}}</style></body>').encode()),
                            headers={'Cache-Control':'no-store'})
    new=inner.router.routes.pop();inner.router.routes.remove(old);inner.router.routes.insert(index,new)
    @inner.get(SCRIPT)
    def script():
        qualified();row=next(r for r in extra['source_pins']if path(r['path'])==ROOT/JS)
        return Response(read(row),media_type='text/javascript',headers={'Cache-Control':'no-store'})
    return CaptureAdmissionASGI(outer)
