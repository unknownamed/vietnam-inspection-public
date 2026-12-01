"""User-owned Surface finite multi-region whole-image query session. --check is metadata-only; never auto-queries.
No credentials, private assets, QA imports, installation, scheduler or remote commands.
"""
from pathlib import Path
from contextlib import closing
from uuid import UUID,uuid4
from urllib.request import Request,urlopen
import argparse,ast,datetime,hashlib,json,math,os,signal,sqlite3,sys,time
ROOT=Path(__file__).resolve().parents[2]
PROFILE=Path(__file__).resolve().parent
LAUNCHER='tools/run-Surface-multi-roi-product-v2.py'
SCOPES={'surface-native9':('surface7b-location-query9-v1','query-source-freeze.json',
    'server_owned_Surface_location_native9_QUERY_v1','broker')}
STORE_ROOTS={'surface-native9':'runtime/dino7b-surface-location-api-v1'}
BASE_NAME='qa-output/surface7b-location-product-preparation-v1/Root-source-freeze-v1.json'
BASE_SHA='4962d63de22bdb539468be65432474fb2c40d809d189d67a3df8f417e0057a09'
BASE_BYTES=11538
GROUP=None
OWNER=None
SCOPE=None
REMOTE=None
SERVER_PID=None
_CLOSED={}
_INPUT_IDENTITIES={}
def require(v, c):
    if v is not True: raise ValueError('owned_product_session_' + c)

def now(): return datetime.datetime.now(datetime.timezone.utc).isoformat()

def uuid(v):
    try: return str(UUID(v)) == v
    except (ValueError, TypeError): return False

def raw(path):
    p = Path(path); p = p if p.is_absolute() else ROOT / p
    require(p.resolve().is_relative_to(ROOT),'project_metadata_or_query_path')
    for parent in (p,*p.parents):
        if parent==ROOT.parent:break
        require(not parent.is_symlink() and not (parent.exists() and
                getattr(parent.lstat(),'st_file_attributes',0)&0x400),'no_aliased_input_or_metadata')
    st = p.lstat()
    require(p.is_file() and not p.is_symlink() and st.st_nlink == 1 and
            not getattr(st, 'st_file_attributes', 0) & 0x400 and 0 < st.st_size <= 16*1024**2, 'plain_bounded_file')
    b = p.read_bytes(); after = p.lstat()
    require((st.st_dev,st.st_ino,st.st_size,st.st_mtime_ns) ==
            (after.st_dev,after.st_ino,after.st_size,after.st_mtime_ns), 'unchanged_file_read')
    return b

def pin(path):
    p = Path(path); p = p if p.is_absolute() else ROOT / p; b = raw(p)
    return {'path':str(p.resolve()),'sha256':hashlib.sha256(b).hexdigest(),'bytes':len(b)}

def checked(r):
    actual = pin(r['path'])
    require(actual['sha256'] == r['sha256'] and ('bytes' not in r or actual['bytes'] == r['bytes']), 'exact_pin')
    return json.loads(raw(r['path']))

def same(a,b):
    def resolved(value):
        p=Path(value);return (p if p.is_absolute() else ROOT/p).resolve()
    return (resolved(a['path']) == resolved(b['path']) and a['sha256'] == b['sha256'])

def save(p,value):
    with Path(p).open('x',encoding='utf-8') as f: json.dump(value,f,ensure_ascii=False,indent=2,allow_nan=False)

def sessions():
    return {p.name for kind in ('runtime','qa-output') if (ROOT/kind/GROUP).exists()
            for p in (ROOT/kind/GROUP).iterdir() if p.is_dir() and uuid(p.name)}

