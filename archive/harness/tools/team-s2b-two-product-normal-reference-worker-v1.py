"""Fixed S2b SoliDAIR and Casting independent REF32/CAL64/DEV32 package comparison; imported only by an owned GPU Job.
No hub downloads, joblib, prior unknown normal bank, optimizer or labels enter this worker.
"""
from __future__ import annotations

import argparse
from collections import Counter
import hashlib
import importlib.util
import io
import json
import math
import os
from pathlib import Path
import random
import sys
import time

PROJECT = Path(__file__).resolve().parents[1]
SITE = PROJECT/'runtime/environments/dfine-cuda-cp312-v1/Lib/site-packages'
ASSET_ROOT = PROJECT/'runtime/team-reference-s2b-v1'
ARCH_ROOT = ASSET_ROOT/'official-dinov2'
ASSETS = {'backbone_s2b.pt': ('35d24f7c98bc6e6b9c1fa21c2623e803aeeb32ab5343e76fffceff597e8707f3', 88277314)}
COUNTS = {'REF': 32, 'CAL': 64, 'DEV': 32}
PACKAGE_SPECS = {'solidair': ((2448,2048),(798,658),(47,57)), 'casting': ((512,512),(504,504),(36,36))}
TOTAL_COUNTS = {role: count*2 for role,count in COUNTS.items()}
WALL_SECONDS, SEED, BANK_CHUNK = None, 42, 20000


def require(ok, code):
    if not ok:
        raise ValueError(code)


def identity(stat):
    return [stat.st_dev, stat.st_ino, stat.st_nlink, stat.st_size,
            stat.st_mtime_ns, stat.st_ctime_ns]


def read_json(path):
    return json.loads(Path(path).read_text('utf-8'))


def validate_plan(plan):
    recipe, data, cal = plan['S2B'], plan['data'], plan['calibration']
    require(plan['schema_version'] == 1 and plan['plan_id'] == 'team-s2b-two-product-normal-reference-v1'
            and plan['new_optimizer_updates'] == 0 and plan['maximum_worker_wall_seconds'] is None
            and plan['finite_natural_end'] == 256 and len(data['packages']) == 2
            and [p['package_id'] for p in data['packages']] == list(PACKAGE_SPECS)
            and all(tuple(p['native_dimensions']) == PACKAGE_SPECS[p['package_id']][0]
                    and tuple(p['processed_dimensions']) == PACKAGE_SPECS[p['package_id']][1]
                    and tuple(p['patch_map_shape']) == PACKAGE_SPECS[p['package_id']][2]
                    and p['counts']['REF'] == 32 and p['counts']['CAL'] == 64 and p['counts']['DEV'] == 32
                    for p in data['packages'])
            and recipe['weights_sha256'] == ASSETS['backbone_s2b.pt'][0]
            and recipe['weights_bytes'] == ASSETS['backbone_s2b.pt'][1]
            and recipe['official_source_commit'] == '7764ea0f912e53c92e82eb78a2a1631e92725fc8'
            and recipe['maxside'] == 800 and recipe['patch_size'] == 14 and recipe['use_fg'] is False
            and recipe['maximum_model_forwards'] == 256 and recipe['query_chunk_bank_tokens'] == BANK_CHUNK
            and recipe['precision'] == 'FP16_backbone_FP32_normalized_features_FP16_bank_and_query_FP32_best'
            and recipe['top_k_regions'] == 5 and recipe['sensitivity'] == 0
            and cal['cutoff'] == 'mean_CAL64_image_scores_plus3_population_std_numpy_float64'
            and cal['normal_only'] is True and cal['independent_per_package'] is True
            and cal['positive_rule'] == 'image_score_strictly_greater_than_cutoff'
            and cal['evaluation_labels_or_error_examples_used_to_fit_cutoff'] is False,
            'fixed_S2b_two_package_recipe_changed')


