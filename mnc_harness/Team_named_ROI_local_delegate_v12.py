"""Typed local delegation to one existing Team warm owner; never owns/loads a model.
Normal query closure is original verified quiescence, not process/GPU absence.
Unknown publication/closure keeps the permanent local and original claims blocked.
"""
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
from pathlib import Path
from threading import RLock
from types import ModuleType
from urllib.request import Request, build_opener, HTTPRedirectHandler, ProxyHandler
from uuid import UUID, uuid4
import json,os,time
from .manual_roi import canonical,digest,ROIError
from .team_amf_anmf_contract_v4 import ROOT,path,read,pin,save,require
from .Team_multi_roi_submission_v11 import CachedAuthority
from .product_multi_roi_v1 import identity

SELF='mnc_harness/Team_named_ROI_local_delegate_v12.py'
FACTORY='mnc_harness/Team_named_ROI_local_factory_v22.py'
JS='mnc_harness/roi_inspection_static/Team-named-ROI-operator-v6.js'
CLI='tools/run-Team-named-ROI-operator-v40.py'
NAMES={SELF,FACTORY,JS,CLI,'mnc_harness/Team_named_ROI_operator_factory_v40.py','profiles/reviewed-Team-named-ROI-local-session-v40/run-owned-Team-named-ROI-local-session-v40.py'}
TEAM='http://127.0.0.1:8904';PORT=8908
OWNER_HELPER='profiles/reviewed-product-session-v7/ownership_v1.py'
OWNER_SHA='e2acbd825d7b3db60903f8d8c71b9272755365bda07f74b3a8a01ddf9d0ae8e7'
BASE=ROOT/'runtime/Team15-named-ROI-local-delegate-v1'
LOADS=('backbone_load_count','head_load_count','model_bundle_load_count')
CAS_KEYS={'expected_revision','expected_roi_version','expected_review_revision'}
BEGIN_KEYS={'expected_bundle_revision','expected_context_sha256','expected_bundle_digest','expected_confirmation_sha256'}

class Authority:
    def __init__(self,ref):
        self.ref=ref;self.raw=read(ref);d=self.data=json.loads(self.raw)
        require(d.get('review_state')=='Root_reviewed_Team_named_ROI_local_typed_delegate_v12'
            and d.get('scope')=='team-amf-anmf' and d.get('port')==PORT
            and d.get('host')=='127.0.0.1','new_explicit_typed_local_delegate_authority')
        require(type(d.get('maximum_model_queries_per_confirmed_request'))is int
            and type(d.get('maximum_backbone_forwards_per_request'))is int
            and d.get('maximum_model_queries_per_confirmed_request')==1
            and d.get('maximum_backbone_forwards_per_request')==1
            and d.get('new_optimizer_REF_CAL_GT')==0
            and all(d.get(k)is False for k in ('automatic_query','automatic_retry','automatic_preload','automatic_restart','Cloud_or_public_execution','arbitrary_upstream_or_command_allowed'))
            and d.get('active_cancel_retires_original_warm_worker')is True,'fixed_original_manual_policy')
        self.cached=CachedAuthority(d['cached_registration'])
        require(self.cached.original_ref==d['Team_registration']
            and all(d[key]==self.cached.data[key]for key in('original_api_source','original_engine_source')),
            'same_exact_metadata_bound_Team14_API_engine')
        self.store=self.cached.store;self.warm_owner=d['warm_owner_session_id']
        require(str(UUID(self.warm_owner))==self.warm_owner
            and self.warm_owner==self.cached.data['existing_warm_owner_session_id'],'existing_warm_owner_only')
        self.ready_raw=read(d['Team_ready']);self.ready=json.loads(self.ready_raw)
        require(d['Team_ready']==self.cached.ready_ref and self.ready_raw==self.cached.ready_raw
            and self.ready['session_id']==self.warm_owner and path(self.ready['store'])==self.store
            and self.ready['listener']['is_in_our_private_Job']is True,'actual_original_ready_store_Job_evidence')
        self.worker_ready_ref=self.ready['model_ready']['ready'];self.worker_ready_raw=read(self.worker_ready_ref);self.worker_ready=json.loads(self.worker_ready_raw)
        require(self.worker_ready['owner_session_id']==self.warm_owner and self.worker_ready['registration']==d['Team_registration'],'original_ready_worker_metadata')
        source={str(path(r['path'])):r for r in d['source_pins']}
        require(all(str(ROOT/n)in source for n in NAMES)
            and type(d.get('reviewed_source_count'))is int
            and len(source)==len(d['source_pins'])==d['reviewed_source_count']
            and d.get('Team_explicit_reviewed_source_union_v1')is True
            and digest(d['source_pins'])==d.get('reviewed_source_union_sha256'),
            'new_exact_Root_reviewed_source_union')
        self.rows=tuple(deepcopy(d['source_pins']))
        helper=[r for r in self.rows if path(r['path'])==ROOT/OWNER_HELPER]
        require(len(helper)==1 and helper[0]['sha256']==OWNER_SHA,'original_native_owner_helper')
        self.helper_raw=read(helper[0]);self.verify()
    def verify(self):
        require(read(self.ref)==self.raw and read(self.data['Team_ready'])==self.ready_raw and read(self.worker_ready_ref)==self.worker_ready_raw,'immutable_local_authority')
        self.cached.verify()
        for r in self.rows:read(r)
    def live_upstream(self):
        # Native listener/PID creation proof only. Original warm monitor remains
        # authority for UID/SID/cwd/Job/lease/GPU/source/resource protection.
        m=ModuleType('_Team_named_ROI_exact_upstream_owner');m.__file__=str(ROOT/OWNER_HELPER)
        exec(compile(self.helper_raw,m.__file__,'exec'),m.__dict__);m.PORT=8904
        i=self.ready['listener']
        require(m.listener_pids()=={i['pid']} and m.original_pid_absent(i)is False,'same_original_loopback_listener_PID_start')

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,*a,**k):raise ROIError('Team_delegate_no_redirect')

