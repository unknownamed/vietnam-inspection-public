"""Fixed team-only token/promotion/drain boundary; uses the common product query claim."""
from copy import deepcopy
from threading import RLock
from uuid import uuid4
import json,os,time
from fastapi import HTTPException,Request
from fastapi.responses import Response
from .manual_roi import digest
from .team_amf_anmf_contract_v1 import ROOT,read,pin,save,require
from .product_submission_drain_v1 import SubmissionDrainASGI,AdmissionGate

class TeamController:
    def __init__(self,engine,journal,session_id,verify):
        self.engine=engine;self.journal=journal;self.session_id=session_id;self.verify=verify
        self.lock=RLock();self.current=None;self.completed={};self.draining=False
        self.ledger=ROOT/'runtime/product-query-cancel-v1';self.audit=ROOT/'qa-output/team-AMF-ANMF-product-v1'/session_id
    def public(self,r):return {k:r.get(k) for k in ('token','inspection_id','revision','session_id','state','cancel_requested','closure_verified','result_promoted','cancelled_result_eligible_for_reuse')}
    def exact(self,v):
        require(self.current is not None and set(v)=={'token','inspection_id','revision','session_id'} and all(v[k]==self.current[k] for k in v),'exact_session_token_photo_revision')
        return self.current
    def persist(self,r,phase):save(self.audit/r['token']/(str(time.time_ns())+'-'+phase+'.json'),self.public(r))
    def begin(self,identity,payload):
        self.verify()
        with self.lock:
            require(not self.draining and self.current is None,'admission_closed_or_active')
            bound=self.journal.binding(identity,payload)
            if self.journal.current(identity)['current']:return {'state':'reused_current_binding_no_new_query','token':None}
            fingerprint=digest({'kind':'team-AMF-ANMF','registration':self.engine.source_pin,'request':bound['request']})
            require(not (self.ledger/'retired'/(fingerprint+'.json')).exists(),'same_failed_or_completed_query_no_retry')
            r={'token':str(uuid4()),'inspection_id':identity,'revision':payload.expected_revision,'session_id':self.session_id,
               'fingerprint':fingerprint,'CAS':payload.model_dump(),'request_sha256':digest(bound['request']),'state':'reserved','started':False,'cancel_requested':False,'closure_verified':False,'result_promoted':False,'cancelled_result_eligible_for_reuse':False}
            r['claim']=save(self.ledger/'active-query.json',{'owner_session_id':self.session_id,'server_PID':os.getpid(),'token':r['token'],'fingerprint':fingerprint})
            # Three fixed private branches: two natural product queries and one local cancel.
            budget=ROOT/'runtime/team-AMF-ANMF-product-budget-v1'/self.engine.source_pin['sha256'];budget.mkdir(parents=True,exist_ok=True)
            slot=None
            for n in (1,2,3):
                try:slot=save(budget/(str(n)+'.json'),{'token':r['token'],'request_sha256':r['request_sha256'],'registration':self.engine.source_pin});break
                except FileExistsError:continue
            if slot is None:
                r.update(state='blocked_budget_exhausted_no_engine',closure_verified=True);self.current=r;self.release(r);raise HTTPException(423,'team_fixed_functional_budget_exhausted')
            r['budget_slot']=slot;self.engine.stop.clear();self.current=r;self.persist(r,'reserved');return self.public(r)
    def release(self,r):
        require(r['closure_verified'] is True,'unverified_closure_claim_retained')
        current=json.loads(read(r['claim']));require(current['token']==r['token'] and current['owner_session_id']==self.session_id,'exact_common_claim_before_archive')
        save(self.ledger/'retired'/(r['fingerprint']+'.json'),self.public(r));self.persist(r,'closed')
        os.rename(self.ledger/'active-query.json',self.audit/r['token']/'active-claim-closed.json')
        self.completed[r['token']]=self.public(r);self.current=None
    def cancel(self,value):
        with self.lock:
            r=self.exact(value)
            if r['result_promoted']:return self.public(r)
            r['cancel_requested']=True;self.engine.stop.set();r['state']='cancel_requested';self.persist(r,'cancel_requested')
            if not r['started']:
                r.update(state='cancelled_before_engine_entry',closure_verified=True);self.release(r)
            return self.public(r)
    def status(self,value):
        with self.lock:
            if self.current is not None:r=self.exact(value)
            else:
                r=self.completed.get(value.get('token'));require(r is not None and all(r[k]==value[k] for k in ('token','inspection_id','revision','session_id')),'exact_closed_token')
            return self.public(r)
    def execute(self,identity,payload,token):
        with self.lock:
            r=self.current;require(r is not None and r['token']==token and r['inspection_id']==identity and r['CAS']==payload.model_dump() and not r['started'] and not r['cancel_requested'],'token_before_engine')
            r['started']=True;r['state']='running';self.persist(r,'running')
        try:
            result=self.journal.assess(identity,payload)
            with self.lock:
                require(not r['cancel_requested'],'cancel_not_promoted');r.update(state='complete',closure_verified=True,result_promoted=True);self.release(r)
            return result
        except BaseException:
            with self.lock:
                last=self.engine.last
                if last and last.get('resource_closure_verified') is True:
                    r.update(state='cancelled_resources_closed_discard_only' if r['cancel_requested'] else 'failed_resources_closed_preserved',closure_verified=True,result_promoted=False)
                    self.release(r)
                else:r['state']='blocked_closure_unverified';self.persist(r,'blocked')
            raise
    def drain(self):
        with self.lock:
            self.draining=True
            if self.current and not self.current['started']:self.cancel({k:self.current[k] for k in ('token','inspection_id','revision','session_id')})
            return {'query_controller_idle':self.current is None,'cancel_controller_state':None if self.current is None else self.public(self.current)}