def native_regions(patch_map, positive_mask, native_dimensions, processed_dimensions):
    """SciPy ndimage.label 8-connectivity and stable peak-ranked top5 semantics."""
    height, width = len(patch_map), len(patch_map[0]); seen = set(); components = []
    for y in range(height):
        for x in range(width):
            if (y,x) in seen or not positive_mask[y][x]: continue
            seen.add((y,x)); stack = [(y,x)]; points = []
            while stack:
                py, px = stack.pop(); points.append((py,px))
                for dy in (-1,0,1):
                    for dx in (-1,0,1):
                        ny,nx=py+dy,px+dx
                        if 0<=ny<height and 0<=nx<width and (ny,nx) not in seen and positive_mask[ny][nx]:
                            seen.add((ny,nx)); stack.append((ny,nx))
            ys=[v[0] for v in points]; xs=[v[1] for v in points]; sx=native_dimensions[0]/processed_dimensions[0]; sy=native_dimensions[1]/processed_dimensions[1]
            components.append({'bbox':[int(min(xs)*14*sx),int(min(ys)*14*sy),
                int((max(xs)+1)*14*sx),int((max(ys)+1)*14*sy)],
                'peak':max(patch_map[py][px] for py,px in points)})
    return sorted(components,key=lambda item:-item['peak'])[:5]


def validate_inputs(document, cohort_sha, plan):
    require(set(document) == {'schema_version','cohort_sha256','packages'}
            and document['schema_version'] == 1 and document['cohort_sha256'] == cohort_sha
            and type(document['packages']) is list and len(document['packages']) == 2,
            'label_free_two_package_manifest_required')
    fields = {'role','sample_id','image_path','image_sha256','decoded_pixel_sha256','width','height'}
    result = []
    for package, spec in zip(document['packages'], plan['data']['packages'], strict=True):
        require(set(package) == {'package_id','cohort_sha256','samples'}
                and package['package_id'] == spec['package_id']
                and package['cohort_sha256'] == spec['cohort']['sha256'], 'per_package_cohort_pin_required')
        rows = package['samples']; native = PACKAGE_SPECS[package['package_id']][0]
        require(type(rows) is list and len(rows) == 128 and Counter(r['role'] for r in rows) == COUNTS
                and len({r['sample_id'] for r in rows}) == 128
                and len({r['decoded_pixel_sha256'] for r in rows}) == 128, 'fixed_disjoint_REF32_CAL64_DEV32_required')
        for row in rows:
            require(set(row) == fields and (row['width'],row['height']) == native
                    and type(row['sample_id']) is str and bool(row['sample_id'])
                    and all(type(row[k]) is str and len(row[k]) == 64 and all(c in '0123456789abcdef' for c in row[k])
                            for k in ('image_sha256','decoded_pixel_sha256')),
                    'native_label_free_record_required')
            require(Path(row['image_path']).is_absolute() and Path(row['image_path']).is_file(), 'existing_absolute_image_required')
        for role in COUNTS:
            encoded = json.dumps([r for r in rows if r['role']==role],sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False).encode()
            require(hashlib.sha256(encoded).hexdigest() == spec['role_rows_canonical_sha256'][role], 'same_existing_role_rows_required')
        result.append(package | {'samples':[row for role in COUNTS for row in rows if row['role']==role]})
    return result


class ControlledStop(Exception):
    pass


