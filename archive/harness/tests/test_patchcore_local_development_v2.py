"""No Torch/model/GPU: actual bytes, scalar math and explicit fake Job seams."""
from copy import deepcopy
from dataclasses import asdict,replace
import hashlib
import importlib.util
import json
from pathlib import Path
import random
import struct
import sys
from types import SimpleNamespace

import pytest

from mnc_harness import patchcore as core
from mnc_harness import patchcore_local_development_v2 as p
from mnc_harness.evaluation import FilePin

PROJECT=Path(__file__).resolve().parents[1]


def parent():
    spec=importlib.util.spec_from_file_location('explicit_whole320_fixture',PROJECT/'tools/run-patchcore-local-development-v2.py')
    value=importlib.util.module_from_spec(spec);spec.loader.exec_module(value);return value


def requests(cwd):
    manifest,records=core.load_cohort(FilePin(path=PROJECT/'configs/data/solidair-surface-v1.manifest.json',sha256=core.DATASET_SHA256))
    members=core.membership(manifest,records);images=cwd/'images';images.mkdir()
    for row in members['fit']+members['dev']:
        path=images/(row['sample_id']+'.image');path.write_bytes(row['sample_id'].encode())
        row['image_sha256']=hashlib.sha256(path.read_bytes()).hexdigest()
    fields=('sample_id','image_sha256','decoded_pixel_sha256','width','height')
    value={'schema_version':1,'fit':{'schema_version':1,'role':'OPAQUE_IMAGES_ONLY',
        'samples':[row|{'image_path':str(images/(row['sample_id']+'.image'))} for row in members['fit']]},
        'dev':core.make_requests(members,images),'normal_membership_sha256':core.digest(members['fit']),
        'dev_membership_sha256':core.digest(members['dev']),'threshold_rule':asdict(p.ThresholdRule())}
    p.validate_request_set(value);return value


def test_default_inert_and_closed_before_model_or_gpu(monkeypatch,capsys):
    m=parent();monkeypatch.setattr(m.sys,'argv',['fixed'])
    monkeypatch.setattr(m,'execute',lambda:pytest.fail('inert entry must not execute'))
    m.main();assert '--execute' in capsys.readouterr().out
    m=parent();m.WORKER_SHA=None
    with pytest.raises(ValueError,match='unregistered'):m.execute()


def test_imports_never_pull_model_or_parent_dto_into_child_core():
    import ast
    for relative in ('mnc_harness/patchcore_local_development_v2.py','tools/patchcore-local-development-worker-v2.py'):
        tree=ast.parse((PROJECT/relative).read_bytes())
        imports=[node for node in tree.body if isinstance(node,(ast.Import,ast.ImportFrom))]
        assert not any((getattr(n,'module',None) or '').startswith(('torch','numpy','scipy','PIL','pydantic')) for n in imports)
    assert 'torch' not in sys.modules and 'torchvision' not in sys.modules


def test_prespecified_rule_is_train_only_and_not_independent_loo_or_probability():
    value=asdict(p.ThresholdRule())
    assert value['image_quantile_numerator']==99 and value['region_quantile_numerator']==995
    assert value['dev_used_for_selection'] is value['independent_leave_one_image_out_refits'] is False
    assert value['score_normalization']=='none' and value['calibration_qualified'] is False
    for changes in ({'image_quantile_numerator':98},{'dev_used_for_selection':True},{'image_quantile_denominator':True}):
        with pytest.raises(ValueError):replace(p.ThresholdRule(),**changes)


def test_all_same_image_selected_support_is_excluded_without_refitting_bank():
    bank=[[0.,0.],[1.,1.],[4.,4.]];indices=[0,1599,1600]
    assert p.support_excluded_reference([[0.,0.]],bank,indices,0)==[32.]
    assert p.support_excluded_reference([[4.,4.]],bank,indices,1)==[18.]
    with pytest.raises(ValueError,match='no_external'):p.support_excluded_reference([[0.]],[[0.]],[0],0)


@pytest.mark.parametrize('count,numerator,denominator',[(1,99,100),(499,99,100),(171,995,1000),(1051,1,2),(1051,1,1)])
def test_radix_quantile_actual_fp32_bytes_matches_scalar_sorted(tmp_path,count,numerator,denominator):
    rng=random.Random(22);values=[rng.random()*17 for _ in range(count)]+([] if count==1 else [])
    raw=struct.pack('<%df'%count,*values);rounded=list(struct.unpack('<%df'%count,raw))
    path=tmp_path/'scores.f32';path.write_bytes(raw);calls=[]
    actual=p.quantile_f32(path,numerator,denominator,expected_count=count,monitor=lambda:calls.append(1))
    assert actual==p.quantile(rounded,numerator,denominator) and len(calls)==4
    assert path.read_bytes()==raw


