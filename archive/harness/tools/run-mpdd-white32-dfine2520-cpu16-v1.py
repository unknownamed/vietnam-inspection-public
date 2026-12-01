"""Final2520 D-FINE CPU16 transfer on fixed MPDD32; no target TRAIN.

Reuse the frozen native A5 CPU adaptation and owned WindowsJob. Read the
qualified final publication directly, without copying it or rescanning the
whole environment. Semantic GT and the floor/ceil raster scorer are fixed
before outputs; this is exposed DEV, not factory or GPU-equivalence proof.
"""
from __future__ import annotations
import argparse,ast,hashlib,json,math,sys
from pathlib import Path
from types import ModuleType

ROOT=Path(__file__).resolve().parents[1]
BASIS=('tools/run-dfine1900-cpu-screen32-v2.py','454cc70a5779f9ff1d00b9c4426eddbdc80591de0e94c4d5d4560ee95b7c046e')
MASK=('tools/run-mpdd-white32-rtdetr-transfer-v1.py','ead1f8a67e7d42c47e1f8fd8977875428f4fca3e08f80861a926e4b06212d388')
PUBLICATION=('qa-output/cross-product-transfer-2026-10-17/dfine2520-white32-v1/final-publication-binding.json','ce0bee70689678e9788bce78ca9a5e761810963209b3933dbda13778cf0c30ae')
COHORT=('qa-output/cross-product-transfer-2026-10-17/mpdd-bracket-white32-v1.cohort.json','50adde4f5235168b334eb7a332caacd83a87df525d92e0ae5d9df2ffda56d713')
INTEGRITY=('qa-output/cross-product-transfer-2026-10-17/mpdd-bracket-white32-v1.selected-integrity.json','94f2624c1cbe0dfec4a71d99a8366d697d21d6eecd4ca2c1fb292a9905869a3f')
PLAN=('configs/comparison/cross-product-transfer-v1.plan.json','c27622fea7856651bdbbd386895dfe680322765f8606442fb1d6d2845052041d')
DECISION=('qa-output/cross-product-transfer-2026-10-17/dfine2520-parallel-decision-v1.json','5fc3c34b5f183a9ad280d8cadaa796de6a16830dd204bebc43d403317253d34f')
PAYLOAD='3d551d197ca16edbffe78fd5ad70e9eaa2c05ff271e8b2ba30b11376b5ba30d6'
STAGE=ROOT/'runtime/cross-product-transfer/mpdd-white32-dfine2520-cpu16-v1'
QA=ROOT/'qa-output/cross-product-transfer-2026-10-17/dfine2520-white32-v1'

def sha(raw):return hashlib.sha256(raw).hexdigest()
def canonical(value):return json.dumps(value,sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False).encode()
def require(ok,code):
    if ok is not True:raise ValueError('MPDD_DFINE2520_'+code)

