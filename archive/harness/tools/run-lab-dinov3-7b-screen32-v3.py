"""Qualify the exact completed e50 batch; preserve its failed host ledger.

Only the host fingerprint schema is corrected. Existing v2 registration, worker,
guardian, resources and two fixed batches are reused without GPU repetition.
"""
from __future__ import annotations
import argparse,ast,hashlib,json,math,re,sys,time
from copy import deepcopy
from dataclasses import asdict
from pathlib import Path
from types import ModuleType

ROOT=Path(__file__).resolve().parents[1]
BASE=('tools/run-lab-dinov3-7b-screen32-v2.py','d0d2cc1beb3234fb2404114bb4079ebe1240cc8f9abe7b15eb310b13a6ca85fd')
JOB='00000000-0000-4000-8000-371a8a3b3bd1';RAW_SHA='862ca45690d7f7d689c7715cc3cb11e94ba8ba84e22cc12216ff9ada717721cc'
ORIGINAL_LEDGER_SHA='c6098d4453cbe62d962d225f08df09170a2fb2b90aad9df90fad14bdd42f3177'
HOME=ROOT/'runtime/dinov3-7B-screen32-v2';QA=ROOT/'qa-output/dinov3-7B-screen32-v2'
SIDECAR=QA/'e50-completed-first-batch-inference-qualification-v3.json';LEDGER=HOME/'ledger-v3.json'

def require(ok,code):
    if ok is not True:raise ValueError('DINO_7B_screen_v3_'+code)
def canonical(v):return json.dumps(v,sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False).encode()
def sha(raw):return hashlib.sha256(raw).hexdigest()
def read(path,pin=None):
    p=Path(path);require(p.is_file() and not p.is_symlink() and 0<p.stat().st_size<=8*1024**2,'bounded_existing_file_required')
    raw=p.read_bytes();require(pin is None or sha(raw)==pin,'metadata_SHA_changed');return raw

def fingerprint_sha(value,kind):
    common={'algorithm','sha256','tensor_count','tensor_bytes'};fields=common if kind=='head' else common|{'container_count','scalar_count'}
    algorithm='sorted_named_FP32_head_tensor_bytes_v1' if kind=='head' else 'typed_containers_and_exact_cpu_tensor_bytes_sha256_v1'
    require(kind in ('head','state') and type(value) is dict and set(value)==fields and value['algorithm']==algorithm
        and type(value['sha256']) is str and re.fullmatch('[0-9a-f]{64}',value['sha256']) is not None
        and all(type(value[k]) is int and value[k]>0 for k in fields-{'algorithm','sha256'}),'original_structured_fingerprint_schema_required')
    return value['sha256']
def fingerprint_valid(value,kind):fingerprint_sha(value,kind);return True

def original_ledger():
    v=json.loads(read(HOME/'ledger.json',ORIGINAL_LEDGER_SHA));require(len(v['attempts'])==1 and v['attempts'][0]['job_id']==JOB
        and v['attempts'][0]['state']=='failed' and v['attempts'][0]['elapsed_wall_seconds']==v['total_wall_seconds']==1930.6559999999881
        and v['completed']=={'final':{}} and v['score'] is None,'exact_failed_host_ledger_preserved');return v

def qualify_sidecar(ledger):
    original=original_ledger();link=ledger['completed_first_batch_qualification'];require(link['path']==str(SIDECAR),'exact_sidecar_path_required')
    side=json.loads(read(SIDECAR,link['sha256']))
    require(side['purpose']=='completed_e50_inference_qualified_after_local_schema_fix_v3' and side['job_id']==JOB
        and side['original_report_sha256']==RAW_SHA and side['original_failed_ledger_sha256']==ORIGINAL_LEDGER_SHA
        and side['original_failed_host_row']==original['attempts'][0] and side['original_host_outcome']=='failed'
        and side['original_host_cost_seconds']==1930.6559999999881 and side['original_worker_exit_code']==0
        and side['two_typed_cleanup_verified'] is True and side['SSH_closed'] is True and side['original_TRAIN_attempt_reclassified'] is False
        and ledger['evaluation_run_id']==original['evaluation_run_id'] and ledger['attempts'][0]==original['attempts'][0]
        and type(side['metadata_readback_cost_seconds']) in (int,float) and math.isfinite(side['metadata_readback_cost_seconds']) and side['metadata_readback_cost_seconds']>=0
        and type(ledger['total_wall_seconds']) in (int,float) and math.isfinite(ledger['total_wall_seconds'])
        and ledger['total_wall_seconds']>=original['total_wall_seconds']+side['metadata_readback_cost_seconds']
        and set(side['completed_images'])==set(original['attempts'][0]['requested_ids']) and len(side['completed_images'])==16
        and all(ledger['completed']['final'][k]==v for k,v in side['completed_images'].items()),'exact_completed_first_batch_sidecar_required')
    fingerprint_sha(side['head_fingerprint'],'head');fingerprint_sha(side['all_saved_state_fingerprint'],'state');return side