@pytest.mark.parametrize('raw',[struct.pack('<f',float('nan')),struct.pack('<f',float('inf')),struct.pack('<f',-1.),b'bad'])
def test_quantile_rejects_nonfinite_negative_partial_or_wrong_count(tmp_path,raw):
    path=tmp_path/'scores';path.write_bytes(raw)
    with pytest.raises(ValueError):p.quantile_f32(path,99,100,expected_count=1)


def test_fixed_request_has_499_normals_and_full175_without_labels(tmp_path):
    value=requests(tmp_path)
    assert len(value['fit']['samples'])==499 and len(value['dev'])==25
    text=json.dumps(value)
    assert not any('"'+field+'"' in text for field in ('is_defect','boxes','annotation','source_sample_id','subtype'))
    for kind in ('extra_gt','duplicate_dev','cross_split','rule'):
        changed=deepcopy(value)
        if kind=='extra_gt':changed['fit']['samples'][0]['is_defect']=False
        elif kind=='duplicate_dev':changed['dev'][1]['samples'][0]=changed['dev'][0]['samples'][0]
        elif kind=='cross_split':changed['dev'][0]['samples'][0]=changed['fit']['samples'][0]
        else:changed['threshold_rule']['image_quantile_numerator']=98
        with pytest.raises(ValueError):p.validate_request_set(changed)


def host(m,ram=16,disk=100):
    return {'available_ram_bytes':ram*1024**3,'disk_free_bytes':disk*1024**3,'observed_monotonic':m.time.monotonic()}


def test_host_memory_and_disk_are_fresh_admission_and_running_guards():
    m=parent();assert m.check_host(host(m,8,24),admission=True)
    assert m.check_host(host(m,4,16))
    for value,admission in ((host(m,7,24),True),(host(m,8,23),True),(host(m,3,100),False),(host(m,16,15),False),
                             (host(m)|{'available_ram_bytes':None},False),(host(m)|{'observed_monotonic':0},False)):
        with pytest.raises(ValueError):m.check_host(value,admission=admission)


def fake_result(m,request,cwd):
    support=m.smoke();bank=cwd/'bank';bank.mkdir();dev=cwd/'dev';dev.mkdir()
    support.write(bank/'bank-manifest.json',{'explicit_fixture':True});support.write(bank/'threshold-evidence.json',{'explicit_fixture':True})
    batches=[]
    for i,batch in enumerate(request['dev']):
        path=dev/f'batch-{i:02d}.json';support.write(path,{'explicit_fixture':True})
        batches.append({'path':str(path),'sha256':support.sha(path),'request_sha256':core.digest(batch)})
    proof={'manifest_sha256':support.RUNTIME_SHA,'file_count':17158,'bytes':4743630554,'actual_all_file_sha256_verified':True}
    phase={'allocated_bytes':50,'reserved_bytes':100,'peak_allocated_bytes':100,'peak_reserved_bytes':200}
    return {'schema_version':1,'state':'whole320_raw_development_completed','request_sha256':core.digest(request),
        'recipe_sha256':core.PatchcoreRecipe().fingerprint,'gpu_uuid':support.GPU,'fit_count':499,'dev_count':175,
        'bank_manifest':{'path':str(bank/'bank-manifest.json'),'sha256':support.sha(bank/'bank-manifest.json')},
        'threshold_evidence':{'path':str(bank/'threshold-evidence.json'),'sha256':support.sha(bank/'threshold-evidence.json')},
        'batches':batches,'precision':'FP32_no_autocast_no_TF32','allocator_fraction':.30,'peak_allocated_bytes':100,'peak_reserved_bytes':200,
        'elapsed_compute_seconds':1.,'source_labels_supplied_to_model':False,'calibration_qualified':False,'factory_qualified':False,
        'memory_profile':p.MEMORY_PROFILE,'distance_block_shape':[8,256],
        'phase_memory':{'after_bank_before_cache_release':deepcopy(phase),'after_bank_cache_release':deepcopy(phase)},
        'confidence':None,'runtime_prepost':{'before':proof,'after':deepcopy(proof)}}


