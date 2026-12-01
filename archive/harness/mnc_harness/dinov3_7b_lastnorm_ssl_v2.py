"""Bounded B adaptation core; import is inert and does not admit a GPU job.

Only an owning, source-pinned worker may call this helper. It supplies exactly
32 audited TRAIN samples, original clean mean-L2 targets and a protected context
for each update. This is custom feature consistency on the official backbone,
not the official DINOv3 full pretraining recipe and not classifier-head training.
"""
from __future__ import annotations

import hashlib

PARAMETER_NAMES = (
    "layer.39.norm1.weight", "layer.39.norm1.bias",
    "layer.39.norm2.weight", "layer.39.norm2.bias",
)
PARAMETER_COUNT = 16384
UPDATES = 50
SEED = 20261017
FEATURE_RECIPE = "native512_patch16_last4096_patchL2_mean_L2_v1"


def require(ok, message):
    if ok is not True:
        raise ValueError("DINO7B_B_LASTNORM_" + message)


def _bytes(torch, tensor):
    """Exact BF16 parameter bits without NumPy BF16 conversion."""
    return bytes(tensor.detach().cpu().contiguous().view(-1).view(dtype=torch.uint8).tolist())


def _parameter_sha(torch, parameters):
    return {name: hashlib.sha256(_bytes(torch, p)).hexdigest() for name, p in parameters.items()}


def prefix39(torch, model, pixels):
    """Exact official forward prefix, with no autograd graph retained."""
    with torch.no_grad():
        hidden = model.embeddings(pixels)
        position = model.rope_embeddings(pixels)
        for block in model.layer[:39]:
            hidden = block(hidden, position_embeddings=position)
    return hidden.detach(), position


def mean_l2(torch, model, hidden, position):
    output = model.norm(model.layer[39](hidden, position_embeddings=position))
    require(tuple(output.shape) == (1, 1029, 4096), "native512_output_shape")
    patch = torch.nn.functional.normalize(output[0, 5:, :].float(), dim=-1, eps=1e-12)
    result = torch.nn.functional.normalize(patch.mean(dim=0), dim=0, eps=1e-12)
    require(bool(torch.isfinite(result).all().item()), "finite_student_feature")
    return result


