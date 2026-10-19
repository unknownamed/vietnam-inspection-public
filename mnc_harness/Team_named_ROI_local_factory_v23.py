"""New Team-only named-ROI entry. Existing cached and warm applications are untouched."""
import asyncio,json
from html import escape
from uuid import UUID
from fastapi import FastAPI,Request
from fastapi.responses import JSONResponse,HTMLResponse,Response
from starlette.concurrency import run_in_threadpool
from .team_amf_anmf_contract_v4 import ROOT,path,read,require
from .Team_multi_roi_submission_v11 import create_app as cached_app
from .Team_named_ROI_local_delegate_v13 import Authority,Delegate,NAMES,PORT,TEAM

PREFIX='/api/Team-named-ROI-delegate-v1'
JS='mnc_harness/roi_inspection_static/Team-named-ROI-operator-v6.js'
SCRIPT='/Team-named-ROI-operator-v6.js'

class LocalNamedROI:
    """Shares original gate/task ownership; adds the actual delegate to final idle drain."""
    def __init__(self,cached,api,authority,controller,owner):
        self.cached=cached;self.app=cached.app;self.api=api;self.a=authority;self.controller=controller
        self.session_id=owner;self.control=cached.control
        self.gate=cached.original.gate;self.tasks=cached.original.tasks
    def verify(self):self.a.verify();self.cached.verify()
    async def reply(self,send,status,value):
        body=json.dumps(value,separators=(',',':')).encode()
        await send({'type':'http.response.start','status':status,'headers':[(b'content-type',b'application/json'),(b'cache-control',b'no-store')]})
        await send({'type':'http.response.body','body':body})
    async def __call__(self,scope,receive,send):
        if scope['type']!='http':return await self.cached(scope,receive,send)
        route=scope.get('path','');method=scope.get('method','')
        if route==self.control:
            if method!='POST' or scope.get('client',('',0))[0]not in('127.0.0.1','::1'):return await self.reply(send,404,{'state':'not_found'})
            # Own drain must stay callable even if a supplementary source changed.
            self.gate.drain();original=self.cached.original.controller_state();own=self.controller.drain()
            return await self.reply(send,200,{'session_id':self.session_id,**self.gate.drain(),
                'query_controller_idle':original['query_controller_idle']and own['query_controller_idle'],
                'delegate_state':own['delegate_state'],'upstream_warm_session_controlled':False})
        try:self.verify()
        except BaseException:return await self.reply(send,503,{'code':'Team_named_ROI_source_unqualified'})
        if route.startswith(PREFIX+'/'):
            headers={k.lower():v for k,v in scope.get('headers',[])}
            if(scope.get('client',('',0))[0]not in('127.0.0.1','::1')or headers.get(b'host')!=b'127.0.0.1:8908'
                or(headers.get(b'origin')not in(None,b'http://127.0.0.1:8908'))
                or headers.get(b'sec-fetch-site')not in(None,b'same-origin',b'none')):
                return await self.reply(send,403,{'code':'Team_named_ROI_local_same_origin_only'})
            cleanup_control=route.endswith(('/cancel','/status'))
            admitted=False
            if not cleanup_control:
                admitted=self.gate.admit()
                if not admitted:return await self.reply(send,503,{'code':'Team_named_ROI_draining'})
            async def work():
                try:return await self.api(scope,receive,send)
                finally:
                    if admitted:self.gate.leave()
            task=asyncio.create_task(work());self.tasks.add(task)
            def done(t):
                self.tasks.discard(t)
                if not t.cancelled():t.exception()
            task.add_done_callback(done);return await asyncio.shield(task)
        return await self.cached(scope,receive,send)

