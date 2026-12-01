# Version 4 of frozen6f86: explicit full-FP32 runtime override; legacy settings remain declared.
"""Reviewed, opt-in D-FINE-X fit-probe/train/predict worker.

Import is inert. ML imports happen only inside explicit entry points after pins,
role schemas and owned runtime checks. An external owner enforces GPU admission,
process lifetime and final GPU/process cleanup; this worker never resets a GPU.
"""

from __future__ import annotations

import argparse
from dataclasses import asdict
import hashlib
import json
import math
import os
from pathlib import Path
import random
import re
import signal
import sys
import time
from uuid import uuid4

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from mnc_harness.dfine_training import (
    COCO_WEIGHTS_SHA256, SOURCE_COMMIT, SOURCE_ZIP_SHA256, TRAIN_CONTRACT,
    TRAIN_CONTRACT_SHA256, TrainSettings, canonical, crop_targets, digest,
    epoch_schedule, file_hash, fixed_tiles, global_nms, plain, restore_box,
    transform_box, validate_inference_request, validate_original_training_manifest,
)


MAX_FRAMES=24
MAX_CHAIN=3
_FUNCTION=re.compile(r'[A-Za-z_<>][A-Za-z0-9_.<>]{0,79}\Z')
_TYPES=frozenset({'RuntimeError','OutOfMemoryError','ValueError','TypeError','KeyError','AttributeError',
    'IndexError','AssertionError','NotImplementedError','ImportError','ModuleNotFoundError','MemoryError',
    'FileNotFoundError','PermissionError','OSError','SystemExit','KeyboardInterrupt'})
_CURRENT_PHASE='not_started'
_LOSS_FAILURE_CONTEXT=None
PRECISION_POLICY="full_fp32_model_loss_backward_v1"
FIT_SCOPE="dfine_x_fp32_micro1_one_optimizer_step_peak_only"


def _precision_evidence(settings_amp="fp16"):
    return {"precision_policy":PRECISION_POLICY,"runtime_precision_override":True,
        "settings_amp_declaration":settings_amp,"settings_amp_controls_runtime":False,
        "scaler_enabled":False,"autocast_enabled":False,"tf32_allowed":False,"effective_grad_scaler_scale":1.}


def _precision_matches(value,settings_amp="fp16"):
    if type(value) is not dict:return False
    for key,expected in _precision_evidence(settings_amp).items():
        actual=value.get(key)
        if type(expected) is float:
            if type(actual) not in (int,float) or not math.isfinite(actual) or actual!=expected:return False
        elif type(actual) is not type(expected) or actual!=expected:return False
    return True


def _configure_fp32_runtime(torch):
    # These controls affect this owned process only; no device/global server
    # setting or another process is changed.
    torch.backends.cuda.matmul.allow_tf32=False
    torch.backends.cudnn.allow_tf32=False
    _require_fp32_runtime(torch)


def _require_fp32_runtime(torch):
    if (torch.is_autocast_enabled("cuda") or torch.backends.cuda.matmul.allow_tf32 is not False
            or torch.backends.cudnn.allow_tf32 is not False):
        raise ValueError("dfine_fp32_requires_autocast_disabled")


def _require_fp32_model(torch,model):
    _require_fp32_runtime(torch)
    for _,value in (*model.named_parameters(),*model.named_buffers()):
        if value.is_floating_point() and value.dtype!=torch.float32:
            raise ValueError("dfine_fp32_model_dtype_invalid")


def _set_phase(value):
    global _CURRENT_PHASE
    if not re.fullmatch(r'[a-z0-9_]{1,80}',value):raise ValueError('dfine_phase_invalid')
    _CURRENT_PHASE=value

def category(error):
    # Text is examined in memory only. None of it is returned or written.
    text=str(error).lower()
    if type(error).__name__=='OutOfMemoryError' or 'out of memory' in text:return 'CudaOrHostOutOfMemory'
    if any(token in text for token in ('non-finite','nonfinite','not finite')):return 'NonfiniteValueOrGradient'
    if any(token in text for token in ('modified by an inplace operation','in-place operation','inplace operation')):
        return 'AutogradInplace'
    if any(token in text for token in ('size mismatch','sizes of tensors must match','must match the size',
            'mat1 and mat2 shapes','cannot be multiplied','shape mismatch','invalid for input of size')):
        return 'ShapeMismatch'
    if isinstance(error,AttributeError):return 'MissingAttribute'
    if isinstance(error,KeyError):return 'MissingKey'
    if isinstance(error,(ImportError,ModuleNotFoundError)):return 'ImportCompatibility'
    if isinstance(error,(SystemExit,KeyboardInterrupt)):return 'ControlExit'
    if isinstance(error,ValueError) and re.fullmatch('dfine_[a-z0-9_]{1,100}',str(error)):
        return 'ReviewedWorkerContractViolation'
    return 'OtherRuntimeException'

def source_label(filename):
    path=Path(filename).absolute()
    if path==Path(__file__).absolute():return 'worker/dfine_worker.py'
    for root,prefix in ((Path('/tmp/mnc-harness-1015/assets/dfine-train-seed42-v2/source'),'official/'),(Path('/tmp/mnc-harness-1015/environments/cuda-cp310-v1/site'),'runtime/')):
        if path.is_relative_to(root.absolute()):
            relative=path.relative_to(root.absolute()).as_posix()
            if len(relative)<=220 and re.fullmatch(r'[A-Za-z0-9_./-]+\.py',relative):return prefix+relative
    return None

def structured_details(error):
    text=str(error);details={}
    identifier=r'([A-Za-z_][A-Za-z0-9_]{0,63})'
    if isinstance(error,KeyError) and len(error.args)==1 and type(error.args[0]) is str and re.fullmatch(identifier,error.args[0]):
        details['key_identifier']=error.args[0]
    if isinstance(error,TypeError):
        unexpected=re.search(r"unexpected keyword argument ['\"]"+identifier+r"['\"]",text)
        if unexpected:details['unexpected_keyword_identifier']=unexpected.group(1)
        if re.search(r'missing \d+ required (?:positional|keyword-only) arguments?',text):
            details['missing_argument_identifiers']=re.findall(r"['\"]"+identifier+r"['\"]",text)[-8:]
    if isinstance(error,AttributeError):
        attribute=re.search(r"['\"]"+identifier+r"['\"] object has no attribute ['\"]"+identifier+r"['\"]",text)
        if attribute:details.update(class_identifier=attribute.group(1),attribute_identifier=attribute.group(2))
        else:
            attribute=re.search(r"has no attribute ['\"]"+identifier+r"['\"]",text)
            if attribute:details['attribute_identifier']=attribute.group(1)
    if category(error)=='ShapeMismatch':
        shapes=[]
        for raw in re.findall(r'[\[(]([0-9 ,x]+)[\])]',text[:4096]):
            values=[int(value) for value in re.findall(r'\d+',raw)]
            if 1<=len(values)<=8 and all(value<=10000000 for value in values):shapes.append(values)
            if len(shapes)==8:break
        if shapes:details['numeric_shapes']=shapes
    return details