class TeamDrainASGI(SubmissionDrainASGI):
    """Original shield/count implementation with one fixed team route, no global map mutation."""
    def __init__(self,app,session_id,verify,controller):
        from uuid import UUID
        require(str(UUID(session_id))==session_id,'canonical_owner_session_UUID')
        self.app=app;self.session_id=session_id;self.product_scope='team-amf-anmf'
        self.control='/_SubmissionSession/'+session_id+'/drain';self.gate=AdmissionGate();self.tasks=set()
        self.validate_sources=verify;self.controller_state=controller.drain
    async def __call__(self,scope,receive,send):
        # Parent implementation sees only a private copy for exact admission classification;
        # actual app receives its unchanged real path through the adapter below.
        if scope['type']=='http' and scope.get('method')=='POST' and scope.get('path','').endswith('/team-image-analyze'):
            pieces=scope['path'].split('/')
            if len(pieces)==5 and pieces[1:3]==['api','inspections'] and pieces[3]:
                # Do not mutate shared ASGI app or global route table for concurrent requests.
                return await self._shield_team(scope,receive,send)
        # Base fixed mapping has no team scope; fixed non-query paths use same helper with
        # its original identity only for routing classification, never execution authority.
        return await self._non_query(scope,receive,send)
    async def _shield_team(self,scope,receive,send):
        import asyncio
        self.validate_sources()
        if not self.gate.admit():return await self.reply(send,503,{'code':'Submission_session_draining'})
        async def actual():
            try:return await self.app(scope,receive,send)
            finally:self.gate.leave()
        task=asyncio.create_task(actual());self.tasks.add(task)
        def done(t):
            self.tasks.discard(t)
            if not t.cancelled():t.exception()
        task.add_done_callback(done);return await asyncio.shield(task)
    async def _non_query(self,scope,receive,send):
        if scope['type']!='http':return await self.app(scope,receive,send)
        self.validate_sources();p=scope.get('path','')
        if p.startswith('/_SubmissionSession/'):
            if p!=self.control or scope.get('method')!='POST' or scope.get('client',('',0))[0] not in ('127.0.0.1','::1'):return await self.reply(send,404,{'state':'not_found'})
            self.gate.drain();return await self.reply(send,200,{'session_id':self.session_id,**self.gate.drain(),**self.controller_state()})
        if scope.get('method')=='POST' and p=='/api/product-query/begin':return await self._shield_team(scope,receive,send)
        return await self.app(scope,receive,send)