def adapt50(torch, model, samples, *, read_rgb01_and_target, update_context,
            boundary, record_update, record_checkpoint):
    """Run exactly 50 updates when the externally owned worker authorizes it.

    samples contain only {sample_id}; the owning worker validates source IDs,
    pixels, target bytes, model identity, exclusion roles and immutable inputs.
    read_rgb01_and_target returns CUDA FP32 raw RGB [1,3,512,512] in [0,1]
    and the pinned original FP32 clean normalized mean4096 target. No labels,
    CAL/DEV/TEST paths, source reads, admission or subprocesses exist here.
    FP32 AdamW masters are coupled only to four original BF16 backbone tensors;
    official forward dtypes and the zero-step representation stay unchanged.
    """
    require(len(samples) == 32 and len({r["sample_id"] for r in samples}) == 32,
            "exact32_unique_TRAIN")
    require(callable(update_context) and callable(boundary) and callable(record_update) and callable(record_checkpoint),
            "owning_worker_callbacks_required")
    require(len(model.layer) == 40 and model.config.hidden_size == 4096,
            "official7B_architecture")
    require(all(p.dtype == torch.bfloat16 and p.device.type == "cuda"
                for p in model.parameters()), "original_BF16_CUDA_backbone")
    model.eval().requires_grad_(False)
    named = dict(model.named_parameters())
    selected = {name: named[name] for name in PARAMETER_NAMES}
    require(sum(p.numel() for p in selected.values()) == PARAMETER_COUNT,
            "exact16384_backbone_parameters")
    frozen_versions = {n: p._version for n, p in named.items() if n not in selected}
    before = _parameter_sha(torch, selected)
    for p in selected.values():
        p.requires_grad_(True)
    masters = {n: torch.nn.Parameter(p.detach().float().clone()) for n, p in selected.items()}
    initial = {n: p.detach().clone() for n, p in masters.items()}
    optimizer = torch.optim.AdamW(list(masters.values()), lr=1e-4,
                                 betas=(0.9, 0.999), eps=1e-8, weight_decay=0.0)
    torch.manual_seed(SEED)
    torch.cuda.manual_seed_all(SEED)
    require(not optimizer.state, "fresh_optimizer_not_resume")
    mean = torch.tensor([.485, .456, .406], device="cuda").reshape(1, 3, 1, 1)
    std = torch.tensor([.229, .224, .225], device="cuda").reshape(1, 3, 1, 1)
    def checkpoint_snapshot():
        return {"selected_parameter_state": {n: p.detach().cpu().clone() for n, p in selected.items()},
                "master_parameter_state": {n: p.detach().cpu().clone() for n, p in masters.items()},
                "optimizer_state": optimizer.state_dict(), "CPU_RNG_state": torch.get_rng_state(),
                "CUDA_RNG_state": torch.cuda.get_rng_state(),
                "actual_backbone_forwards_attempted": attempts,
                "actual_backbone_forwards_completed": completed_forwards,
                "actual_optimizer_updates": completed_updates,
                "fresh_seed": SEED, "parameter_names": list(PARAMETER_NAMES)}
    ledger = []
    attempts = completed_forwards = completed_updates = 0
    torch.cuda.reset_peak_memory_stats()
    try:
        for index in range(UPDATES):
            sample = samples[index % len(samples)]
            boundary("before_update", index)
            with update_context(index):
                rgb, target = read_rgb01_and_target(sample)
                require(tuple(rgb.shape) == (1, 3, 512, 512) and rgb.dtype == torch.float32
                        and rgb.device.type == "cuda" and bool(torch.isfinite(rgb).all().item())
                        and float(rgb.min().item()) >= 0 and float(rgb.max().item()) <= 1,
                        "audited_native512_raw_RGB")
                require(tuple(target.shape) == (4096,) and target.dtype == torch.float32
                        and target.device.type == "cuda" and not target.requires_grad
                        and bool(torch.isfinite(target).all().item())
                        and abs(float(target.norm().item()) - 1) < 1e-5, "original_clean_meanL2_target")
                # Deterministic lighting-only view; no geometric resampling or labels.
                key = f"{SEED}\0B_BRIGHTNESS\0{index}\0{sample['sample_id']}".encode()
                u = int.from_bytes(hashlib.sha256(key).digest()[:8], "big") / (2**64 - 1)
                brightness = 0.85 + 0.30 * u
                pixels = ((rgb.mul(brightness).clamp(0, 1) - mean) / std).to(torch.bfloat16)
                for p in selected.values():
                    p.grad = None
                optimizer.zero_grad(set_to_none=True)
                attempts += 1
                hidden, position = prefix39(torch, model, pixels)
                student = mean_l2(torch, model, hidden, position)
                completed_forwards += 1
                consistency = 1.0 - (student * target).sum()
                anchor = sum((masters[n] - initial[n]).square().mean() for n in masters) / len(masters)
                loss = consistency + 1e-3 * anchor
                require(bool(torch.isfinite(loss).item()), "finite_TRAIN_only_loss")
                loss.backward()
                # The parameter master and the original BF16 tensor share this
                # step's gradient. All other backbone tensors remain frozen.
                for name, p in selected.items():
                    require(p.grad is not None and bool(torch.isfinite(p.grad).all().item()),
                            "finite_actual_backbone_gradient")
                    direct = p.grad.detach().float()
                    regularizer = (2e-3 / (len(masters) * p.numel())) * (masters[name] - initial[name])
                    masters[name].grad = direct + regularizer.detach()
                grad_norm = torch.nn.utils.clip_grad_norm_(list(masters.values()), max_norm=0.1)
                require(bool(torch.isfinite(grad_norm).item()), "finite_actual_gradient_norm")
                optimizer.step()
                completed_updates += 1
                with torch.no_grad():
                    for name, p in selected.items():
                        p.copy_(masters[name].to(dtype=torch.bfloat16))
                torch.cuda.synchronize()
                require(all(p._version == frozen_versions[n] and p.grad is None
                            and not p.requires_grad for n, p in named.items() if n in frozen_versions),
                        "all_other_backbone_parameters_unchanged")
                row = {"update": completed_updates, "sample_id": sample["sample_id"],
                       "brightness": brightness, "loss": float(loss.detach().item()),
                       "consistency_loss": float(consistency.detach().item()),
                       "gradient_norm_before_clip": float(grad_norm.detach().item()),
                       "selected_BF16_parameter_SHA256": _parameter_sha(torch, selected),
                       "cuda_allocated_bytes": torch.cuda.memory_allocated(),
                       "cuda_reserved_bytes": torch.cuda.memory_reserved(),
                       "cuda_peak_allocated_bytes": torch.cuda.max_memory_allocated(),
                       "cuda_peak_reserved_bytes": torch.cuda.max_memory_reserved()}
                record_update(row)
                ledger.append(row)
                record_checkpoint(checkpoint_snapshot())
                del rgb, target, pixels, hidden, position, student, loss, consistency, anchor
            boundary("after_update", index)
        after = _parameter_sha(torch, selected)
        require(attempts == completed_forwards == completed_updates == UPDATES,
                "exact50_forwards_and_optimizer_updates")
        require(any(before[n] != after[n] for n in selected), "actual_backbone_bit_change_required")
        require(all(int(optimizer.state[p]["step"].item()) == UPDATES for p in masters.values()),
                "exact50_AdamW_state_steps")
        return {"scope": "DINOv3_7B_lastblock_norm4_unlabeled_mean_consistency_B_v1",
                "state": "adapted_final50_not_downstream_qualified", "actual_backbone_forward_attempts": attempts,
                "actual_backbone_forwards_completed": completed_forwards,
                "actual_backbone_optimizer_updates": completed_updates, "head_optimizer_updates": 0,
                "additional_teacher_forwards": 0, "teacher_model_copies": 0,
                "labels_used": False, "parameter_names": list(PARAMETER_NAMES), "parameter_count": PARAMETER_COUNT,
                "before_selected_SHA256": before, "after_selected_SHA256": after,
                "all_other_backbone_parameter_versions_unchanged": True, "ledger": ledger,
                "selected_parameter_state": {n: p.detach().cpu().clone() for n, p in selected.items()},
                "master_parameter_state": {n: p.detach().cpu().clone() for n, p in masters.items()},
                "optimizer_state": optimizer.state_dict(), "CPU_RNG_state": torch.get_rng_state(),
                "CUDA_RNG_state": torch.cuda.get_rng_state()}
    finally:
        try:
            record_checkpoint(checkpoint_snapshot())
        finally:
            for p in selected.values():
                p.grad = None
                p.requires_grad_(False)