@pytest.fixture
def main_fixture(tmp_path,monkeypatch):
    m=parent();m.ROOT=tmp_path/'runtime';m.QA=tmp_path/'qa';m.WORKER_SHA=hashlib.sha256(m.WORKER.read_bytes()).hexdigest();m.EXTENSION_SHA=hashlib.sha256(m.EXTENSION.read_bytes()).hexdigest()
    support=m.smoke();support.LOCK_ROOT=tmp_path/'lock';monkeypatch.setattr(m,'metadata',lambda:{'explicit_fixture':True})
    monkeypatch.setattr(m,'select_requests',requests);monkeypatch.setattr(m,'host_resources',lambda path:host(m))
    monkeypatch.setattr(m,'score_verified',lambda receipt,request,cwd:{'explicit_fixture_scoring':True,'confidence':None})
    weights=PROJECT.parent/'하네스 베트남/runtime-models/public-anomaly/wide_resnet50_2-9ba9bcbe.pth'
    actual_sha=support.sha;monkeypatch.setattr(support,'sha',lambda path:core.WEIGHT_SHA256 if Path(path)==weights else actual_sha(path))
    def snapshot():
        return {'gpu_uuid':support.GPU,'free_mib':9000,'total_mib':12282,'process_ids':[111],
            'process_inventory_complete':True,'device_memory_complete':True,'per_process_memory_complete':False,
            'per_process_memory_bytes':None,'process_type_known':False,'observed_monotonic':support.time.monotonic()}
    monkeypatch.setattr(support,'snapshot',snapshot);events=[]
    class Job:
        def __init__(self):self.evidence={'pid':12345,'process_created_filetime':555,'owner_sid':'explicit-fixture','process_group':'private_windows_job','job_assigned_before_resume':True};self.job=object();self.resumed=False
        def start(self,args,env,cwd,memory):
            assert memory==4096 and args[1:4]==['-I','-S','-B']
            manifest=json.loads((cwd/'manifest.json').read_bytes())
            for relative,expected in manifest['source_pins'].items():assert actual_sha(cwd/relative)==expected
            assert env['CUDA_VISIBLE_DEVICES']==support.GPU and env['CUBLAS_WORKSPACE_CONFIG']==':4096:8'
            self.cwd=cwd;self.request=json.loads((cwd/'request.json').read_bytes());p.validate_request_set(self.request);events.append('start')
        def resume(self):self.resumed=True;events.append('resume');support.write(self.cwd/'result.json',fake_result(m,self.request,self.cwd))
        def poll(self):return 0
        def cleanup(self):events.append('cleanup');return {'cleanup_verified':True,'remaining_processes':0}
    import mnc_harness.process_runner as runner
    import mnc_harness.local_gpu_job as owned
    monkeypatch.setattr(runner,'_WindowsJob',Job)
    monkeypatch.setattr(owned,'observe_job_members',lambda child:(owned.OwnedJobMember(12345,555,'explicit-fixture'),)+((owned.OwnedJobMember(23456,666,'explicit-fixture'),) if child.resumed else ()))
    monkeypatch.setattr(support,'own_controls',lambda child:events.append('controls') or {'cpu_count':4,'priority_class':'BELOW_NORMAL'})
    return m,support,Job,events


def test_real_main_all_inputs_sources_dispatch_cleanup_and_persistent_dedup(main_fixture):
    m,s,job,events=main_fixture;out=m.execute();receipt=s.parse(Path(out['path']).read_bytes())
    assert out['overall_verified'] is True and receipt['state']=='exposed_development_evaluated'
    assert events==['start','controls','resume','cleanup']
    assert len(receipt['observed_owned_members'])==2 and receipt['post_gpu']['all_observed_owned_pids_absent'] is True
    assert receipt['metrics']['value']['explicit_fixture_scoring'] is True
    with pytest.raises(ValueError,match='unchanged_attempt'):m.execute()
    assert len(events)==4


