"""Explicit tiny byte/array/Job fixtures only: no model, GPU, network or server."""
from copy import deepcopy
from dataclasses import asdict
import hashlib
import importlib.util
import io
import json
from pathlib import Path
from types import SimpleNamespace
from uuid import uuid4

from fastapi.testclient import TestClient
from PIL import Image
import pytest

from mnc_harness.local_operator_wire import canonical,digest,validate_request,ROLE,OPERATOR_FAMILY
from mnc_harness import local_patchcore_operator as runtime
from mnc_harness.local_operator_provider import LocalModelProvider,LocalOperatorJournal
from mnc_harness.model_port import AnalysisOutput,ModelRegistration
from mnc_harness.contracts import Box,Finding
from mnc_harness.storage import Store,RevisionConflict
from mnc_harness.evaluation import FilePin

def image_bytes():
    out=io.BytesIO();Image.new('RGB',(2448,2048),(100,101,102)).save(out,format='PNG');return out.getvalue()

def request(root,image=None):
    image=image or image_bytes();job=str(uuid4())
    c={'job_id':job,'inspection_id':str(uuid4()),'expected_revision':1,'inspection_snapshot_sha256':'1'*64,
        'store_binding_sha256':'2'*64,'catalog_sha256':'3'*64,'registration_sha256':'4'*64,
        'model_id':'explicit-test-model','model_version':'5'*64,'inference_policy_sha256':'6'*64,'nonce':str(uuid4())}
    im={'image_sha256':hashlib.sha256(image).hexdigest(),'decoded_pixel_sha256':hashlib.sha256(b'RGB:2448x2048:'+Image.open(io.BytesIO(image)).tobytes()).hexdigest(),
        'width':2448,'height':2048};identity=digest({'context':c,'image':im})
    return {'schema_version':1,'role':ROLE,'operator_context':c,'samples':[{'sample_id':identity,
        'image_path':str(root/job/'input'/(identity+'.image')),**im}]}

@pytest.mark.parametrize('mutation',['role','label','shape','id','foreign_path','revision_bool'])
def test_operator_role_native_scope_and_no_label_lookup(tmp_path,mutation):
    value=request(tmp_path);validate_request(value)
    if mutation=='role':value['role']='DEV_INPUTS_ONLY'
    elif mutation=='label':value['samples'][0]['label']=True
    elif mutation=='shape':value['samples'][0]['width']=512
    elif mutation=='id':value['samples'][0]['sample_id']='f'*64
    elif mutation=='foreign_path':value['samples'][0]['image_path']=str(tmp_path/'other'/Path(value['samples'][0]['image_path']).name)
    else:value['operator_context']['expected_revision']=True
    with pytest.raises(ValueError):validate_request(value)

def test_native_projection_retains_unbounded_distance_and_never_fakes_probability(tmp_path):
    from mnc_harness.adapters.patchcore_operator import project
    from mnc_harness.patchcore_tiled import TiledRecipe
    from mnc_harness.patchcore import SCORE_KIND
    value=request(tmp_path);identity=value['samples'][0]['sample_id'];grid=[[0.]*306 for _ in range(256)]
    for y in range(10,15):
        for x in range(20,25):grid[y][x]=20.
    raw={'schema_version':1,'recipe_sha256':TiledRecipe(tile_size=512).fingerprint,'bank_sha256':'a'*64,
        'source_labels_supplied_to_model':False,'score_kind':SCORE_KIND,'normalization':'none',
        'samples':{identity:{'image_sha256':value['samples'][0]['image_sha256'],'image_score':300.,'tile_scores':[300.]*63,'score_grid':grid}}}
    before=canonical(raw);policy=SimpleNamespace(image_threshold=250.,region_threshold=10.,verify=lambda:{'rule':{'tile_size':512},'bank_sha256':'a'*64})
    model=ModelRegistration('explicit-test-model','5'*64,'fixture')
    output=project(raw,value,policy,bank_sha256='a'*64,model=model)
    assert len(output.findings)==1 and output.findings[0].defect_type=='other' and output.findings[0].confidence is None
    assert output.findings[0].box.x==pytest.approx(160/2448) and canonical(raw)==before
    policy.image_threshold=301.;output=project(raw,value,policy,bank_sha256='a'*64,model=model)
    assert output.findings==[]