def runtime_supplement():
    value={'metadata_read_only':True,'new_cuda_context_requested':False,'state':'unavailable'}
    torch=sys.modules.get('torch')
    if torch is None:return value
    try:
        version=str(getattr(torch,'__version__',''));backend=str(getattr(getattr(torch,'version',None),'cuda',''))
        if re.fullmatch(r'[0-9][0-9A-Za-z.+_-]{0,63}',version):value['torch_version']=version
        if re.fullmatch(r'[0-9]+(?:\.[0-9]+){0,2}',backend):value['torch_cuda_version']=backend
        if torch.cuda.is_initialized():
            allocated=torch.cuda.max_memory_allocated();reserved=torch.cuda.max_memory_reserved()
            if type(allocated) is int and type(reserved) is int and 0<=allocated<=reserved:
                value.update(peak_allocated_bytes=allocated,peak_reserved_bytes=reserved)
        value['state']='available_loaded_runtime_only'
    except BaseException:value['state']='supplement_unavailable_diagnostic_preserved'
    return value

def exception_diagnostic(error):
    chain=[];seen=set()
    while error is not None and id(error) not in seen and len(chain)<MAX_CHAIN:
        seen.add(id(error));frames=[];omitted=0;trace=error.__traceback__
        while trace is not None:
            code=trace.tb_frame.f_code;label=source_label(code.co_filename)
            if label is not None:
                frames.append({'source':label,'function':code.co_name if _FUNCTION.fullmatch(code.co_name) else '<redacted>',
                    'line':int(trace.tb_lineno)})
            else:omitted+=1
            trace=trace.tb_next
        omitted+=max(0,len(frames)-MAX_FRAMES)
        chain.append({'exception_type':type(error).__name__ if type(error).__name__ in _TYPES else 'OtherException',
            'category':category(error),'details':structured_details(error),'frames':frames[-MAX_FRAMES:],'omitted_frame_count':omitted})
        error=error.__cause__ if error.__cause__ is not None else None if error.__suppress_context__ else error.__context__
    return {'exception_chain':chain,'chain_limit':MAX_CHAIN,'frames_per_exception_limit':MAX_FRAMES,
        'raw_messages_saved':False,'locals_saved':False,'source_text_saved':False}


def _read_json(path, limit=8 * 1024 * 1024):
    path = plain(path)
    if path.stat().st_size > limit:
        raise ValueError("dfine_json_too_large")
    return json.loads(path.read_text(encoding="utf-8"))


def _atomic_json(path, value):
    path = plain(path)
    temporary = path.with_name(path.name + "." + uuid4().hex + ".tmp")
    with temporary.open("x", encoding="utf-8") as stream:
        stream.write(canonical(value))
        stream.flush()
        os.fsync(stream.fileno())
    temporary.replace(path)


def _verify_assets(path):
    import mnc_harness.dfine_training as training_module
    assets = _read_json(path)
    required = {"schema_version", "source_root", "source_tree_fingerprint", "weights_path", "weights_sha256",
                "runtime_pins"}
    if type(assets) is not dict or set(assets) != required or assets["schema_version"] != 1 or assets["weights_sha256"] != COCO_WEIGHTS_SHA256:
        raise ValueError("dfine_assets_contract_invalid")
    root = plain(assets["source_root"])
    inventory = _read_json(root / "source-files.json")
    if (inventory["source_commit"] != SOURCE_COMMIT or inventory["archive_sha256"] != SOURCE_ZIP_SHA256
            or inventory["tree_fingerprint"] != assets["source_tree_fingerprint"]
            or digest(inventory["file_hashes"]) != assets["source_tree_fingerprint"]):
        raise ValueError("dfine_source_registration_changed")
    actual = {}
    for item in root.rglob("*"):
        plain(item)
        if item.is_file() and item.relative_to(root).as_posix() != "source-files.json":
            actual[item.relative_to(root).as_posix()] = file_hash(item)
    if actual != inventory["file_hashes"] or file_hash(plain(assets["weights_path"])) != COCO_WEIGHTS_SHA256:
        raise ValueError("dfine_source_or_weights_changed")
    expected_names = {"dfine_worker.py", "dfine_training.py"}
    if {Path(pin["path"]).name for pin in assets["runtime_pins"]} != expected_names or len(assets["runtime_pins"]) != 2:
        raise ValueError("dfine_worker_pins_missing")
    for pin in assets["runtime_pins"]:
        if set(pin) != {"path", "sha256"} or file_hash(plain(pin["path"])) != pin["sha256"]:
            raise ValueError("dfine_worker_source_changed")
    if not any(Path(pin["path"]).resolve() == Path(__file__).resolve() for pin in assets["runtime_pins"]):
        raise ValueError("dfine_worker_pin_wrong_module")
    if not any(Path(pin["path"]).resolve() == Path(training_module.__file__).resolve() for pin in assets["runtime_pins"]):
        raise ValueError("dfine_geometry_pin_wrong_module")
    return assets


def _runtime_environment(device):
    if not sys.dont_write_bytecode or device != "cuda":
        raise ValueError("dfine_explicit_guarded_cuda_required")
    selected = os.environ.get("CUDA_VISIBLE_DEVICES", "")
    if not selected.startswith("GPU-") or "," in selected:
        raise ValueError("dfine_single_pinned_gpu_uuid_required")
    if os.name != "posix" or os.getuid() == 0 or len(os.sched_getaffinity(0)) > 4:
        raise ValueError("dfine_owned_linux_cpu_limits_unverified")
    if not re.fullmatch(r"[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}", Path.cwd().name) or os.getpgrp() != os.getpid():
        raise ValueError("dfine_private_uuid_directory_and_group_required")
    if Path("/proc/self/oom_score_adj").read_text().strip() != "1000":
        raise ValueError("dfine_oom_priority_unverified")
    group = next(row.split(":", 2)[2] for row in Path("/proc/self/cgroup").read_text().splitlines() if row.startswith("0::"))
    cgroup = Path("/sys/fs/cgroup") / group.lstrip("/")
    if int((cgroup / "memory.max").read_text()) > 8 * 1024 ** 3 or (cgroup / "memory.swap.max").read_text().strip() != "0":
        raise ValueError("dfine_host_memory_limits_unverified")
    for key in ("HF_HUB_OFFLINE", "TRANSFORMERS_OFFLINE"):
        if os.environ.get(key) != "1":
            raise ValueError("dfine_offline_environment_required")
    return {"gpu_uuid": selected, "uid": os.getuid(), "pid": os.getpid(), "pgid": os.getpgrp(),
            "cwd": str(Path.cwd()), "cgroup": group, "cpu_affinity": sorted(os.sched_getaffinity(0)),
            "host_memory_max_bytes": int((cgroup / "memory.max").read_text()), "host_swap_max_bytes": 0}


