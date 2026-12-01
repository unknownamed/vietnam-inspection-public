"""One archived Team7 photo/map/R1 display. No Delegate or model lifecycle authority."""
import json,sqlite3
from contextlib import closing
from urllib.parse import parse_qsl,urlencode
from uuid import UUID
from fastapi.responses import HTMLResponse,Response
from .team_amf_anmf_contract_v3 import ROOT,path,read,require
from .Team_named_ROI_local_delegate_v1 import Authority as OriginalAuthority
from .Team_multi_roi_submission_v1 import create_app as cached_app
from .product_operator_summary_api_v6 import install_operator_summary,FILES
from .product_operator_summary_v1 import project_summary,render_summary
from .product_multi_roi_v1 import map_original
from .manual_roi import digest

SELF='mnc_harness/Team_named_ROI_operator_factory_v15.py'
CLI='tools/run-Team-named-ROI-operator-v15.py'
OWNER='profiles/reviewed-Team-named-ROI-local-session-v15/run-owned-Team-named-ROI-local-session-v15.py'
REPORT_JS='mnc_harness/roi_inspection_static/Team-operator-summary-report-v1.js'
REPORT_SCRIPT='/Team-operator-summary-report-v1.js'
SOURCES=set(FILES)|{SELF,CLI,OWNER,REPORT_JS}
BASE_REG='qa-output/product-release-actual-v1/Root-Team-named-ROI-local-display2-registration-v1.json'
BASE_SHA='03d5044eefe9a79df90ae0440386bef63099efa8fb8cffccab790a9062b48c85'
BASE_BYTES=34577
PHOTO='00000000-0000-4000-8000-e1cdf7627509'
ASSESSMENT='00000000-0000-4000-8000-0f718e82936e'
MAPPING='00000000-0000-4000-8000-4102dba2db44'
STORE='00000000-0000-4000-8000-e83b02a3b2c1'
CASE={'photo_id':PHOTO,'assessment_id':ASSESSMENT,'mapping_id':MAPPING,'bundle_revision':2,'report_revision':1}
PORT=8904

class DisplayAuthority:
    def __init__(self,ref):
        self.ref=ref;self.raw=read(ref);d=self.data=json.loads(self.raw)
        require(d.get('review_state')=='Root_reviewed_Team7_archived_summary_display_v2'
            and d.get('scope')=='team-amf-anmf'and d.get('host')=='127.0.0.1'and d.get('port')==PORT,
            'readonly_display_fixed_Root_authority')
        require(type(d.get('new_model_calls_allowed'))is int and d['new_model_calls_allowed']==0
            and all(d.get(k)is False for k in('automatic_query','automatic_preload','automatic_retry','automatic_restart',
                'writes_original_metadata','writes_original_reports','borrowed_model_signals_allowed','Cloud_or_public_execution')),
            'readonly_display_no_query_write_or_model_authority')
        require(d.get('fixed_case')==CASE,'readonly_display_fixed_saved_case')
        owner=d['owner_session_id'];require(str(UUID(owner))==owner,'readonly_display_new_UUID')
        base=d['original_display_registration']
        require(path(base['path'])==ROOT/BASE_REG and base['sha256']==BASE_SHA and base['bytes']==BASE_BYTES,'readonly_display_exact_original_authority')
        self.original=OriginalAuthority(base)
        require(self.original.store.name==STORE and owner not in(self.original.data['owner_session_id'],self.original.warm_owner),
            'readonly_display_original_store_new_independent_owner')
        require(d['Team_registration']==self.original.data['Team_registration']
            and d['warm_owner_session_id']==self.original.warm_owner,'readonly_display_original_source_history')
        self.store=self.original.store;self.warm_owner=self.original.warm_owner
        base_rows={str(path(x['path'])):x for x in self.original.rows}
        rows=d['source_pins'];lookup={str(path(x['path'])):x for x in rows}
        expected=set(base_rows)|{str(ROOT/n)for n in SOURCES}
        require(len(lookup)==len(rows)and set(lookup)==expected,'readonly_display_exact_source_union')
        require(all(lookup[k]==v for k,v in base_rows.items()),'readonly_display_old_source_graph_unchanged')
        self.rows=rows;self.summary_rows=[lookup[str(ROOT/n)]for n in SOURCES];self.verify()
    def verify(self):
        require(read(self.ref)==self.raw,'readonly_display_registration_unchanged');self.original.verify()
        for row in self.rows:read(row)