def belongs_to_owner(doc,session):
    # An active fingerprint has no session_id and grants no STOP authority.
    # Only a persisted owner/session/request/token audit can bind this query.
    active=ROOT/'runtime/product-query-cancel-v1/active-query.json'
    claim=json.loads(raw(active)) if active.exists() else None
    requestsha=hashlib.sha256(json.dumps(doc,sort_keys=True,separators=(',',':'),
        ensure_ascii=False,allow_nan=False).encode()).hexdigest()
    folder=ROOT/'qa-output/product-query-cancel-v1'/OWNER
    for path in folder.glob('*/*.json'):
        row=json.loads(raw(path))
        token=row.get('token')
        if not (type(token) is str and uuid(token) and token==path.parent.name):continue
        if claim is not None and claim.get('owner_session_id')==OWNER:
            if claim.get('token')!=token:continue
        if (row.get('owner_session_id')==OWNER and row.get('session_id')==session
            and row.get('request_sha256')==requestsha):return True
    return False


def audit_identity_closure(report,spec,jid):
    """Original Surface identity/resource proof only, never a runtime/result PASS."""
    unit='mnc-harness-'+jid+'.service';previous=None
    for audit in report['audits']:
        receipt=audit['receipt']
        require(receipt.get('job_id')==jid and receipt.get('unit')==unit
                and receipt.get('gpu_uuid')==spec['gpu_uuid']
                and receipt.get('guardian_sha256')==spec['guardian_sha256'],
                'Surface_audit_exact_remote_spec')
        keys={tuple(value) for value in receipt['owned_identity_keys']}
        identities=[receipt[name] for name in ('guardian','worker')]
        for identity in identities:
            require(identity['uid']==spec['own_uid'] and identity['cwd']==spec['cwd']
                    and identity['pgid']==identity['pid'] and identity['cgroup'].endswith('/'+unit)
                    and all(type(identity[k]) is int and identity[k]>0 for k in ('pid','pgid','start_ticks'))
                    and (identity['pid'],identity['uid'],identity['start_ticks']) in keys,
                    'Surface_UID_start_cwd_PGID_cgroup')
        require(identities[0]['pid']!=identities[1]['pid']
                and identities[0]['cgroup']==identities[1]['cgroup'],
                'Surface_distinct_owned_guardian_worker')
        snapshot=audit['snapshot']
        require(snapshot['gpu_telemetry_complete'] is True
                and any(gpu['uuid']==spec['gpu_uuid'] for gpu in snapshot['gpus'])
                and not any((p['pid'],p['uid'],p['start_ticks']) in keys for p in snapshot['gpu_processes']),
                'Surface_no_remaining_owned_GPU')
        observed=audit['observed_monotonic']
        require(type(observed) in (int,float) and math.isfinite(observed)
                and (previous is None or observed>previous),'Surface_ordered_two_empty_audits')
        previous=observed