class TeamHTTP:
    def __init__(self,authority):self.authority=authority;self.opener=build_opener(ProxyHandler({}),NoRedirect)
    def call(self,photo,route,method='GET',body=None,token=None,timeout=30):
        identity(photo)
        allowed={'review':('GET','/api/inspections/'+photo+'/roi-reference-review'),
            'assessment':('GET','/api/inspections/'+photo+'/team-image-assessment'),
            'begin':('POST','/api/product-query/begin'),
            'analyze':('POST','/api/inspections/'+photo+'/team-image-analyze'),
            'status':('POST','/api/product-query/status'),'cancel':('POST','/api/product-query/cancel'),
            'warm':('GET','/_TeamWarmSession/'+self.authority.warm_owner+'/status')}
        require(route in allowed and method==allowed[route][0],'fixed_Team_typed_route_only')
        self.authority.live_upstream()
        data=None if body is None else canonical(body).encode()
        headers={}if body is None else{'Content-Type':'application/json'}
        if route=='analyze':require(type(token)is str and str(UUID(token))==token,'original_token_header');headers['X-Product-Query-Token']=token
        with self.opener.open(Request(TEAM+allowed[route][1],data=data,headers=headers,method=method),timeout=timeout)as response:
            require(response.geturl()==TEAM+allowed[route][1],'no_redirect')
            raw=response.read(8*1024**2+1);require(len(raw)<=8*1024**2,'bounded_original_JSON')
            return json.loads(raw)