def logical_snapshot(store):
    """Read-only row/schema evidence. Existing constructors may run idempotent DDL.

    This is logical data preservation, never a physical SQLite/WAL byte claim.
    No database is created, copied, migrated or repaired by this check.
    """
    require(store.name==STORE,'readonly_display_exact_store_snapshot')
    queries={
        'inspections.sqlite3':(
            ('inspection','SELECT * FROM inspections WHERE id=?',(PHOTO,)),
            ('manual_identity','SELECT * FROM manual_roi_identity WHERE id=1',()),
            ('ROI','SELECT * FROM manual_roi_state WHERE inspection_id=?',(PHOTO,)),
            ('reference_review','SELECT * FROM roi_reference_review_state_v1 WHERE inspection_id=?',(PHOTO,)),
            ('analysis','SELECT * FROM casting_image_assessments_v1 WHERE assessment_id=? AND inspection_id=?',(ASSESSMENT,PHOTO))),
        'operator-multi-roi-v1.sqlite3':(
            ('bundle','SELECT * FROM bundle_versions WHERE photo=? AND revision=2',(PHOTO,)),
            ('head','SELECT * FROM bundle_heads WHERE photo=?',(PHOTO,)),
            ('mapping','SELECT * FROM bundle_mappings WHERE id=? AND photo=?',(MAPPING,PHOTO)),
            ('R1','SELECT * FROM bundle_reports WHERE mapping=? AND revision=1',(MAPPING,)))}
    values={}
    for filename,statements in queries.items():
        db=store/filename;require(db.is_file()and not db.is_symlink()and not db.is_junction(),'readonly_display_existing_database')
        with closing(sqlite3.connect(db.as_uri()+'?mode=ro',uri=True,timeout=3))as c:
            c.execute('PRAGMA query_only=ON');c.execute('BEGIN')
            schema=c.execute("SELECT type,name,tbl_name,sql FROM sqlite_master ORDER BY type,name").fetchall()
            rows={}
            for label,sql,args in statements:
                found=c.execute(sql,args).fetchall();require(len(found)==1,'readonly_display_existing_fixed_rows')
                rows[label]=digest(found)
            values[filename]={'schema_sha256':digest(schema),'row_sha256':rows}
    return values