def query_closures(before, registration, store, stop, drain=None):
    values = {}; pending = []
    for sid in sorted(sessions()-before):
        if sid in _CLOSED:
            values[sid] = _CLOSED[sid]; continue
        local = ROOT/'runtime'/GROUP/sid; qa = ROOT/'qa-output'/GROUP/sid
        fpath = qa/SCOPES[SCOPE][1]; bpath = local/'binding.json'; request = local/'operator-request.json'
        if not all(p.exists() for p in (fpath,bpath,request)):
            pending.append(sid);continue
        f = json.loads(raw(fpath))
        if not same(f['static_registration'], registration): continue
        bpin = pin(bpath); broker = checked(bpin); doc = json.loads(raw(request))
        if not belongs_to_owner(doc,sid):
            pending.append(sid)  # Missing exact audit never authorizes STOP or cleanup.
            continue
        require(broker['session_id'] == sid and broker['purpose'] == SCOPES[SCOPE][2], 'exact_query_scope')
        iid = doc['inspection_id']; require(uuid(iid), 'inspection_UUID')
        database=store/'inspections.sqlite3'
        if not database.is_file():pending.append(sid);continue
        with closing(sqlite3.connect(database.as_uri()+'?mode=ro',uri=True)) as connection:
            identity=connection.execute('SELECT document FROM manual_roi_identity WHERE id=1').fetchone()
            inspection=connection.execute('SELECT document FROM inspections WHERE id=?',(iid,)).fetchone()
        if identity is None or inspection is None:pending.append(sid);continue
        identity=json.loads(identity[0]);inspection=json.loads(inspection[0])
        expected_store=hashlib.sha256(json.dumps(identity,sort_keys=True,separators=(',',':'),
            ensure_ascii=False,allow_nan=False).encode()).hexdigest()
        require(expected_store==doc.get('store_binding_sha256'),'Surface_request_store_binding_changed')
        require(Path(identity['root']).resolve()==store and Path(identity['database']).resolve()==database
            and inspection['id']==iid,'exact_Surface_store_binding')
        original=store/'images'/(iid+'.png')
        # A different server's session is not our authority to signal or clean.
        if not original.exists():pending.append(sid);continue
        st=original.stat();identity=(st.st_dev,st.st_ino,st.st_size,st.st_mtime_ns)
        if sid in _INPUT_IDENTITIES:
            require(_INPUT_IDENTITIES[sid]==identity,'store_original_identity_preserved')
        else:
            require(hashlib.sha256(raw(original)).hexdigest() == doc['image']['image_sha256'], 'store_bound_original')
            _INPUT_IDENTITIES[sid]=identity
        require(checked(broker['cohort'])['request_sha256'] == hashlib.sha256(
            json.dumps(doc,sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False).encode()).hexdigest(), 'same_snapshot')
        cohort=checked(broker['cohort'])
        require(same(cohort['request'],pin(request)) and Path(cohort['request']['path']).resolve()==request,
                'Surface_exact_original_request_pin')
        frozen_pins={str((Path(row['path']) if Path(row['path']).is_absolute() else ROOT/row['path']).resolve()):row
                     for row in f['source_pins']}
        for boundpath in (bpath,request):
            require(str(boundpath.resolve()) in frozen_pins
                    and same(frozen_pins[str(boundpath.resolve())],pin(boundpath)),'Surface_dynamic_broker_and_request_frozen')
        if stop and not (local/'STOP').exists():
            save(local/'STOP',{'purpose':'Root_exact_owned_functional_session_STOP','registration':registration,'broker':bpin})
        reports = [p for p in qa.glob('*.json') if uuid(p.stem)]
        require(len(reports) <= 1, 'single_execute_attempt')
        closed = None
        if reports:
            report_pin = pin(reports[0]); report = checked(report_pin)
            require(same(report[SCOPES[SCOPE][3]],bpin) and same(report['freeze'],pin(fpath)), 'same_execution_registration')
            spec = report['spec']; jid = report['job_id']
            prepared=checked(pin(local/'prepared.json'))
            require(prepared['job_id']==jid and prepared['spec']==spec
                    and same(prepared['freeze'],pin(fpath))
                    and report['cohort_sha256']==broker['cohort']['sha256']
                    and report['input_manifest_sha256']==broker['inputs']['sha256']
                    and report['request_sha256']==broker['request_sha256'],
                    'Surface_exact_prepared_job_broker_request')
            require(report.get('purpose')=='surface7B_location_native9_QUERY_v1',
                    'Surface_original_parent_purpose')
            require(uuid(jid) and spec['job_id'] == jid and spec['own_uid'] == 1015 and
                    spec['cwd'] == '/tmp/mnc-harness-1015/'+jid and
                    spec['gpu_uuid'] == REMOTE['gpu_uuid'], 'exact_remote_owner')
            require(report['cleanup_verified'] is report['source_post_verified'] is report['ssh_connection_closed'] is True and
                    len(report['audits']) == 2, 'two_cleanup_sourcepost_SSH')
            for audit in report['audits']:
                require(audit['unit_inactive'] is audit['guardian_identity_absent'] is audit['source_pins_unchanged'] is
                        audit['proc_scan_complete'] is True and audit['cgroup_members'] == audit['owned_cwd_processes'] == [] and
                        audit['receipt']['worker_cleanup_verified'] is True and audit['receipt']['remaining_owned_gpu_processes'] == 0
                        and audit['receipt'].get('remaining_worker_processes')==0,
                        'actual_empty_owned_audit')
            audit_identity_closure(report,spec,jid)
            closed = {'kind':'actual_execution_closed','receipt':report_pin,'state':report['state'],
                      'new_model_forwards':report.get('new_model_forwards'),'remaining_owned_processes':0,
                      'original_runtime_flags':[audit['receipt'].get('training_runtime_postexit_verified')
                                                for audit in report['audits']],
                      'closure_scope':'owned_resources_only_not_result_or_runtime_qualification'}
        # No original execution report: pending. Preparation never proves execute absence.
        values[sid] = closed
        if closed is not None: _CLOSED[sid] = closed
    return values,pending