def _offline_guard(source_root, readonly_files):
    source = Path(source_root).resolve()
    files = {Path(path).resolve() for path in readonly_files}
    def protected(value):
        if not isinstance(value, (str, bytes, os.PathLike)):
            return False
        path = Path(os.fsdecode(value)).resolve()
        return path == source or path.is_relative_to(source) or path in files
    def audit(event, args):
        if event.startswith("socket.") or event in {"subprocess.Popen", "os.system", "os.fork", "os.posix_spawn", "os.exec", "os.spawn", "os.startfile"}:
            raise PermissionError("dfine_network_or_process_forbidden")
        if event == "open":
            filename, mode, flags = args
            writing = isinstance(mode, str) and any(char in mode for char in "wax+") or isinstance(flags, int) and flags & (os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC)
            if writing and protected(filename):
                raise PermissionError("dfine_readonly_asset_write_forbidden")
        if event in {"os.remove", "os.rmdir", "os.mkdir", "os.chmod", "os.utime", "os.truncate"} and protected(args[0]):
            raise PermissionError("dfine_readonly_asset_write_forbidden")
        if event in {"os.rename", "os.replace"} and any(protected(path) for path in args[:2]):
            raise PermissionError("dfine_readonly_asset_write_forbidden")
    sys.addaudithook(audit)


def _import_runtime(assets):
    import torch
    import torchvision
    torch.set_num_threads(4)
    torch.backends.cudnn.benchmark = False
    torch.backends.cudnn.deterministic = True
    def forbidden(*args, **kwargs):
        raise PermissionError("dfine_automatic_download_forbidden")
    torch.hub.load_state_dict_from_url = forbidden
    torch.hub.download_url_to_file = forbidden
    sys.path.insert(0, assets["source_root"])
    from src.nn.backbone.hgnetv2 import HGNetv2
    from src.zoo.dfine import DFINE, DFINETransformer, HybridEncoder, DFINECriterion, HungarianMatcher
    import src
    if not Path(src.__file__).resolve().is_relative_to(Path(assets["source_root"]).resolve()):
        raise ValueError("dfine_source_module_collision")
    return torch, torchvision, (HGNetv2, DFINE, DFINETransformer, HybridEncoder, DFINECriterion, HungarianMatcher)


def _make_model(torch, classes):
    HGNetv2, DFINE, Transformer, Encoder, _, _ = classes
    backbone = HGNetv2(name="B5", return_idx=[1, 2, 3], freeze_stem_only=True,
                       freeze_at=0, freeze_norm=True, pretrained=False)
    encoder = Encoder(in_channels=[512, 1024, 2048], feat_strides=[8, 16, 32], hidden_dim=384,
        nhead=8, dim_feedforward=2048, dropout=0., enc_act="gelu", use_encoder_idx=[2],
        num_encoder_layers=1, expansion=1., depth_mult=1., act="silu", eval_spatial_size=[1024, 1024])
    decoder = Transformer(num_classes=1, hidden_dim=256, num_queries=300,
        feat_channels=[384, 384, 384], feat_strides=[8, 16, 32], num_levels=3,
        num_points=[3, 6, 3], nhead=8, num_layers=6, dim_feedforward=1024, dropout=0.,
        activation="relu", num_denoising=100, label_noise_ratio=.5, box_noise_scale=1.,
        eval_spatial_size=[1024, 1024], eval_idx=-1, aux_loss=True,
        cross_attn_method="default", query_select_method="default", reg_max=32, reg_scale=8, layer_scale=1)
    return DFINE(backbone, encoder, decoder)


def _load_coco(torch, model, path):
    # Never retry safe loading with unrestricted pickle.
    checkpoint = torch.load(path, map_location="cpu", weights_only=True)
    if isinstance(checkpoint.get("ema"), dict) and isinstance(checkpoint["ema"].get("module"), dict):
        state, container = checkpoint["ema"]["module"], "ema.module"
    elif isinstance(checkpoint.get("model"), dict):
        state, container = checkpoint["model"], "model"
    else:
        raise ValueError("dfine_official_checkpoint_container_invalid")
    target = model.state_dict()
    if set(state) != set(target):
        raise ValueError("dfine_coco_state_keys_changed")
    heads = {"decoder.enc_score_head.weight", "decoder.enc_score_head.bias", "decoder.denoising_class_embed.weight"}
    heads |= {f"decoder.dec_score_head.{index}.{kind}" for index in range(6) for kind in ("weight", "bias")}
    spatial = {"decoder.anchors", "decoder.valid_mask"}
    filtered, skipped = {}, {}
    for key, value in state.items():
        if not torch.is_tensor(value):
            raise ValueError("dfine_state_non_tensor")
        if key in heads:
            expected_rows = 81 if key.endswith("denoising_class_embed.weight") else 80
            if value.shape[0] != expected_rows or target[key].shape[0] != (2 if expected_rows == 81 else 1) or value.shape[1:] != target[key].shape[1:]:
                raise ValueError("dfine_class_transfer_shape_invalid")
            skipped[key] = {"source_shape": list(value.shape), "target_shape": list(target[key].shape), "reason": "new_single_foreground_head"}
        elif key in spatial:
            skipped[key] = {"source_shape": list(value.shape), "target_shape": list(target[key].shape), "reason": "regenerated_native1024_spatial_cache"}
        elif value.shape != target[key].shape:
            raise ValueError("dfine_nonclass_state_shape_changed")
        else:
            filtered[key] = value
    result = model.load_state_dict(filtered, strict=False)
    if set(result.missing_keys) != set(skipped) or result.unexpected_keys:
        raise ValueError("dfine_transfer_missing_keys_unregistered")
    return {"container": container, "loaded_tensor_count": len(filtered), "reinitialized": skipped,
            "source_sha256": COCO_WEIGHTS_SHA256, "historical_r18_weights_used": False}


def _omit_exact_empty_denoising(outputs, targets):
    """Drop only the pinned source's nonexistent DN task for all-normal input.

    The ordinary 300 queries, including their negative VFL and DDF, remain the
    same objects. Tensor metadata is sufficient; this helper imports no ML.
    """
    if not targets or any(target["labels"].numel() for target in targets):
        return outputs, False
    dn_keys = {"dn_outputs", "dn_pre_outputs", "dn_meta"}
    if not any(key in outputs for key in dn_keys):
        return outputs, False
    if not dn_keys <= outputs.keys():
        raise ValueError("dfine_empty_denoising_contract_changed")
    meta = outputs["dn_meta"]
    if (type(meta) is not dict or set(meta) != {"dn_positive_idx", "dn_num_group", "dn_num_split"}
            or meta["dn_positive_idx"] is not None or type(meta["dn_num_group"]) is not int
            or meta["dn_num_group"] != 0 or meta["dn_num_split"] != [0, 300]):
        raise ValueError("dfine_empty_denoising_contract_changed")
    batch_size = len(targets)
    def shapes_match(row, queries):
        return (type(row) is dict and "pred_logits" in row and "pred_boxes" in row
                and tuple(row["pred_logits"].shape) == (batch_size, queries, 1)
                and tuple(row["pred_boxes"].shape) == (batch_size, queries, 4))
    dn_outputs = outputs["dn_outputs"]
    if (not shapes_match(outputs, 300) or type(dn_outputs) is not list or len(dn_outputs) != 6
            or not all(shapes_match(row, 0) for row in dn_outputs)
            or not shapes_match(outputs["dn_pre_outputs"], 0)):
        raise ValueError("dfine_empty_denoising_contract_changed")
    return {key: value for key, value in outputs.items() if key not in dn_keys}, True