class ReadOnlyDisplay:
    """Counts and shields reads with the original cached gate; no upstream HTTP/model calls."""
    def __init__(self,cached,authority,owner,snapshot):
        self.cached=cached;self.app=cached.app;self.a=authority;self.session_id=owner
        self.control='/_SubmissionSession/'+owner+'/drain'
        self.gate=cached.original.gate;self.tasks=cached.original.tasks
        self.controller=self.app.state.team_product_controller
        self.logical_before=snapshot
    def verify(self):
        self.a.verify();self.cached.verify()
        require(logical_snapshot(self.a.store)==self.logical_before,
            'readonly_display_analysis_ROI_bundle_mapping_R1_logical_rows_unchanged')
    async def reply(self,send,status,value):return await self.cached.original.reply(send,status,value)
    def selected_read(self,route,query):
        require(len(query)<=4096,'readonly_display_bounded_query')
        pairs=parse_qsl(query.decode('ascii'),keep_blank_values=True,strict_parsing=True)
        require(len({k for k,v in pairs})==len(pairs),'readonly_display_unique_query_keys');v=dict(pairs)
        base='/api/operator-multi-roi/'+PHOTO
        fixed={'/','/operator-multi-roi/'+PHOTO,'/operator-multi-roi/team-multi-roi-v1.js',
            '/operator-multi-roi/product-multi-roi-v2.css',REPORT_SCRIPT,base,base+'/sources',
            base+'/revisions/2',base+'/semantic/'+ASSESSMENT,'/api/inspections/'+PHOTO+'/image'}
        if route in fixed:require(not v,'readonly_display_no_extra_query');return query
        if route==base+'/report/'+MAPPING:
            require(set(v)<= {'report_revision'}and v.get('report_revision','1')=='1','readonly_display_only_saved_R1')
            return b'report_revision=1'
        if route=='/api/inspections/'+PHOTO+'/report':
            require(set(v)<= {'assessment_id','lang'}and v.get('assessment_id',ASSESSMENT)==ASSESSMENT
                and v.get('lang','ko')in('ko','vi'),'readonly_display_fixed_original_report')
            return urlencode({'assessment_id':ASSESSMENT,'lang':v.get('lang','ko')}).encode('ascii')
        if route=='/api/operator-summary/'+PHOTO:
            require(set(v)=={'lang','expected_mapping_id','expected_bundle_revision','expected_context_sha256'}
                and v['lang']in('ko','vi')and v['expected_mapping_id']==MAPPING and v['expected_bundle_revision']=='2'
                and len(v['expected_context_sha256'])==64 and all(c in'0123456789abcdef'for c in v['expected_context_sha256']),
                'readonly_display_exact_UI_expected_binding')
            return query
        if route=='/api/operator-summary-report/'+PHOTO+'/'+MAPPING:
            require(set(v)=={'report_revision','lang'}and v['report_revision']=='1'and v['lang']in('ko','vi'),
                'readonly_display_exact_R1_fragment');return query
        raise ValueError('readonly_display_route_not_allowed')
    async def __call__(self,scope,receive,send):
        if scope['type']!='http':return await self.cached(scope,receive,send)
        route=scope.get('path','');method=scope.get('method','');headers={k.lower():v for k,v in scope.get('headers',[])}
        local=scope.get('client',('',0))[0]in('127.0.0.1','::1')and headers.get(b'host')==b'127.0.0.1:8904'
        # Browser address-bar/user-link navigation may retain a cross-site initiator.
        # This exception admits only the two fixed HTML documents, never an API,
        # report, iframe, image, script, XHR, mutation or caller-selected query.
        navigation=(method in('GET','HEAD')and route in('/','/operator-multi-roi/'+PHOTO)
            and not scope.get('query_string',b'')and headers.get(b'origin')is None
            and headers.get(b'sec-fetch-site')==b'cross-site'
            and headers.get(b'sec-fetch-mode')==b'navigate'
            and headers.get(b'sec-fetch-dest')==b'document'and headers.get(b'sec-fetch-user')==b'?1')
        same_origin=(headers.get(b'origin')in(None,b'http://127.0.0.1:8904')
            and headers.get(b'sec-fetch-site')in(None,b'same-origin',b'none'))
        local=local and(same_origin or navigation)
        if not local:return await self.reply(send,403,{'code':'readonly_display_local_origin_only'})
        if route==self.control:
            if method!='POST':return await self.reply(send,404,{'state':'not_found'})
            self.gate.drain();idle=self.controller.drain()
            return await self.reply(send,200,{'session_id':self.session_id,**self.gate.drain(),
                'query_controller_idle':idle['query_controller_idle'],'upstream_warm_session_controlled':False,
                'logical_rows_unchanged':logical_snapshot(self.a.store)==self.logical_before,
                'logical_snapshot_sha256':digest(self.logical_before),
                'database_physical_bytes_unchanged_claimed':False})
        if method not in('GET','HEAD'):return await self.reply(send,423,{'code':'readonly_saved_analysis_no_mutation'})
        try:
            self.verify();query=self.selected_read(route,scope.get('query_string',b''))
        except BaseException:return await self.reply(send,404,{'code':'readonly_display_route_or_source_not_qualified'})
        forwarded=dict(scope,query_string=query)
        return await self.cached.original._shield_team(forwarded,receive,send)