class FixtureProvider:
    """Explicit Store transaction fixture; never claims an actual OS execution."""
    def __init__(self,root):self.runtime_root=root;self.last_receipt=None;self.mutation=None
    def admission(self):return {'model':ModelRegistration('fixture','5'*64,'fixture'),'registration_sha256':'4'*64,
        'policy_sha256':'6'*64,'catalog_sha256':'3'*64}
    def readiness(self):return {'ready':False}
    def execute(self,value,image_path):
        self.request=deepcopy(value);job=value['operator_context']['job_id'];folder=self.runtime_root/job;folder.mkdir(parents=True)
        receipt={'job_id':job,'request_sha256':digest(value),'cleanup_verified':True,'gpu_cleanup_verified':True,'remaining_processes':0}
        (folder/'receipt.json').write_bytes(canonical(receipt));self.last_receipt=runtime.pin(folder/'receipt.json')
        if self.mutation:self.mutation(value,image_path)
        return self.verify(self.last_receipt,value)
    def verify(self,receipt_pin,value):
        receipt=runtime.read_pin(receipt_pin)
        assert receipt['job_id']==value['operator_context']['job_id'] and receipt['request_sha256']==digest(value)
        return {'receipt':receipt,'receipt_pin':receipt_pin,'output':AnalysisOutput(model_id='fixture',model_version='5'*64,findings=[])}

@pytest.fixture
def product(tmp_path):
    store=Store(tmp_path/'store');image=image_bytes();record=store.create_inspection({'product_family':OPERATOR_FAMILY},image,'fixture.png',2448,2048)
    provider=FixtureProvider(tmp_path/'owned');journal=LocalOperatorJournal(store,provider,explicit_fixture=True)
    return store,record,provider,journal

def test_store_commits_only_pending_generic_result_and_retained_receipt_atomically(product):
    store,record,provider,journal=product
    assert journal.readiness()['ready'] is False  # Fixture can never enable a pilot.
    output=journal.analyze(record.id,1)
    assert (output.status,output.review_decision,output.revision)==('analyzed','pending',2)
    assert output.findings==[] and output.reviewer is None
    receipt=journal.history_receipts(record.id)[0]
    assert receipt['role']==ROLE and receipt['confidence'] is None and receipt['factory_qualified'] is False
    assert receipt['snapshot_sha256']==digest(output.model_dump(mode='json'))
    Path(receipt['execution_receipt']['path']).write_bytes(b'{}')
    with pytest.raises(ValueError):journal.history_receipts(record.id)

def test_revision_race_keeps_operator_review_and_never_commits_stale_result(product):
    store,record,provider,journal=product
    provider.mutation=lambda *_:store.replace_analysis(record.id,1,[],'other','other')
    with pytest.raises(RevisionConflict):journal.analyze(record.id,1)
    assert store.get_inspection(record.id).model_id=='other' and journal.history_receipts(record.id)==[]
    with store._connection() as c:
        assert c.execute('SELECT state FROM local_operator_state').fetchone()['state']=='idle'

def test_image_race_and_unknown_cleanup_hold_without_operator_normal_result(product):
    store,record,provider,journal=product
    def mutate(_request,path):
        path.write_bytes(b'changed');Path(provider.last_receipt['path']).write_bytes(b'{}')
    provider.mutation=mutate
    with pytest.raises(ValueError):journal.analyze(record.id,1)
    assert store.get_inspection(record.id).status=='registered' and journal.history_receipts(record.id)==[]
    with store._connection() as c:
        assert c.execute('SELECT state FROM local_operator_state').fetchone()['state']=='blocked'
    with pytest.raises(ValueError):journal.analyze(record.id,1)

def test_production_rejects_fixture_provider_and_unregistered_executor(tmp_path):
    with pytest.raises(ValueError):LocalOperatorJournal(Store(tmp_path/'store'),FixtureProvider(tmp_path/'owned'))
    assert LocalModelProvider().readiness()['ready'] is False
    provider=LocalModelProvider();provider.executor=SimpleNamespace(readiness=lambda:{'ready':True})
    with pytest.raises(ValueError):provider.readiness()