@pytest.mark.parametrize('reason',['new_gpu','host_ram','host_unknown','disk','timeout'])
def test_running_resource_or_unknown_stops_only_owned_job_and_retains_cleanup(main_fixture,monkeypatch,reason):
    m,s,job,events=main_fixture;original=s.snapshot;count=[]
    def snapshot():
        count.append(1);value=original()
        if reason=='new_gpu' and len(count)==3:value['process_ids']=[111,12345,23456,98765]
        return value
    monkeypatch.setattr(s,'snapshot',snapshot);monkeypatch.setattr(job,'poll',lambda self:None)
    calls=[]
    def resources(path):
        calls.append(1)
        if len(calls)>2:
            if reason=='host_ram':return host(m,3)
            if reason=='disk':return host(m,16,15)
            if reason=='host_unknown':return host(m)|{'available_ram_bytes':None}
        return host(m)
    monkeypatch.setattr(m,'host_resources',resources)
    if reason=='timeout':monkeypatch.setattr(p,'RUNTIME_SECONDS',0)
    out=m.execute();receipt=s.parse(Path(out['path']).read_bytes())
    assert out['overall_verified'] is False and receipt['cleanup_verified'] is True and receipt['remaining_processes']==0
    assert receipt['gpu_cleanup_verified'] is True and 'metrics' not in receipt and events[-1]=='cleanup'


def test_incomplete_raw_results_or_foreign_output_paths_reject(main_fixture):
    m,s,job,events=main_fixture;cwd=m.ROOT/'candidate';cwd.mkdir(parents=True);request=requests(cwd);value=fake_result(m,request,cwd)
    m.validate_result(value,request,cwd)
    for mutation in (lambda v:v.update(dev_count=174),lambda v:v['batches'].pop(),lambda v:v['batches'][0].update(path=str(cwd.parent/'foreign.json')),
                     lambda v:v.update(confidence=.9),lambda v:v['runtime_prepost']['after'].update(actual_all_file_sha256_verified=False)):
        changed=deepcopy(value);mutation(changed)
        with pytest.raises(ValueError):m.validate_result(changed,request,cwd)


def test_gt_scoring_refuses_missing_or_boolean_cleanup_even_for_valid_raw(main_fixture):
    m,s,job,events=main_fixture
    # Original implementation, not the explicit test scoring replacement.
    original=parent().score_verified
    for receipt in ({},{'overall_verified':True,'cleanup_verified':True,'remaining_processes':False,'gpu_cleanup_verified':True,
        'source_pins_unchanged':True,'inputs_and_python_unchanged':True,'exit_code':0}):
        with pytest.raises(ValueError,match='cleanup_before_gt'):original(receipt,{},m.ROOT)


def test_nonzero_cli_on_failed_or_unknown_result(monkeypatch,capsys):
    m=parent();monkeypatch.setattr(m.sys,'argv',['fixed','--execute']);monkeypatch.setattr(m,'execute',lambda:{'overall_verified':False})
    with pytest.raises(SystemExit) as error:m.main()
    assert error.value.code==1 and json.loads(capsys.readouterr().out)['overall_verified'] is False


