"""Fixed source-only NF4 existing DEV160/type27 qualification; Root's owned Windows Job calls it.

Importing this module imports no ML backend and performs no model operation.
The owner supplies admitted modules and a continuous resource/STOP observer.
This does not issue execution authorization or replace any product model.
"""
from pathlib import Path
import hashlib
import io
import json
import struct
import time


def require(value, code):
    if value is not True:
        raise ValueError('local7b_NF4_' + code)


def state_sha(state):
    h = hashlib.sha256()
    for name, tensor in sorted(state.items()):
        values = tensor.detach().cpu().flatten().tolist()
        h.update(json.dumps({'name': name, 'shape': list(tensor.shape), 'dtype': 'float32'},
                            sort_keys=True, ensure_ascii=False, separators=(',', ':')).encode())
        h.update(b'\0')
        h.update(struct.pack('<' + str(len(values)) + 'f', *values))
    return h.hexdigest()


def read_pin(ref):
    p = Path(ref['path'])
    before = p.stat()
    require(p.is_file() and not p.is_symlink() and before.st_nlink == 1
            and before.st_size == ref['bytes'] <= 1024**2, 'bounded_input')
    raw = p.read_bytes()
    after = p.stat()
    require((before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns) ==
            (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns)
            and hashlib.sha256(raw).hexdigest() == ref['sha256'], 'input_changed')
    return raw