def test_new_concrete_api_default_closed_existing_KO_VI_workflow(tmp_path):
    from mnc_harness.local_operator_api import create_app
    with TestClient(create_app(tmp_path/'api')) as client:
        config=client.get('/api/config').json()
        assert config['execution']=={'inference':False,'research':False,'lab':False}
        assert config['languages']==['ko','vi'] and config['local_model']['ready'] is False
        response=client.post('/api/inspections',data={'product_family':'bracket'},files={'file':('fixture.png',image_bytes(),'image/png')})
        assert response.status_code==201;record=response.json()
        assert client.post('/api/inspections/'+record['id']+'/analyze').status_code==423
        for language in ('ko','vi'):
            report=client.get('/api/inspections/'+record['id']+'/report?lang='+language)
            assert report.status_code==200 and '<span class="confidence">' not in report.text

def good_resource():
    return {'job_assigned_before_resume':True,'breakaway_allowed':False,'memory_limit_mb':4096,'max_cpu_threads':4,
        'timeout_seconds':300,'allocator_fraction':.30,'pid':11,'process_created_filetime':22,'owner_sid':'S-fixture',
        'controls':{'cpu_affinity_mask':15,'cpu_count':4,'priority_class':'BELOW_NORMAL','priority_class_value':0x4000},
        'observed_owned_members':[{'pid':11,'process_created_filetime':22,'owner_sid':'S-fixture'}],
        'post_gpu':{'process_inventory_complete':True,'device_memory_complete':True,'other_gpu_idle_claimed':False,'per_process_memory_bytes':None}}

@pytest.mark.parametrize('mutation',['suspend','cpu','ram','unknownGPU','missingLeader','foreignSID','duplicate','probability'])
def test_native_resource_proof_rejects_unknown_and_weakened_controls(mutation):
    value=good_resource();runtime.verify_resource_receipt(value)
    if mutation=='suspend':value['job_assigned_before_resume']=False
    elif mutation=='cpu':value['controls']['cpu_affinity_mask']=255
    elif mutation=='ram':value['memory_limit_mb']=8192
    elif mutation=='unknownGPU':value['post_gpu']['process_inventory_complete']=False
    elif mutation=='missingLeader':value['pid']=99
    elif mutation=='foreignSID':value['observed_owned_members'][0]['owner_sid']='foreign'
    elif mutation=='duplicate':value['observed_owned_members']*=2
    else:value['allocator_fraction']=True
    with pytest.raises(ValueError):runtime.verify_resource_receipt(value)

def test_frozen_rescorer_prefix_is_same_math_without_publish_side_effects():
    parent=runtime.full_parent();function=runtime.readonly_rescorer(parent)
    import ast,inspect
    tree=ast.parse(inspect.getsource(parent.score_verified));original=tree.body[0]
    cut=next(i for i,n in enumerate(original.body) if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='cleanup_path' for t in n.targets))
    assert function.__code__.co_argcount==4
    assert 'write' not in function.__code__.co_names
    assert 'score_complete_dev' in function.__code__.co_names and 'verify_sampling_plan' in function.__code__.co_names
    assert cut>10

def test_worker_and_default_entrypoint_import_no_ML_or_start_process(tmp_path):
    import sys
    project=Path(__file__).resolve().parents[1]
    spec=importlib.util.spec_from_file_location('inert_local_operator_worker',project/'tools/patchcore-local-operator-worker.py')
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    value={'photo':'통합 하네스'};file=tmp_path/'value.json';module.write(file,value)
    assert file.read_bytes()==canonical(value) and module.sha(file)==digest(value)
    assert not {'torch','torchvision'}&set(sys.modules)