def test_real_streaming_nn_operator_path_matches_squared_l2_without_numpy_or_torch(tmp_path,monkeypatch):
    """Execute the production loop with an explicit scalar tensor fixture.

    1,026 support rows crosses the actual1,024-row block boundary. Excluding
    image0 removes all1,024 matching rows; remaining distances exceed1.
    """
    import math
    class Vector:
        def __init__(self,values):self.values=list(values)
        def __len__(self):return len(self.values)
        def __getitem__(self,key):return Vector(self.values[key])
        def __setitem__(self,key,value):self.values[key]=value.values
    class Expanded:
        def __init__(self,rows):self.rows=rows
        def __sub__(self,other):return Difference(self.rows,other.rows)
    class Difference:
        def __init__(self,q,s):self.q,self.s=q,s
        def __pow__(self,power):assert power==2;return self
        def sum(self,dim):
            assert dim==-1
            return Distances([[math.fsum((a-b)**2 for a,b in zip(q,s)) for s in self.s] for q in self.q])
    class Distances:
        def __init__(self,rows):self.rows=rows
        def min(self,dim):assert dim==1;return SimpleNamespace(values=Vector(min(row) for row in self.rows))
    class Matrix:
        def __init__(self,rows):self.rows=rows
        def __len__(self):return len(self.rows)
        def __getitem__(self,key):
            if type(key) is tuple:return Expanded(self.rows)
            if type(key) is list:return Matrix([self.rows[i] for i in key])
            return Matrix(self.rows[key])
    class Buffer:
        def __init__(self,raw):self.raw=raw
        def reshape(self,a,b):
            assert a==-1 and b==1024
            values=struct.unpack('<%df'%(len(self.raw)//4),self.raw)
            return Matrix([values[i:i+b] for i in range(0,len(values),b)])
    fake_numpy=SimpleNamespace(frombuffer=lambda raw,dtype:Buffer(raw))
    monkeypatch.setitem(sys.modules,'numpy',fake_numpy)
    class Boolean:
        def __init__(self,value):self.value=value
        def all(self):return self
        def item(self):return self.value
    fake_torch=SimpleNamespace(float32='explicit_fp32',full=lambda shape,value,device:Vector([value]*shape[0]),
        tensor=lambda cpu,dtype,device:cpu,
        minimum=lambda left,right:Vector(min(a,b) for a,b in zip(left.values,right.values)),
        isfinite=lambda value:Boolean(all(math.isfinite(v) for v in value.values)))
    path=tmp_path/'bank.f32'
    with path.open('wb') as stream:
        for value,count in ((1.,1024),(4.,1),(5.,1)):
            raw=struct.pack('<1024f',*([value]*1024))
            for _ in range(count):stream.write(raw)
    selected=list(range(1024))+[1600,1601];levels=[1+i/8 for i in range(9)];query=Matrix([[v]*1024 for v in levels]);calls=[]
    all_support=p.nearest_from_bank(query,path,selected,torch=fake_torch,device='fixture',monitor=lambda:calls.append(1))
    excluded=p.nearest_from_bank(query,path,selected,torch=fake_torch,device='fixture',monitor=lambda:calls.append(1),excluded_image=0)
    assert all_support.values==[(v-1)**2*1024 for v in levels]
    assert excluded.values==[(v-4)**2*1024 for v in levels]
    assert len(calls)==22  #5support+10query, then5support+2nonemptyquery


def test_new_memory_limits_reduce_only_batch_working_set_and_preserve_threshold_math():
    from mnc_harness import patchcore_local_development as old
    assert (p.QUERY_ROWS,p.SUPPORT_ROWS)==(8,256)
    assert p.QUERY_ROWS*p.SUPPORT_ROWS*1024*4==8*1024**2
    assert 32*1024*1024*4//(p.QUERY_ROWS*p.SUPPORT_ROWS*1024*4)==16
    assert asdict(p.ThresholdRule())==asdict(old.ThresholdRule())
    import ast
    first=ast.parse((PROJECT/'mnc_harness/patchcore_local_development.py').read_bytes())
    second=ast.parse((PROJECT/'mnc_harness/patchcore_local_development_v2.py').read_bytes())
    functions=lambda tree:{n.name:ast.dump(n,include_attributes=False) for n in tree.body if isinstance(n,(ast.FunctionDef,ast.ClassDef))}
    a,b=functions(first),functions(second)
    assert set(a)==set(b)
    assert [name for name in a if a[name]!=b[name]]==['nearest_from_bank']


def test_cache_release_retains_global_peak_and_failure_reader_never_initializes_cuda():
    spec=importlib.util.spec_from_file_location('explicit_v2_worker',PROJECT/'tools/patchcore-local-development-worker-v2.py')
    worker=importlib.util.module_from_spec(spec);spec.loader.exec_module(worker)
    fake=SimpleNamespace(cuda=SimpleNamespace(is_initialized=lambda:False))
    assert worker.allocator_evidence(fake) is None
    fake.cuda=SimpleNamespace(is_initialized=lambda:True,memory_allocated=lambda _:10,memory_reserved=lambda _:20,
        max_memory_allocated=lambda _:100,max_memory_reserved=lambda _:200)
    assert worker.allocator_evidence(fake)=={'allocated_bytes':10,'reserved_bytes':20,'peak_allocated_bytes':100,'peak_reserved_bytes':200}
    tree=__import__('ast').parse((PROJECT/'tools/patchcore-local-development-worker-v2.py').read_bytes())
    calls=[n for n in __import__('ast').walk(tree) if isinstance(n,__import__('ast').Call)
        and isinstance(n.func,__import__('ast').Attribute) and n.func.attr=='reset_peak_memory_stats']
    assert len(calls)==1  # Startup only, no phase reset.


def test_wrong_block_or_reset_peak_metadata_fails_before_scoring(main_fixture):
    m,s,job,events=main_fixture;cwd=m.ROOT/'candidate';cwd.mkdir(parents=True);request=requests(cwd);value=fake_result(m,request,cwd)
    m.validate_result(value,request,cwd)
    for change in (lambda v:v.update(distance_block_shape=[32,1024]),
        lambda v:v['phase_memory']['after_bank_cache_release'].update(peak_allocated_bytes=50),
        lambda v:v['phase_memory']['after_bank_cache_release'].update(allocated_bytes=True)):
        changed=deepcopy(value);change(changed)
        with pytest.raises(ValueError):m.validate_result(changed,request,cwd)
