"""Explicit fake Job / source-only compatibility; no Torch/process/GPU calls."""
from copy import deepcopy
import ast
import hashlib
import importlib.util
import json
from pathlib import Path
import sys
from types import SimpleNamespace
import pytest
from mnc_harness.patchcore_tiled import TiledRecipe,memory_plan

PROJECT=Path(__file__).resolve().parents[1]


def parent():
    path=PROJECT/'tools/run-patchcore-local-tiled-probe.py'
    spec=importlib.util.spec_from_file_location('inert_tiled_probe_parent',path)
    m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);return m


def result(m,request):
    profiles=[]
    for size in (1024,512):
        recipe=TiledRecipe(tile_size=size);k=recipe.tiles_per_photo
        timing={'count':k,'total_seconds':k*.001,'minimum_seconds':.001,'median_seconds':.001,'p90_seconds':.001,'maximum_seconds':.001}
        profiles.append({'tile_size':size,'recipe_sha256':recipe.fingerprint,'tile_count':k,
            'samples':[{'sample_id':r['sample_id'],'image_sha256':r['image_sha256'],'feature_shape':[1600,1024],
                'dtype':'float32','all_tile_features_finite':True,'first_tile_feature_sha256':'1'*64,'tile_count':k,
                'feature_timing':deepcopy(timing),'matrix_timing':deepcopy(timing),'whole_image_pipeline_seconds':k*.003,
                'fusion_and_cpu_overhead_seconds':k*.001,'original_grid_shape':[256,306],
                'original_grid_finite':True,'original_grid_sha256':'2'*64} for r in request['samples']],
            'first_sample_first_tile_repeat_identical':True,
            'distance_diagnostics':{'negative_before_clamp_count':0,'minimum_before_clamp':0.,'matrix_calls':1,'maximum_matrix_elements':256*1024},
            'global_peak_allocated_bytes':100,'global_peak_reserved_bytes':200})
    runtime={'manifest_sha256':m.RUNTIME_SHA,'file_count':17158,'bytes':4743630554,'actual_all_file_sha256_verified':True}
    return {'schema_version':1,'state':'tiled_feature_matrix_fusion_timing_verified','request_sha256':m.digest(request),
        'gpu_uuid':m.GPU,'profiles':profiles,'precision':'FP32_no_autocast_no_TF32',
        'distance_precision_profile':'FP32_norm_gemm_squared_l2_clamp_zero_no_autocast_no_TF32_v1',
        'allocator_fraction':.30,'peak_allocated_bytes':100,'peak_reserved_bytes':200,'elapsed_compute_seconds':1.,
        'timing_support_bank_sha256':m.TIMING_BANK_SHA,
        'timing_support_scope':'qualified_whole320_bank_for_kernel_timing_only_not_highres_candidate_bank',
        'candidate_bank_fitted':False,'threshold_applied':False,'raw_scores_emitted':False,
        'model_loaded':True,'gpu_used':True,'detection_evaluated':False,'performance_qualified':False,
        'memory_plan':memory_plan(),'confidence':None,'runtime_prepost':{'before':runtime,'after':deepcopy(runtime)}}