def cohort(tp,positive,gt,fp=2):
    ratio=lambda a,b:a/b if b else None;negative=122;fn=positive-tp
    return {'complete':True,'missing_sample_ids':[],'engine_errors':{},
        'counts':{'expected_samples':positive+negative,'completed_samples':positive+negative,'positive_images':positive,
            'negative_images':negative,'ground_truth_instances':gt,'tp':tp,'fn':fn,'fp':fp,'tn':negative-fp,
            'matched_instances':0,'predicted_boxes':0},
        'metrics':{'image_recall':tp/positive,'normal_image_fpr':fp/negative,'image_precision':ratio(tp,tp+fp),
            'image_f1':ratio(2*tp,2*tp+fp+fn),'balanced_accuracy':(tp/positive+1-fp/negative)/2,
            'location_recall':0.,'box_precision':None,'image_location_hit_recall':0.,
            'per_source_class_location_recall':[{'source_class':0,'matched':0,'total':gt,'recall':0.}]}}

@pytest.mark.parametrize('mutation',['full_recall','clean_recall','FPR','false_rate','incomplete','normal_subset'])
def test_both_native_public_targets_and_exact_exposed_denominators_required(mutation):
    value={'native_policy':cohort(51,53,93),'common_clean_dev':{'native_policy':cohort(34,35,59)}}
    assessed=runtime.assess_native_targets(value)
    assert assessed['release_qualified'] is False and assessed['confidence'] is None
    if mutation=='full_recall':value['native_policy']=cohort(50,53,93)
    elif mutation=='clean_recall':value['common_clean_dev']['native_policy']=cohort(33,35,59)
    elif mutation=='FPR':value['native_policy']=cohort(51,53,93,3)
    elif mutation=='false_rate':value['native_policy']['metrics']['image_recall']=1.
    elif mutation=='normal_subset':value['common_clean_dev']['native_policy']=cohort(34,35,59,1)
    else:value['native_policy']['complete']=False
    with pytest.raises(ValueError):runtime.assess_native_targets(value)

def test_public_authority_rejects_rehashed_failure_before_scorer_or_dispatch(tmp_path,monkeypatch):
    parent=SimpleNamespace(ROOT=tmp_path/'full',smoke=lambda:None,profile=lambda:{'explicit_fixture':True})
    monkeypatch.setattr(runtime,'full_parent',lambda:parent)
    job=str(uuid4());value={'job_id':job,'cwd':str(parent.ROOT/job),'parent_source_sha256':runtime.FULL_PARENT_SHA,
        'state':'exposed_development_evaluated','overall_verified':True,'cleanup_verified':False}
    path=tmp_path/'forged.json';path.write_bytes(canonical(value))
    with pytest.raises(ValueError,match='actual_full_public_execution'):runtime.verify_public_pilot(runtime.pin(path))

def test_registration_qualifies_once_repeated_readiness_never_rescores_175_or_hashes_674_photos(tmp_path,monkeypatch):
    project=tmp_path/'project';cwd=project/'full'/str(uuid4());cwd.mkdir(parents=True)
    def make(path,value):
        path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes(canonical(value));return runtime.pin(path)
    public=make(project/'public-report.json',{'explicit_fixture':True})
    metrics_pin=make(cwd/'development-metrics.json',{});result_pin=make(cwd/'result.json',{})
    report={'cwd':str(cwd),'result':{**result_pin,'value':{'batches':[]}},'metrics':metrics_pin}
    model=ModelRegistration('fixture','5'*64,'fixture')
    proof={'report':report,'metrics':{'binding':{'inference_policy_sha256':'6'*64}},'model':model,
        'bank_manifest':make(cwd/'bank/bank-manifest.json',{}),'bank_payload':make(cwd/'bank/bank.f32',{}),
        'threshold':make(cwd/'bank/threshold-evidence.json',{})}
    for path in (cwd/'request.json',cwd/'scoring-proof.json',cwd/'cleanup-evidence.json',cwd/'sampling-plan.jsonl',
            cwd/'bank/normal-score-grid.f32',project/'configs/data/solidair-surface-v1.manifest.json',
            project/'configs/data/solidair-surface-v1.records.json',project/'configs/comparison/common-clean-dev.json',project/'full-source.py'):
        make(path,{})
    parent=SimpleNamespace(profile=lambda:{'source_pins':{}},SCORING_SOURCES={})
    monkeypatch.setattr(runtime,'PROJECT',project);monkeypatch.setattr(runtime,'FULL_PARENT',project/'full-source.py')
    monkeypatch.setattr(runtime,'full_parent',lambda:parent)
    monkeypatch.setattr(runtime,'verify_registration_sources',lambda _: {})
    calls=[]
    def pilot(_):
        calls.append('full175_replay')
        if (cwd/'sampling-plan.jsonl').read_bytes()!=canonical({}):raise ValueError('fixture_retained_sampling_changed')
        return deepcopy(proof)
    monkeypatch.setattr(runtime,'verify_public_pilot',pilot)
    value=runtime.LocalPatchcoreRegistration(FilePin(**public),(),model.model_id,model.model_version,'6'*64)
    regpin=make(project/'registration.json',runtime.registration_dict(value))
    executor=runtime.LocalPatchcorePhotoExecutor(regpin)
    for _ in range(5):assert executor.readiness()['ready'] is True
    assert calls==['full175_replay']
    # The cached closure excludes674 photo paths, and uses no images/GT on polls.
    assert len(executor._qualification.dependencies)<25
    (cwd/'sampling-plan.jsonl').write_bytes(b'changed')
    assert executor.readiness()['ready'] is False and calls==['full175_replay','full175_replay']
    assert executor._qualification is None

