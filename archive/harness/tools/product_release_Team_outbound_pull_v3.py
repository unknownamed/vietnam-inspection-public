"""One immutable Cloudflare claim -> exact existing Team service. Source candidate only.

No listener, tunnel, SSH, model implementation, installation or automatic retry.
--check reads pinned metadata only. --once requires Root's separate finite approval.
"""
from pathlib import Path
from uuid import UUID, uuid4
from urllib.request import Request, build_opener, HTTPRedirectHandler
from urllib.error import HTTPError
from concurrent.futures import ThreadPoolExecutor
from types import ModuleType
import argparse, ctypes, hashlib, json, os, re, sqlite3, sys, time

ROOT=Path(__file__).resolve().parents[1]
ORIGIN='https://mnc-inspection-demo.pages.dev'
TEAM='http://127.0.0.1:8897';CACHED='http://127.0.0.1:8900';MAX=8388608
REG_SHA='63ac50377536019ca0ae755e278d7e391fd8a303c0fcae0c3e77ade7f68fec99'
SELF='tools/product_release_Team_outbound_pull_v3.py'
HELPER='profiles/reviewed-product-session-v7/ownership_v1.py'
HELPER_SHA='e2acbd825d7b3db60903f8d8c71b9272755365bda07f74b3a8a01ddf9d0ae8e7'


def require(v,c):
    if v is not True:raise ValueError(c)


def canonical(v):return json.dumps(v,sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False).encode()
def digest(b):return hashlib.sha256(b).hexdigest()


def project(value):
    p=Path(value);p=p if p.is_absolute() else ROOT/p
    require('..' not in p.parts and p.resolve().is_relative_to(ROOT),'private_project_path')
    for q in (p,*p.parents):
        if q==ROOT.parent:break
        require(not q.is_symlink() and not q.is_junction(),'no_path_alias')
    return p.resolve()


def read(ref):
    require(type(ref) is dict and set(ref)=={'path','sha256','bytes'} and type(ref['bytes']) is int
            and 0<ref['bytes']<=8*1024**2,'exact_bounded_pin')
    b=project(ref['path']).read_bytes();require(len(b)==ref['bytes'] and digest(b)==ref['sha256'],'source_pin')
    return b


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,*_args,**_kwargs):raise ValueError('redirect_refused')


class Transport:
    def __init__(self,binding,secret=None):self.binding=binding;self.secret=secret;self.opener=build_opener(NoRedirect)
    def call(self,base,path,method='GET',value=None,raw=None,headers=None,limit=MAX,timeout=30,binary=False):
        require(base in (ORIGIN,TEAM,CACHED) and path.startswith('/') and not any(x in path for x in ('..','://','\\')),'fixed_route_only')
        if '?' in path:
            require(base==TEAM and re.fullmatch(r'/api/inspections/[0-9a-f-]{36}/team-semantic-map\?assessment_id=[0-9a-f-]{36}',path) is not None,'fixed_owned_semantic_query_only')
        data=raw if raw is not None else canonical(value) if value is not None else None
        h=dict(headers or {})
        if value is not None:h['Content-Type']='application/json'
        if base==ORIGIN:
            require(self.secret is not None,'worker_secret_required')
            h.update(Authorization='Bearer '+self.secret,**{'X-Worker-Id':self.binding['worker_id']})
        r=Request(base+path,data=data,headers=h,method=method)
        with self.opener.open(r,timeout=timeout) as response:
            require(response.geturl()==base+path,'no_redirect');b=response.read(limit+1)
            require(len(b)<=limit,'bounded_response')
            if response.status==204:return None
            return b if binary else json.loads(b)


