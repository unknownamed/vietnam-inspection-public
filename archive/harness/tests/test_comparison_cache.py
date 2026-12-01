"""Pure cache geometry/mount/lineage tests; never imports Torch or starts WSL."""
import ast
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import struct
from types import ModuleType
from types import SimpleNamespace

import pytest

from mnc_harness import comparison_cache as c
from mnc_harness.experiments import ArtifactFile

ROOT=Path(__file__).parents[1]
SEED=ROOT/'seeds/patchcore512-postprocess-v1/src/algorithm.py'


def seed_pure():
    tree=ast.parse(SEED.read_bytes());names={'_canonical','_sha','_inputs','_mask_rectangles','_regions'}
    nodes=[n for n in tree.body if isinstance(n,(ast.Import,ast.ImportFrom)) or isinstance(n,ast.FunctionDef) and n.name in names]
    value=ModuleType('_explicit_seed_pure_functions');exec(compile(ast.Module(body=nodes,type_ignores=[]),str(SEED),'exec'),value.__dict__)
    return value


@pytest.fixture
def cache(tmp_path):
    phases=[]
    for role in ('TRAIN','DEV'):
        ip=tmp_path/(role.lower()+'-index.json');dp=tmp_path/(role.lower()+'-grid.f32')
        dp.write_bytes(struct.pack('<4f',0,1,2,3));ip.write_bytes(b'{}')
        phases.append(c.CachePhase(role=role,index=ArtifactFile(path=ip,sha256=c.digest(ip.read_bytes())),data=ArtifactFile(path=dp,sha256=c.digest(dp.read_bytes()))))
    proof=tmp_path/'execution.json';proof.write_bytes(b'{}')
    return c.CacheRegistration(train=phases[0],dev=phases[1],lineage_sha256='a'*64,
        execution_proof=ArtifactFile(path=proof,sha256=c.digest(b'{}')))


def index():
    row={'image_sha256':'b'*64,'width':17,'height':9,'rows':2,'columns':3,'offset':0,'bytes':24,
        'sha256':c.digest(struct.pack('<6f',*range(6))),'bank_scope':'frozen_full_bank'}
    value={'schema_version':1,'kind':c.SCHEMA,'role':'DEV','dataset_manifest_sha256':c.DATASET_SHA,'lineage_sha256':'a'*64,
        'policy':deepcopy(c.POLICY),'data_sha256':'c'*64,'data_bytes':24,'samples':{'d'*64:row}}
    expected={'d'*64:{k:row[k] for k in ('image_sha256','width','height')}}
    return value,expected


def validate(value,expected):return c.validate_index(c.canonical(value),role='DEV',data_sha256='c'*64,data_bytes=24,
    expected_samples=expected,lineage_sha256='a'*64)


def test_original_native_cell8_geometry_and_exact_inventory():
    value,expected=index();assert validate(value,expected)==value
    assert c.POLICY['cell_pixels']==8 and 'not_independent_LOO' in c.POLICY['normal_selection_exposure']


@pytest.mark.parametrize('change',['role','labels','class','missing','width','cell16','offset','boolbytes','bank','policybool','lineage'])
def test_cache_never_carries_ground_truth_or_changes_role_geometry_origin(change):
    value,expected=index();row=next(iter(value['samples'].values()))
    if change=='role':value['role']='TRAIN'
    elif change=='labels':value['labels']={}
    elif change=='class':row['is_defect']=True
    elif change=='missing':value['samples']={}
    elif change=='width':row['width']=18
    elif change=='cell16':row['columns']=2
    elif change=='offset':row['offset']=4
    elif change=='boolbytes':row['bytes']=True
    elif change=='bank':row['bank_scope']='own_support_excluded'
    elif change=='policybool':value['policy']['DEV_labels_in_cache']=0
    else:value['lineage_sha256']='e'*64
    with pytest.raises(ValueError):validate(value,expected)


def test_phase_runtime_exposes_only_train_or_dev_assets_and_retains_full_registration(cache,tmp_path):
    runtime=c.PhaseScopedComparisonCandidateRuntime(tmp_path/'manifest.json',tmp_path/'workers',cache_registration=cache)
    fingerprint=runtime.fingerprint
    with pytest.raises(ValueError,match='phase_not_bound'):runtime._assets()
    runtime._cache_phase='TRAIN';rows=runtime._assets()
    assert {x['name'] for x in rows}=={'asset_0','asset_1'}
    assert {x['path'] for x in rows}=={str(cache.train.index.path),str(cache.train.data.path)}
    runtime._cache_phase='DEV';rows=runtime._assets()
    assert {x['name'] for x in rows}=={'asset_2','asset_3'}
    assert not {x['path'] for x in rows}&{str(cache.train.index.path),str(cache.train.data.path)}
    assert runtime.fingerprint==fingerprint
    cache.dev.data.path.write_bytes(b'changed')
    with pytest.raises(ValueError):runtime._assets()