def _criterion(torch, classes):
    Base, Matcher = classes[4:]
    class FiniteStockCriterion(Base):
        def __init__(self, *args, **kwargs):
            super().__init__(*args, **kwargs)
            self.empty_zero_terms_masked = set()
            self.empty_denoising_batches_omitted = 0

        def forward(self, outputs, targets, **kwargs):
            self._empty_target = not any(target["labels"].numel() for target in targets)
            outputs, omitted = _omit_exact_empty_denoising(outputs, targets)
            self.empty_denoising_batches_omitted += int(omitted)
            return super().forward(outputs, targets, **kwargs)

        def get_loss(self, *args, **kwargs):
            global _LOSS_FAILURE_CONTEXT
            values = super().get_loss(*args, **kwargs)
            for key, value in values.items():
                if not torch.isfinite(value).all():
                    _LOSS_FAILURE_CONTEXT={"term":key,"stage":"raw","empty_target":self._empty_target,"value_status":"nonfinite"}
                    raise ValueError("dfine_nonfinite_raw_stock_loss")
                # Stock forward's final nan_to_num must receive finite values,
                # including the weighted term, so it cannot hide this failure.
                if key in self.weight_dict and not torch.isfinite(value * self.weight_dict[key]).all():
                    _LOSS_FAILURE_CONTEXT={"term":key,"stage":"weighted","empty_target":self._empty_target,"value_status":"nonfinite"}
                    raise ValueError("dfine_nonfinite_weighted_stock_loss")
            return values
    return FiniteStockCriterion(matcher=Matcher(weight_dict={"cost_class": 2, "cost_bbox": 5, "cost_giou": 2},
        use_focal_loss=True, alpha=.25, gamma=2.), weight_dict={"loss_vfl": 1, "loss_bbox": 5,
        "loss_giou": 2, "loss_fgl": .15, "loss_ddf": 1.5}, losses=["vfl", "boxes", "local"],
        alpha=.75, gamma=2., num_classes=1, reg_max=32)


def _loss_fp32_tree(torch, value):
    """Differentiable dtype promotion at the explicit criterion boundary."""
    if torch.is_tensor(value):
        return value.float() if value.is_floating_point() else value
    if type(value) is dict:return {key:_loss_fp32_tree(torch,item) for key,item in value.items()}
    if type(value) is list:return [_loss_fp32_tree(torch,item) for item in value]
    if type(value) is tuple:return tuple(_loss_fp32_tree(torch,item) for item in value)
    return value


def _forward_loss(torch,model,criterion,tensor,targets):
    # Explicit, source-bound runtime override. Legacy settings.amp is preserved
    # as a declaration and does not select precision for this worker version.
    _require_fp32_runtime(torch)
    if tensor.dtype!=torch.float32:raise ValueError("dfine_fp32_input_dtype_invalid")
    outputs=model(tensor,targets)
    losses=criterion(_loss_fp32_tree(torch,outputs),targets)
    loss=sum(losses.values())
    return losses,loss


def _gradient_summary(entries,statistics,*,phase,scale):
    if len(entries)!=len(statistics) or type(scale) not in (int,float) or not math.isfinite(scale) or scale<=0:
        raise ValueError("dfine_gradient_diagnostic_contract_invalid")
    totals={"nan_elements":0,"positive_inf_elements":0,"negative_inf_elements":0}
    bad=[];norms=[];maximum=0.;elements=0
    for (name,count),row in zip(entries,statistics):
        nan,pos,neg,absolute,norm=row
        if any(not math.isfinite(value) or value<0 or int(value)!=value for value in (nan,pos,neg)):
            raise ValueError("dfine_gradient_diagnostic_count_invalid")
        for key,value in zip(totals,(nan,pos,neg)):totals[key]+=int(value)
        elements+=count
        if nan+pos+neg:
            if len(bad)<16:bad.append({"parameter":name,"nan_elements":int(nan),"positive_inf_elements":int(pos),"negative_inf_elements":int(neg)})
        if math.isfinite(absolute):maximum=max(maximum,absolute)
        if math.isfinite(norm):norms.append(norm)
    finite=not any(totals.values())
    return {"phase":phase,"scale":float(scale),"parameter_count_with_gradient":len(entries),"gradient_elements":elements,
        **totals,"all_elements_finite":finite,"finite_absolute_max":maximum,
        "l2_norm_fp64":math.hypot(*norms) if finite and len(norms)==len(entries) else None,
        "fp64_norm_reductions_finite":len(norms)==len(entries),
        "nonfinite_parameter_examples":bad,"nonfinite_parameter_examples_limit":16,
        "gradient_values_saved":False,"gradients_modified_by_diagnostic":False}


def _gradient_diagnostics(torch,model,*,phase,scale):
    entries=[];statistics=[]
    with torch.no_grad():
        for name,parameter in model.named_parameters():
            gradient=parameter.grad
            if gradient is None or not gradient.numel():continue
            if gradient.is_sparse or not re.fullmatch(r"[A-Za-z0-9_.]{1,200}",name):
                raise ValueError("dfine_gradient_diagnostic_parameter_invalid")
            value=gradient.detach();finite=torch.isfinite(value)
            # where affects diagnostic statistics only, never parameter.grad.
            maximum=torch.where(finite,value.abs(),torch.zeros((),dtype=value.dtype,device=value.device)).amax()
            entries.append((name,value.numel()))
            statistics.append(torch.stack((torch.isnan(value).sum().double(),torch.isposinf(value).sum().double(),
                torch.isneginf(value).sum().double(),maximum.double(),torch.linalg.vector_norm(value.double()))))
        host=torch.stack(statistics).cpu().tolist() if statistics else []
    return _gradient_summary(entries,host,phase=phase,scale=scale)


def _photo(sample):
    from PIL import Image
    if file_hash(plain(sample["image_path"])) != sample["image_sha256"]:
        raise ValueError("dfine_image_bytes_changed")
    with Image.open(sample["image_path"]) as source:
        if source.size != (sample["width"], sample["height"]):
            raise ValueError("dfine_image_dimensions_changed")
        image = source.convert("RGB")
    # Original source contract: ASCII RGB:<width>x<height>: followed by raw RGB.
    header = f"RGB:{image.width}x{image.height}:".encode("ascii")
    if hashlib.sha256(header + image.tobytes()).hexdigest() != sample["decoded_pixel_sha256"]:
        image.close()
        raise ValueError("dfine_decoded_pixels_changed")
    return image