class Delegate:
    def __init__(self,authority,inner,owner):
        identity(owner);require(owner!=authority.warm_owner,'delegate_new_API_owner_not_original')
        self.a=authority;self.owner=owner;self.repo=inner.state.product_multi_roi_v1['store']
        self.bridge=inner.state.product_multi_roi_v1['bridge'];self.journal=inner.state.team_product_journal
        self.http=TeamHTTP(authority);self.lock=RLock();self.current=None;self.completed={};self.draining=False
        self.out=BASE/'owners'/owner;self.out.mkdir(parents=True,exist_ok=False)
        self.common=BASE/'active-query.json'
        require(not self.common.exists(),'unresolved_local_delegate_claim_no_PID_fallback')
        save(self.out/'startup.json',{'authority':authority.ref,'owner_session_id':owner,'API_PID':os.getpid(),
            'warm_owner_borrowed':authority.warm_owner,'model_loads_requested':0,'automatic_restart':False})
    def event(self,r,name,value):
        folder=self.out/r['token_sha256'];folder.mkdir(exist_ok=True)
        return save(folder/(str(time.time_ns())+'-'+name+'.json'),value)
    def public(self,r,control=False):
        keys=('inspection_id','revision','session_id','state','cancel_requested','closure_verified','result_promoted',
            'mapping_current','mapping_id','new_model_POST_attempted','actual_backbone_forwards','error_code')
        value={k:r.get(k)for k in keys}
        if control:value['token']=r['token']
        return value
    def snapshot(self,photo):
        identity(photo);self.a.verify();context=self.bridge.context(photo);bundle=self.repo.get(photo)
        require(bundle is not None and len(bundle['regions'])>=2 and all(x['label'].strip()for x in bundle['regions'])
            and bundle['confirmation']is not None and bundle['context']==context
            and bundle['confirmation']['revision']==bundle['revision']
            and bundle['confirmation']['bundle_digest']==bundle['bundle_digest']
            and bundle['confirmation']['context_sha256']==digest(context)
            and context['original_request_sha256']is not None,'current_explicit_named_bundle_required')
        payload={'expected_bundle_revision':bundle['revision'],'expected_context_sha256':digest(context),
            'expected_bundle_digest':bundle['bundle_digest'],'expected_confirmation_sha256':digest(bundle['confirmation'])}
        cas={'expected_revision':context['source_inspection_revision'],'expected_roi_version':context['source_ROI_version'],
            'expected_review_revision':context['source_review_revision']}
        return context,bundle,payload,cas
    def state(self,photo):
        identity(photo);self.a.verify()
        with self.lock:
            active=self.current;eligible=False;payload=None
            try:_,_,payload,_=self.snapshot(photo);eligible=not self.draining and active is None
            except(ROIError,ValueError):pass
            last=next((r for r in reversed(list(self.completed.values()))if r['inspection_id']==photo),None)
            value={'inspection_id':photo,'query_eligible':False,'draining':self.draining,'begin_binding':payload,
                'active':None if active is None or active['inspection_id']!=photo else self.public(active,True),
                'another_photo_active':active is not None and active['inspection_id']!=photo,
                'last_closed':None if last is None else self.public(last),
                'new_photo_original_setup_URL':TEAM+'/','same_photo_source_URL':TEAM+'/',
                'scope':'whole_image_analysis_mapped','independent_region_inference':False}
        # Network/resource observation does not hold the controller lock or block cancel.
        if eligible:
            try:
                reuse=self.journal.current(photo)['current']is True
                if not reuse:self.warm_ready(photo)
                value['query_eligible']=True;value['reuses_current_original']=reuse
            except BaseException:value['upstream_not_ready_or_unverified']=True
        return value
    def original_token(self,r):return r['original_token']
    def original_status(self,r):
        value=self.http.call(r['inspection_id'],'status','POST',self.original_token(r))
        require(all(value.get(k)==v for k,v in self.original_token(r).items()),'exact_original_token_status')
        return value
    def warm_ready(self,photo):
        v=self.http.call(photo,'warm');require(v['model_ready']is True and v['phase']=='ready'
            and v['owner_session_id']==self.a.warm_owner and 0<=v['same_host_resource_frame_age_seconds']<=2,'original_fresh_protected_ready_not_preload')
        ready=json.loads(read(v['ready']));start=json.loads(read(pin(ROOT/'runtime/team-AMF-ANMF-warm-workers-v3'/self.a.warm_owner/'owned-start.json')))
        require(ready['registration']==start['registration']==self.a.data['Team_registration']
            and ready['warm_worker_id']==start['warm_worker_id']==v['warm_worker_id']
            and ready['worker_PID']==start['private_job']['pid']==self.a.worker_ready['worker_PID']
            and ready['warm_worker_id']==self.a.worker_ready['warm_worker_id'] and ready['GPU_allocated_bytes']>0
            and all(ready[k]==1 for k in LOADS),'same_actual_loaded_once_worker')
        require(ready.get('type_head_load_count')==1,'same_actual_component_head_loaded_once')
        return v['warm_worker_id']
    def release(self,r):
        require(r['closure_verified']is True,'unknown_closure_keeps_claim')
        held=json.loads(read(r['claim']))
        require(held['owner_session_id']==self.owner and held['token_sha256']==r['token_sha256']
            and held['fingerprint']==r['fingerprint'],'exact_local_claim_before_archive')
        self.event(r,'closed',self.public(r));os.rename(self.common,self.out/r['token_sha256']/'local-active-closed.json')
        self.completed[r['token']]=r;self.current=None
    def mapped(self,r,aid):
        # OriginalBridge.source calls original retained()+engine verifier, including
        # actual request quiescence/semantic bytes; no model, re-score or invented GT.
        source=self.bridge.source(r['inspection_id'],aid)
        require(source['kind']=='semantic_mask' and source['original_request_sha256']==r['context']['original_request_sha256'],'strict_original_semantic_same_request')
        mapped=self.repo.link(r['inspection_id'],r['bundle']['revision'],source)
        latest=self.repo.get(r['inspection_id']);context=self.bridge.context(r['inspection_id'])
        is_current=self.repo.current(latest,mapped,context)
        r.update(mapping_id=mapped['mapping_id'],mapping_current=is_current)
        self.event(r,'mapping',{'mapping':mapped,'current':is_current,'late_mapping_promoted':False if not is_current else None})
        return mapped
    def begin(self,photo,payload):
        with self.lock:
            require(not self.draining and self.current is None,'delegate_admission_closed_or_busy')
            context,bundle,wanted,cas=self.snapshot(photo)
            require(type(payload)is dict and set(payload)==BEGIN_KEYS and payload==wanted
                and type(payload['expected_bundle_revision'])is int,'exact_manual_bundle_CAS')
            original=self.journal.current(photo)
            if original['current']:
                # Explicit button may reuse the exact current original; it never reruns it.
                fake={'token_sha256':digest({'reuse':str(uuid4())}),'inspection_id':photo,'context':context,'bundle':bundle}
                mapped=self.mapped(fake,original['record']['assessment_id'])
                return {'state':'reused_verified_original_mapping','new_model_POST_attempted':False,
                    'actual_backbone_forwards':0,'mapping_id':mapped['mapping_id'],'mapping_current':fake['mapping_current']}
            require(not(ROOT/'runtime/product-query-cancel-v1/active-query.json').exists(),'original_common_query_busy')
            worker=self.warm_ready(photo);fingerprint=digest({'kind':'Team_named_ROI_local_delegate_v1',
                'registration':self.a.data['Team_registration'],'context':context,'CAS':cas,'bundle':wanted})
            token=str(uuid4());r={'token':token,'token_sha256':digest(token),'inspection_id':photo,'revision':cas['expected_revision'],
                'session_id':self.owner,'CAS':cas,'context':context,'bundle':bundle,'warm_worker_id':worker,
                'fingerprint':fingerprint,'state':'reserving_original','started':False,'cancel_requested':False,
                'closure_verified':False,'result_promoted':False,'new_model_POST_attempted':False,'actual_backbone_forwards':0}
            # Permanent once event precedes original begin; no lost-response retry.
            save(BASE/'attempts'/(fingerprint+'.json'),{'fingerprint':fingerprint,'owner_session_id':self.owner,
                'photo':photo,'CAS':cas,'bundle_binding':wanted,'authority':self.a.ref,'automatic_retry':False})
            r['claim']=save(self.common,{'owner_session_id':self.owner,'API_PID':os.getpid(),'token_sha256':r['token_sha256'],
                'fingerprint':fingerprint,'inspection_id':photo,'authority':self.a.ref})
            self.current=r;self.event(r,'begin-attempt',self.public(r))
            try:
                q=self.http.call(photo,'begin','POST',{'inspection_id':photo,'CAS':cas})
                original_token={k:q[k]for k in ('token','inspection_id','revision','session_id')}
                require(original_token['inspection_id']==photo and original_token['revision']==cas['expected_revision']
                    and original_token['session_id']==self.a.warm_owner and str(UUID(original_token['token']))==original_token['token'],'same_original_reserved_token')
                r['original_token']=original_token;r['state']='reserved'
                self.event(r,'reserved',{'original_token_sha256':digest(original_token['token']),'control':self.public(r)})
                return self.public(r,True)
            except BaseException:
                r['state']='blocked_original_begin_unknown';r['error_code']='delegate_begin_unknown_no_retry'
                self.event(r,'blocked',self.public(r));raise
    def exact(self,photo,value):
        require(type(value)is dict and set(value)=={'token','inspection_id','revision','session_id'},'exact_delegate_token_fields')
        r=self.current if self.current and self.current['token']==value['token']else self.completed.get(value['token'])
        require(r is not None and photo==r['inspection_id'] and all(r[k]==value[k]for k in value),'exact_delegate_owner_photo_revision_token')
        return r
    def cancel(self,photo,value):
        with self.lock:
            r=self.exact(photo,value)
            if r['closure_verified']:return self.public(r)
            require('original_token'in r,'unknown_original_reservation_not_falsely_closed')
            r['cancel_requested']=True;r['state']='cancel_requested'
            if not r.get('cancel_POST_attempted'):
                r['cancel_POST_attempted']=True;self.event(r,'cancel-attempt',self.public(r))
                self.http.call(photo,'cancel','POST',self.original_token(r))
            if not r['started']:
                closed=self.original_status(r)
                require(closed['state']=='cancelled_before_engine_entry' and closed['closure_verified']is True
                    and closed['result_promoted']is False and closed['cancelled_result_eligible_for_reuse']is False,'original_reserved_cancel_no_model')
                self.a.verify();r.update(state='cancelled_before_model_closed',closure_verified=True,actual_backbone_forwards=0)
                self.release(r)
            return self.public(r)
    def inspect(self,photo,value):
        with self.lock:
            r=self.exact(photo,value);require(self.current is r and not r['started'] and not r['cancel_requested'],'one_exact_inspect')
            require(self.snapshot(photo)[1]==r['bundle'],'bundle_unchanged_before_model')
            self.a.verify();require(self.warm_ready(photo)==r['warm_worker_id'],'same_worker_before_model')
            r.update(started=True,state='running',new_model_POST_attempted=True,actual_backbone_forwards=None)
            self.event(r,'model-POST-attempt',self.public(r))
        # Original owner shields its compute, and this future stays strongly owned.
        response_error=False;closed=None
        with ThreadPoolExecutor(max_workers=1)as pool:
            future=pool.submit(self.http.call,photo,'analyze','POST',r['CAS'],self.original_token(r)['token'],None)
            while True:
                try:
                    self.a.verify();require(not(self.out/'STOP').exists(),'own_API_STOP')
                except BaseException:
                    with self.lock:r['cancel_requested']=True;r['state']='protection_lost_cancel_requested'
                with self.lock:cancel=r['cancel_requested']and not r.get('cancel_POST_attempted')
                if cancel:
                    try:self.cancel(photo,value)
                    except BaseException:pass # Unknown cancel never grants closure/retry.
                if future.done():
                    try:future.result()
                    except BaseException:response_error=True
                    try:closed=self.original_status(r)
                    except BaseException:closed=None
                    if closed is not None and closed.get('closure_verified')is True:break
                    if closed is not None and closed.get('state')=='blocked_closure_unverified':
                        with self.lock:r.update(state='blocked_original_closure_unknown',error_code='delegate_original_closure_unverified')
                        self.event(r,'blocked',self.public(r));return self.public(r)
                time.sleep(.25)
        with self.lock:
            self.event(r,'original-closed',{'original_control':{k:v for k,v in closed.items()if k!='token'}})
            if closed['result_promoted']is not True:
                require(closed['state']in('cancelled_resources_closed_discard_only','failed_resources_closed_preserved'),'original_discard_resource_closure')
                warm=self.http.call(photo,'warm');retirement=warm['retirement'];retired=json.loads(read(retirement))
                require(path(retirement['path'])==ROOT/'runtime/team-AMF-ANMF-warm-workers-v3'/self.a.warm_owner/'retirement.json'
                    and retired['registration']==self.a.data['Team_registration'] and retired['owner_session_id']==self.a.warm_owner
                    and retired['warm_worker_id']==r['warm_worker_id'] and retired['private_job']['pid']==self.a.worker_ready['worker_PID']
                    and retired['state']=='complete_owned_warm_worker_retired_resources_closed'
                    and retired['resource_closure_verified']is True and retired['source_post_verified']is True
                    and retired['cleanup']=={'cleanup_verified':True,'remaining_processes':0}
                    and len(retired['GPU_cleanup_observations'])==2 and all(x['own_PID_absent']is True for x in retired['GPU_cleanup_observations']),'original_exact_retirement_Job0_two_GPU_absence_sourcepost')
                self.event(r,'retirement-proof',{'retirement':retirement,'original_runtime_or_result_qualification_granted':False})
                self.a.verify();r.update(state='cancelled_discard_closed'if r['cancel_requested']else'failed_preserved_closed',closure_verified=True,result_promoted=False)
                self.release(r);return self.public(r)
            # An original completion may win cancellation or HTTP response delivery.
            # Qualify actual retained quiescence below, but never call it cancel success
            # or promote it through this delegate after an unknown response/cancel.
            original=self.journal.current(photo)
            require(closed['state']=='complete' and closed['cancel_requested']is False and original['current']is True,'original_current_after_CAS')
            record=original['record'];result=record['result']
            require(record['inspection_id']==photo and digest(record['request'])==r['context']['original_request_sha256']
                and result['actual_backbone_forwards']==1 and result['query_completion_verified']is True
                and result['warm_worker_retained']is True and result['source_post_verified']is True
                and result['cleanup_verified']is False and result['remaining_processes']==1,'original_quiescent_retained_not_GPU_absence')
            completion=json.loads(read(result['owned_completion']))
            require(result['owner_session_id']==self.a.warm_owner and completion['warm_worker_id']==r['warm_worker_id']
                and completion['model_load_delta']==0 and completion['actual_backbone_forwards']==1,'same_actual_existing_resident_producer')
            self.event(r,'quiescent-proof',{'original_owned_completion':result['owned_completion'],'resource_closure_verified':False})
            if response_error or r['cancel_requested']:
                self.bridge.source(photo,record['assessment_id']);self.a.verify()
                r.update(state='closed_original_retained_unqualified',closure_verified=True,result_promoted=False,
                    actual_backbone_forwards=1,error_code='original_complete_won_cancel_or_response_unknown')
                self.release(r);return self.public(r)
            try:self.mapped(r,record['assessment_id'])
            except BaseException:
                r.update(mapping_current=False,mapping_id=None,error_code='original_retained_mapping_failed_no_model_retry')
                self.event(r,'mapping-failed-original-retained',self.public(r))
            self.a.verify()
            r.update(state='complete_mapped_current'if r['mapping_current']else'complete_original_retained_mapping_stale',
                closure_verified=True,result_promoted=bool(r['mapping_current']),actual_backbone_forwards=1)
            self.release(r);return self.public(r)
    def status(self,photo,value):
        with self.lock:return self.public(self.exact(photo,value))
    def drain(self):
        with self.lock:
            self.draining=True
            if self.current and not self.current['started']and'original_token'in self.current:
                try:self.cancel(self.current['inspection_id'],{k:self.current[k]for k in('token','inspection_id','revision','session_id')})
                except BaseException:pass
            return {'query_controller_idle':self.current is None,
                'delegate_state':None if self.current is None else self.public(self.current)}