def run_qualification(torch, transformers, bnb, Image, plan, *, owner, observe, output_dir):
    """Only inside an admitted, suspended-before-resume Windows Job.

    owner evidence and the observer are supplied by the separately reviewed
    launcher. observe must raise on STOP/source/identity/resource violations,
    and its independent monitor must remain live during from_pretrained/forward.
    186 forwards only; one closed NF4QUERY1 logit is reused. Original precision predictions are metadata only.
    """
    require(owner['job_assigned_before_resume'] is True and owner['breakaway_allowed'] is False
            and owner['private_job_memory_MiB'] == 24576 and owner['CPU_logical_processors'] == 4
            and type(owner['process_created_filetime']) is int and bool(owner['owner_sid'])
            and owner['continuous_observer_running'] is True, 'owned_Job_and_observer')
    require(torch.__version__ == '2.9.1+cu128' and transformers.__version__ == '4.56.0'
            and bnb.__version__ == '0.50.2', 'fixed_versions')
    base = Path(plan['runtime']['site']).resolve()
    target = Path(plan['runtime']['target_site']).resolve()
    require(Path(torch.__file__).resolve().is_relative_to(base)
            and Path(transformers.__file__).resolve().is_relative_to(base)
            and Path(bnb.__file__).resolve().is_relative_to(target), 'isolated_runtime_origins')
    require(bnb.cextension.lib.compiled_with_cuda is True
            and Path(bnb.cextension.lib._lib._name).name == 'libbitsandbytes_cuda128.dll', 'native_cuda128_not_CPU_fallback')
    require(torch.cuda.device_count() == 1 and torch.cuda.current_device() == 0
            and torch.cuda.get_device_capability(0) == (8, 9), 'fixed_visible_sm89')
    torch.set_num_threads(4)
    torch.backends.cuda.matmul.allow_tf32 = False
    torch.backends.cudnn.allow_tf32 = False
    torch.backends.cudnn.benchmark = False
    torch.use_deterministic_algorithms(True)
    total = torch.cuda.get_device_properties(0).total_memory
    torch.cuda.set_per_process_memory_fraction(8 * 1024**3 / total, 0)
    torch.cuda.reset_peak_memory_stats()
    observe('before_load')
    quant = transformers.BitsAndBytesConfig(load_in_4bit=True, bnb_4bit_quant_type="nf4",
        bnb_4bit_compute_dtype=torch.bfloat16, bnb_4bit_quant_storage=torch.uint8,
        bnb_4bit_use_double_quant=False, llm_int8_enable_fp32_cpu_offload=False,
        llm_int8_skip_modules=[])
    started = time.perf_counter()
    model, loading = transformers.DINOv3ViTModel.from_pretrained(plan['original_assets'],
        local_files_only=True, trust_remote_code=False, use_safetensors=True,
        quantization_config=quant, device_map={'': 0}, dtype=torch.bfloat16,
        attn_implementation='sdpa', low_cpu_mem_usage=True, output_loading_info=True)
    require(not loading.get('missing_keys') and not loading.get('unexpected_keys')
            and not loading.get('mismatched_keys') and not loading.get('error_msgs'), 'exact_official_checkpoint_coverage')
    torch.cuda.synchronize()
    cold_seconds = time.perf_counter() - started
    model.eval().requires_grad_(False)
    modules = [(n, m) for n, m in model.named_modules() if isinstance(m, torch.nn.Linear)]
    require(len(modules) == 280 and all(isinstance(m, bnb.nn.Linear4bit)
            and m.weight.dtype == torch.uint8 and m.weight.quant_state is not None
            and m.weight.quant_state.quant_type == "nf4" and m.compute_dtype == torch.bfloat16
            and m.weight.quant_state.absmax.device.type == "cuda"
            and m.weight.quant_state.code.device.type == "cuda" for _, m in modules), 'all280_linear_NF4')
    require(all(t.device.type == 'cuda' and t.device.index == 0
                for t in list(model.parameters()) + list(model.buffers())), 'no_CPU_disk_or_meta_offload')
    observe('loaded')
    from .local_7b_nf4_owned_v1 import read as read_metadata
    import os
    output_dir = Path(output_dir).resolve()
    require(output_dir == Path(__file__).resolve().parents[1]/'runtime/local-7b-NF4-dev160-type27-v1', 'owned_output')
    cohort = read_metadata(plan['cohort']);rows = cohort['rows']
    require(len(rows)==187 and [r['new_forward_ordinal'] for r in rows if r['new_forward_ordinal'] is not None]==list(range(186)), 'fixed_membership')
    cp = torch.load(io.BytesIO(read_pin(plan['Casting_head']['checkpoint'])),map_location='cpu',weights_only=True)
    require(cp['step']==200 and cp['TRAIN_count']==512 and state_sha(cp['model_state'])==plan['Casting_head']['head_state_SHA'], 'Casting_head')
    train_mean,train_std = cp['TRAIN_mean'],cp['TRAIN_population_std_floor1e6']
    require(hashlib.sha256(struct.pack('<8192f',*train_mean.tolist(),*train_std.tolist())).hexdigest()==plan['Casting_head']['TRAIN_statistics_SHA']
            and bool((train_std>=1e-6).all()),'Casting_stats')
    casting = torch.nn.Linear(4096,1,device='cpu',dtype=torch.float32)
    casting.load_state_dict(cp['model_state'],strict=True);casting.eval().requires_grad_(False)
    tcp = torch.load(io.BytesIO(read_pin(plan['type_head']['checkpoint'])),map_location='cpu',weights_only=True)
    require(tcp['step']==200 and tcp['TRAIN_only'] is True and tcp['source_type_codes']==plan['type_head']['source_type_codes']
            and tcp['feature_recipe']==plan['type_head']['feature_recipe'],'type_head_contract')
    typed_head = torch.nn.Linear(4096,2,device='cpu',dtype=torch.float32)
    typed_head.load_state_dict(tcp['head'],strict=True);typed_head.eval().requires_grad_(False)
    def type_sha():
        h=hashlib.sha256()
        for n,p in typed_head.named_parameters():
            h.update(n.encode()+b'\0');h.update(struct.pack('<'+str(p.numel())+'f',*p.detach().flatten().tolist()))
        return h.hexdigest()
    require(type_sha()==plan['type_head']['head_state_SHA'],'type_state')
    require(all(p.device.type=='cpu' and p.dtype==torch.float32 and bool(torch.isfinite(p).all())
                for p in list(casting.parameters())+list(typed_head.parameters())),'CPU_FP32_heads')
    mean=torch.tensor([.485,.456,.406],device='cuda').reshape(1,3,1,1)
    std=torch.tensor([.229,.224,.225],device='cuda').reshape(1,3,1,1)
    records=[];times=[];pool_hash=hashlib.sha256();pool_bytes=0;completed=0
    pool_path=output_dir/'new186-meanfeatures.f32'
    with pool_path.open('xb') as pool,(output_dir/'completed-predictions-v1.jsonl').open('x',encoding='utf-8') as ledger:
        with torch.inference_mode():
            for row in rows:
                record={'index':row['index'],'sample_id':row['sample_id'],'group':row['group'],'raw_RGB_SHA256':row['raw_RGB_sha256']}
                if row['reuse_completed_NF4_QUERY1']:
                    prior=read_metadata(row['reused_NF4_result']);closed=read_metadata(row['reused_NF4_completion'])
                    require(prior['technical_output_gate'] is True and closed['cleanup_verified'] is closed['owned_GPU_cleanup_verified'] is closed['source_post_verified'] is True
                            and prior['forwards'][0]==row['reused_NF4_first_forward'],'closed_same_RGB_reuse')
                    z=row['reused_NF4_first_forward']['logit']
                    record.update(logit=z,is_defect=z>plan['Casting_head']['cutoff'],new_forward=False,
                        reused_actual_result=row['reused_NF4_result'],new_pool_row=None)
                else:
                    i=row['new_forward_ordinal'];require(i==completed,'exact_order')
                    observe('before_forward_'+str(i));raw=read_pin(row['image'])
                    with Image.open(io.BytesIO(raw)) as im:
                        require(im.mode=='RGB' and im.size==(512,512),'same_RGB512');rgb=im.tobytes()
                    require(hashlib.sha256(rgb).hexdigest()==row['raw_RGB_sha256'],'unprefixed_RGB')
                    pixels=torch.frombuffer(bytearray(rgb),dtype=torch.uint8).reshape(512,512,3).permute(2,0,1).unsqueeze(0).cuda().float()
                    pixels=((pixels/255-mean)/std).to(torch.bfloat16)
                    torch.cuda.synchronize();start=time.perf_counter()
                    output=model(pixel_values=pixels).last_hidden_state
                    torch.cuda.synchronize();elapsed=time.perf_counter()-start
                    require(tuple(output.shape)==(1,1029,4096) and bool(torch.isfinite(output).all()),'finite_tokens')
                    patch=torch.nn.functional.normalize(output[0,5:].float(),dim=-1,eps=1e-12)
                    vector=torch.nn.functional.normalize(patch.mean(dim=0),dim=0,eps=1e-12).cpu()
                    require(bool(torch.isfinite(vector).all()) and abs(float(vector.norm())-1)<=1e-4,'mean_L2')
                    data=struct.pack('<4096f',*vector.tolist());pool.write(data);pool.flush();pool_hash.update(data);pool_bytes+=len(data);times.append(elapsed)
                    record.update(mean_SHA256=hashlib.sha256(data).hexdigest(),new_forward=True,new_pool_row=i,forward_seconds=elapsed)
                    if row['group'].startswith('Casting_'):
                        z=float(casting(((vector-train_mean)/train_std).reshape(1,4096)).item())
                        record.update(logit=z,is_defect=z>plan['Casting_head']['cutoff'])
                    else:
                        z=typed_head(vector.reshape(1,4096))[0];require(bool(torch.isfinite(z).all()),'type_logits')
                        record.update(GT_source_type_id=row['GT_source_type_id'],raw_logits_not_probabilities=z.tolist(),
                            predicted_source_type_id=int(z.argmax().item()),baseline_logits=row['baseline']['raw_logits_not_probabilities'],
                            baseline_type_id=row['baseline']['predicted_source_type_id'],
                            logit_deltas=[v-b for v,b in zip(z.tolist(),row['baseline']['raw_logits_not_probabilities'])],
                            original_source_sample_id=row['original_GT_record']['original_source_sample_id'],
                            original_GT_box_index=row['original_GT_record']['original_GT_box_index'],end_to_end_type_score=None)
                    completed+=1
                    del pixels,output,patch,vector,rgb,raw,data
                    observe('after_forward_'+str(i))
                if row['group'].startswith('Casting_'):
                    record.update(GT_image_defective=row['GT_image_defective'],baseline_logit=row['baseline']['logit'],
                        baseline_is_defect=row['baseline']['is_defect'],logit_delta=record['logit']-row['baseline']['logit'])
                records.append(record);ledger.write(json.dumps(record,ensure_ascii=False,allow_nan=False)+'\n');ledger.flush()
        pool.flush();os.fsync(pool.fileno());ledger.flush();os.fsync(ledger.fileno())
    require(completed==186 and pool_bytes==3047424 and len(records)==187,'finite_counts')
    require(state_sha(casting.state_dict())==plan['Casting_head']['head_state_SHA'] and type_sha()==plan['type_head']['head_state_SHA'],'unchanged_heads')
    def image_metrics(subset):
        TP=sum(x['GT_image_defective'] and x['is_defect'] for x in subset);FN=sum(x['GT_image_defective'] and not x['is_defect'] for x in subset)
        FP=sum(not x['GT_image_defective'] and x['is_defect'] for x in subset);TN=len(subset)-TP-FN-FP
        pos=[x['logit'] for x in subset if x['GT_image_defective']];neg=[x['logit'] for x in subset if not x['GT_image_defective']]
        auc=sum(float(p>n)+.5*float(p==n) for p in pos for n in neg)/(len(pos)*len(neg))
        return {'TP':TP,'FN':FN,'FP':FP,'TN':TN,'recall':TP/(TP+FN),'FPR':FP/(FP+TN),'AUROC':auc,
            'precision':TP/(TP+FP) if TP+FP else 0.,'decision_flips':sum(x['is_defect']!=x['baseline_is_defect'] for x in subset),
            'maximum_absolute_logit_delta':max(abs(x['logit_delta']) for x in subset)}
    cast_rows=[x for x in records if x['group'].startswith('Casting_')]
    cast_metrics={'DEV32':image_metrics([x for x in cast_rows if x['group']=='Casting_DEV32']),
        'DEV128':image_metrics([x for x in cast_rows if x['group']=='Casting_DEV128']),'combined160':image_metrics(cast_rows)}
    typed=[x for x in records if x['group']=='Thread_context25_DEV27']
    confusion=[[sum(x['GT_source_type_id']==a and x['predicted_source_type_id']==b for x in typed) for b in range(2)] for a in range(2)]
    scores=[]
    for i in range(2):
        n=confusion[i][i];pcount=sum(x[i] for x in confusion);tcount=sum(confusion[i]);p=n/pcount if pcount else 0.;recall=n/tcount
        scores.append({'source_type_id':i,'precision':p,'recall':recall,'F1':2*p*recall/(p+recall) if p+recall else 0.})
    correct=sum(confusion[i][i] for i in range(2));macro=sum(x['F1'] for x in scores)/2
    type_metrics={'confusion_GT_rows_pred_columns':confusion,'per_type':scores,'correct':correct,'denominator':27,'macro_F1':macro,
        'decision_flips':sum(x['predicted_source_type_id']!=x['baseline_type_id'] for x in typed),
        'end_to_end_macro_F1':None,'GT_ROI_conditional_only':True,'normal_type_ROIs_invented':0}
    cast_gate=all(x['FN']==x['FP']==0 for x in cast_metrics.values());type_gate=correct>=26 and macro>=0.961038961038961
    result={'state':'complete_fixed_NF4_DEV160_type27_comparison_unqualified_for_deployment',
        'algorithm':'NF4_Linear_weight_only_BF16_compute_no_double_quant','INT4_Linear_modules':len(modules),
        'cold_model_load_seconds':cold_seconds,'new_7B_forwards':186,'Casting_new_forwards':159,'conditional_type_new_forwards':27,
        'reused_QUERY1_predictions':1,'new_optimizer_updates':0,'TRAIN_REF_CAL_forwards':0,'original_precision_forwards':0,
        'CPU_offload':False,'disk_offload':False,'Casting_cutoff':plan['Casting_head']['cutoff'],
        'Casting_metrics':cast_metrics,'conditional_type_metrics':type_metrics,'Casting_no_degradation_gate':cast_gate,
        'conditional_type_no_degradation_gate':type_gate,'paired_no_degradation_gate':cast_gate and type_gate,
        'Casting_original_95_2_image_goals_observed':cast_metrics['combined160']['recall']>=.95 and cast_metrics['combined160']['FPR']<=.02,
        'type_original_09_conditional_goal_observed':macro>=.90,'Casting_bbox_or_type_GT':None,'type_end_to_end':None,
        'predictions':records,'new_mean_pool':{'path':str(pool_path),'sha256':pool_hash.hexdigest(),'bytes':pool_bytes,'shape':[186,4096],
            'dtype':'float32','byte_order':'little','reused_query_vector_in_pool':False},'forward_seconds':times,
        'GPU_peak_allocated_bytes':torch.cuda.max_memory_allocated(),'GPU_peak_reserved_bytes':torch.cuda.max_memory_reserved(),
        'factory_or_FINAL_qualified':False,'product_replaced':False}
    observe('return_to_owner_cleanup')
    return result