def run(request_path):
    began = time.monotonic()
    request = read_json(request_path)
    require(set(request) == {'schema_version', 'run_id', 'worker_sha256', 'basis', 'plan',
                             'inputs', 'cohort_sha256', 'source_pins', 'site_packages',
                             'output_dir', 'owner', 'assets', 'wall_seconds', 'prior_failed_attempt'}
            and request['schema_version'] == 1 and request['wall_seconds'] is None
            and request['prior_failed_attempt'] is None,
            'fixed_GPU_bank_request_required')
    out = Path(request['output_dir']).resolve(strict=True)
    require(out == Path.cwd().resolve() and out.is_relative_to(PROJECT/'runtime')
            and sys.dont_write_bytecode and sys.flags.no_site and sys.flags.isolated
            and os.environ.get('CUDA_VISIBLE_DEVICES') == '0', 'owned_isolated_GPU_CWD_required')
    # No ML package is imported by this utility module or by the owner check.
    basis_path = Path(request['basis']['path']).resolve(strict=True)
    require(basis_path == PROJECT/'tools/rtdetr-r18-focus-phase7-worker-v1.py', 'fixed_owner_basis_required')
    require(hashlib.sha256(basis_path.read_bytes()).hexdigest() == request['basis']['sha256'],
            'owner_basis_pin_changed_before_import')
    basis_spec = importlib.util.spec_from_file_location('normal_bank_owner_basis', basis_path)
    basis = importlib.util.module_from_spec(basis_spec)
    basis_spec.loader.exec_module(basis)
    require(basis.digest(basis_path) == request['basis']['sha256'], 'owner_basis_pin_changed')
    require(not (out/'result.json').exists(), 'fresh_output_required')
    base = {'schema_version': 1, 'run_id': request['run_id'], 'state': 'failed',
            'plan_sha256': request['plan']['sha256'], 'worker_sha256': request['worker_sha256'],
            'inputs_sha256': request['inputs']['sha256'], 'cohort_sha256': request['cohort_sha256'],
            'team_assets': request['assets'],
            'prior_failed_attempt': request['prior_failed_attempt'], 'effective_wall_seconds': request['wall_seconds'], 'new_optimizer_updates': 0, 'seed': SEED, 'RNG_inherited': False,
            'prior_detection_head_loaded': False, 'unknown_team_bank_loaded': False, 'joblib_loaded': False, 'use_fg': False, 'scores_are_probabilities': False,
            'role_attempts': dict.fromkeys(COUNTS, 0), 'role_model_forwards_completed': dict.fromkeys(COUNTS, 0),
            'role_features_completed': dict.fromkeys(COUNTS, 0), 'packages': {}, 'source_pre_post_verified': False,
            'performance_qualified': False, 'model_load_count': 0}
    handles = []
    torch = model = bank = None
    source_pins = {}
    try:
        sys.path.insert(0, str(PROJECT))
        base['owner'] = basis.owner_check(request['owner'])
        site = Path(request['site_packages']).resolve(strict=True)
        require(site == SITE.resolve(strict=True), 'fixed_existing_DFINE_CUDA_site_required')
        source_pins = {str(Path(path).resolve(strict=True)): sha
                       for path, sha in request['source_pins'].items()}
        require(bool(source_pins), 'small_source_closure_pins_required')
        plan_path, inputs_path = basis.pinned(request['plan']), basis.pinned(request['inputs'])
        plan = read_json(plan_path)
        validate_plan(plan)
        for spec in plan['S2B']['architecture_source_files']:
            path=str((ARCH_ROOT/spec['path']).resolve(strict=True))
            require(source_pins.get(path)==spec['sha256'], 'declared_official_architecture_closure_pin_required')
        packages = validate_inputs(read_json(inputs_path), request['cohort_sha256'], plan)
        require(type(request['cohort_sha256']) is str and len(request['cohort_sha256']) == 64
                and all(c in '0123456789abcdef' for c in request['cohort_sha256']), 'cohort_SHA_required')
        small_pins = {**source_pins, str(Path(__file__).resolve()): request['worker_sha256'],
                      str(basis_path): request['basis']['sha256'],
                      str(plan_path): request['plan']['sha256'], str(inputs_path): request['inputs']['sha256']}

        def sources():
            require(all(basis.digest(path) == sha for path, sha in small_pins.items()),
                    'small_source_or_role_manifest_pin_changed')

        sources()
        small_identities = {path: identity(Path(path).stat()) for path in small_pins}
        asset_root = Path(request['assets']['root']).resolve(strict=True)
        require(asset_root == ASSET_ROOT.resolve(strict=True) and not out.is_relative_to(asset_root),
                'fixed_local_S2b_asset_root_required')
        specs = request['assets']['files']
        require(len(specs) == 1 and {Path(spec['path']).name for spec in specs} == set(ASSETS),
                'exact_single_team_backbone_required')
        for spec in specs:
            path = Path(spec['path'])
            require(path.is_absolute() and not path.is_symlink() and path.resolve(strict=True).parent == asset_root
                    and (spec['sha256'], spec['bytes']) == ASSETS[path.name]
                    and len(spec['identity']) == 6, 'parent_pinned_official_asset_required')
            handle = path.open('rb')
            fd_identity = identity(os.fstat(handle.fileno()))
            handles.append((path, handle, spec['identity'], fd_identity))
            # Windows Path.stat and fstat expose different ctime semantics.
            # Keep both complete identities; compare stable common fields once.
            require(fd_identity[:5] == spec['identity'][:5]
                    and identity(path.stat(follow_symlinks=False)) == spec['identity'],
                    'parent_hashed_asset_identity_changed')

        def control():
            require(all(identity(Path(path).stat()) == value for path, value in small_identities.items()),
                    'active_source_or_role_manifest_changed')
            require(all(identity(os.fstat(handle.fileno())) == fd_value
                        and identity(path.stat(follow_symlinks=False)) == path_value
                        for path, handle, path_value, fd_value in handles), 'active_official_asset_identity_changed')
            if (out/'STOP').exists():
                raise ControlledStop('parent_STOP_or_resource_fault')

        from mnc_harness.adapters.rtdetr_worker import install_readonly_guard
        install_readonly_guard(asset_root)
        # Do not expose unrelated project egg-info to Transformers metadata.
        sys.path[:] = [path for path in sys.path if Path(path).resolve() != PROJECT]
        sys.path.insert(0, str(site))
        for key, value in {'HF_HUB_OFFLINE': '1', 'TRANSFORMERS_OFFLINE': '1',
                           'HF_DATASETS_OFFLINE': '1', 'HF_HUB_DISABLE_TELEMETRY': '1',
                           'HF_HOME': str(out/'cache/hf'), 'TORCH_HOME': str(out/'cache/torch')}.items():
            os.environ[key] = value
        os.environ['XFORMERS_DISABLED'] = '1'
        require(str(ARCH_ROOT.resolve()) not in sys.path, 'fresh_architecture_import_required')
        sys.path.insert(0,str(ARCH_ROOT.resolve(strict=True)))
        import numpy as np
        import torch
        import PIL
        from PIL import Image
        from dinov2.hub.backbones import dinov2_vits14
        critical = {'torch': (torch,'2.9.1+cu128'), 'numpy': (np,'2.2.6'), 'PIL': (PIL,'12.3.0')}

        def origins():
            result = {}
            for name, (module, version) in critical.items():
                path = Path(module.__file__).resolve(strict=True)
                require(path.is_relative_to(site) and module.__version__ == version,
                        'critical_dependency_origin_or_version_changed')
                result[name] = {'path': str(path), 'version': version}
            for name, module in tuple(sys.modules.items()):
                if name == 'dinov2' or name.startswith('dinov2.'):
                    path=Path(module.__file__).resolve(strict=True)
                    require(path.is_relative_to(ARCH_ROOT) and str(path) in source_pins, 'official_architecture_origin_or_pin_changed')
                    result[name]={'path':str(path),'sha256':source_pins[str(path)]}
                if name == 'mnc_harness' or name.startswith('mnc_harness.'):
                    path = Path(module.__file__).resolve(strict=True)
                    require(path.is_relative_to(PROJECT/'mnc_harness') and str(path) in source_pins
                            and basis.digest(path) == source_pins[str(path)], 'loaded_mnc_source_origin_or_pin_changed')
                    result[name] = {'path': str(path), 'sha256': source_pins[str(path)]}
            return result

        base['dependency_origins'] = origins()
        require(torch.cuda.is_available(), 'CUDA_required')
        torch.set_num_threads(4)
        torch.set_num_interop_threads(1)
        torch.backends.cuda.matmul.allow_tf32 = False
        torch.backends.cudnn.allow_tf32 = False
        torch.backends.cudnn.benchmark = False
        random.seed(SEED)
        np.random.seed(SEED)
        torch.manual_seed(SEED)
        torch.cuda.manual_seed_all(SEED)
        control()
        model = dinov2_vits14(pretrained=False)
        checkpoint_handle = handles[0][1]; checkpoint_handle.seek(0)
        state = torch.load(checkpoint_handle, map_location='cpu', weights_only=True)
        expected = model.state_dict()
        require(isinstance(state,dict) and set(state)==set(expected)
                and all(type(value) is torch.Tensor and tuple(value.shape)==tuple(expected[key].shape)
                        for key,value in state.items()), 'strict_tensor_only_S2b_state_shape_required')
        loading=model.load_state_dict(state,strict=True)
        require(not loading.missing_keys and not loading.unexpected_keys, 'strict_S2b_loading_required')
        base['loaded_tensor_count']=len(state); base['model_load_count']+=1; del state,expected
        model.to(device='cuda',dtype=torch.float16).eval().requires_grad_(False)
        require(all(not parameter.requires_grad and parameter.dtype==torch.float16 for parameter in model.parameters())
                and all(not module.training for module in model.modules()), 'frozen_FP16_eval_required')
        parameter_versions=[parameter._version for parameter in model.parameters()]
        base.update(model_class=type(model).__name__, model_source_commit=plan['S2B']['official_source_commit'],
            asset_verification='prior_materialized_SHA256_and_parent_worker_retained_identity_lease',
            input_profile='native_RGB_to_L_bilinear_no_upscale_max800_floor14_repeat3_ImageNet_normalized',
            bank_recipe='independent_REF32_full_FP16_normalized384vectors_no_subsampling_use_fgFalse',
            attn_implementation='official_MemEffAttention_tensor_SDPA_fallback_XFORMERS_DISABLED',
            all_parameters_frozen=True, adaptation_role='controlled_REF32_CAL64_not_team88_22_accuracy')
        mean=torch.tensor([.485,.456,.406],device='cuda').reshape(1,3,1,1)
        std=torch.tensor([.229,.224,.225],device='cuda').reshape(1,3,1,1)
        def progress():
            summary = {key:value for key,value in base.items() if key not in ('packages','dependency_origins','loading_info')}
            summary['packages'] = {name:{key:value for key,value in package.items() if key not in ('scored_images','reference_images')}
                                   for name,package in base['packages'].items()}
            basis.atomic_json(out/'progress.json',summary | {'elapsed_seconds':time.monotonic()-began})

        with torch.inference_mode():
            for package in packages:
                name=package['package_id']; native,processed,grid=PACKAGE_SPECS[name]
                tokens=grid[0]*grid[1]; reference_parts=[]; bank=None
                state={'package_id':name,'cohort_sha256':package['cohort_sha256'],'cutoff':None,'bank':None,
                       'role_attempts':dict.fromkeys(COUNTS,0),'role_model_forwards_completed':dict.fromkeys(COUNTS,0),
                       'role_features_completed':dict.fromkeys(COUNTS,0),'scored_images':[],'reference_images':[],
                       'native_dimensions':list(native),'processed_dimensions':list(processed),'patch_map_shape':list(grid),
                       'use_fg':False,'state':'running'}
                base['packages'][name]=state
                package_out=out/name;package_out.mkdir()
                for row in package['samples']:
                    control();role=row['role'];base['phase']=name+'_'+role
                    with Path(row['image_path']).open('rb') as handle:
                        before=identity(os.fstat(handle.fileno()));encoded=handle.read()
                        require(before==identity(os.fstat(handle.fileno())),'active_image_changed')
                    require(hashlib.sha256(encoded).hexdigest()==row['image_sha256'],'image_bytes_pin_changed')
                    with Image.open(io.BytesIO(encoded)) as original, original.convert('RGB') as image:
                        require(image.mode=='RGB' and image.size==native,'native_RGB_dimensions_required')
                        pixels=image.tobytes()
                        pixel_payload=b'RGB:2448x2048:'+pixels if name=='solidair' else pixels
                        require(hashlib.sha256(pixel_payload).hexdigest()==row['decoded_pixel_sha256'],'decoded_RGB_pin_changed')
                        scale=min(1.0,800/max(image.size))
                        actual=tuple(max(14,int(d*scale)//14*14) for d in image.size)
                        require(actual==processed,'fixed_maxside_floor14_dimensions_required')
                        gray=np.asarray(image.convert('L').resize(processed,Image.Resampling.BILINEAR),np.float32)/255
                    value=torch.from_numpy(gray).to('cuda')[None,None]
                    value=((value.repeat(1,3,1,1)-mean)/std).to(torch.float16)
                    base['role_attempts'][role]+=1;state['role_attempts'][role]+=1
                    require(sum(base['role_attempts'].values())<=256,'forward_budget_exceeded');progress()
                    output=model.forward_features(value)['x_norm_patchtokens'][0];torch.cuda.synchronize()
                    base['role_model_forwards_completed'][role]+=1;state['role_model_forwards_completed'][role]+=1
                    require(tuple(output.shape)==(tokens,384) and torch.isfinite(output).all().item(),'S2b_patch_shape_finite_required')
                    require((output.float().norm(dim=-1)>0).all().item(),'nonzero_patch_features_required')
                    features=torch.nn.functional.normalize(output.float(),dim=-1)
                    cpu_features=features.to(torch.float16).cpu().contiguous()
                    feature_sha=hashlib.sha256(cpu_features.numpy().tobytes()).hexdigest()
                    base['role_features_completed'][role]+=1;state['role_features_completed'][role]+=1
                    evidence={key:row[key] for key in ('role','sample_id','image_sha256','decoded_pixel_sha256')}
                    evidence['normalized_features_sha256']=feature_sha
                    if role=='REF':
                        reference_parts.append(cpu_features);state['reference_images'].append(evidence)
                        if len(reference_parts)==32:
                            saved_bank=torch.cat(reference_parts,dim=0)
                            require(tuple(saved_bank.shape)==(32*tokens,384),'full_REF_bank_shape_required')
                            bank_path=package_out/'bank.pt'
                            torch.save({'schema_version':1,'package_id':name,'cohort_sha256':package['cohort_sha256'],
                                'features':saved_bank,'references':state['reference_images'],'feature_kind':base['bank_recipe']},bank_path)
                            state['bank']={'path':str(bank_path),'sha256':basis.digest(bank_path),'bytes':bank_path.stat().st_size,'shape':[32*tokens,384]}
                            bank=saved_bank.to('cuda');reference_parts.clear();del saved_bank
                    else:
                        require(bank is not None,'complete_independent_REF_bank_required')
                        nearest_similarity=torch.full((tokens,),-1.0,device='cuda',dtype=torch.float32)
                        query=features.to(bank.dtype)
                        for start in range(0,len(bank),BANK_CHUNK):
                            control();similarity=query@bank[start:start+BANK_CHUNK].T
                            nearest_similarity=torch.maximum(nearest_similarity,similarity.max(dim=1).values.float());del similarity
                        distances=1-nearest_similarity
                        require(torch.isfinite(distances).all().item(),'finite_cosine_distances_required')
                        score=float(distances.max().item())
                        result=evidence|{'package_id':name,'image_score':score,'patch_map_shape':list(grid),
                            'native_dimensions':list(native),'processed_dimensions':list(processed),
                            'patch_map':distances.reshape(*grid).cpu().tolist()}
                        if role=='DEV':
                            require(state['cutoff'] is not None,'independent_CAL_before_DEV_required')
                            result['is_defect']=score>state['cutoff']
                            native_positive=(distances.reshape(*grid).cpu().numpy()>state['cutoff']).tolist()
                            result['defects']=native_regions(result['patch_map'],native_positive,native,processed) if result['is_defect'] else []
                        map_path=package_out/f"patch-map-{len(state['scored_images']):03d}.json"
                        basis.atomic_json(map_path,result)
                        state['scored_images'].append(evidence|{'image_score':score,'is_defect':result.get('is_defect'),
                            'defects':result.get('defects'),'patch_map':{'path':str(map_path),'sha256':basis.digest(map_path),'bytes':map_path.stat().st_size}})
                        if role=='CAL' and sum(item['role']=='CAL' for item in state['scored_images'])==64:
                            scores=np.asarray([item['image_score'] for item in state['scored_images'] if item['role']=='CAL'],dtype=np.float64)
                            state['cutoff']=float(scores.mean()+3*scores.std(ddof=0))
                            state['calibration_mean']=float(scores.mean());state['calibration_population_std']=float(scores.std(ddof=0))
                            state['cutoff_rule']='CAL64_mean_plus3_population_std_strict_greater_ties_normal'
                        del nearest_similarity,query,distances
                    del value,output,features,cpu_features;progress()
                require(state['role_attempts']==state['role_model_forwards_completed']==state['role_features_completed']==COUNTS
                        and len(state['scored_images'])==96 and state['bank'] is not None and state['cutoff'] is not None,
                        'complete_independent_package_role_coverage_required')
                state['state']='complete';bank=None;reference_parts.clear();torch.cuda.empty_cache();progress()
        require(base['role_attempts']==base['role_model_forwards_completed']==base['role_features_completed']==TOTAL_COUNTS
                and base['model_load_count']==1 and all(p['state']=='complete' for p in base['packages'].values()),
                'complete_finite256_one_model_load_required')
        control()
        require(all(not parameter.requires_grad for parameter in model.parameters())
                and all(not module.training for module in model.modules())
                and [parameter._version for parameter in model.parameters()] == parameter_versions,
                'frozen_model_changed')
        sources()
        base['dependency_origins_after'] = origins()
        base.update(state='complete', source_pre_post_verified=True, performance_qualified=True)
    except ControlledStop as error:
        base.update(state='controlled_stop', error_type=type(error).__name__, error=str(error))
    except Exception as error:
        base.update(state='failed', error_type=type(error).__name__, error=str(error)[:512])
    finally:
        # The parent additionally verifies Windows Job termination and GPU residue.
        model = bank = None
        if torch is not None and torch.cuda.is_initialized():
            base['cuda_peak_allocated_bytes'] = torch.cuda.max_memory_allocated()
            base['cuda_peak_reserved_bytes'] = torch.cuda.max_memory_reserved()
            torch.cuda.empty_cache()
        for _, handle, _, _ in handles:
            handle.close()
        base['elapsed_seconds'] = time.monotonic()-began
        basis.atomic_json(out/'result.json', base)
    return 0 if base['state'] == 'complete' else 1


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--request', required=True)
    raise SystemExit(run(parser.parse_args().request))