@pytest.fixture
def fake_executor(tmp_path,monkeypatch):
    """Real parent launch path; only private Job/telemetry and pilot replaced."""
    import mnc_harness.process_runner as process
    import mnc_harness.local_gpu_job as native
    import mnc_harness.patchcore as core
    actual_project=Path(__file__).resolve().parents[1];project=tmp_path/'project';project.mkdir()
    for relative in ('mnc_harness/local_operator_wire.py','mnc_harness/__init__.py'):
        path=project/relative;path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes((actual_project/relative).read_bytes())
    weights=project.parent/'하네스 베트남/runtime-models/public-anomaly/wide_resnet50_2-9ba9bcbe.pth'
    weights.parent.mkdir(parents=True);weights.write_bytes(b'explicit fixture weights never loaded')
    monkeypatch.setattr(core,'WEIGHT_SHA256',runtime.file_sha(weights))
    monkeypatch.setattr(runtime,'PROJECT',project);monkeypatch.setattr(runtime,'ROOT',tmp_path/'owned')
    registration_file=project/'registration.json';registration_file.write_bytes(b'{}')
    executor=runtime.LocalPatchcorePhotoExecutor(runtime.pin(registration_file))
    source_pin=FilePin(path=Path(runtime.__file__),sha256=runtime.file_sha(runtime.__file__))
    reg=SimpleNamespace(source_pins=(source_pin,),model_id='explicit-test-model',model_version='5'*64,inference_policy_sha256='6'*64)
    proof={'model':ModelRegistration('explicit-test-model','5'*64,'fixture')}
    for key in ('bank_manifest','bank_payload','threshold'):
        path=project/(key+'.json');path.write_bytes(b'{}');proof[key]=runtime.pin(path)
    monkeypatch.setattr(executor,'registration',lambda:(reg,proof))
    output=AnalysisOutput(model_id=reg.model_id,model_version=reg.model_version,findings=[])
    monkeypatch.setattr(runtime,'validate_result',lambda *args:output)
    events=[];options={'exit':0,'cleanup':True,'monitor_failure':False,'GPU_absence':True}
    def raw(path,limit=2*1024**2,expected=None):
        data=Path(path).read_bytes();assert len(data)<=limit
        if expected is not None:assert hashlib.sha256(data).hexdigest()==expected
        return data
    def write(path,value):Path(path).write_bytes(canonical(value))
    snapshot=lambda:{'process_ids':[] if options['GPU_absence'] else [11],'free_mib':10500}
    def monitor(*args):
        events.append('monitor')
        if options['monitor_failure']:raise ValueError('local_operator_fixture_resource_stop')
    smoke=SimpleNamespace(PYTHON=Path(__file__),PYTHON_SHA=runtime.file_sha(__file__),ENV=project/'env',GPU='GPU-fixture',
        RUNTIME=project/'runtime.json',RUNTIME_SHA='a'*64,PROBE=actual_project/'tools/patchcore-local-feature-probe.py',
        raw=raw,write=write,environment=lambda _: {},snapshot=snapshot,checked_snapshot=lambda x:x,
        own_controls=lambda _:good_resource()['controls'],admit_baseline=lambda a,b:b,monitor_resources=monitor)
    parent=SimpleNamespace(smoke=lambda:smoke,profile=lambda:{'source_pins':{'mnc_harness/__init__.py':runtime.file_sha(project/'mnc_harness/__init__.py')}},
        host_resources=lambda _: {},check_host=lambda *a,**k:{})
    monkeypatch.setattr(runtime,'full_parent',lambda:parent)
    class Job:
        def __init__(self):self.job=1;self.calls=0;self.evidence={k:v for k,v in good_resource().items() if k in
            ('pid','process_created_filetime','owner_sid','job_assigned_before_resume','breakaway_allowed')}
        def start(self,args,env,cwd,memory):
            events.append('suspended_start');assert args[1:4]==['-I','-S','-B'] and memory==4096
            self.cwd=cwd;self.evidence['process_group']='private_windows_job'
            req=json.loads((cwd/'request.json').read_bytes());manifest=json.loads((cwd/'manifest.json').read_bytes())
            assert digest(req)==manifest['request_sha256']
            for relative,expected in manifest['source_pins'].items():assert runtime.file_sha(cwd/relative)==expected
            assert Path(req['samples'][0]['image_path']).read_bytes()==image_bytes()
            (cwd/'result.json').write_bytes(canonical({'explicit_fixture_result':True}))
        def resume(self):events.append('resume')
        def poll(self):
            self.calls+=1
            if options['monitor_failure']:return None
            return None if self.calls==1 else options['exit']
        def cleanup(self):events.append('cleanup');self.job=None;return {'cleanup_verified':options['cleanup'],'remaining_processes':0 if options['cleanup'] else 1}
    monkeypatch.setattr(process,'_WindowsJob',Job)
    monkeypatch.setattr(native,'observe_job_members',lambda _:(native.OwnedJobMember(11,22,'S-fixture'),))
    r=request(runtime.ROOT);r['operator_context']['registration_sha256']=executor.registration_pin.sha256
    image={k:r['samples'][0][k] for k in ('image_sha256','decoded_pixel_sha256','width','height')}
    identity=digest({'context':r['operator_context'],'image':image});r['samples'][0].update(sample_id=identity,
        image_path=str(runtime.ROOT/r['operator_context']['job_id']/'input'/(identity+'.image')))
    path=project/'input.png';path.write_bytes(image_bytes())
    return executor,r,path,reg,proof,events,options

def test_real_concrete_parent_fake_job_dispatch_sources_and_retained_verification(fake_executor):
    executor,value,path,reg,proof,events,options=fake_executor
    result=executor._execute_owned(value,path,reg,proof)
    assert result['output'].findings==[] and events.index('suspended_start')<events.index('resume')<events.index('cleanup')
    assert result['receipt']['cleanup_verified'] is True and result['receipt']['post_gpu']['all_observed_owned_pids_absent'] is True
    assert runtime.read_pin(executor.last_receipt)['request_sha256']==digest(value)

@pytest.mark.parametrize('condition',['worker_error','cleanup_unknown','new_GPU_client','owned_GPU_remains'])
def test_real_parent_failure_never_projects_and_always_cleans_private_job(fake_executor,condition):
    executor,value,path,reg,proof,events,options=fake_executor
    if condition=='worker_error':options['exit']=1
    elif condition=='cleanup_unknown':options['cleanup']=False
    elif condition=='new_GPU_client':options['monitor_failure']=True
    else:options['GPU_absence']=False
    with pytest.raises(ValueError):executor._execute_owned(value,path,reg,proof)
    receipt=runtime.read_pin(executor.last_receipt)
    assert receipt['overall_verified'] is False and events[-1]=='cleanup'