def _batch(torch, sample, spec, *, seed, epoch, index, augment=True):
    from PIL import Image, ImageEnhance
    image = _photo(sample)
    crop = image.crop(spec["crop"])
    image.close()
    if crop.size != (1024, 1024):
        raise ValueError("dfine_train_crop_not_native1024")
    complete, partial = crop_targets(sample, spec["crop"])
    if partial or sample["is_defect"] and not complete:
        raise ValueError("dfine_partial_or_empty_positive_crop")
    nonce = int(digest([seed, epoch, index, sample["sample_id"]])[:16], 16)
    rng = random.Random(nonce)
    hflip, vflip, turns = (rng.random() < .5, rng.random() < .5, rng.randrange(4)) if augment else (False, False, 0)
    if hflip:
        crop = crop.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
    if vflip:
        crop = crop.transpose(Image.Transpose.FLIP_TOP_BOTTOM)
    for _ in range(turns):
        crop = crop.transpose(Image.Transpose.ROTATE_90)
    if augment:
        crop = ImageEnhance.Brightness(crop).enhance(rng.uniform(.9, 1.1))
        crop = ImageEnhance.Contrast(crop).enhance(rng.uniform(.9, 1.1))
    data = bytearray(crop.tobytes())
    crop.close()
    tensor = torch.frombuffer(data, dtype=torch.uint8).reshape(1024, 1024, 3).permute(2, 0, 1).float().div_(255).unsqueeze(0).to("cuda")
    boxes = []
    for target in complete:
        x1, y1, x2, y2 = transform_box(target["xyxy"], hflip=hflip, vflip=vflip, quarter_turns=turns)
        boxes.append([(x1 + x2) / 2048, (y1 + y2) / 2048, (x2 - x1) / 1024, (y2 - y1) / 1024])
    targets = [{"labels": torch.zeros(len(boxes), dtype=torch.int64, device="cuda"),
                "boxes": torch.tensor(boxes, dtype=torch.float32, device="cuda").reshape(-1, 4)}]
    return tensor, targets


def _optimizer(torch, model, settings):
    groups = {}
    for name, parameter in model.named_parameters():
        if not parameter.requires_grad:
            continue
        backbone = name.startswith("backbone.")
        norm = "norm" in name.lower() or "bn" in name.lower()
        groups.setdefault((backbone, norm), []).append(parameter)
    return torch.optim.AdamW([{"params": values,
        "lr": settings.backbone_learning_rate if backbone else settings.learning_rate,
        "weight_decay": 0. if norm else settings.weight_decay} for (backbone, norm), values in groups.items()],
        betas=(.9, .999), lr=settings.learning_rate, weight_decay=settings.weight_decay)


def _train_mode(torch, model):
    model.train()
    for module in model.modules():
        if isinstance(module, torch.nn.modules.batchnorm._BatchNorm):
            module.eval()  # Freeze norm statistics; trainable affine parameters remain trainable.