@pytest.fixture
def fixture(tmp_path,monkeypatch):
    m=parent();m.ROOT=tmp_path/'runtime';m.QA=tmp_path/'qa';m.LOCK_ROOT=tmp_path/'lock'
    m.PROBE_SHA=hashlib.sha256(m.PROBE.read_bytes()).hexdigest()
    m.SOURCES={p:hashlib.sha256((PROJECT/p).read_bytes()).hexdigest() for p in m.SOURCES}
    monkeypatch.setattr(m,'metadata',lambda:{'explicit_inert_fixture':True})
    def host(path):return {'available_ram_bytes':16*1024**3,'disk_free_bytes':100*1024**3,'observed_monotonic':m.time.monotonic()}
    monkeypatch.setattr(m,'host_resources',host)
    sources=[]
    for i in range(2):
        path=tmp_path/('source%d'%i);raw=('inert%d'%i).encode();path.write_bytes(raw)
        row=SimpleNamespace(image_sha256=hashlib.sha256(raw).hexdigest(),decoded_pixel_sha256='3'*64,width=2448,height=2048)
        sources.append((row,hashlib.sha256(str(i).encode()).hexdigest(),path))
    monkeypatch.setattr(m,'select_rows',lambda:sources)
    original_sha=m.sha
    weights=PROJECT.parent/'하네스 베트남/runtime-models/public-anomaly/wide_resnet50_2-9ba9bcbe.pth'
    from mnc_harness.patchcore import WEIGHT_SHA256
    monkeypatch.setattr(m,'sha',lambda p:WEIGHT_SHA256 if Path(p)==weights else m.TIMING_BANK_SHA if Path(p)==m.TIMING_BANK else original_sha(p))
    def snapshot():return {'gpu_uuid':m.GPU,'free_mib':10000,'total_mib':12282,'process_ids':[111],
        'process_inventory_complete':True,'device_memory_complete':True,'per_process_memory_complete':False,
        'per_process_memory_bytes':None,'process_type_known':False,'observed_monotonic':m.time.monotonic()}
    monkeypatch.setattr(m,'snapshot',snapshot);events=[]
    class Job:
        def __init__(self):
            self.evidence={'pid':12345,'process_created_filetime':555,'owner_sid':'fixture-only','process_group':'private_windows_job','job_assigned_before_resume':True}
            self.job=object();self.resumed=False
        def start(self,args,env,cwd,memory):
            assert memory==4096 and args[1:4]==['-I','-S','-B'] and env['CUDA_VISIBLE_DEVICES']==m.GPU
            self.cwd=cwd;self.request=json.loads((cwd/'request.json').read_bytes());manifest=json.loads((cwd/'manifest.json').read_bytes())
            assert manifest['timing_bank_sha256']==m.TIMING_BANK_SHA and Path(manifest['timing_bank_path'])==m.TIMING_BANK
            for relative,sha in manifest['source_pins'].items():assert original_sha(cwd/relative)==sha
            assert manifest['request_sha256']==m.digest(self.request);events.append('start')
        def resume(self):self.resumed=True;m.write(self.cwd/'result.json',result(m,self.request));events.append('resume')
        def poll(self):return 0
        def cleanup(self):events.append('cleanup');return {'cleanup_verified':True,'remaining_processes':0}
    import mnc_harness.process_runner as runner
    import mnc_harness.local_gpu_job as owned
    monkeypatch.setattr(runner,'_WindowsJob',Job)
    monkeypatch.setattr(owned,'observe_job_members',lambda child:(owned.OwnedJobMember(12345,555,'fixture-only'),)+((owned.OwnedJobMember(23456,666,'fixture-only'),) if child.resumed else ()))
    monkeypatch.setattr(m,'own_controls',lambda child:events.append('controls') or {'cpu_count':4,'priority_class':'BELOW_NORMAL'})
    return m,Job,events


def test_real_main_fake_job_source_input_manifest_dispatch_both_profiles_cleanup_and_dedup(fixture):
    m,job,events=fixture;out=m.execute();receipt=json.loads(Path(out['path']).read_bytes())
    assert out['overall_verified'] is True and events==['start','controls','resume','cleanup']
    assert receipt['remaining_processes']==0 and receipt['post_gpu']['all_observed_owned_pids_absent'] is True
    assert receipt['candidate_bank_fitted'] is False and receipt['result']['value']['threshold_applied'] is False
    assert [v['tile_count'] for v in receipt['result']['value']['profiles']]==[12,63]
    with pytest.raises(ValueError,match='unchanged_probe'):m.execute()