def registration(path, digest):
    """Preflight reads pinned metadata only; no app imports, store writes or ports."""
    own=pin(path)
    require(own['sha256']==digest,'exact_session_registration_SHA')
    r=checked(own)
    require(r.get('review_state')=='Root_reviewed_owned_product_session_v1'
            and r.get('scope') in SCOPES,'Root_fixed_scope_review')
    require(type(r.get('port')) is int and r['port']==8899,'loopback_port')
    require(r.get('CPU_processors')==2 and r.get('private_Job_MiB')==8192,'CPU2_8GiB')
    require(r.get('automatic_query') is False and r.get('automatic_install') is False
            and r.get('parent_SSH') is False,'no_automatic_operations')
    rows=r['source_pins']
    require(type(rows) is list and len(rows)==len({str(Path(x['path']).resolve()) for x in rows}),
            'unique_session_source_pins')
    required={str(p.resolve()) for p in (Path(__file__),PROFILE/'ownership_v1.py',
              ROOT/'mnc_harness/process_runner.py',ROOT/LAUNCHER)}
    actual=set()
    for row in rows:
        p=Path(row['path']);p=p if p.is_absolute() else ROOT/p
        actual.add(str(p.resolve()));value=pin(p)
        require(value['sha256']==row['sha256'] and value['bytes']==row['bytes'],'session_source_pin')
    require(required<=actual,'public_owned_source_closure_required')
    require(same(r['base_freeze'],{'path':BASE_NAME,'sha256':BASE_SHA})
            and r['base_freeze']['bytes']==BASE_BYTES,'exact_original_Surface_native9_base')
    base=checked(r['base_freeze']);supplement=checked(r['supplement'])
    require(base.get('review_state')=='Root_reviewed_frozen'
            and supplement.get('review_state')=='Root_reviewed_product_submission_composition_v1'
            and supplement.get('scope')==r['scope'],'same_real_product_registration')
    require(same(supplement['base_source_freeze'],r['base_freeze']),'supplement_same_base')
    flow=checked(r['multi_roi_flow_registration'])
    require(same(r['multi_roi_flow_registration'],supplement['operator_multi_roi_flow_registration'])
            and flow.get('review_state')=='Root_reviewed_Surface_multi_ROI_finite_flow_v1'
            and flow.get('scope')=='surface-native9' and flow.get('port')==8899
            and flow.get('automatic_query') is False
            and flow.get('independent_region_inference') is False
            and flow.get('coverage')=='whole_image_analysis_mapped', 'finite_multi_ROI_flow_registration')
    require(Path(flow['data_dir']).resolve()==Path(r['data_dir']).resolve(), 'same_original_flow_store')
    for row in flow['source_pins']+flow['flow_source_pins']:
        actual_pin=pin(row['path'])
        require(actual_pin['sha256']==row['sha256'] and actual_pin['bytes']==row['bytes'], 'flow_source_pin')
    require(same(r['multi_roi_finite_budget'],flow['finite_functional_budget']), 'same_separate_finite1_budget')
    finite=checked(r['multi_roi_finite_budget'])
    require(finite.get('review_state')=='Root_reviewed_finite_Surface_multi_ROI_functional_budget_v1'
            and type(finite.get('max_new_query_attempts')) is int and finite['max_new_query_attempts']==1
            and type(finite.get('max_new_backbone_forwards')) is int and finite['max_new_backbone_forwards']==9
            and finite.get('no_automatic_retry') is True and finite.get('automatic_query') is False
            and finite.get('historical_budget_reset_or_expanded') is False, 'finite_one_attempt_native9_only')
    require(supplement.get('cancellation_enabled') is True,'exact_owner_query_controller_required')
    active=r['query_registration'];checked(active)
    for leftover,code in ((ROOT/'runtime/surface7b-location-query9-v1/active-query-claim.json',
                           'original_loader_claim_present_requires_exact_Root_resolution'),
                          (ROOT/'runtime/product-query-cancel-v1/active-query.json',
                           'overlay_query_claim_present_requires_exact_Root_resolution')):
        require(not leftover.exists(),code)
    functional=supplement.get('functional_engine_registration')
    require(type(functional) is dict,'Surface_functional_registration_required')
    require(same(active,functional if functional is not None else r['base_freeze']),
            'exact_engine_registration')
    budget=checked(r['functional_budget'])
    require(type(budget.get('max_new_query_attempts')) is int and budget['max_new_query_attempts']>=0
            and type(budget.get('max_new_backbone_forwards')) is int and budget['max_new_backbone_forwards']>=0
            and budget.get('no_automatic_retry') is True
            and budget['max_new_query_attempts']==2 and budget['max_new_backbone_forwards']==18,
            'external_finite_Surface_budget_two_only')
    # The underlying engine registration/budget remains the execution authority.
    # This parent does not grant a new count or silently replace a budget.
    if functional is not None:
        f=checked(functional)
        require(same(f['functional_budget'],r['functional_budget']), 'same_engine_budget_metadata')
        require(f.get('review_state')=='Root_reviewed_frozen'
                and f.get('purpose')=='finite_Surface_native9_functional_cancel_and_distinct_photo_v1'
                and f.get('new_model_QUERY_budget')==2 and f.get('new_optimizer_updates')==0
                and same(f['original_base_freeze'],r['base_freeze']),'same_Surface_functional_scope')
        require(f['source_pins'][:len(base['source_pins'])]==base['source_pins']
                and len(f['source_pins'])==len(base['source_pins'])+4
                and f.get('allowed_historical_source_registrations')==[{'path':BASE_NAME,'sha256':BASE_SHA,'bytes':BASE_BYTES}],
                'original_Surface_graph_history_preserved_plus_four_sources')
    assets=checked(r['external_assets_metadata'])
    require(assets.get('ready_for_reviewed_scope') is True
            and assets.get('scope')==r['scope'],'external_assets_reviewed_for_scope')
    remote=r['remote_owner']
    require(type(remote['own_uid']) is int and remote['own_uid']>=0
            and type(remote['cwd_prefix']) is str and remote['cwd_prefix'].startswith('/tmp/')
            and remote['cwd_prefix'].endswith('/') and remote['gpu_uuid'].startswith('GPU-'),
            'explicit_remote_owner_metadata')
    require(remote['own_uid']==1015 and remote['cwd_prefix']=='/tmp/mnc-harness-1015/',
            'original_Surface_remote_owner_namespace')
    verifier=ROOT/'mnc_harness/Surface_native9_query_verifier_v1.py'
    require(str(verifier.resolve()) in actual,'fixed_Surface_verifier_source_pin_required')
    require(functional is not None and f['execution_gpu_uuid']==remote['gpu_uuid']
            and uuid(remote['gpu_uuid'][4:]),'same_Root_selected_Surface_GPU')
    store=Path(r['data_dir']).resolve()
    namespace=(ROOT/STORE_ROOTS[r['scope']]).resolve()
    require((store==namespace or store.is_relative_to(namespace)) and store!=ROOT,
            'original_scope_store_namespace')
    require(store!=namespace,'explicit_Surface_substore_required')
    out=Path(r['out_dir']).resolve()
    require(out.parent==(ROOT/'runtime/product-owned-sessions-v1').resolve()
            and uuid(out.name) and not out.exists(),'new_owned_output_UUID')
    # All control and registration paths must stay within this project with no links.
    for p in (store,out,Path(own['path'])):
        require(p.is_relative_to(ROOT),'project_owned_path')
        for q in (p,*p.parents):
            if q==ROOT.parent:break
            require(not q.is_symlink() and not (q.exists() and getattr(q.lstat(),'st_file_attributes',0)&0x400),
                    'no_aliased_control_path')
    return r,own


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--session-registration',required=True)
    parser.add_argument('--sha256',required=True)
    mode=parser.add_mutually_exclusive_group()
    mode.add_argument('--check',action='store_true')
    mode.add_argument('--launch',action='store_true')
    a=parser.parse_args(argv)
    r,registration_pin=registration(a.session_registration,a.sha256)
    if not a.launch:
        print(json.dumps({'state':'metadata_preflight_only_no_app_server_or_query',
                          'scope':r['scope'],'new_model_calls':0,'SSH':0,'store_opened':False}))
        return
    require(r['scope']=='surface-native9','Surface_only_scope_required')
    require(os.name=='nt','Windows_private_Job_required')
    # Import only reviewed public sources after their exact byte pins were checked.
    sys.path.insert(0,str(ROOT));sys.path.insert(0,str(PROFILE))
    import ownership_v1 as owned
    from mnc_harness.process_runner import _WindowsJob
    global GROUP,SCOPE,REMOTE,OWNER,SERVER_PID
    SCOPE=r['scope'];GROUP=SCOPES[SCOPE][0];REMOTE=r['remote_owner'];owned.PORT=r['port']
    require(owned.closed() and not owned.listener_pids(),'never_replace_existing_listener')
    out=Path(r['out_dir']).resolve();out.mkdir(parents=True,exist_ok=False)
    store=Path(r['data_dir']).resolve();before=sessions();sid=str(uuid4());OWNER=sid
    interrupted=[False]
    prior_sigint=signal.signal(signal.SIGINT,lambda *_:interrupted.__setitem__(0,True))
    job=_WindowsJob();ready=False;closed=False;resumed=False;reason=None
    expected_raw=raw(a.session_registration)
    def sources():
        require(pin(a.session_registration)==registration_pin
                and raw(a.session_registration)==expected_raw,'registration_changed')
        for row in r['source_pins']:
            value=pin(row['path'])
            require(value['sha256']==row['sha256'] and value['bytes']==row['bytes'],'source_changed')
        for key in ('base_freeze','supplement','query_registration','functional_budget','external_assets_metadata','multi_roi_flow_registration','multi_roi_finite_budget'):
            checked(r[key])
    cmd=[str(ROOT/'.venv/Scripts/python.exe'),'-B','-X','utf8',str(ROOT/LAUNCHER),
         '--scope',SCOPE,'--base-freeze',str(Path(r['base_freeze']['path'])),
         '--supplement',str(Path(r['supplement']['path'])),
         '--supplement-sha256',r['supplement']['sha256'],'--data-dir',str(store),
         '--port',str(r['port']),'--session-id',sid]
    result={'state':'failed_preserved','started_UTC':now(),'scope':SCOPE,'command':cmd,
            'session_id':sid,'session_registration':registration_pin,'normal_wall_limit':None,
            'query_initiated_by_parent':False,'STOP_policy':'own_new_registration_and_storebound_local_STOP_only'}
    try:
        sources()
        job.start(cmd,dict(os.environ,CUDA_VISIBLE_DEVICES='',PYTHONDONTWRITEBYTECODE='1',
            PYTHONIOENCODING='utf8',OMP_NUM_THREADS='2',MKL_NUM_THREADS='2'),ROOT,8192)
        owned.bind_owned_CPU_two_processors(job)
        require(job.evidence['CPU_logical_processors']==2,'exact_CPU2_required')
        result['private_Job']=dict(job.evidence)
        result['launcher_identity']=owned.owned_listener_identity(job,job.evidence['pid'])
        save(out/'start.json',result);job.resume();resumed=True
        attention=0
        while True:
            try:
                if interrupted[0] or (out/'STOP').exists():reason='STOP'
                elif (out/'END_UI_SESSION').exists() and reason is None:reason='END_UI_SESSION'
                values,pending=query_closures(before,r['query_registration'],store,reason=='STOP')
                result.update(query_closures=values,pending_query_sessions=pending)
                if not ready and not owned.closed():
                    listeners=owned.listener_pids();require(len(listeners)==1,'one_owned_listener')
                    result['listener_identity']=owned.owned_listener_identity(job,next(iter(listeners)))
                    SERVER_PID=result['listener_identity']['pid']
                    save(out/'server-ready.json',{'state':'owned_loopback_ready_no_query_initiated',
                        'session_id':sid,'port':r['port'],'scope':SCOPE,'data_dir':str(store),
                        'listener_identity':result['listener_identity']})
                    ready=True
                if job.poll() is not None:
                    require(not pending and all(v is not None for v in values.values()),
                            'server_exit_unclosed_query_stays_for_attention')
                    closed=True;reason='server_exited';break
                if reason is not None and ready:
                    request=Request('http://127.0.0.1:'+str(r['port'])+'/_SubmissionSession/'+sid+'/drain',
                        data=b'{}',headers={'Content-Type':'application/json'},method='POST')
                    with urlopen(request,timeout=3) as response:drain=json.loads(response.read(4096))
                    require(drain.get('session_id')==sid and drain.get('admission_closed') is True
                            and type(drain.get('active_requests')) is int,'exact_drain_ACK')
                    result['drain']=drain
                    # Take closure snapshot AFTER closing admission; never use a
                    # pre-drain empty snapshot as authority to kill the Job.
                    sources()
                    values,pending=query_closures(before,r['query_registration'],store,reason=='STOP',drain=drain)
                    result.update(query_closures=values,pending_query_sessions=pending)
                    if (drain['active_requests']==0 and drain.get('query_controller_idle') is True
                        and not pending and all(v is not None for v in values.values())):
                        closed=True;break
                time.sleep(.2)
            except KeyboardInterrupt:
                reason='STOP'  # Drain + exact local STOP, then keep waiting for real closure.
            except Exception as error:
                reason='STOP';attention+=1
                if attention==1:
                    save(out/'attention.json',{'error_type':type(error).__name__,
                        'local_termination_deferred':True,'remote_cleanup_claimed':False})
                time.sleep(.2)
        result['stop_reason']=reason
    finally:
        # A suspended child has never accepted a request. Once resumed, there is
        # no force-kill fallback for missing drain/remote evidence.
        if not resumed:closed=True
        require(closed,'active_child_cleanup_deferred_until_verified_remote_closure')
        result['cleanup']=job.cleanup();limit=time.monotonic()+5
        while time.monotonic()<limit:
            if (owned.closed() and not owned.listener_pids()
                    and owned.original_pid_absent(job.evidence)):break
            time.sleep(.1)
        result['port_closed']=owned.closed() and not owned.listener_pids()
        result['original_PID_absent']=owned.original_pid_absent(job.evidence) if job.evidence else True
        if 'listener_identity' in result:
            result['listener_PID_absent']=owned.original_pid_absent(result['listener_identity'])
        sources();result['source_post_verified']=True;result['ended_UTC']=now()
        require(result['cleanup']=={'cleanup_verified':True,'remaining_processes':0}
                and result['port_closed'] and result['original_PID_absent']
                and result.get('listener_PID_absent',True),'exact_owned_local_cleanup')
        result['state']=('complete_owned_product_session_closed'
            if ready and reason!='server_exited' else 'failed_unexpected_server_exit_closed'
            if reason=='server_exited' else 'failed_before_ready_closed')
        save(out/'completion.json',result)
        signal.signal(signal.SIGINT,prior_sigint)


if __name__=='__main__':main()
