"""Fixed normal-only NF4 CAL128 MAX adaptation; Root's owned Windows Job calls it.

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


def run_calibration(torch, transformers, bnb, Image, plan, *, owner, observe, output_dir):
    """Only inside an admitted, suspended-before-resume Windows Job.

    owner evidence and the observer are supplied by the separately reviewed
    launcher. observe must raise on STOP/source/identity/resource violations,
    and its independent monitor must remain live during from_pretrained/forward.
    128 normal CAL forwards only. DEV160 logits are reused after fixing MAX128 cut.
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
    from .local_7b_nf4_owned_v1 import read as read_metadata,save
    import os
    output_dir=Path(output_dir).resolve()
    require(output_dir==Path(__file__).resolve().parents[1]/'runtime/local-7b-NF4-CAL128-adaptation-v1','owned_output')
    manifest=read_metadata(plan['cohort']);rows=manifest['rows']
    require(len(rows)==128 and all(r['role']=='CAL' and r['GT_image_defective'] is False for r in rows)
            and [r['index'] for r in rows]==list(range(128)),'exact128normalCAL')
    cp=torch.load(io.BytesIO(read_pin(plan['Casting_head']['checkpoint'])),map_location='cpu',weights_only=True)
    require(cp['step']==200 and cp['TRAIN_count']==512 and state_sha(cp['model_state'])==plan['Casting_head']['head_state_SHA'],'same_frozen_head')
    train_mean,train_std=cp['TRAIN_mean'],cp['TRAIN_population_std_floor1e6']
    require(hashlib.sha256(struct.pack('<8192f',*train_mean.tolist(),*train_std.tolist())).hexdigest()==plan['Casting_head']['TRAIN_statistics_SHA'],'same_original_TRAIN_stats')
    head=torch.nn.Linear(4096,1,device='cpu',dtype=torch.float32)
    head.load_state_dict(cp['model_state'],strict=True);head.eval().requires_grad_(False)
    mean=torch.tensor([.485,.456,.406],device='cuda').reshape(1,3,1,1)
    std=torch.tensor([.229,.224,.225],device='cuda').reshape(1,3,1,1)
    cal=[];times=[];pool_hash=hashlib.sha256();pool_bytes=0;pool_path=output_dir/'CAL128-meanfeatures.f32'
    with pool_path.open('xb') as pool,(output_dir/'completed-CAL-logits-v1.jsonl').open('x',encoding='utf-8') as ledger:
        with torch.inference_mode():
            for row in rows:
                i=row['index'];observe('before_forward_'+str(i));raw=read_pin(row['image'])
                with Image.open(io.BytesIO(raw)) as im:
                    require(im.mode=='RGB' and im.size==(512,512),'native512');rgb=im.tobytes()
                require(hashlib.sha256(rgb).hexdigest()==row['raw_RGB_sha256'],'original_RAW_RGB')
                value=torch.frombuffer(bytearray(rgb),dtype=torch.uint8).reshape(512,512,3).permute(2,0,1).unsqueeze(0).cuda().float()
                value=((value/255-mean)/std).to(torch.bfloat16)
                torch.cuda.synchronize();start=time.perf_counter()
                output=model(pixel_values=value).last_hidden_state
                torch.cuda.synchronize();elapsed=time.perf_counter()-start
                require(tuple(output.shape)==(1,1029,4096) and bool(torch.isfinite(output).all()),'finite_tokens')
                patch=torch.nn.functional.normalize(output[0,5:].float(),dim=-1,eps=1e-12)
                vector=torch.nn.functional.normalize(patch.mean(dim=0),dim=0,eps=1e-12).cpu()
                require(bool(torch.isfinite(vector).all()) and abs(float(vector.norm())-1)<=1e-4,'finite_mean_L2')
                z=float(head(((vector-train_mean)/train_std).reshape(1,4096)).item())
                data=struct.pack('<4096f',*vector.tolist());pool.write(data);pool.flush();pool_hash.update(data);pool_bytes+=len(data);times.append(elapsed)
                record={'index':i,'sample_id':row['sample_id'],'role':'CAL','GT_image_defective':False,
                    'raw_RGB_SHA256':row['raw_RGB_sha256'],'logit':z,'mean_SHA256':hashlib.sha256(data).hexdigest(),'forward_seconds':elapsed}
                cal.append(record);ledger.write(json.dumps(record,allow_nan=False)+'\n');ledger.flush()
                del value,output,patch,vector,rgb,raw,data
                observe('after_forward_'+str(i))
        pool.flush();os.fsync(pool.fileno());ledger.flush();os.fsync(ledger.fileno())
    require(len(cal)==128 and pool_bytes==2097152 and state_sha(head.state_dict())==plan['Casting_head']['head_state_SHA'],'completed_fixed128')
    # Sole threshold rule, fixed BEFORE reading any saved DEV logits below.
    cut=max(r['logit'] for r in cal)
    policy={'policy_id':'casting-A512-NF4-originalCAL128-MAX-v1','normal_CAL_manifest':plan['cohort'],
        'calibration_sample_count':128,'cutoff':cut,'rule':'MAX128normal_NF4_logits_strictgreater_tiesnormal',
        'max_CAL_sample_ids':[x['sample_id'] for x in cal if x['logit']==cut],
        'original_precision_cutoff_preserved':plan['Casting_head']['cutoff'],
        'head_state_SHA':plan['Casting_head']['head_state_SHA'],'original_TRAIN_statistics_SHA':plan['Casting_head']['TRAIN_statistics_SHA'],
        'known_CAL_TEST_alias_exposure_preserved':manifest['known_CAL64_TEST_alias_exposure_preserved'],
        'DEV_used_for_cut_selection':False,'threshold_sweep':False,'head_training_updates':0,'product_replaced':False}
    save(output_dir/'normal-only-adapted-policy-v1.json',policy)
    observe('cut_frozen_before_saved_DEV_scalar_rescore')
    # Scalar-only post-calibration score. No DEV image, feature, model call or cut search.
    prior=read_metadata(plan['reused_DEV160']['result']);closed=read_metadata(plan['reused_DEV160']['completion'])
    require(closed['cleanup_verified'] is closed['owned_GPU_cleanup_verified'] is closed['source_post_verified'] is True,'closed_reused_DEV')
    dev=[r for r in prior['predictions'] if r['group'].startswith('Casting_')]
    require(len(dev)==160 and len({r['sample_id'] for r in dev})==160 and sum(r['GT_image_defective'] for r in dev)==80,'same_DEV160')
    rescored=[dict(r,is_defect_at_new_CAL_cut=r['logit']>cut,original_fixed_cut_is_defect=r['is_defect']) for r in dev]
    def metrics(rs):
        TP=sum(r['GT_image_defective'] and r['is_defect_at_new_CAL_cut'] for r in rs)
        FN=sum(r['GT_image_defective'] and not r['is_defect_at_new_CAL_cut'] for r in rs)
        FP=sum(not r['GT_image_defective'] and r['is_defect_at_new_CAL_cut'] for r in rs);TN=len(rs)-TP-FN-FP
        pos=[r['logit'] for r in rs if r['GT_image_defective']];neg=[r['logit'] for r in rs if not r['GT_image_defective']]
        return {'TP':TP,'FN':FN,'FP':FP,'TN':TN,'recall':TP/(TP+FN),'FPR':FP/(FP+TN),
            'precision':TP/(TP+FP) if TP+FP else 0.,
            'AUROC':sum(float(p>n)+.5*float(p==n) for p in pos for n in neg)/(len(pos)*len(neg)),
            'flips_from_original_fixed_cut':sum(r['is_defect_at_new_CAL_cut']!=r['original_fixed_cut_is_defect'] for r in rs)}
    scored={'DEV32':metrics([r for r in rescored if r['group']=='Casting_DEV32']),
        'DEV128':metrics([r for r in rescored if r['group']=='Casting_DEV128']),'combined160':metrics(rescored)}
    gate=all(r['FN']==r['FP']==0 for r in scored.values())
    result={'state':'complete_NF4_normal_CAL128_adaptation_reused_DEV160_scored_not_deployment',
        'normal_only_policy':policy,'CAL_logits':cal,'cutoff':cut,'new_backbone_forwards':128,'new_CAL_forwards':128,
        'new_DEV_forwards':0,'new_TRAIN_REF_forwards':0,'reused_DEV_scalar_predictions':160,'original_precision_forwards':0,
        'new_optimizer_updates':0,'type_head_calls':0,'type_metrics_unchanged_from_closed_result':prior['conditional_type_metrics'],
        'original_fixed_cut_comparison':plan['reused_DEV160']['result'],'original_fixed_cut_metrics':prior['Casting_metrics'],
        'original_fixed_cut_no_degradation_gate':prior['Casting_no_degradation_gate'],'post_CAL_metrics':scored,
        'post_CAL_TP80_FP0_no_regression_gate':gate,'no_further_sweep_or_extension':True,'DEV_predictions_rescored':rescored,
        'CAL_in_sample_FP_at_MAX':sum(r['logit']>cut for r in cal),'CAL_is_validation_FPR_estimate':False,
        'CPU_offload':False,'disk_offload':False,'INT4_Linear_modules':len(modules),'cold_model_load_seconds':cold_seconds,
        'forward_seconds':times,'new_CAL_mean_pool':{'path':str(pool_path),'sha256':pool_hash.hexdigest(),'bytes':pool_bytes,'shape':[128,4096],'dtype':'float32'},
        'GPU_peak_allocated_bytes':torch.cuda.max_memory_allocated(),'GPU_peak_reserved_bytes':torch.cuda.max_memory_reserved(),
        'known_CAL_TEST_alias_count_preserved':3,'independent_FINAL':False,'factory_qualified':False,'product_replaced':False,
        'Casting_location_or_type_GT':None,'end_to_end_type':None}
    observe('return_to_owner_cleanup')
    return result