@pytest.mark.parametrize('change',['missing63','candidate_claim','prediction_claim','grid_shape','features_partial','bad_timing','negative_nan','peak_reset','runtime'])
def test_exact_scope_completeness_precision_proof_required(fixture,change):
    m,_,_=fixture;request={'samples':[{'sample_id':'a','image_sha256':'1'*64},{'sample_id':'b','image_sha256':'2'*64}]}
    value=result(m,request);m.validate_result(value,request)
    if change=='missing63':value['profiles'].pop()
    elif change=='candidate_claim':value['candidate_bank_fitted']=True
    elif change=='prediction_claim':value['detection_evaluated']=True
    elif change=='grid_shape':value['profiles'][1]['samples'][0]['original_grid_shape']=[320,320]
    elif change=='features_partial':value['profiles'][1]['samples'][0]['tile_count']=62
    elif change=='bad_timing':value['profiles'][1]['samples'][0]['feature_timing']['count']=False
    elif change=='negative_nan':value['profiles'][1]['distance_diagnostics']['minimum_before_clamp']=float('nan')
    elif change=='peak_reset':value['profiles'][1]['global_peak_allocated_bytes']=50
    else:value['runtime_prepost']['after']['actual_all_file_sha256_verified']=False
    with pytest.raises(ValueError):m.validate_result(value,request)


@pytest.mark.parametrize('reason',['new_client','unknown_gpu','host_low','cleanup_unknown','timeout'])
def test_resource_yield_unknown_and_timeout_always_clean_only_own_job(fixture,monkeypatch,reason):
    m,job,events=fixture
    if reason!='cleanup_unknown':monkeypatch.setattr(job,'poll',lambda self:None)
    old=m.snapshot;calls=[]
    def snapshot():
        calls.append(1);value=old()
        if len(calls)==3:
            if reason=='new_client':value['process_ids']=[111,12345,23456,98765]
            elif reason=='unknown_gpu':value['process_inventory_complete']=False
        return value
    monkeypatch.setattr(m,'snapshot',snapshot)
    if reason=='host_low':
        count=[]
        def host(path):
            count.append(1);return {'available_ram_bytes':(3 if len(count)>1 else 16)*1024**3,'disk_free_bytes':100*1024**3,'observed_monotonic':m.time.monotonic()}
        monkeypatch.setattr(m,'host_resources',host)
    if reason=='cleanup_unknown':
        def cleanup(self):events.append('cleanup');return {'cleanup_verified':None,'remaining_processes':0}
        monkeypatch.setattr(job,'cleanup',cleanup)
    if reason=='timeout':
        original=m.time.monotonic;counter=[]
        def clock():counter.append(1);return original()+(1000 if len(counter)>9 else 0)
        monkeypatch.setattr(m.time,'monotonic',clock)
    out=m.execute();receipt=json.loads(Path(out['path']).read_bytes())
    assert out['overall_verified'] is False and events[-1]=='cleanup' and receipt['remaining_processes']==0


def test_inert_and_closed_before_source_or_gpu(monkeypatch,capsys):
    m=parent();monkeypatch.setattr(m.sys,'argv',['fixed']);m.main();assert '--execute' in capsys.readouterr().out
    m.PROBE_SHA=None  # Explicit missing-registration fixture; production pins are reviewed separately.
    with pytest.raises(ValueError,match='unregistered'):m.execute()
    assert 'torch' not in sys.modules and 'torchvision' not in sys.modules


def test_frozen_runtime_verifier_and_all_native_job_ownership_helpers_ast_identical():
    parse=lambda relative:ast.parse((PROJECT/relative).read_bytes())
    defs=lambda tree:{n.name:ast.dump(n,include_attributes=False) for n in tree.body if isinstance(n,ast.FunctionDef)}
    old,new=defs(parse('tools/patchcore-local-feature-probe.py')),defs(parse('tools/patchcore-local-tiled-probe.py'))
    assert old['verify_runtime']==new['verify_runtime']
    a,b=defs(parse('tools/run-patchcore-local-feature-smoke-v3.py')),defs(parse('tools/run-patchcore-local-tiled-probe.py'))
    for name in ('raw','sha','parse','environment','checked_snapshot','admit_baseline','monitor_resources','own_controls','execution_lock'):
        assert a[name]==b[name]