def build():
    source=ROOT/BASIS[0];raw=source.read_bytes();require(sha(raw)==BASIS[1],'frozen_CPU16_basis_changed')
    tree=ast.parse(raw);counts={'worker_int':{},'worker_string':0,'execute_update':0,'label_import':0,'staging':0,'score':0}
    class Bind(ast.NodeTransformer):
        function=''
        def visit_FunctionDef(self,node):
            before=self.function
            if not before:self.function=node.name
            node=self.generic_visit(node);self.function=before;return node
        def visit_Constant(self,node):
            if self.function=='owned_worker':
                if type(node.value)is int and node.value in {1900,30100,30,160}:
                    old=node.value;counts['worker_int'][old]=counts['worker_int'].get(old,0)+1
                    return ast.copy_location(ast.Constant({1900:2520,30100:39920,30:40,160:0}[old]),node)
                if type(node.value)is str:
                    replacements={'dfine1900_CPU32_CUDA_initialization_forbidden':'dfine2520_CPU32_CUDA_initialization_forbidden',
                        'actual1900_payload_metadata_required':'actual2520_payload_metadata_required',
                        'partial_training_updates':'training_updates',
                        'not_reusable_for_GPU_or2520_without_separate_equivalence':'not_reusable_for_GPU_or_other_checkpoint_without_separate_equivalence'}
                    if node.value in replacements:counts['worker_string']+=1;return ast.copy_location(ast.Constant(replacements[node.value]),node)
            if self.function=='execute':
                if type(node.value)is int and node.value==1900:counts['execute_update']+=1;return ast.copy_location(ast.Constant(2520),node)
                if node.value=='partial_training_updates':return ast.copy_location(ast.Constant('training_updates'),node)
            return node
    tree.body=[n for n in tree.body if not isinstance(n,ast.If) and not(isinstance(n,ast.FunctionDef)and n.name in {'prepare','main'})]
    execute=next(n for n in tree.body if isinstance(n,ast.FunctionDef)and n.name=='execute')
    for node in list(execute.body):
        if isinstance(node,ast.ImportFrom)and node.module=='mnc_harness.development_data':execute.body.remove(node);counts['label_import']+=1
    lock=next(n for n in execute.body if isinstance(n,ast.With));body=lock.body
    start=next(i for i,n in enumerate(body)if isinstance(n,ast.Assign)and ast.unparse(n).startswith('dataset = load_development_dataset('))
    end=next(i for i,n in enumerate(body)if isinstance(n,ast.Assign)and any(isinstance(v,ast.Name)and v.id=='request'for v in n.targets))
    require(end>start,'fixed_original_parent_staging_boundary');body[start:end]=ast.parse('rows=stage_inputs(context,cwd)').body;counts['staging']+=1
    score=next(i for i,n in enumerate(body)if isinstance(n,ast.ImportFrom)and n.module=='mnc_harness'and any(v.name=='dfine_evaluation'for v in n.names))
    body[score:]=ast.parse('return finish_masks(context,cwd,request,receipt)').body;counts['score']+=1
    tree=Bind().visit(tree)
    expected={'worker_int':{1900:3,30100:1,30:1,160:1},'worker_string':4,'execute_update':1,'label_import':1,'staging':1,'score':1}
    require(counts==expected,'exact_checkpoint_membership_scoring_adapter_sites')
    ns={'__file__':str(Path(__file__).resolve()),'__name__':'_MPDD2520_fixed_CPU16_body'}
    exec(compile(ast.fix_missing_locations(tree),str(source),'exec'),ns)
    ns.update(ROOT=ROOT,STAGE=STAGE,QA=QA,PAYLOAD=PAYLOAD,WALL=900,require=require)
    ns['prepare']=lambda:prepare(ns);ns['stage_inputs']=lambda context,cwd:stage_inputs(ns,context,cwd)
    ns['finish_masks']=lambda context,cwd,request,receipt:finish(ns,context,cwd,request,receipt)
    ns['adaptation_counts']=counts
    return ns

