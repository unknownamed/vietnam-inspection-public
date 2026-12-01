"""Inert clean157 extension: preserve CPU16 V2's actual32 and compute only125.

The exact frozen V2 execution body is reused. Changed sites concern input
membership/counts and raw-output joining only. Original source/cache hashes
remain original; no old row is represented as a new V3 prediction.
"""
from __future__ import annotations
import ast,hashlib,json,sys
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
BASIS=('tools/run-dfine1900-cpu-screen32-v2.py','454cc70a5779f9ff1d00b9c4426eddbdc80591de0e94c4d5d4560ee95b7c046e')
CLEAN=('configs/comparison/common-clean-dev.json','401de4de7e71606306a1b537ae90d85e35c28fe8c6ed623d78f25b825f1b0b29')
PRIOR=('qa-output/dfine1900-cpu-screen32-v2/completed-screen32-proof.json','1cb26713911fbe1e44251e8c2a79849179b4ef206f58efa9237a6e9b415361f4')
MEMBERSHIP='9f7ae50ef91256de0c145ef587d0b2b3fc6bf45381cb94f32eccc77bb6fba390'
def canonical(v):return json.dumps(v,sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False).encode()
def sha(v):return hashlib.sha256(v).hexdigest()
def require(ok,code):
    if ok is not True:raise ValueError('dfine1900_clean157_'+code)