def inference_row(ctx,row,number):
    if number!=0:return row
    ledger=json.loads(read(LEDGER));side=qualify_sidecar(ledger)
    require(row==side['original_failed_host_row'] and side['registration_sha256']==ctx['registration_sha256'],'only_exact_e50_inference_qualification_allowed')
    # This temporary inference view does not replace either retained failed row.
    # The underlying worker receipt succeeded; the original host validator failed.
    return dict(row,state='complete',completed_ids=side['completed_ids'],report_path=str(QA/(JOB+'.json')),
        report_sha256=RAW_SHA,original_local_host_outcome='failed',qualification_authority=str(SIDECAR))

def namespace():
    raw=read(ROOT/BASE[0],BASE[1]);v2=ModuleType('_fixed_partial78_screen_v2');v2.__file__=str(ROOT/BASE[0]);sys.modules[v2.__name__]=v2
    exec(compile(raw,v2.__file__,'exec'),v2.__dict__)
    fn=next(v for v in ast.parse(raw).body if isinstance(v,ast.FunctionDef) and v.name=='namespace');sites={'head':0,'state':0,'headset':0,'stateset':0,'row':0}
    for node in ast.walk(fn):
        if isinstance(node,ast.Call) and ast.unparse(node.func)=="ctx['w'].pin" and len(node.args)==1:
            text=ast.unparse(node.args[0]);kind='head' if text=="index['partial_head_fingerprint']" else 'state' if text=="state['all_saved_state_fingerprint']" else None
            if kind:node.func=ast.Name(id='fingerprint_valid',ctx=ast.Load());node.args.append(ast.Constant(value=kind));sites[kind]+=1
        if isinstance(node,ast.Call) and ast.unparse(node.func) in ('fingerprints.add','states.add'):
            kind='head' if ast.unparse(node.func)=='fingerprints.add' else 'state';node.args=[ast.Call(func=ast.Name(id='fingerprint_sha',ctx=ast.Load()),args=[node.args[0],ast.Constant(value=kind)],keywords=[])];sites[kind+'set']+=1
        if isinstance(node,ast.FunctionDef) and node.name=='execution_proof':
            loop=next(v for v in node.body if isinstance(v,ast.For) and ast.unparse(v.target)=='(number, row)')
            loop.body[0:0]=ast.parse('row=inference_row(ctx,row,number)').body;sites['row']+=1
    require(sites=={'head':1,'state':1,'headset':1,'stateset':1,'row':1},'exact_five_host_schema_and_first_row_sites_required')
    v2.__dict__.update(fingerprint_valid=fingerprint_valid,fingerprint_sha=fingerprint_sha,inference_row=inference_row)
    exec(compile(ast.fix_missing_locations(ast.Module(body=[fn],type_ignores=[])),str(Path(__file__)),'exec'),v2.__dict__);m=v2.namespace()
    def next_batch(r,ledger):
        side=qualify_sidecar(ledger);require(side['registration_sha256']==sha(canonical(r)),'same_registered_partial78_bundle_required')
        comparison=deepcopy(ledger);comparison['attempts'][0]['state']='complete';comparison['attempts'][0]['completed_ids']=side['completed_ids']
        return v2.next_screen_batch(r,comparison)
    original_finish=m.finish_math
    def finish(ctx,ledger):
        original_finish(ctx,ledger)
        if ledger['score'] is not None:
            ledger['score']['owned_execution_evidence']['first_batch_host_schema_correction']=ledger['completed_first_batch_qualification']
            ledger['score']['owned_execution_evidence']['original_first_host_outcome_preserved']='failed'
    m.next_batch=next_batch;m.finish_math=finish;m.empty_ledger=lambda r:require(False,'qualified_first_batch_ledger_required')
    execute=next(v for v in ast.parse(read(ROOT/v2.BASE[0],v2.BASE[1])).body if isinstance(v,ast.FunctionDef) and v.name=='execute');count=0
    for node in ast.walk(execute):
        if isinstance(node,ast.Constant) and node.value=='ledger.json':node.value='ledger-v3.json';count+=1
    require(count==1,'one_new_ledger_path_preserves_original_file')
    exec(compile(ast.fix_missing_locations(ast.Module(body=[execute],type_ignores=[])),str(Path(__file__)),'exec'),m.__dict__);return m

