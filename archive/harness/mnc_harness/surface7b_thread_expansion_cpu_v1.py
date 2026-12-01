"""New TRAIN crop-context factor; original fixed head math and negative draws.

Inert at import. The owned CPU launcher supplies a closed, SHA-pinned positive
pool and the original negative vectors, in their original relative order.
"""
from pathlib import Path
from types import ModuleType
import hashlib

OLD_SHA = '86f6efabf7365e522bcc0e9a68be61b71cd8ff8f855ba544819d9b3817166ed4'
NEGATIVE_SEQUENCE_SHA = '7f260a62700081358d0929a4e7392a88f6b754c72630dc5c9bef1b73ed72c2bf'


def require(value, code):
    if value is not True:
        raise ValueError('surface_thread_expansion_' + code)


def load_trainer(path, *, fixed_mean, fixed_std, reader, original_negative_ids):
    raw = Path(path).read_bytes()
    require(hashlib.sha256(raw).hexdigest() == OLD_SHA, 'original_math_SHA')
    require(len(original_negative_ids) == 30464
            and original_negative_ids == sorted(set(original_negative_ids)),
            'original_negative_global_ids')
    source = raw.decode('utf-8').replace('\r\n', '\n')
    changes = [
        ('POSITIVE_ROWS=2795\n', 'POSITIVE_ROWS=5841\n'),
        ('TRAIN_ROWS=33259\n', 'TRAIN_ROWS=36305\n'),
        ('TRAIN_BYTES=544915456\n', 'TRAIN_BYTES=594821120\n'),
        ('    mean=data.mean(dim=0);std=data.std(dim=0,unbiased=False).clamp_min(1e-6)\n',
         '    mean=_fixed_mean.detach().clone();std=_fixed_std.detach().clone()\n'),
        ("    sampling=torch.Generator(device='cpu');sampling.manual_seed(SEED)\n",
         "    require(negative.tolist()==list(range(30464)), 'original_negative_pool_first')\n"
         "    require(len({(r['source_sample_id'],r['original_GT_index']) for r in row_sources if r['original_GT_index'] is not None})==76, 'all_original_and_related_76_GT')\n"
         "    probe=torch.Generator(device='cpu');probe.manual_seed(SEED)\n"
         "    probe_hash=hashlib.sha256()\n"
         "    for _ in range(200):\n"
         "        torch.randint(2795,(256,),generator=probe)\n"
         "        ordinals=torch.randint(30464,(256,),generator=probe).tolist()\n"
         "        probe_hash.update(struct.pack('<256q',*[_old_negative_ids[j] for j in ordinals]))\n"
         "    require(probe_hash.hexdigest()==_negative_sequence_SHA,'original_negative_pre_optimizer_replay')\n"
         "    sampling=torch.Generator(device='cpu');sampling.manual_seed(SEED)\n"
         "    positive_sampling=torch.Generator(device='cpu');positive_sampling.manual_seed(SEED)\n"
         "    negative_sequence_hash=hashlib.sha256()\n"),
        ('            ip=positive[torch.randint(len(positive),(256,),generator=sampling)]\n',
         '            torch.randint(2795,(256,),generator=sampling)\n'
         '            ip=positive[torch.randint(len(positive),(256,),generator=positive_sampling)]\n'),
        ('            inn=negative[torch.randint(len(negative),(256,),generator=sampling)]\n',
         '            inn=negative[torch.randint(len(negative),(256,),generator=sampling)]\n'
         "            negative_sequence_hash.update(struct.pack('<256q',*[_old_negative_ids[j] for j in inn.tolist()]))\n"),
        ("        steps={name:int(optimizer.state[p]['step'].item()) for name,p in model.named_parameters()}\n",
         "        require(negative_sequence_hash.hexdigest()==_negative_sequence_SHA,'actual_original_negative_sequence')\n"
         "        steps={name:int(optimizer.state[p]['step'].item()) for name,p in model.named_parameters()}\n"),
    ]
    for before, after in changes:
        require(source.count(before) == 1, 'exact_original_replacement_site')
        source = source.replace(before, after, 1)
    source = source.replace("'original_TRAIN_positive_photos':43,'original_bbox_GT':56", "'original_TRAIN_positive_photos':53,'original_bbox_GT':76", 1)
    provenance = "'normal_alias_sha256':normal_alias_sha256"
    require(source.count(provenance) == 3, 'checkpoint_result_provenance_sites')
    source = source.replace(provenance, provenance +
        ", 'positive_sampler':'uniform_expanded_positive_row'" +
        ", 'single_change':'append_related_original_TRAIN_positive_bbox_rows'" +
        ", 'original_negative_global_row_sequence_sha256':negative_sequence_hash.hexdigest()")
    rng = "'sampling_RNG':sampling.get_state()"
    require(source.count(rng) == 2, 'all_checkpoint_rng_sites')
    source = source.replace(rng, rng + ", 'positive_sampling_RNG':positive_sampling.get_state()")
    ns = ModuleType('_surface_thread_expansion_original_head_math')
    ns.__file__ = str(path)
    exec(compile(source, str(path), 'exec'), ns.__dict__)
    ns._fixed_mean, ns._fixed_std = fixed_mean, fixed_std
    ns._old_negative_ids = original_negative_ids
    ns._negative_sequence_SHA = NEGATIVE_SEQUENCE_SHA
    ns._transformed_source_sha256 = hashlib.sha256(source.encode()).hexdigest()
    ns.read_feature = lambda pin, root: reader(pin)
    return ns
