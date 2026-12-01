"""Only the one native47→CPU200 experiment; metadata qualification and binding, no ML."""
from pathlib import Path
from types import ModuleType
import hashlib,json,os
ROOT=Path(__file__).resolve().parents[3];QA=Path(__file__).resolve().parent
TRAIN=ROOT/'qa-output/thread7b-native-TRAIN-context-CPU200-v1';OUT=ROOT/'runtime/thread7b-native-TRAIN-context-CPU200-v1'
STATIC_SHA='310fd717d69a86cc44fe3ce9a6475dd9ad968189f654d554149ea13c8d5f84dc'
SCIENCE_SHA='405069de15b818f41e0a726b8c3392086a2fdb35919b2ed214b8467a31fe5c49'
FEATURE_JOB='00000000-0000-4000-8000-3a8cf3086061'
def need(v,c):
 if v is not True:raise ValueError('native_context_closed_head_'+c)
def pin(p):
 p=Path(p).resolve();s=p.lstat();need(p.is_file()and not p.is_symlink()and p.suffix in('.json','.py')and 0<s.st_size<16*1024**2,'bounded_metadata_source');b=p.read_bytes();a=p.lstat();need((s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns)==(a.st_ino,a.st_size,a.st_mtime_ns,a.st_ctime_ns),'stable_metadata');return {'path':str(p),'sha256':hashlib.sha256(b).hexdigest(),'bytes':len(b)}
def checked(r):
 need(set(r)=={'path','sha256','bytes'}and pin(r['path'])==r,'exact3pin_metadata');return json.loads(Path(r['path']).read_bytes())
def save(p,d):
 raw=(json.dumps(d,indent=2,sort_keys=True,allow_nan=False)+'\n').encode()
 if p.exists():need(p.read_bytes()==raw,'preserve_existing_exact_data')
 else:
  with p.open('xb')as f:f.write(raw);f.flush();os.fsync(f.fileno())
 return pin(p)
def qualify():
 helperpath=QA/'binding_v1.py';m=ModuleType('_native_context_binding_local');m.__file__=str(helperpath);exec(compile(helperpath.read_bytes(),str(helperpath),'exec'),m.__dict__)
 refs={n:pin(TRAIN/n)for n in('head-binding-v1.json','owned-training-completion-v1.json','feature-to-training-completion-v1.json','Root-chain-source-freeze-v1.json','science-plan-v1.json')}
 need(refs['Root-chain-source-freeze-v1.json']['sha256']==STATIC_SHA and refs['science-plan-v1.json']['sha256']==SCIENCE_SHA,'fixed_Root_science_authorization')
 b=checked(refs['head-binding-v1.json']);chain=checked(refs['feature-to-training-completion-v1.json']);c=checked(refs['owned-training-completion-v1.json'])
 need(chain['state']=='complete_closed_feature47_to_owned_native_Thread_fresh200_unscored'and chain['Root_static_authorization']==refs['Root-chain-source-freeze-v1.json']and chain['feature_job_id']==FEATURE_JOB and chain['CPU_training_launch_attempts']==1 and chain['head_optimizer_updates']==200 and chain['source_post_verified']is chain['owned_CPU_cleanup_verified']is chain['feature_cleanup_sourcepost_SSH_verified']is True and chain['head_binding']==refs['head-binding-v1.json']and chain['owned_training_completion']==refs['owned-training-completion-v1.json'],'genuine_single_training_natural_close')
 need(b['purpose']=='closed_native_Thread_context_head200_unscored_for_later_reviewed_evaluation'and b['actual_feature_binding']['feature_prepared']['path'].replace('\\','/').endswith('/runtime/thread7b-native-TRAIN-positive-feature47-v1/prepared.json')and Path(b['checkpoint']['path']).resolve()==OUT/'patch-head200.pt'and b['new_CAL_cut']is None and b['CAL_DEV_evaluation_complete']is False,'only_fixed_new_head_scope')
 r=checked(b['closed_training_result']);tf=checked(b['training_freeze']);inputs=checked(b['inputs']);planref=pin(TRAIN/'training-plan-v1.json');plan=checked(planref)
 need(Path(b['closed_training_result']['path']).resolve()==OUT/'local-training-result-v1.json'and b['closed_training_completion']==refs['owned-training-completion-v1.json']and Path(b['training_freeze']['path']).resolve()==TRAIN/'Root-source-freeze-v1.json'and Path(b['inputs']['path']).resolve()==TRAIN/'inputs-v1.json'and chain['closed_training_result']==b['closed_training_result']and chain['actual_training_freeze']==b['training_freeze'],'exact_closed_receipt_paths')
 frozen={str(Path(x['path']).resolve()):x for x in tf['source_pins']}
 for q in(b['inputs'],b['row_weights'],planref,refs['Root-chain-source-freeze-v1.json'],refs['science-plan-v1.json']):need(frozen.get(str(Path(q['path']).resolve()))==q,'actual_training_sourceclosure')
 need(tf['actual_inputs']==b['inputs']and tf['actual_feature_binding']==b['actual_feature_binding']and tf['Root_static_authorization']==refs['Root-chain-source-freeze-v1.json'],'exact_training_dynamic_data')
 # Historical feature eligibility is reused from the actual reviewed training receipt; raw features are not reread.
 prepared=checked(b['actual_feature_binding']['feature_prepared']);need(prepared['job_id']==FEATURE_JOB,'exact_feature47_job')
 normalized=dict(b,purpose='closed_native_context_final200_for_original_CAL576_only_v1',checkpoint={k:b['checkpoint'][k]for k in('path','sha256','bytes')},architecture=m.ARCH,parameter_count=135233,original_CPU_head_binding=refs['head-binding-v1.json'],local_training_result=b['closed_training_result'],local_CPU_completion=b['closed_training_completion'],local_CPU_source_freeze=b['training_freeze'],training_plan=planref,original_inputs=b['inputs'],architecture_source=frozen[str((ROOT/'mnc_harness/surface7b_residual32_cpu_v1.py').resolve())],row_weights_manifest=b['row_weights'],row_weights_FP32_SHA=r['row_weights_SHA'],TRAIN_positive_rows=7801,TRAIN_positive_photos=53,TRAIN_original_GT_boxes=76,positive_sampler='deterministic_fullpool_GT_equalweights_no_sampling',native_feature47_job_id=FEATURE_JOB,source_qualification='sameRootstatic310fd_science405069_actualnative47_and_closedownedCPU200_no_payload_reread')
 m.qualify_local(normalized,r,c,plan,inputs,tf)
 need(normalized['head_state_SHA']==r['head_state_SHA']and normalized['checkpoint']['sha256']==r['head_checkpoint']['sha256'],'actualCP_state_data_not_literal')
 bindingref=save(QA/'head-binding-v1.json',normalized)
 metadata=[*refs.values(),b['closed_training_result'],b['training_freeze'],b['inputs'],b['row_weights'],planref,*b['actual_feature_binding'].values()]
 return normalized,bindingref,metadata
if __name__=='__main__':
 b,r,p=qualify();print(json.dumps({'state':'qualified_closed_native_context200_metadata_no_model','head_binding':r,'checkpoint':b['checkpoint'],'head_state_SHA':b['head_state_SHA'],'small_metadata_refs':p,'CP_deserializations_feature_image_SSH_calls':0}))