def test_phase_bound_before_super_run_and_restored_after_failure(cache,tmp_path,monkeypatch):
    runtime=c.PhaseScopedComparisonCandidateRuntime(tmp_path/'manifest.json',tmp_path/'runtime',cache_registration=cache);observed=[]
    def inert(self,*args):observed.append({x['name'] for x in self._assets()});raise ValueError('explicit no worker fixture')
    monkeypatch.setattr(c.ComparisonCandidateRuntime,'_run',inert)
    for phase,names in (('fit',{'asset_0','asset_1'}),('predict',{'asset_2','asset_3'})):
        with pytest.raises(ValueError,match='explicit no worker'):runtime._run(None,None,(),phase,None,None)
        assert runtime._cache_phase is None and observed[-1]==names
    assert runtime._cache_lock.acquire(blocking=False);runtime._cache_lock.release()


def test_box_masks_and_dense_regions_preserve_original_pixels_and_native_order():
    seed=seed_pure();boxes=[{'source_class':0,'box':{'x':.5,'y':0.,'width':.5,'height':1.}}]
    assert seed._mask_rectangles(2,3,17,9,boxes)==[(1,0,3,2)]
    rows=seed._regions([-1,2,2,-1,-1,2],2,3,17,9,min_cells=1)
    assert rows==[{'x':8/17,'y':0.,'width':9/17,'height':1.}]
    with pytest.raises(ValueError):seed._regions([True],1,1,8,8)
    boxes[0]['source_class']=1
    with pytest.raises(ValueError):seed._mask_rectangles(2,3,17,9,boxes)


def test_seed_fit_predict_have_real_training_and_cpu_inference_without_download_or_cache_labels():
    tree=ast.parse(SEED.read_bytes());definitions={n.name:n for n in tree.body if isinstance(n,ast.FunctionDef)}
    imports=[a.name for n in tree.body if isinstance(n,ast.Import) for a in n.names]
    assert not set(imports)&{'torch','torchvision','numpy'}
    fit=ast.unparse(definitions['fit']);predict=ast.unparse(definitions['predict'])
    assert 'loss.backward()' in fit and 'optimizer.step()' in fit and 'torch.save(state, path)' in fit
    assert "_inputs(config, 'TRAIN')" in fit and "_inputs(config, 'DEV')" in predict
    assert "weights_only=True" in predict and '.eval()' in predict and 'torch.inference_mode()' in predict
    assert not any(name in fit+predict for name in ('torch.hub','download','subprocess','http','cuda','trusted_labels'))
    assert fit.index('optimizer.step()')<fit.index('nonfinite_final_TRAIN_parameters_or_normalization')<fit.index('torch.save(state, path)')


def test_actual_runtime_stages_opaque_sample_id_as_prediction_filename(cache,tmp_path):
    runtime=c.PhaseScopedComparisonCandidateRuntime(tmp_path/'manifest.json',tmp_path/'runtime',cache_registration=cache)
    source=tmp_path/'source';(source/'src').mkdir(parents=True);raw=b'# explicit inert source fixture\n'
    (source/'src/algorithm.py').write_bytes(raw)
    snapshot=SimpleNamespace(workspace=source,file_hashes={'src/algorithm.py':c.digest(raw)})
    opaque='d'*64;image=b'explicit inert fixture image bytes'
    descriptor={'sample_id':opaque,'image_ref':c.digest(image),'image_sha256':c.digest(image),'width':8,'height':8}
    dataset=SimpleNamespace(model_inputs=lambda role:(SimpleNamespace(sample_id=opaque,model_dump=lambda **kw:descriptor),),read_model_image=lambda identity:image)
    stage,samples=runtime._stage(dataset,snapshot,'DEV')
    path=Path(samples[0]['image_path'])
    assert path.stem==opaque and path.read_bytes()==image and c.digest(image)==samples[0]['image_sha256']
    assert not {'is_defect','boxes','group_id','source_sample_id'}&set(samples[0])


def test_registered_factory_reuses_all_planning_feedback_controller_and_cancellation_logic():
    old=ast.parse((ROOT/'mnc_harness/comparison_autonomy.py').read_bytes())
    new=ast.parse((ROOT/'mnc_harness/comparison_cache_autonomy.py').read_bytes())
    defs=lambda t:{n.name:n for n in t.body if isinstance(n,(ast.FunctionDef,ast.ClassDef))}
    a,b=defs(old),defs(new)
    for name in a:
        if name in ('inspect_application_implementation','ComparisonRunner','create_comparison_development'):continue
        assert ast.dump(a[name],include_attributes=False)==ast.dump(b[name],include_attributes=False),name
    methods=lambda n:{x.name:ast.dump(x,include_attributes=False) for x in n.body if isinstance(x,ast.FunctionDef)}
    original,changed=methods(a['ComparisonRunner']),methods(b['ComparisonRunner'])
    assert {name for name in original if original[name]!=changed[name]}=={'_registered'}
    factory=deepcopy(b['create_cached_comparison_development']);factory.name='create_comparison_development'
    assert ast.dump(factory,include_attributes=False)==ast.dump(a['create_comparison_development'],include_attributes=False)