def prepare(ns):
    read=ns['raw'];pub=json.loads(read(ROOT/PUBLICATION[0],PUBLICATION[1]));cohort=json.loads(read(ROOT/COHORT[0],COHORT[1]))
    integrity=json.loads(read(ROOT/INTEGRITY[0],INTEGRITY[1]));plan=json.loads(read(ROOT/PLAN[0],PLAN[1]));json.loads(read(ROOT/DECISION[0],DECISION[1]))
    require(pub['payload_sha256']==PAYLOAD and pub['updates']==2520 and pub['committed_exposures']==39920
        and pub['cursor']=={'epoch':40,'index':0} and plan['role']=='exposed_cross_product_development_transfer','final2520_and_transfer_role')
    require(cohort['membership_and_label_sha256']=='555ebc7fcb16fb94853c2138c3d815398df135fe01bbfd1d8e1dd9f7aba5bfa7'
        and len(cohort['members'])==32 and len({v['sample_id']for v in cohort['members']})==32
        and sum(v['image_defective']for v in cohort['members'])==16,'same_fixed_MPDD32')
    report=json.loads(read(pub['source_report']['path'],pub['source_report']['sha256'],128*1024));final=json.loads(read(pub['Root_final_replay']['path'],pub['Root_final_replay']['sha256']))
    cp=report['qualification']['durable_checkpoint']
    require(report['state']==final['state']=='windows_same_run_training_completed' and final['qualification_equal']is True
        and final['payload_sha256']==cp['sha256']==PAYLOAD and cp['binding']==pub['binding']
        and cp['updates']==2520 and cp['committed_exposures']==39920 and cp['cursor']==pub['cursor'],'qualified_final_training_metadata')
    require(all(report[k]['cleanup_verified']is True and report[k]['remaining_processes']==0 for k in ['gpu_stage','audit_stage']),'final_TRAIN_cleanup_required')
    dev=json.loads(read(pub['completed_DEV_result']['path'],pub['completed_DEV_result']['sha256'],512*1024))
    require(dev['all175_completed']is True and dev['model_sha256']==PAYLOAD,'completed_same_checkpoint_DEV_evidence')
    for pin in (ns['A5'],ns['IO'],ns['HELPER'],ns['POLICY'],ns['NATIVE'],ns['ASSETS'],ns['INVENTORY'],ns['GEOMETRY'],*ns['SCORING'],MASK):read(ROOT/pin[0],pin[1],512*1024)
    ns['cpu_predict_ast'](read(ROOT/ns['A5'][0],ns['A5'][1],512*1024))
    runtime=json.loads(read(ROOT/ns['RUNTIME'][0],ns['RUNTIME'][1]));python=Path(runtime['base_python_root'])/'python.exe'
    pin=next(v for v in runtime['base_python_files']if v['path']=='python.exe');read(python,pin['sha256'],512*1024)
    folder=Path(pub['training_folder']);metadata={}
    for item in pub['files']:
        path=folder/item['relative'];s=path.stat();require(path.resolve().is_relative_to(folder.resolve())and not path.is_symlink()
            and [s.st_dev,s.st_ino,s.st_nlink,s.st_size,s.st_mtime_ns]==item['identity'],'final_publication_identity_changed')
        if path.suffix!='.pth':metadata[item['relative']]=json.loads(read(path,item['sha256'],16384))
    receipt=next(v for k,v in metadata.items()if k.endswith('.receipt.json'))
    require(receipt['publication_source_sha256']==ns['IO'][1]and receipt['sha256']==PAYLOAD and receipt['binding']==pub['binding'],'qualified_final_publisher')
    return {'publication':pub,'snapshot':{'files':pub['files']},'cohort':cohort,'integrity':integrity,'runtime':runtime,'python':python,'folder':folder,
        'metadata':metadata,'assets':json.loads(read(ROOT/ns['ASSETS'][0],ns['ASSETS'][1])),'policy':json.loads(read(ROOT/ns['POLICY'][0],ns['POLICY'][1]))}

def stage_inputs(ns,context,cwd):
    checks={v['sample_id']:v for v in context['integrity']['records']};rows=[]
    for member in context['cohort']['members']:
        known=checks[member['sample_id']];require(known['image_sha256']==member['image_sha256']and known['dimensions']==[1024,1024],'pinned_native_photo')
        data=ns['raw'](member['image_path'],member['image_sha256'],8*1024**2);target=cwd/'images'/(member['sample_id']+'.image')
        with target.open('xb')as f:f.write(data)
        rows.append({'sample_id':member['sample_id'],'image_path':str(target),'image_sha256':member['image_sha256'],
            'decoded_pixel_sha256':known['RGB_pixel_sha256'],'width':1024,'height':1024})
    return rows