def load_binding(ref):
    data=json.loads(read(ref));require(data.get('review_state')=='Root_reviewed_Cloudflare_Team_outbound_finite1_v3'
        and data.get('project_origin')==ORIGIN and data.get('max_new_query_attempts')==1
        and data.get('maximum_backbone_forwards_per_request')==1 and data.get('optimizer_REF_CAL')==0
        and data.get('automatic_model_retry') is False,'separate_Root_finite1_authority')
    require(data.get('public_inference_authorized') is True and data.get('local_history_retention_acknowledged') is True,
            'public_and_private_retention_approval_required')
    reg=data['Team_registration'];require(reg['sha256']==REG_SHA and reg['bytes']==37067,'original_Team7_registration')
    marker=json.loads(read(data['Team_store_marker']))
    require(marker['source_registration']==reg and marker.get('private_history_imported') is False,'same_original_store_marker')
    cached=json.loads(read(data['cached_registration']))
    require(cached.get('review_state')=='Root_reviewed_Team_warm_multi_ROI_cached_v1'
            and cached['source_registration']==reg and cached.get('new_model_calls_allowed')==0,
            'same_approved_cached_mapper')
    original=json.loads(read(reg));rows=original['source_pins']+data['source_pins']
    for row in rows:read(row)
    require(any(project(r['path'])==ROOT/SELF for r in data['source_pins']),'adapter_source_pin')
    require(digest((ROOT/HELPER).read_bytes())==HELPER_SHA,'reviewed_owner_reader')
    require(str(UUID(data['worker_id']))==data['worker_id'],'worker_UUID')
    for part in ('AMF','ANMF'):
        value=data['references'][part];record=json.loads(read(value['document']))
        require(record['reference_id']==value['reference_id'] and record['version']==value['version'],
                'Root_public_reference_exact_version')
    # CPU/session identity remains private; never sent to the cloud or visitor.
    for name,port in [('Team_ready',8897),('cached_ready',8900)]:
        value=json.loads(read(data[name]));identity=value.get('listener',value.get('listener_identity'))
        require(type(identity) is dict,'exact_existing_listener_receipt')
        if name=='Team_ready':
            require(value['session_id']==data['Team_session_id'] and project(value['store'])==project(cached['data_dir'])
                    and project(data['Team_store_marker']['path']).parent==project(value['store']),'same_ready_owner_store')
        data[name+'_identity']=identity
    # Capture the original approved arrays once; later checks do not accept a new array.
    metadata=[ref,reg,data['Team_store_marker'],data['cached_registration'],data['Team_ready'],data['cached_ready']]
    metadata.extend(data['references'][part]['document'] for part in ('AMF','ANMF'))
    data['_source_post_snapshot']=canonical({'rows':rows+cached['source_pins']+metadata,
        'helper':{'path':HELPER,'sha256':HELPER_SHA,'bytes':(ROOT/HELPER).stat().st_size}})
    verify_source_post(data)
    return data


def verify_source_post(binding):
    snapshot=json.loads(binding['_source_post_snapshot'])
    for row in snapshot['rows']+[snapshot['helper']]:read(row)


def token_projection(value):
    return {**{k:value[k] for k in ('inspection_id','revision','session_id')},
            'token_sha256':digest(value['token'].encode())}


def ledger_projection(value):
    # Defense in depth: control credentials never enter the SQLite ledger.
    if type(value) is dict:
        return {(k+'_sha256' if k in ('token','claim_token','claim_nonce','nonce') else k):
                digest(canonical(v)) if k in ('token','claim_token','claim_nonce','nonce') else ledger_projection(v)
                for k,v in value.items()}
    if type(value) is list:return [ledger_projection(v) for v in value]
    return value


class PreparationStopped(Exception):pass


def live(binding):
    helper=ModuleType('_outbound_exact_owner');helper.__file__=str(ROOT/HELPER)
    exec(compile((ROOT/HELPER).read_bytes(),helper.__file__,'exec'),helper.__dict__)
    for name,port in [('Team_ready',8897),('cached_ready',8900)]:
        helper.PORT=port;identity=binding[name+'_identity']
        require(helper.listener_pids()=={identity['pid']} and helper.original_pid_absent(identity) is False,
                'same_registered_listener_PID_and_creation_time')


class Ledger:
    def __init__(self,path):
        self.path=path
        with sqlite3.connect(path) as c:c.execute('CREATE TABLE IF NOT EXISTS events(name TEXT PRIMARY KEY,body TEXT NOT NULL)')
    def once(self,name,value):
        with sqlite3.connect(self.path) as c:c.execute('INSERT INTO events VALUES(?,?)',(name,canonical(ledger_projection(value)).decode()))
    def save(self,name,value):self.once(name+'-'+uuid4().hex,value)


def workflow_cas(value,actor):
    w=value['workflow'];return {'expected_revision':w['inspection_revision'],
        'expected_roi_version':w['roi']['roi_version'],'expected_review_revision':w['review']['review_revision'],'actor':actor}


