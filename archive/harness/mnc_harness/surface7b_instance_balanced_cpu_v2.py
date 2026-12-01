"""Inert v2 sampler; separate positive RNG preserves baseline negative draws."""
from pathlib import Path
from types import ModuleType
import hashlib

OLD_SHA = '86f6efabf7365e522bcc0e9a68be61b71cd8ff8f855ba544819d9b3817166ed4'

def require(value, code):
    if value is not True:
        raise ValueError('surface_instance_balanced_' + code)

def load_trainer(path, *, fixed_mean, fixed_std, reader):
    raw = Path(path).read_bytes()
    require(hashlib.sha256(raw).hexdigest() == OLD_SHA, 'original_helper_SHA')
    source = raw.decode('utf-8').replace('\r\n', '\n')
    replacements = [
        ('    mean=data.mean(dim=0);std=data.std(dim=0,unbiased=False).clamp_min(1e-6)\n',
         '    mean=_fixed_mean.detach().clone();std=_fixed_std.detach().clone()\n'),
        ("    sampling=torch.Generator(device='cpu');sampling.manual_seed(SEED)\n",
         "    groups={}\n"
         "    for index in positive.tolist():\n"
         "        row=row_sources[index]\n"
         "        require(row['original_role']=='TRAIN' and row['original_GT_index'] is not None,'positive_original_TRAIN_GT')\n"
         "        groups.setdefault((row['source_sample_id'],row['original_GT_index']),[]).append(index)\n"
         "    group_keys=sorted(groups)\n"
         "    require(len(group_keys)==56 and len({k[0] for k in group_keys})==43,'original_56_GT_43_photos')\n"
         "    positive_groups=[torch.tensor(groups[k],dtype=torch.int64) for k in group_keys]\n"
         "    require(min(map(len,positive_groups))==2 and max(map(len,positive_groups))==168,'original_positive_GT_row_range')\n"
         "    sampling=torch.Generator(device='cpu');sampling.manual_seed(SEED)\n"
         "    positive_sampling=torch.Generator(device='cpu');positive_sampling.manual_seed(SEED)\n"
         "    negative_sequence_hash=hashlib.sha256()\n"),
        ('            ip=positive[torch.randint(len(positive),(256,),generator=sampling)]\n',
         '            torch.randint(len(positive),(256,),generator=sampling)  # Preserve exact original RNG advance.\n'
         '            chosen_GT=torch.randint(len(positive_groups),(256,),generator=positive_sampling)\n'
         '            ip=torch.stack([positive_groups[g][torch.randint(len(positive_groups[g]),(),generator=positive_sampling)] for g in chosen_GT.tolist()])\n'),
    ]
    for old, new in replacements:
        require(source.count(old) == 1, 'exact_reviewed_replacement_site')
        source = source.replace(old, new, 1)
    provenance_site = "'normal_alias_sha256':normal_alias_sha256"
    require(source.count(provenance_site) == 3, 'checkpoint_and_result_provenance_sites')
    source = source.replace(provenance_site, provenance_site +
        ", 'positive_sampler':'uniform_original_GT_then_uniform_positive_row'" +
        ", 'positive_GT_group_count':56, 'negative_sequence_same_as_original':True" +
        ", 'negative_global_row_sequence_sha256':negative_sequence_hash.hexdigest()")
    rng_site = "'sampling_RNG':sampling.get_state()"
    require(source.count(rng_site) == 2, 'intermediate_and_final_sampling_RNG_sites')
    source = source.replace(rng_site, rng_site + ", 'positive_sampling_RNG':positive_sampling.get_state()")
    negative_site = '            inn=negative[torch.randint(len(negative),(256,),generator=sampling)]\n'
    require(source.count(negative_site) == 1, 'exact_original_negative_sampling_site')
    source = source.replace(negative_site, negative_site +
        "            negative_sequence_hash.update(struct.pack('<256q',*inn.tolist()))\n", 1)
    ns = ModuleType('_surface_instance_balanced_v2_original_math')
    ns.__file__ = str(path)
    exec(compile(source, str(path), 'exec'), ns.__dict__)
    ns._fixed_mean = fixed_mean
    ns._fixed_std = fixed_std
    ns._transformed_source_sha256 = hashlib.sha256(source.encode('utf-8')).hexdigest()
    ns.read_feature = lambda pin, root: reader(pin)
    return ns