def build():
    source=ROOT/BASIS[0];basis=source.read_bytes();require(sha(basis)==BASIS[1],'frozen_CPU16_basis_changed')
    tree=ast.parse(basis);counts={k:0 for k in ('paths','state','metadata_ready','worker_phase','worker_count','remaining_inputs','merge','result_bound','GT','final_fields','provenance','progress_fields','ETA','completion_error','GT_error')}
    class Extend(ast.NodeTransformer):
        function=''
        def visit_FunctionDef(self,node):
            old=self.function;self.function=node.name;node=self.generic_visit(node);self.function=old;return node
        def visit_Constant(self,node):
            if type(node.value)is str:
                value=node.value
                if 'dfine1900-cpu-screen32-v2' in value:
                    counts['paths']+=1;return ast.copy_location(ast.Constant(value.replace('dfine1900-cpu-screen32-v2','dfine1900-cpu-clean157-v3')),node)
                changes={'partial1900_CPU32_scored_after_owned_cleanup':('partial1900_CPU157_scored_after_owned_cleanup','state'),
                    'inert_CPU32_metadata_ready':('inert_CPU157_metadata_ready','metadata_ready'),
                    'CPU32_predictions_complete_pending_parent_cleanup_and_scoring':('CPU125_predictions_complete_pending_parent_cleanup_and_scoring','worker_phase'),
                    'complete_CPU32_required':('complete_CPU125_required','completion_error'),
                    'same32_GT_denominators':('same_clean157_GT_denominators','GT_error'),
                    'cache_reusable_for_same1900_policy157_extension':('original_CPU16_32_raw_reused_with_preserved_source','final_fields'),
                    'screen32_only_not_final_model_selection':('clean157_development_comparison_not_factory_qualification','final_fields'),
                    'first_image_included_in_fixed32':('first_image_included_in_clean157_extension','progress_fields'),
                    'total32_ETA_guaranteed':('total125_ETA_guaranteed','progress_fields')}
                if value in changes:
                    after,key=changes[value];counts[key]+=1;return ast.copy_location(ast.Constant(after),node)
            return node
        def visit_Compare(self,node):
            if self.function=='owned_worker' and ast.unparse(node)=="timing['completed'] == 32":
                counts['worker_count']+=1;node.comparators=[ast.Constant(125)]
            if self.function=='execute' and len(node.comparators)==1 and ast.dump(node.comparators[0])==ast.dump(ast.parse('(32,12,20)',mode='eval').body):
                counts['GT']+=1;node.comparators=[ast.parse('(157,35,59)',mode='eval').body]
            return self.generic_visit(node)
        def visit_Dict(self,node):
            if self.function=='owned_worker':
                for k,v in zip(node.keys,node.values):
                    if isinstance(k,ast.Constant) and k.value=='completed_images' and isinstance(v,ast.Constant) and v.value==32:
                        v.value=125;counts['worker_count']+=1
            is_final=self.function=='execute' and any(isinstance(k,ast.Constant) and k.value=='screen32_only_not_final_model_selection' for k in node.keys)
            node=self.generic_visit(node)
            if is_final:
                node.keys.append(ast.Constant('source_provenance'));node.values.append(ast.parse("context['reuse_provenance']",mode='eval').body);counts['provenance']+=1
            return node
        def visit_For(self,node):
            if self.function=='execute' and ast.unparse(node.iter)=="context['cohort']['sample_ids']":
                node.iter=ast.parse("context['remaining_ids']",mode='eval').body;counts['remaining_inputs']+=1
            return self.generic_visit(node)
        def visit_Assign(self,node):
            is_result=self.function=='execute' and ast.unparse(node)=="result = json.loads(raw(cwd / 'predictions.json', limit=64 * 1024 ** 2))"
            node=self.generic_visit(node)
            if is_result:
                #125 images can exceed32's64MiB raw container cap. This only
                #bounds result parsing after cleanup; model math is unchanged.
                limit=node.value.args[0].keywords[0];require(limit.arg=='limit','fixed_result_read_limit_site')
                limit.value=ast.parse('128*1024**2',mode='eval').body;counts['result_bound']+=1
                counts['merge']+=1;return [node,*ast.parse('result,request=_combine_preserved32(context,request,result)').body]
            return node
        def visit_BinOp(self,node):
            if self.function=='save_image' and ast.unparse(node)=="31 * value['image_seconds']":node.left=ast.Constant(124);counts['ETA']+=1
            return self.generic_visit(node)
    tree=Extend().visit(tree);ast.fix_missing_locations(tree)
    expected={'paths':2,'state':2,'metadata_ready':1,'worker_phase':1,'worker_count':2,'remaining_inputs':1,'merge':1,'result_bound':1,'GT':1,'final_fields':2,'provenance':1,'progress_fields':2,'ETA':1,'completion_error':1,'GT_error':1}
    require(counts==expected,'exact_input_count_join_only_sites_changed')
    # __file__ deliberately belongs to V3: child command, self-SHA and owned
    # manifest must name this new entry, never accidentally call frozen V2.
    ns={'__file__':str(Path(__file__).resolve()),'__name__':'_fixed_CPU16_clean157_execution_body'}
    exec(compile(tree,str(source),'exec'),ns);ns['__doc__']=__doc__;prior_prepare=ns['prepare']
    def prepare():
        c=prior_prepare();read=ns['raw'];proof=json.loads(read(ROOT/PRIOR[0],PRIOR[1],128*1024));clean=json.loads(read(ROOT/CLEAN[0],CLEAN[1],65536))
        require(clean['membership_sha256']==MEMBERSHIP and len(clean['sample_ids'])==157
            and sha(canonical(sorted(clean['sample_ids'])))==MEMBERSHIP,'fixed_common_clean157_required')
        old_ids=set(c['cohort']['sample_ids']);require(len(old_ids)==32 and old_ids<=set(clean['sample_ids']),'actual32_subset_required')
        receipt_raw=read(proof['receipt']['path'],proof['receipt']['sha256'],128*1024);receipt=json.loads(receipt_raw)
        require(proof['source_sha256']==receipt['source_sha256']==BASIS[1] and proof['checkpoint_sha256']==c['snapshot']['checkpoint_payload_sha256']
            and proof['inference_policy_sha256']==ns['POLICY'][1] and proof['CPU2_or_GPU_or2520_cache_mixed'] is False
            and receipt['cleanup_verified'] is True and receipt['remaining_processes']==0 and receipt['exit_code']==0
            and receipt['controls']['cpu_count']==16 and receipt['controls']['cpu_affinity_mask']==0xFFFF0,'actual_clean_CPU16_32_receipt_required')
        require({p['sample_id'] for p in proof['cache_entries']}==old_ids and len(proof['cache_entries'])==32,'retained32_cache_pins_required')
        remaining=[k for k in clean['sample_ids'] if k not in old_ids];require(len(remaining)==125,'only125_new_images_required')
        contract={'checkpoint_sha256':ns['PAYLOAD'],'A5_sha256':ns['A5'][1],'geometry_sha256':ns['GEOMETRY'][1],
            'runtime_manifest_sha256':ns['RUNTIME'][1],'torch':'2.9.1+cu128','torchvision':'0.24.1+cu128','device':'cpu','backend':'pytorch_CPU16_affinity4to19',
            'CPU_threads':16,'CPU_affinity_mask':0xFFFF0,'precision':'FP32_no_CPU_autocast','preprocessing':'A5_native1024_stride512_original_coordinate_restore',
            'inference_policy_sha256':ns['POLICY'][1],'inference_body_basis_sha256':BASIS[1],'A5_predict_CPU_transform_unchanged':True}
        c.update(cohort=clean,remaining_ids=remaining,prior32_ids=old_ids,prior32_proof=proof,
            reuse_provenance={'original32_execution_source':{'path':BASIS[0],'sha256':BASIS[1]},'original32_completion_proof':{'path':PRIOR[0],'sha256':PRIOR[1]},
                'original32_raw_predictions':proof['raw_predictions'],'original32_request_sha256':proof['request_sha256'],'original32_receipt':proof['receipt'],
                'original32_cache_entries':proof['cache_entries'],'new125_execution_source':{'path':str(Path(__file__).resolve()),'sha256':sha(Path(__file__).read_bytes())},
                'same_compute_contract':contract,'same_compute_contract_sha256':sha(canonical(contract)),
                'original_cache_candidate_source_sha256_preserved':True,'old_rows_not_represented_as_new_V3_predictions':True,
                'old32_inference_not_recomputed':True,'original_GT_and_scorer_unchanged':True,'prior32_score_not_rerun_as_separate_cohort':True})
        return c
    def combine(c,request,result):
        proof=c['prior32_proof'];read=ns['raw'];old_raw=read(proof['raw_predictions']['path'],proof['raw_predictions']['sha256'],64*1024**2);old=json.loads(old_raw)
        old_request_path=Path(proof['raw_predictions']['path']).with_name('request.json');old_request=json.loads(read(old_request_path,proof['request_sha256'],256*1024))
        old_ids=c['prior32_ids'];new_ids=set(c['remaining_ids']);require(set(old['samples'])==old_ids and set(result['samples'])==new_ids
            and set(v['sample_id'] for v in old_request['samples'])==old_ids and set(v['sample_id'] for v in request['samples'])==new_ids
            and not old_ids&new_ids and old_ids|new_ids==set(c['cohort']['sample_ids']),'disjoint_actual32_plus_new125_required')
        require({k:v for k,v in old.items() if k!='samples'}=={k:v for k,v in result.items() if k!='samples'}
            and set(old_request)==set(request) and all(old_request[k]==request[k] for k in request if k!='samples'),'same_frozen_raw_and_request_contract')
        rows={v['sample_id']:v for v in old_request['samples']+request['samples']};merged={**old['samples'],**result['samples']}
        require(all(merged[k]['image_sha256']==rows[k]['image_sha256'] for k in rows),'same_original_photo_SHA_required')
        return {**result,'samples':merged},{**request,'samples':[rows[k] for k in c['cohort']['sample_ids']]}
    ns['prepare']=prepare;ns['_combine_preserved32']=combine;ns['extension_delta_sites']=counts;return ns

def main(argv=None):return build()['main'](argv)
if __name__=='__main__':raise SystemExit(main())