def recover_completed_first_batch():
    began=time.monotonic();m=namespace();ctx=m.setup('7B');p=ctx['p']
    with p.own_candidate_and_device_lock():
        old=original_ledger();require(not SIDECAR.exists() and not LEDGER.exists(),'existing_qualification_preserved_no_retry')
        require(json.loads(read(HOME/'active-owner.json'))['active'] is False,'existing_owner_must_be_inactive')
        raw=json.loads(read(QA/(JOB+'.json'),RAW_SHA));spec=ctx['tr'].reconstruct(ctx['g'],raw['spec'])
        require(canonical(raw['spec'])==canonical(asdict(spec)),'unchanged_serialized_original_spec');raw['spec']=asdict(spec)
        ids=ctx['registration']['fixed_batches'][0];request=m.request_for(ctx,JOB,'final',[ctx['registration']['inputs']['final'][k] for k in ids],0)
        index=m.verify_chunk(ctx,raw,spec,request);require(sorted(index['outputs'])==ids and index['inference_tile_forwards']==1008,'all_first16_completed_before_readback')
        folder=QA/JOB;folder.mkdir();outputs=m.fetch_outputs(ctx,spec,index,request,folder)
        from mnc_harness import dinov3_detection_candidate as head
        require(sha(Path(head.__file__).read_bytes())==ctx['w'].HEAD_SHA,'fixed_raw_prediction_validator_required')
        for identity,row in outputs.items():
            value=json.loads(read(row['path'],row['sha256']));require(len(read(row['path']))==row['bytes'],'same_cached_prediction_bytes')
            head.validate_raw(value,[ctx['registration']['inputs']['final'][identity]],expected_bundle_sha256=ctx['registration']['heads']['final']['bundle_sha256'],candidate_id=ctx['registration']['candidate_id'])
        side={'purpose':'completed_e50_inference_qualified_after_local_schema_fix_v3','job_id':JOB,'registration_sha256':ctx['registration_sha256'],
            'original_report_sha256':RAW_SHA,'original_failed_ledger_sha256':ORIGINAL_LEDGER_SHA,'original_failed_host_row':old['attempts'][0],
            'original_host_outcome':'failed','original_host_cost_seconds':old['total_wall_seconds'],'original_worker_exit_code':0,'two_typed_cleanup_verified':True,'SSH_closed':True,
            'original_TRAIN_attempt_reclassified':False,'head_fingerprint':index['partial_head_fingerprint'],'all_saved_state_fingerprint':index['partial_state_qualification']['all_saved_state_fingerprint'],
            'partial_state_qualification':index['partial_state_qualification'],'completed_ids':ids,'completed_images':outputs,'native_tile_forwards':1008,
            'new_GPU_forwards':0,'metadata_readback_cost_seconds':time.monotonic()-began,'qualifier_source_sha256':sha(Path(__file__).read_bytes())}
        side_raw=canonical(side)
        with SIDECAR.open('xb') as f:f.write(side_raw)
        ledger=deepcopy(old);ledger['completed']['final']=outputs;ledger['total_wall_seconds']+=side['metadata_readback_cost_seconds']
        ledger['completed_first_batch_qualification']={'path':str(SIDECAR),'sha256':sha(side_raw)};qualify_sidecar(ledger);m.save(LEDGER,ledger)
        require(sha(read(HOME/'ledger.json'))==ORIGINAL_LEDGER_SHA,'original_failed_host_ledger_changed')
    return {'state':'first16_CPU_fullstate_and_protected_inference_qualified_original_failure_preserved','completed_images':16,
        'sidecar_sha256':sha(side_raw),'remaining_reserved_second_batch':16,'second_GPU_started':False,'total_wall_seconds':ledger['total_wall_seconds']}

def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__);group=p.add_mutually_exclusive_group();group.add_argument('--qualify-completed-first-batch',action='store_true');group.add_argument('--execute-second',action='store_true');a=p.parse_args(argv)
    if a.qualify_completed_first_batch:result=recover_completed_first_batch()
    elif a.execute_second:
        require(LEDGER.exists(),'qualified_cache_ledger_required');m=namespace();result=m.execute('7B')
    else:result={'state':'source_only_no_execution','GPU_started':False}
    print(json.dumps(result,ensure_ascii=False));return 1 if result.get('state')=='failed' else 0
if __name__=='__main__':raise SystemExit(main())