def _to_cpu(torch, value):
    if torch.is_tensor(value):
        return value.detach().cpu()
    if isinstance(value, dict):
        return {key: _to_cpu(torch, item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return type(value)(_to_cpu(torch, item) for item in value)
    return value


def _save_checkpoint(torch, path, model, optimizer, scaler, *, binding, settings, cursor, updates, exposures,
                     purpose="training"):
    temporary = path.with_name(path.name + "." + uuid4().hex + ".tmp")
    state = {"schema_version": 1, "purpose": purpose, "binding": binding, "settings": asdict(settings),
        "model": _to_cpu(torch, model.state_dict()), "optimizer": _to_cpu(torch, optimizer.state_dict()),
        "scaler": scaler.state_dict(), "cursor": cursor, "updates": updates, "committed_exposures": exposures,
        "python_rng": random.getstate(), "torch_rng": torch.get_rng_state(),
        "cuda_rng": torch.cuda.get_rng_state_all(), "gradients_pending": False,**_precision_evidence(settings.amp)}
    with temporary.open("xb") as stream:
        torch.save(state, stream)
        stream.flush()
        os.fsync(stream.fileno())
    temporary.replace(path)
    _atomic_json(path.with_suffix(".receipt.json"), {"schema_version": 1, "path": path.name,
        "sha256": file_hash(path), "binding": binding, "settings_sha256": settings.fingerprint,
        "purpose": purpose,
        "cursor": cursor, "updates": updates, "committed_exposures": exposures,
        "gradients_pending": False,**_precision_evidence(settings.amp)})
    return state


def _restore_checkpoint(torch, path, model, optimizer, scaler, *, binding, settings, purpose="training"):
    pin = _read_json(path.with_suffix(".receipt.json"))
    if (pin["sha256"] != file_hash(path) or pin["binding"] != binding
            or pin["settings_sha256"] != settings.fingerprint or pin.get("purpose") != purpose
            or not _precision_matches(pin,settings.amp)):
        raise ValueError("dfine_resume_checkpoint_binding_changed")
    state = torch.load(path, map_location="cpu", weights_only=True)
    if (state["binding"] != binding or digest(state["settings"]) != settings.fingerprint
            or state["gradients_pending"] is not False or state.get("purpose") != purpose
            or not _precision_matches(state,settings.amp)
            or state.get("scaler")!={}):
        raise ValueError("dfine_resume_state_invalid")
    model.load_state_dict(state["model"], strict=True)
    optimizer.load_state_dict(state["optimizer"])
    scaler.load_state_dict(state["scaler"])
    random.setstate(state["python_rng"])
    torch.set_rng_state(state["torch_rng"])
    torch.cuda.set_rng_state_all(state["cuda_rng"])
    return state["cursor"], state["updates"], state["committed_exposures"]


def _binding(assets, manifest, settings):
    return {"source_commit": SOURCE_COMMIT, "source_tree_fingerprint": assets["source_tree_fingerprint"],
        "coco_initial_sha256": COCO_WEIGHTS_SHA256, "train_member_fingerprint": manifest["member_fingerprint"],
        "source_manifest_sha256": manifest["source_manifest_sha256"], "contract_sha256": TRAIN_CONTRACT_SHA256,
        "settings_sha256": settings.fingerprint, "runtime_pins_fingerprint": digest(assets["runtime_pins"])}


def train(args, *, probe=False):
    _set_phase("training_input_verification")
    if probe and (args.resume is not None or args.resume_sha256 is not None):
        raise ValueError("dfine_fit_probe_must_start_from_coco_only")
    assets = _verify_assets(args.assets)
    manifest = validate_original_training_manifest(_read_json(args.train_manifest))
    settings = TrainSettings(**_read_json(args.settings))
    binding = _binding(assets, manifest, settings)
    environment = _runtime_environment(args.device)
    output = plain(args.output)
    if not output.resolve().is_relative_to(Path.cwd().resolve()):
        raise ValueError("dfine_output_outside_owned_job")
    if output.exists() and any(output.iterdir()) and (probe or args.resume is None):
        raise ValueError("dfine_output_not_fresh_requires_resume")
    output.mkdir(parents=True, exist_ok=True)
    if output.is_relative_to(plain(assets["source_root"])) or any(Path(sample["image_path"]).is_relative_to(output) for sample in manifest["samples"]):
        raise ValueError("dfine_output_overlaps_readonly_inputs")
    if not probe and args.resume is None and (output / "progress.jsonl").exists():
        raise ValueError("dfine_existing_training_requires_explicit_resume")
    if not probe:
        if file_hash(args.fit_receipt) != args.fit_receipt_sha256:
            raise ValueError("dfine_fit_probe_receipt_pin_changed")
        receipt = _read_json(args.fit_receipt)
        if (receipt.get("binding") != binding or receipt.get("fit_passed") is not True
                or receipt.get("fit_probe_scope") != "dfine_x_fp32_micro1_one_optimizer_step_peak_only"
                or receipt.get("runtime_environment_fingerprint") is None or not _precision_matches(receipt,settings.amp)):
            raise ValueError("dfine_successful_fit_probe_required")
    _offline_guard(assets["source_root"], [assets["weights_path"], args.train_manifest, args.assets,
        args.settings, *[sample["image_path"] for sample in manifest["samples"]]])
    torch, torchvision, classes = _import_runtime(assets)
    _configure_fp32_runtime(torch)
    runtime_fingerprint = digest({"torch": torch.__version__, "torchvision": torchvision.__version__,
        "cuda": torch.version.cuda, "python": sys.version, "gpu_name": torch.cuda.get_device_name(0)})
    if not probe and receipt["runtime_environment_fingerprint"] != runtime_fingerprint:
        raise ValueError("dfine_fit_probe_environment_changed")
    random.seed(settings.seed)
    torch.manual_seed(settings.seed)
    torch.cuda.manual_seed_all(settings.seed)
    model = _make_model(torch, classes)
    transfer = _load_coco(torch, model, assets["weights_path"]) if args.resume is None else {"resumed": True}
    model.to("cuda",dtype=torch.float32)
    _require_fp32_model(torch,model)
    criterion = _criterion(torch, classes).to("cuda")
    optimizer = _optimizer(torch, model, settings)
    scaler = torch.amp.GradScaler("cuda",enabled=False)
    if scaler.is_enabled() or scaler.get_scale()!=1.:raise ValueError("dfine_fp32_scaler_must_be_disabled")
    cursor, updates, exposures = {"epoch": 0, "index": 0}, 0, 0
    if args.resume is not None:
        if not args.resume_sha256 or file_hash(args.resume) != args.resume_sha256:
            raise ValueError("dfine_resume_pin_changed")
        cursor, updates, exposures = _restore_checkpoint(torch, Path(args.resume), model, optimizer, scaler,
                                                        binding=binding, settings=settings)
    stop = {"requested": False}
    def request_stop(signum, frame):
        # No CUDA synchronization, serialization or process kill in a signal handler.
        stop["requested"] = True
    previous = {number: signal.signal(number, request_stop) for number in (signal.SIGTERM, signal.SIGINT)}
    samples = {sample["sample_id"]: sample for sample in manifest["samples"]}
    result = {"schema_version": 1, "binding": binding, "settings": asdict(settings), "contract": TRAIN_CONTRACT,
        "attempt_id": uuid4().hex,
        "environment": environment, "runtime_environment_fingerprint": runtime_fingerprint, "transfer": transfer,
        "seeded_but_cuda_kernel_bitwise_determinism_not_claimed": True, "fit_passed": False,
        "training_completed": False,**_precision_evidence(settings.amp),
        "cleanup_owner": "external_guardian_must_verify_process_and_gpu_zero"}
    numeric={"schema_version":1,"binding":binding,**_precision_evidence(settings.amp),
        "initial_grad_scaler_scale":float(scaler.get_scale()),"automatic_overflow_retries":0,
        "nonfinite_loss_replacement_used":False,"losses_by_label":{},"loss_totals_by_label":{},"gradient_checks":[],
        "successful_optimizer_steps":0,"fit_probe_exposures":0,"raw_tensors_saved":False}
    def record_numeric(phase):
        _set_phase(phase);numeric["phase"]=phase;_atomic_json(output/"numeric-diagnostics.json",numeric)
    checkpoint = output / ("probe-roundtrip.pth" if probe else "latest.pth")
    try:
        torch.cuda.reset_peak_memory_stats()
        _train_mode(torch, model)
        optimizer.zero_grad(set_to_none=True)
        if probe:
            schedule = epoch_schedule(manifest, 0, seed=settings.seed)
            chosen = [next(item for item in schedule if not samples[item["sample_id"]]["is_defect"]),
                      next(item for item in schedule if samples[item["sample_id"]]["is_defect"])]
            losses_by_label = {}
            for index, spec in enumerate(chosen):
                label="positive" if samples[spec["sample_id"]]["is_defect"] else "negative"
                record_numeric("probe_"+label+"_input")
                tensor, targets = _batch(torch, samples[spec["sample_id"]], spec, seed=settings.seed, epoch=0, index=index, augment=False)
                numeric["fit_probe_exposures"]+=1
                record_numeric("probe_"+label+"_forward_loss")
                losses,loss=_forward_loss(torch,model,criterion,tensor,targets)
                losses_by_label[label]={key:float(value.detach()) for key,value in losses.items()}
                loss_finite=bool(torch.isfinite(loss));numeric["losses_by_label"]=losses_by_label
                numeric["loss_totals_by_label"][label]={"finite":loss_finite,"value":float(loss.detach()) if loss_finite else None}
                record_numeric("probe_"+label+"_loss_recorded")
                if not torch.isfinite(loss) or not loss.requires_grad:
                    raise ValueError("dfine_probe_loss_invalid")
                record_numeric("probe_"+label+"_backward")
                scaler.scale(loss / 2).backward()
                gradient=_gradient_diagnostics(torch,model,phase=label+"_after_fp32_backward",scale=scaler.get_scale())
                numeric["gradient_checks"].append(gradient);record_numeric("probe_"+label+"_gradient_checked")
                if not gradient["all_elements_finite"] or gradient["parameter_count_with_gradient"]==0:
                    raise ValueError("dfine_probe_nonfinite_fp32_gradient")
                del tensor, targets, losses, loss
            record_numeric("probe_unscale")
            scaler.unscale_(optimizer)
            gradient=_gradient_diagnostics(torch,model,phase="after_disabled_scaler_unscale_before_clip",scale=1.)
            numeric["gradient_checks"].append(gradient);record_numeric("probe_unscaled_gradient_checked")
            if not gradient["all_elements_finite"] or not gradient["fp64_norm_reductions_finite"]:
                raise ValueError("dfine_probe_nonfinite_fp32_gradient_after_unscale")
            record_numeric("probe_clip_gradient")
            torch.nn.utils.clip_grad_norm_(model.parameters(), settings.clip_grad_norm, error_if_nonfinite=True)
            old_scale = scaler.get_scale()
            record_numeric("probe_optimizer_step")
            scaler.step(optimizer)
            scaler.update()
            if scaler.get_scale() < old_scale:
                raise ValueError("dfine_probe_amp_step_skipped")
            numeric["successful_optimizer_steps"]=1;record_numeric("probe_checkpoint_roundtrip")
            optimizer.zero_grad(set_to_none=True)
            _save_checkpoint(torch, checkpoint, model, optimizer, scaler, binding=binding, settings=settings,
                             cursor={"epoch": 0, "index": 0}, updates=1, exposures=2, purpose="fit_probe_discarded")
            restored = _restore_checkpoint(torch, checkpoint, model, optimizer, scaler, binding=binding, settings=settings,
                                           purpose="fit_probe_discarded")
            if restored != ({"epoch": 0, "index": 0}, 1, 2):
                raise ValueError("dfine_probe_checkpoint_roundtrip_failed")
            record_numeric("probe_completed")
            result.update(fit_passed=True, probe_losses=losses_by_label, optimizer_step=True,
                          checkpoint_roundtrip=True, probe_weights_must_not_initialize_full_training=True,
                          fit_probe_scope="dfine_x_fp32_micro1_one_optimizer_step_peak_only",
                          empty_target_zero_terms_masked=sorted(criterion.empty_zero_terms_masked),
                          precision_policy=numeric["precision_policy"],numeric_diagnostics_sha256=file_hash(output/"numeric-diagnostics.json"))
        else:
            total_updates = math.ceil(998 / settings.accumulation) * settings.epochs
            if args.resume is None:
                _save_checkpoint(torch, checkpoint, model, optimizer, scaler, binding=binding, settings=settings,
                                 cursor=cursor, updates=updates, exposures=exposures)
            with (output / "progress.jsonl").open("a", encoding="utf-8") as progress:
                progress.write(canonical({"event": "attempt_started", "attempt_id": result["attempt_id"],
                    "resumed_from_sha256": args.resume_sha256, "cursor": cursor,
                    "committed_exposures": exposures, "updates": updates}) + "\n")
                progress.flush()
                for epoch in range(cursor["epoch"], settings.epochs):
                    schedule = epoch_schedule(manifest, epoch, seed=settings.seed)
                    begin = cursor["index"] if epoch == cursor["epoch"] else 0
                    if begin % settings.accumulation and begin != len(schedule):
                        raise ValueError("dfine_resume_cursor_not_optimizer_boundary")
                    for group_start in range(begin, len(schedule), settings.accumulation):
                        if stop["requested"]:
                            break
                        group = schedule[group_start:group_start + settings.accumulation]
                        factor = (updates + 1) / settings.warmup_updates if updates < settings.warmup_updates else .5 * (1 + math.cos(math.pi * (updates - settings.warmup_updates) / max(1, total_updates - settings.warmup_updates)))
                        for parameter_group in optimizer.param_groups:
                            # Store base LR once; never infer a backbone group from a changing scheduled LR.
                            if "dfine_base_lr" not in parameter_group:
                                parameter_group["dfine_base_lr"] = parameter_group["lr"]
                            parameter_group["lr"] = parameter_group["dfine_base_lr"] * factor
                        optimizer.zero_grad(set_to_none=True)
                        group_loss = 0.
                        for offset, spec in enumerate(group):
                            if stop["requested"]:
                                break
                            tensor, targets = _batch(torch, samples[spec["sample_id"]], spec,
                                seed=settings.seed, epoch=epoch, index=group_start + offset)
                            _set_phase("training_forward_loss")
                            losses,loss=_forward_loss(torch,model,criterion,tensor,targets)
                            if not torch.isfinite(loss):
                                raise ValueError("dfine_training_loss_nonfinite")
                            _set_phase("training_backward");scaler.scale(loss / len(group)).backward()
                            group_loss += float(loss.detach())
                            progress.write(canonical({"event": "crop_exposed", "epoch": epoch,
                                "attempt_id": result["attempt_id"],
                                "index": group_start + offset, "sample_id": spec["sample_id"],
                                "anchor_index": spec["anchor_index"], "loss": float(loss.detach())}) + "\n")
                            progress.flush()
                            del tensor, targets, losses, loss
                        if stop["requested"]:
                            optimizer.zero_grad(set_to_none=True)
                            break
                        scaler.unscale_(optimizer)
                        _set_phase("training_clip_gradient")
                        try:
                            torch.nn.utils.clip_grad_norm_(model.parameters(), settings.clip_grad_norm, error_if_nonfinite=True)
                        except Exception:
                            numeric["gradient_checks"]=[_gradient_diagnostics(torch,model,phase="training_unscaled_clip_failure",scale=1.)]
                            record_numeric("training_gradient_failure_recorded")
                            raise
                        old_scale = scaler.get_scale()
                        scaler.step(optimizer)
                        scaler.update()
                        if scaler.get_scale() < old_scale:
                            raise ValueError("dfine_training_amp_step_skipped")
                        optimizer.zero_grad(set_to_none=True)
                        updates += 1
                        exposures += len(group)
                        cursor = {"epoch": epoch, "index": group_start + len(group)}
                        if cursor["index"] == len(schedule):
                            cursor = {"epoch": epoch + 1, "index": 0}
                        progress.write(canonical({"event": "optimizer_committed", "updates": updates,
                            "attempt_id": result["attempt_id"],
                            "cursor": cursor, "committed_exposures": exposures, "group_size": len(group),
                            "mean_loss": group_loss / len(group), "peak_allocated_bytes": torch.cuda.max_memory_allocated(),
                            "peak_reserved_bytes": torch.cuda.max_memory_reserved()}) + "\n")
                        progress.flush()
                        epoch_end = cursor["index"] == 0
                        if updates % settings.checkpoint_every_updates == 0 or epoch_end:
                            _save_checkpoint(torch, checkpoint, model, optimizer, scaler, binding=binding, settings=settings,
                                             cursor=cursor, updates=updates, exposures=exposures)
                            if epoch_end and cursor["epoch"] in settings.save_epochs:
                                snapshot = output / f"epoch-{cursor['epoch']:02d}.pth"
                                # Each named checkpoint is independently atomic and pinned.
                                _save_checkpoint(torch, snapshot, model, optimizer, scaler, binding=binding, settings=settings,
                                                 cursor=cursor, updates=updates, exposures=exposures)
                    if stop["requested"]:
                        break
            result.update(training_completed=not stop["requested"] and exposures == 39920,
                interrupted=stop["requested"], committed_exposures=exposures, updates=updates, cursor=cursor,
                resume_from_durable_checkpoint_only=True, partial_accumulation_discarded_on_interrupt=True)
            durable = _read_json(checkpoint.with_suffix(".receipt.json"))
            result.update(durable_cursor=durable["cursor"], durable_updates=durable["updates"],
                          durable_exposures=durable["committed_exposures"],
                          optimizer_updates_since_checkpoint=updates - durable["updates"])
        result["zero_query_denoising_batches_omitted"] = criterion.empty_denoising_batches_omitted
        result["zero_query_denoising_policy"] = "all_targets_empty_group0_split0_300_exact_zero_query_outputs_only"
        result["peak_allocated_bytes"] = torch.cuda.max_memory_allocated()
        result["peak_reserved_bytes"] = torch.cuda.max_memory_reserved()
        result["checkpoint_sha256"] = file_hash(checkpoint)
        _atomic_json(output / ("fit-probe-receipt.json" if probe else "training-result.json"), result)
    finally:
        for number, handler in previous.items():
            signal.signal(number, handler)
        optimizer.zero_grad(set_to_none=True)
        del model, optimizer, criterion, scaler
        torch.cuda.empty_cache()  # Own allocator only; final context teardown is verified by the parent.
        _verify_assets(args.assets)
    return 0 if probe and result["fit_passed"] or not probe and result["training_completed"] else 75


def predict(args):
    destination = plain(args.output)
    if not destination.resolve().is_relative_to(Path.cwd().resolve()) or destination.exists():
        raise ValueError("dfine_prediction_output_must_be_fresh_owned_path")
    if not destination.parent.is_dir():
        raise ValueError("dfine_prediction_output_parent_missing")
    assets = _verify_assets(args.assets)
    request = validate_inference_request(_read_json(args.request))
    if file_hash(args.checkpoint) != args.checkpoint_sha256:
        raise ValueError("dfine_inference_parent_checkpoint_pin_changed")
    _runtime_environment(args.device)
    _offline_guard(assets["source_root"], [args.checkpoint, args.request, args.assets,
                                          *[sample["image_path"] for sample in request["samples"]]])
    torch, _, classes = _import_runtime(assets)
    _configure_fp32_runtime(torch)
    model = _make_model(torch, classes)
    pin = _read_json(Path(args.checkpoint).with_suffix(".receipt.json"))
    if (pin["sha256"] != file_hash(args.checkpoint) or pin["binding"]["contract_sha256"] != TRAIN_CONTRACT_SHA256
            or pin.get("purpose") != "training"
            or not _precision_matches(pin)):
        raise ValueError("dfine_inference_checkpoint_invalid")
    checkpoint = torch.load(args.checkpoint, map_location="cpu", weights_only=True)
    if (checkpoint["binding"] != pin["binding"] or checkpoint["gradients_pending"] is not False
            or checkpoint.get("purpose") != "training"
            or not _precision_matches(checkpoint)
            or checkpoint.get("scaler")!={}):
        raise ValueError("dfine_inference_checkpoint_binding_changed")
    model.load_state_dict(checkpoint["model"], strict=True)
    del checkpoint
    model.to("cuda",dtype=torch.float32).eval()
    _require_fp32_model(torch,model)
    predictions = {}
    from PIL import Image
    try:
        with torch.inference_mode():
            for sample in request["samples"]:
                image = _photo(sample)
                rows = []
                tiles = fixed_tiles(sample["width"], sample["height"])
                for tile_index, tile in enumerate(tiles):
                    crop = image.crop(tile)
                    padded = Image.new("RGB", (1024, 1024))
                    padded.paste(crop, (0, 0))
                    crop.close()
                    tensor = torch.frombuffer(bytearray(padded.tobytes()), dtype=torch.uint8).reshape(1024, 1024, 3).permute(2, 0, 1).float().div_(255).unsqueeze(0).to("cuda")
                    padded.close()
                    _require_fp32_runtime(torch)
                    output = model(tensor)
                    boxes = output["pred_boxes"][0].float().cpu().tolist()
                    scores = output["pred_logits"][0, :, 0].float().sigmoid().cpu().tolist()
                    for query_index, (box, score) in enumerate(zip(boxes, scores)):
                        if not math.isfinite(score) or not 0 <= score <= 1:
                            raise ValueError("dfine_raw_score_invalid")
                        restored = restore_box(box, tile, sample["width"], sample["height"])
                        if restored and score >= .005:
                            rows.append({"bbox": list(restored), "score": score, "source_class": 0,
                                         "tile_index": tile_index, "query_index": query_index})
                    del tensor, output
                image.close()
                predictions[sample["sample_id"]] = {"raw_detections": rows, "detections": global_nms(rows),
                    "tile_count": len(tiles), "image_sha256": sample["image_sha256"]}
        _atomic_json(destination, {"schema_version": 1, "checkpoint_sha256": pin["sha256"],
            "contract_sha256": TRAIN_CONTRACT_SHA256, "score_floor": .005, "global_nms_iou": .5,
            "global_top_k": 100, "coordinate_system": "normalized_original_xyxy", "samples": predictions,
            "scores_are_calibrated_probabilities": False,**_precision_evidence()})
    finally:
        del model
        torch.cuda.empty_cache()
        _verify_assets(args.assets)
    return 0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="mode", required=True)
    for name in ("fit-probe", "train", "predict"):
        mode = sub.add_parser(name)
        mode.add_argument("--assets", required=True, type=Path)
        mode.add_argument("--output", required=True, type=Path)
        mode.add_argument("--device", choices=("cuda",), required=True)
        if name == "predict":
            mode.add_argument("--request", required=True, type=Path)
            mode.add_argument("--checkpoint", required=True, type=Path)
            mode.add_argument("--checkpoint-sha256", required=True)
        else:
            mode.add_argument("--train-manifest", required=True, type=Path)
            mode.add_argument("--settings", required=True, type=Path)
            mode.add_argument("--resume", type=Path)
            mode.add_argument("--resume-sha256")
            if name == "train":
                mode.add_argument("--fit-receipt", required=True, type=Path)
                mode.add_argument("--fit-receipt-sha256", required=True)
    args = parser.parse_args()
    try:
        return predict(args) if args.mode == "predict" else train(args, probe=args.mode == "fit-probe")
    except Exception as error:
        # Finite error categories only; no source, sample bytes or raw tracebacks.
        code = str(error) if type(error) is ValueError and re.fullmatch(r"dfine_[a-z0-9_]+", str(error)) else "dfine_worker_failed"
        failure = {"schema_version": 1, "ok": False, "mode": args.mode, "error_code": code,
            "phase":_CURRENT_PHASE, "loss_failure_context":_LOSS_FAILURE_CONTEXT,**exception_diagnostic(error)}
        candidate = args.output.parent if args.mode == "predict" else args.output
        # Preserve early compatibility failures even before train creates its
        # fixed direct-child output directory. Never create outside this job.
        if (not candidate.exists() and candidate.parent.resolve()==Path.cwd().resolve()
                and candidate.name in {"fit-probe","training"}):
            plain(candidate);candidate.mkdir(mode=0o700)
        if candidate.is_dir() and candidate.resolve().is_relative_to(Path.cwd().resolve()):
            _atomic_json(candidate / ("failure-" + uuid4().hex + ".json"), failure)
            failure["runtime_supplement"]=runtime_supplement()
            _atomic_json(candidate / "failure-details.json", failure)
        print(canonical(failure), flush=True)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