READONLY_STYLE='<style>#add,#remove,#save,#confirm,#actor,#map,#source,#sourceApp,#freshSources,#saveReport,.numeric,#nameLabel,#bundleVersions,#reportVersions{display:none!important}#overlay{pointer-events:none}#reportNotes textarea{display:none!important}.print-notes{display:block!important}#readonlyNotice{border:1px solid #b94014;padding:12px;margin:12px 0}@media print{#readonlyNotice{display:none}}</style>'
READONLY_NOTICE='<p id="readonlyNotice">저장 분석·R1 읽기 전용입니다. 새 검사·영역 편집·의견 저장을 실행하지 않습니다. 현재 모델 준비 상태를 표시하지 않습니다.<br>Chỉ đọc phân tích và R1 đã lưu. Không chạy kiểm tra, sửa vùng hay lưu ý kiến mới; không xác nhận mô hình đang sẵn sàng.</p>'

def create_app(*,registration,owner):
    a=DisplayAuthority(registration);require(a.data['owner_session_id']==owner,'readonly_display_same_owner')
    before=logical_snapshot(a.store)
    cached=cached_app(registration=a.original.data['cached_registration'],session_id=owner);inner=cached.app
    require(logical_snapshot(a.store)==before,'readonly_display_idempotent_startup_logical_rows_unchanged')
    def qualified():
        a.verify();cached.verify()
        require(logical_snapshot(a.store)==before,'readonly_display_saved_rows_unchanged')
    summarypins=[dict(next(x for x in a.rows if path(x['path'])==ROOT/n),path=n)for n in FILES]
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

    routes=[x for x in inner.routes if getattr(x,'path','')=='/operator-multi-roi/{photo}'and'GET'in getattr(x,'methods',set())]
    require(len(routes)==1,'readonly_display_existing_page');old=routes[0];index=inner.router.routes.index(old);previous=old.endpoint
    @inner.get('/operator-multi-roi/{photo}')
    def page(photo:str):
        qualified();require(photo==PHOTO,'readonly_display_fixed_photo');response=previous(photo)
        require(response.body.count(b'</body>')==1 and response.body.count(b'<main data-photo=')==1,'readonly_display_page_boundary')
        body=response.body.replace(b'</body>',(READONLY_STYLE+'<script src="'+REPORT_SCRIPT+'"></script></body>').encode())
        body=body.replace(b'<header>',READONLY_NOTICE.encode()+b'<header>',1)
        return HTMLResponse(body,headers={'Cache-Control':'no-store'})
    fresh=inner.router.routes.pop();inner.router.routes.remove(old);inner.router.routes.insert(index,fresh)
    @inner.get(REPORT_SCRIPT)
    def report_script():
        qualified();row=next(r for r in a.rows if path(r['path'])==ROOT/REPORT_JS)
        return Response(read(row),media_type='text/javascript',headers={'Cache-Control':'no-store'})
    roots=[x for x in inner.routes if getattr(x,'path','')=='/'and'GET'in getattr(x,'methods',set())]
    require(len(roots)==1,'readonly_display_existing_root');inner.router.routes.remove(roots[0])
    @inner.get('/')
    def landing():
        qualified();return HTMLResponse('<html lang="ko"><meta charset="utf-8"><body>'+READONLY_NOTICE+
            '<a href="/operator-multi-roi/'+PHOTO+'">저장 사진·부위·R1 / Ảnh, vùng và R1 đã lưu</a></body></html>',headers={'Cache-Control':'no-store'})
    return ReadOnlyDisplay(cached,a,owner,before)