def create_app(*,registration,owner):
    a=Authority(registration);require(a.data.get('Team_named_ROI_display_ready_observer_v2_reviewed')is True,'Root_reviewed_display_only_v2');require(a.data['owner_session_id']==owner and str(UUID(owner))==owner,'exact_new_registered_API_owner')
    cached=cached_app(registration=a.data['cached_registration'],session_id=owner)
    inner=cached.app;controller=Delegate(a,inner,owner);api=FastAPI(docs_url=None,redoc_url=None,openapi_url=None)
    async def body(request):
        require(request.headers.get('content-type','').split(';')[0]=='application/json','typed_JSON_only')
        raw=bytearray()
        async for chunk in request.stream():
            raw.extend(chunk);require(len(raw)<=16384,'bounded_manual_delegate_body')
        value=json.loads(raw);require(type(value)is dict,'typed_delegate_object');return value
    async def invoke(request,action):
        photo=request.path_params['photo']
        try:
            if action=='state':result=await run_in_threadpool(controller.state,photo)
            else:
                value=await body(request);method={'begin':controller.begin,'inspect':controller.inspect,'cancel':controller.cancel,'status':controller.status}[action]
                result=await run_in_threadpool(method,photo,value)
            return JSONResponse(result,headers={'Cache-Control':'no-store'})
        except BaseException:
            # No raw backend/body/token/path or exception text reaches the UI.
            return JSONResponse({'code':'Team_named_ROI_request_not_qualified_no_retry'},status_code=409,headers={'Cache-Control':'no-store'})
    @api.get(PREFIX+'/{photo}/state')
    async def state(request:Request):return await invoke(request,'state')
    @api.post(PREFIX+'/{photo}/begin')
    async def begin(request:Request):return await invoke(request,'begin')
    @api.post(PREFIX+'/{photo}/inspect')
    async def inspect(request:Request):return await invoke(request,'inspect')
    @api.post(PREFIX+'/{photo}/cancel')
    async def cancel(request:Request):return await invoke(request,'cancel')
    @api.post(PREFIX+'/{photo}/status')
    async def status(request:Request):return await invoke(request,'status')
    # New HTML/JS routes are composed from original immutable page responses.
    pages=[r for r in inner.routes if getattr(r,'path',None)=='/operator-multi-roi/{photo}'and'GET'in getattr(r,'methods',set())]
    require(len(pages)==1,'original_named_ROI_page');original_page=pages[0].endpoint;inner.router.routes.remove(pages[0])
    @inner.get('/operator-multi-roi/{photo}')
    def named_page(photo:str):
        a.verify();response=original_page(photo)
        require(response.body.endswith(b'</html>')and response.body.count(b'</body>')==1,'exact_original_page_boundary')
        response.body=response.body.replace(b'</body>',('<script src="'+SCRIPT+'"></script></body>').encode())
        response.headers['content-length']=str(len(response.body));return response
    @inner.get(SCRIPT)
    def script():
        a.verify();row=next(r for r in a.rows if path(r['path'])==ROOT/JS)
        return Response(read(row),media_type='text/javascript',headers={'Cache-Control':'no-store'})
    roots=[r for r in inner.routes if getattr(r,'path',None)=='/'and'GET'in getattr(r,'methods',set())]
    require(len(roots)==1,'original_cached_root');inner.router.routes.remove(roots[0])
    @inner.get('/')
    def landing():
        a.verify()
        # Source app owns upload/reference/fullframe confirmations. This entry does
        # not proxy those forms or claim a new unified upload workflow.
        with controller.journal.store._connection()as c:
            rows=c.execute('SELECT id FROM inspections ORDER BY rowid DESC LIMIT 100').fetchall()
        links=[]
        for number,row in enumerate(rows,1):
            try:
                photo=str(UUID(row[0]));controller.bridge.context(photo)
                links.append('<li><a href="/operator-multi-roi/'+escape(photo)+'">'+('사진 '+str(number)+' / Ảnh '+str(number))+' · 부위 검토 / Duyệt vùng</a></li>')
            except(ValueError,KeyError):pass
        return HTMLResponse('<!doctype html><html lang="ko"><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>M&C · Team named ROI</title><main>'
            '<h1>Team AMF / ANMF · 부위 검사 / Kiểm tra theo vùng</h1>'
            '<p>먼저 원 검사 화면에서 사진 등록·기준 선택·전체영역을 명시 확정하세요. 이 화면은 같은 사진의 두 부위 이상을 확정한 뒤 원 모델을 한 번 호출하거나 원 분석을 재사용합니다.<br>'
            'Trước hết đăng ký ảnh, chọn tham chiếu và xác nhận toàn ảnh trong màn hình gốc. Sau đó xác nhận ít nhất hai vùng để kiểm tra một lần hoặc dùng lại phân tích gốc.</p>'
            '<p><a href="'+TEAM+'/" target="_blank" rel="noopener">원 사진 등록·기준 화면 / Đăng ký ảnh và tham chiếu gốc</a></p>'
            '<p>부위별 독립 추론·점수·양품·유형 확률이 아닙니다. / Không suy luận hay tạo điểm, kết luận, xác suất riêng từng vùng.</p><ul>'+''.join(links)+'</ul></main></html>',headers={'Cache-Control':'no-store'})
    return LocalNamedROI(cached,api,a,controller,owner)