def finish(ns,context,cwd,request,receipt):
    read=ns['raw'];worker=json.loads(read(cwd/'worker-result.json'));require(worker['CPU_only']is True and worker['CUDA_initialized']is False
        and worker['training_updates']==2520 and worker['completed_images']==32,'completed_CPU2520_prediction_receipt')
    result_raw=read(cwd/'predictions.json',limit=64*1024**2);result=json.loads(result_raw)
    from mnc_harness import dfine_evaluation as scorer
    contract=ns['load'](('mnc_harness/dfine_windows_evaluation_v5.py','2ec14090c02441acce4674c4279b2e1d6adad6c04c06d82c3b0517a481ada900'),'_MPDD2520_frozen_projection')
    projection=contract.scoring_projection(canonical(result),PAYLOAD)
    predictions=scorer.predictions_from_dfine_result(projection,request,context['policy'])
    common_predictions=scorer.predictions_from_dfine_result(projection,request,context['policy'],common_top5=True)
    tree=ast.parse(read(ROOT/MASK[0],MASK[1],512*1024));names={'sha','require','read','raster_box','score_masks'}
    body=[n for n in tree.body if isinstance(n,ast.FunctionDef)and n.name in names];require({n.name for n in body}==names,'exact_frozen_mask_functions')
    scope={'Path':Path,'hashlib':hashlib,'math':math};exec(compile(ast.Module(body=body,type_ignores=[]),str(ROOT/MASK[0]),'exec'),scope)
    score=scope['score_masks'](context['cohort'],predictions)
    common=scope['score_masks'](context['cohort'],common_predictions)
    final={'schema_version':1,'state':'DFINE2520_MPDD32_CPU16_scored_after_owned_cleanup','checkpoint_sha256':PAYLOAD,'training_updates':2520,
        'training_exposures':39920,'additional_TRAIN_updates':0,'cohort_sha256':COHORT[1],
        'membership_and_label_sha256':context['cohort']['membership_and_label_sha256'],'source_sha256':receipt['source_sha256'],
        'inference_policy_sha256':ns['POLICY'][1],'policy':context['policy'],'device':'cpu','backend':'pytorch_CPU16_affinity4to19','precision':'FP32',
        'CPU_GPU_bit_equivalence_claimed':False,'runtime_full_audit_reused_not_repeated':True,'normal_registration_or_adaptation':False,
        'frozen_A5_sha256':ns['A5'][1],'frozen_mask_scorer_sha256':MASK[1],'publication_binding_sha256':PUBLICATION[1],
        'request_sha256':sha(read(cwd/'request.json')),'raw_prediction_sha256':sha(result_raw),
        'receipt':{'path':str(QA/(receipt['job_id']+'-receipt.json')),'sha256':sha(read(QA/(receipt['job_id']+'-receipt.json')))},
        'elapsed_seconds':receipt['elapsed_seconds'],'metrics':{'native_policy':score,'common_top5':common},'native_policy_is_main':True,
        'predicted_boxes':{'native_policy':sum(v['visible_box_count']for v in score['per_image']),
            'common_top5':sum(v['visible_box_count']for v in common['per_image'])},'role':'exposed_cross_product_development_transfer',
        'factory_qualified':False,'all_product_support':False,'confidence':None,'dataset_license':'CC-BY-NC-SA-4.0','commercial_rights_claimed':False}
    ns['write'](QA/'result.json',final)
    return {'state':final['state'],'elapsed_seconds':final['elapsed_seconds'],'image_counts':score['image_counts'],'factory_qualified':False}

def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__);g=p.add_mutually_exclusive_group();g.add_argument('--execute',action='store_true');g.add_argument('--prepare-only',action='store_true');p.add_argument('--owned-worker',type=Path);a=p.parse_args(argv)
    ns=build()
    if a.owned_worker:return ns['owned_worker'](a.owned_worker)
    if a.execute:value=ns['execute']()
    elif a.prepare_only:
        c=ns['prepare']();value={'state':'metadata_only_final2520_MPDD32_ready','images':len(c['cohort']['members']),'TRAIN_or_model_started':False,'adaptation_counts':ns['adaptation_counts']}
    else:value={'state':'inert','TRAIN_or_model_started':False}
    print(json.dumps(value,ensure_ascii=False));return 0 if not a.execute or value.get('state')=='DFINE2520_MPDD32_CPU16_scored_after_owned_cleanup'else 1
if __name__=='__main__':raise SystemExit(main())