def perform(t,binding,job,ledger,out):
    require(job['state']=='claimed' and job['metadata']['reference_policy']==binding['reference_policy_id'],
            'same_immutable_confirmed_policy')
    m=job['metadata'];require(type(m.get('regions')) is list and 2<=len(m['regions'])<=32
        and bool(m.get('actor','').strip()) and job.get('confirmation') is not None,'explicit_regions_confirmation')
    private={'X-Claim-Token':job['claim_token'],'X-Claim-Nonce':job['claim_nonce']}
    cloud='/api/_worker/'+job['id'];proof={'original_sources_verified':True,'begin_attempted':False,'model_post_attempted':False}
    q=None
    def c(path,method='GET',value=None,raw=None,headers=None,binary=False):
        if path=='/close' and method=='POST':
            verify_source_post(binding)
            value['proof']['adapter_source_post_verified']=True
        return t.call(ORIGIN,cloud+path,method,value,raw,{**private,**(headers or {})},binary=binary)
    def checkpoint(stage):
        # Local STOP is independent of cloud availability and always checked first.
        if (out/'STOP').exists():raise PreparationStopped('local_STOP_'+stage)
        control=c('/control')
        require(control.get('state')=='claimed' and type(control.get('cancel_requested')) is bool,
                'exact_active_claim_control')
        if control['cancel_requested']:raise PreparationStopped('visitor_cancel_'+stage)
    def close_reserved(reason):
        # A known token is cancelled once; unknown responses never permit model POST.
        ledger.once('reserved-cancel-attempted',{'reason':reason,**token_projection(token)})
        t.call(TEAM,'/api/product-query/cancel','POST',token)
        closed=t.call(TEAM,'/api/product-query/status','POST',token)
        require(all(closed.get(k)==v for k,v in token.items())
            and closed.get('state')=='cancelled_before_engine_entry'
            and closed.get('closure_verified') is True and closed.get('result_promoted') is False
            and closed.get('cancelled_result_eligible_for_reuse') is False,'exact_reserved_closure_no_model_POST')
        verify_source_post(binding)
        ledger.once('reserved-closed-before-model',{'controller_closure_verified':True,
            'model_post_attempts':0,'new_model_forward_claimed':False,**token_projection(token)})
        status=t.call(TEAM,'/_TeamWarmSession/'+binding['Team_session_id']+'/status')
        require(status.get('owner_session_id')==binding['Team_session_id']
            and type(status.get('model_ready')) is bool,'original_session_retained_observation')
        proof.update(controller_reservation_closed=True,exact_original_token_verified=True,
            controller_token_sha256=digest(token['token'].encode()),controller_closure_verified=True,
            result_promoted=False,source_post_verified=True,cancelled_output_reusable=False,
            session_retained=status['model_ready'])
        # No resource-closure claim: the original warm session may remain resident.
        c('/close','POST',{'state':'cancelled_before_model_closed','proof':proof})
        return {'state':'cancelled_before_model_closed','model_post_attempts':0,
                'local_controller_closure_verified':True,'public_result_promoted':False,
                'session_retained':status['model_ready']}

    try:
        checkpoint('before_upload')
        live(binding)
        # A dormant/retired manager is not restarted or preloaded by this adapter.
        status=t.call(TEAM,'/_TeamWarmSession/'+binding['Team_session_id']+'/status')
        require(status['model_ready'] is True and status['owner_session_id']==binding['Team_session_id'],'existing_warm_ready')
        image=c('/photo',binary=True);require(len(image)==job['photo_bytes'] and digest(image)==job['photo_sha256'],'cloud_photo_exact_SHA')
        boundary='MNC'+uuid4().hex
        form=(f'--{boundary}\r\nContent-Disposition: form-data; name="part_number"\r\n\r\n{m["product"]}\r\n'
              f'--{boundary}\r\nContent-Disposition: form-data; name="file"; filename="public.png"\r\nContent-Type: image/png\r\n\r\n').encode()+image+f'\r\n--{boundary}--\r\n'.encode()
        record=t.call(TEAM,'/api/inspections','POST',raw=form,headers={'Content-Type':'multipart/form-data; boundary='+boundary})
        photo=record['id'];require(str(UUID(photo))==photo,'new_uploaded_photo_only');ledger.once('local-photo',{'cloud_job':job['id'],'inspection_id':photo})
        checkpoint('after_upload')
        base='/api/inspections/'+photo;refbase=base+'/roi-reference-review'
        value=t.call(TEAM,refbase);ref=binding['references'][m['product']]
        value=t.call(TEAM,refbase+'/select','POST',{**workflow_cas(value,m['actor']),'reference_id':ref['reference_id'],'version':ref['version']})
        checkpoint('after_reference_select')
        # User confirmed the full original image; no feature alignment/model call.
        roi={'id':str(uuid4()),'label':'','x':0,'y':0,'width':m['width'],'height':m['height']}
        value=t.call(TEAM,refbase+'/edit','PUT',{**workflow_cas(value,m['actor']),'regions':[roi]})
        checkpoint('after_fullframe_ROI_edit')
        value=t.call(TEAM,refbase+'/confirm','POST',workflow_cas(value,m['actor']))
        checkpoint('after_fullframe_ROI_confirm')
        native=value['inspection_state']['roi']['image']
        require(native['width']==m['width'] and native['height']==m['height'],'same_native_dimensions')
        side='/api/operator-multi-roi/'+photo;s=t.call(CACHED,side)
        s=t.call(CACHED,side,'PUT',{'expected_revision':s['bundle']['revision'] if s['bundle'] else 0,
            'expected_context_sha256':s['context_sha256'],'regions':m['regions']})
        checkpoint('after_region_bundle_save')
        s=t.call(CACHED,side+'/confirm','POST',{'expected_revision':s['bundle']['revision'],
            'expected_context_sha256':s['context_sha256'],'actor':m['actor']})
        revision=s['bundle']['revision'];cas={k:v for k,v in workflow_cas(value,m['actor']).items() if k!='actor'}
        checkpoint('after_region_bundle_confirm')
        verify_source_post(binding)
        checkpoint('immediately_before_begin')
        # Persist BEFORE each non-idempotent call. A lost response is never repeated.
        ledger.once('begin-post-attempted',{'photo':photo,'CAS':cas});proof['begin_attempted']=True
        q=t.call(TEAM,'/api/product-query/begin','POST',{'inspection_id':photo,'CAS':cas})
        token={k:q[k] for k in ('token','inspection_id','revision','session_id')}
        require(q.get('token') is not None and q['session_id']==binding['Team_session_id'],'same_owned_query_token')
        ledger.once('reserved',token_projection(token))
        try:
            verify_source_post(binding)
            checkpoint('immediately_before_model_POST')
        except Exception as stop:
            return close_reserved(type(stop).__name__)
        ledger.once('model-post-attempted',{'photo':photo,**token_projection(token)})
        proof['model_post_attempted']=True
        with ThreadPoolExecutor(max_workers=1) as pool:
            future=pool.submit(t.call,TEAM,base+'/team-image-analyze','POST',cas,None,
                               {'X-Product-Query-Token':q['token']},MAX,86400)
            cancel_sent=False
            while not future.done():
                try:
                    flag=(out/'STOP').exists()
                    if not flag:
                        control=c('/control')
                        require(type(control.get('cancel_requested')) is bool,'cancel_control_boolean')
                        flag=control['cancel_requested']
                    if flag and not cancel_sent:
                        ledger.once('cancel-post-attempted',token_projection(token));cancel_sent=True
                        t.call(TEAM,'/api/product-query/cancel','POST',token)
                except Exception:pass  # Unknown transport never grants closure or model retry.
                time.sleep(1)
            error=None
            try:future.result()
            except Exception as e:error=type(e).__name__
        closed=t.call(TEAM,'/api/product-query/status','POST',token)
        require(closed['closure_verified'] is True,'strict_original_controller_closure')
        proof.update(controller_closure_verified=True,result_promoted=closed['result_promoted'])
        if not closed['result_promoted']:
            require(closed['state']=='cancelled_resources_closed_discard_only','cancelled_owned_resources_only')
            proof.update(source_post_verified=True,resource_closure_verified=True,cancelled_output_reusable=False)
            c('/close','POST',{'state':'cancelled_closed','proof':proof});return {'state':'cancelled_closed','model_post_attempts':1}
        require(error is None,'no_failed_HTTP_result_promotion')
        # Both GET routes execute the original journal.retained + engine7 verifier.
        current=t.call(TEAM,base+'/team-image-assessment');r=current['record'];analysis=r['assessment_id']
        require(str(UUID(analysis))==analysis,'canonical_retained_assessment');result=r['result'];require(current['current'] is True and result['actual_backbone_forwards']==1
            and result['query_completion_verified'] is True and result['source_post_verified'] is True,'strict_current_Team_result')
        mask=t.call(TEAM,base+'/team-semantic-map?assessment_id='+analysis,binary=True)
        linked=t.call(CACHED,side+'/map','POST',{'bundle_revision':revision,'source_analysis_id':analysis})
        mapping=linked['current_mapping'];require(mapping is not None and mapping['source_analysis_id']==analysis,'exact_current_multi_ROI_mapping')
        public={'product':m['product'],'width':m['width'],'height':m['height'],
            'image_decision':result['image_assessment']['is_defect'],'semantic_positive_pixels':result['semantic_positive_pixels'],
            'regions':[{'number':v['number'],'label':v['name'],'semantic_positive_pixels':v['finding_refs'][0]['semantic_positive_pixels']} for v in mapping['regions']]}
        proof.update(original_result_verified=True,source_post_verified=True)
        verify_source_post(binding)
        c('/semantic','PUT',raw=mask,headers={'Content-Type':'image/png'})
        # Preserve original result identity/cost before public close, including a
        # cloud cancellation that wins the close race. Never rescore or rerun it.
        ledger.once('closed-original-result',{'assessment_id':analysis,'mapping_id':mapping['mapping_id'],
            'public_projection_sha256':digest(canonical(public)),'model_post_attempts':1,
            'actual_backbone_forwards':result['actual_backbone_forwards'],
            'original_result_retained':True,'public_promotion_not_yet_confirmed':True})
        c('/close','POST',{'state':'complete','proof':proof,'result':public})
        ledger.once('public-close-accepted',{'public_projection_sha256':digest(canonical(public))})
        return {'state':'complete','model_post_attempts':1,'forward_budget':1,'model_reload_requested':False}
    except Exception as error:
        ledger.save('failure',{'error_type':type(error).__name__,'proof':proof})
        if not proof['begin_attempted'] and not proof['model_post_attempted']:
            c('/close','POST',{'state':'rejected_before_begin','proof':proof})
        # Unknown begin/model outcome keeps the immutable cloud slot blocked.
        raise


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--binding',required=True);p.add_argument('--sha256',required=True)
    mode=p.add_mutually_exclusive_group();mode.add_argument('--check',action='store_true');mode.add_argument('--once',action='store_true')
    a=p.parse_args();file=project(a.binding);ref={'path':str(file),'sha256':a.sha256,'bytes':file.stat().st_size};binding=load_binding(ref)
    if not a.once:print(json.dumps({'state':'metadata_only_not_connected','new_model_calls':0,'public_deployment_claimed':False}));return
    require(os.name=='nt','approved_existing_Windows_environment')
    k=ctypes.WinDLL('kernel32',use_last_error=True);k.GetCurrentProcess.restype=ctypes.c_void_p
    k.IsProcessInJob.argtypes=(ctypes.c_void_p,ctypes.c_void_p,ctypes.POINTER(ctypes.c_int));member=ctypes.c_int()
    require(bool(k.IsProcessInJob(k.GetCurrentProcess(),None,ctypes.byref(member))) and bool(member.value),'approved_CPU_Job_required')
    live(binding)
    secret=os.environ.get('MNC_CLOUDFLARE_WORKER_SECRET','');require(len(secret)>=32,'private_environment_worker_secret')
    out=project(binding['out_dir']);require(out.parent==ROOT/'runtime/Cloudflare-Team-outbound-v1' and not out.exists(),'new_finite_worker_output_UUID')
    # One Root-reviewed finite approval is consumed once, across all output folders.
    authority=ROOT/'runtime/Cloudflare-Team-outbound-v1/authorities';authority.mkdir(parents=True,exist_ok=True)
    with (authority/(ref['sha256']+'.json')).open('x',encoding='utf-8') as f:
        json.dump({'binding_sha256':ref['sha256'],'output':str(out),'model_retry_allowed':False},f)
    out.mkdir(parents=True,exist_ok=False);ledger=Ledger(out/'ledger.sqlite3');nonce=str(uuid4());ledger.once('claim-request',{'nonce':nonce})
    t=Transport(binding,secret);job=t.call(ORIGIN,'/api/_worker/claim','POST',{'nonce':nonce})
    if job is None:print(json.dumps({'state':'no_job','new_model_calls':0}));return
    require(job['claim_nonce']==nonce and str(UUID(job['id']))==job['id'],'exact_claim_delivery')
    ledger.once('claimed',{'cloud_job':job['id'],'photo_sha256':job['photo_sha256'],
        'photo_bytes':job['photo_bytes'],'claim_token_sha256':digest(job['claim_token'].encode()),
        'claim_nonce_sha256':digest(job['claim_nonce'].encode())})
    value=perform(t,binding,job,ledger,out)
    verify_source_post(binding);print(json.dumps(value))


if __name__=='__main__':main()
