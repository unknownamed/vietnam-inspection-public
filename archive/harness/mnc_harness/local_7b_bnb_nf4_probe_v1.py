"""Fixed source-only NF4 QUERY1 probe; Root's owned Windows Job calls it.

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


def run_probe(torch, transformers, bnb, Image, plan, *, owner, observe):
    """Only inside an admitted, suspended-before-resume Windows Job.

    owner evidence and the observer are supplied by the separately reviewed
    launcher. observe must raise on STOP/source/identity/resource violations,
    and its independent monitor must remain live during from_pretrained/forward.
    Four forwards only; original-precision output is read from its closed cache.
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
    raw = read_pin(plan['cohort']['image'])
    with Image.open(io.BytesIO(raw)) as im:
        require(im.mode == 'RGB' and im.size == (512, 512), 'native_RGB512')
        rgb = im.tobytes()
    require(hashlib.sha256(rgb).hexdigest() == plan['cohort']['request']['decoded_pixel_sha256'], 'unprefixed_raw_RGB_identity')
    pixels = torch.frombuffer(bytearray(rgb), dtype=torch.uint8).reshape(512, 512, 3).permute(2, 0, 1).unsqueeze(0).cuda().float()
    mean = torch.tensor([.485, .456, .406], device='cuda').reshape(1, 3, 1, 1)
    std = torch.tensor([.229, .224, .225], device='cuda').reshape(1, 3, 1, 1)
    pixels = ((pixels / 255 - mean) / std).to(torch.bfloat16)
    original = torch.frombuffer(bytearray(read_pin(plan['cohort']['baseline_mean_feature'])), dtype=torch.float32).clone()
    cp = torch.load(io.BytesIO(read_pin(plan['head']['checkpoint'])), map_location='cpu', weights_only=True)
    require(cp['step'] == 200 and cp['TRAIN_count'] == 512, 'fixed_head200')
    train_mean, train_std = cp['TRAIN_mean'], cp['TRAIN_population_std_floor1e6']
    require(state_sha(cp['model_state']) == plan['head']['head_state_SHA']
            and hashlib.sha256(struct.pack('<8192f', *train_mean.tolist(), *train_std.tolist())).hexdigest()
                == plan['head']['TRAIN_statistics_SHA'], 'original_head_and_stats')
    head = torch.nn.Linear(4096, 1, dtype=torch.float32, device='cpu')
    head.load_state_dict(cp['model_state'], strict=True)
    head.eval().requires_grad_(False)
    results, vectors = [], []
    with torch.inference_mode():
        baseline_logit = float(head(((original - train_mean) / train_std).reshape(1, 4096)).item())
        require(abs(baseline_logit - plan['cohort']['baseline_logit']) <= 1e-4, 'saved_BF16_baseline_parity')
        for i in range(4):
            observe('before_forward_' + str(i))
            torch.cuda.synchronize()
            started = time.perf_counter()
            output = model(pixel_values=pixels).last_hidden_state
            torch.cuda.synchronize()
            elapsed = time.perf_counter() - started
            require(tuple(output.shape) == (1, 1029, 4096) and bool(torch.isfinite(output).all()), 'finite_final_tokens')
            patch = torch.nn.functional.normalize(output[0, 5:].float(), dim=-1, eps=1e-12)
            vector = torch.nn.functional.normalize(patch.mean(dim=0), dim=0, eps=1e-12).cpu()
            require(bool(torch.isfinite(vector).all()) and abs(float(vector.norm()) - 1) <= 1e-4, 'finite_L2_vector')
            logit = float(head(((vector - train_mean) / train_std).reshape(1, 4096)).item())
            data = struct.pack('<4096f', *vector.tolist())
            results.append({'index': i, 'forward_seconds': elapsed, 'mean_SHA256': hashlib.sha256(data).hexdigest(),
                'logit': logit, 'is_defect': logit > plan['head']['cutoff'],
                'baseline_cosine': float(torch.dot(vector, original)),
                'baseline_L2': float((vector - original).norm()),
                'baseline_maxabs': float((vector - original).abs().max()),
                'baseline_logit_delta': logit - baseline_logit})
            vectors.append(vector)
            del output, patch
            observe('after_forward_' + str(i))
    repeat_maxabs = max(float((x - vectors[0]).abs().max()) for x in vectors)
    logit_range = max(x['logit'] for x in results) - min(x['logit'] for x in results)
    stable = repeat_maxabs <= 1e-5 and logit_range <= 1e-4
    agreement = all(x['is_defect'] == (baseline_logit > plan['head']['cutoff']) for x in results)
    result = {'state': 'complete_fixed_NF4_QUERY1_probe_unqualified_for_deployment',
        'algorithm': 'NF4_Linear_weight_only_BF16_compute_no_double_quant',
        'native_binary': str(bnb.cextension.lib._lib._name), 'NF4_Linear_modules': len(modules),
        'nonquantized_parameter_dtypes': sorted({str(p.dtype) for p in model.parameters() if p.dtype != torch.uint8}),
        'cold_model_load_seconds': cold_seconds, 'forwards': results, 'baseline_logit': baseline_logit,
        'repeat_maxabs': repeat_maxabs, 'repeat_logit_range': logit_range,
        'technical_output_gate': stable and agreement, 'CPU_offload': False, 'disk_offload': False,
        'GPU_peak_allocated_bytes': torch.cuda.max_memory_allocated(),
        'GPU_peak_reserved_bytes': torch.cuda.max_memory_reserved(),
        'new_quantized_model_loads': 1, 'new_7B_forwards': 4, 'new_optimizer_updates': 0,
        'REF_CAL_forwards': 0, 'accuracy_or_deployment_qualified': False, 'product_replaced': False}
    # Root's owner must still save failure/partial cost, delete all GPU references,
    # close the Job and verify PID/GPU absence + source/asset identity afterwards.
    observe('return_to_owner_cleanup')
    return result
