"""Pure raw43/schema and real parent/fake native Job; no model/GPU/SSH."""
from copy import deepcopy
from contextlib import nullcontext
import ast
import hashlib
import importlib.util
import json
from pathlib import Path
import struct
from types import SimpleNamespace
from uuid import uuid4

import pytest

from mnc_harness import patchcore_cache_export as cache
from mnc_harness.local_operator_wire import canonical,digest
from mnc_harness.evaluation import FilePin

PROJECT=Path(__file__).resolve().parents[1]

def load(path,name):
    spec=importlib.util.spec_from_file_location(name,PROJECT/path);m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);return m

def request(cwd):
    return {'schema_version':1,'role':cache.ROLE,'samples':[
        {'sample_id':'%064x'%i,'image_path':str(cwd/'input'/('%064x.image'%i)),'image_sha256':'a'*64,
            'decoded_pixel_sha256':'b'*64,'width':2448,'height':2048} for i in range(43)],
        'model_binding':{k:('c'*64 if k!='dataset_manifest_sha256' else cache.DATASET_SHA) for k in cache.BINDING_FIELDS}}

def result(value,cwd):
    facts={'manifest_sha256':cache.RUNTIME_SHA,'file_count':17158,'bytes':4743630554,'actual_all_file_sha256_verified':True}
    return {'schema_version':1,'purpose':cache.PURPOSE,'role':cache.ROLE,'request_sha256':digest(value),
        'model_binding':value['model_binding'],'count':43,'batches':[{'path':str(cwd/'raw'/('batch-%02d.json'%i)),
            'sha256':'d'*64,'sample_ids':[r['sample_id'] for r in value['samples'][i*7:(i+1)*7]]} for i in range(7)],
        'precision':'FP32_no_autocast_no_TF32','allocator_fraction':.30,'peak_allocated_bytes':100,'peak_reserved_bytes':200,
        'elapsed_compute_seconds':1.,'runtime_prepost':{'before':facts,'after':facts},'confidence':None,'factory_qualified':False}

@pytest.mark.parametrize('mutation',['role','GT','count','duplicate','order','foreign_path','shape','dataset'])
def test_only_fixed43_label_free_TRAIN_research_role(tmp_path,mutation):
    cwd=tmp_path/str(uuid4());value=request(cwd);cache.validate_export_request(value)
    if mutation=='role':value['role']='OPERATOR_INPUTS_ONLY'
    elif mutation=='GT':value['samples'][0]['label']=1
    elif mutation=='count':value['samples'].pop()
    elif mutation=='duplicate':value['samples'][1]=deepcopy(value['samples'][0])
    elif mutation=='order':value['samples'].reverse()
    elif mutation=='foreign_path':value['samples'][0]['image_path']=str(tmp_path/'foreign.image')
    elif mutation=='shape':value['samples'][0]['width']=512
    else:value['model_binding']['dataset_manifest_sha256']='f'*64
    with pytest.raises(ValueError):cache.validate_export_request(value)

@pytest.mark.parametrize('mutation',['partial','runtime','boolcount','owned_path','confidence','precision'])
def test_master_result_requires43_seven_batches_runtime_and_raw_binding(tmp_path,mutation):
    cwd=tmp_path/str(uuid4());req=request(cwd);value=result(req,cwd);cache.validate_export_result(value,req,cwd)
    if mutation=='partial':value['batches'].pop()
    elif mutation=='runtime':value['runtime_prepost']['before']['actual_all_file_sha256_verified']=False
    elif mutation=='boolcount':value['count']=True
    elif mutation=='owned_path':value['batches'][0]['path']=str(tmp_path/'foreign.json')
    elif mutation=='confidence':value['confidence']=.9
    else:value['precision']='fp16'
    with pytest.raises(ValueError):cache.validate_export_result(value,req,cwd)

def test_research_integrity_does_not_call_operator_target_gate(monkeypatch):
    from mnc_harness import local_patchcore_operator as op
    called=[]
    monkeypatch.setattr(op,'verify_complete_development',lambda p:(called.append(p) or {'metrics':{'native_policy':'below_goal_fixture'}}))
    monkeypatch.setattr(op,'verify_public_pilot',lambda *_:(_ for _ in ()).throw(AssertionError('operator gate must stay separate')))
    pin=FilePin(path=PROJECT/'explicit-fixture-not-read.json',sha256='a'*64)
    actual=cache.verify_research_model(pin)
    assert called==[pin] and actual['metrics']['native_policy']=='below_goal_fixture'

def test_parent_default_inert_and_unregistered_no_model_or_process(monkeypatch,capsys):
    m=load('tools/run-patchcore-local-train-cache.py','inert_TRAIN43_parent')
    monkeypatch.setattr(m.sys,'argv',['run-patchcore-local-train-cache.py']);m.main()
    assert '--execute' in capsys.readouterr().out
    monkeypatch.setattr(m,'WORKER_SHA',None)
    with pytest.raises(ValueError,match='unregistered'):m.source_profile()

def test_raw_batch_keeps_FP32_cell8_and_no_probability(tmp_path):
    from mnc_harness.patchcore import SCORE_KIND
    req=request(tmp_path/str(uuid4()));row=req['samples'][0]
    raw={'schema_version':1,'recipe_sha256':req['model_binding']['recipe_sha256'],'bank_sha256':req['model_binding']['bank_sha256'],
        'source_labels_supplied_to_model':False,'score_kind':SCORE_KIND,'normalization':'none','samples':{
            row['sample_id']:{'image_sha256':row['image_sha256'],'image_score':1000.,'tile_scores':[1000.]*63,
                'score_grid':[[1000.]*306 for _ in range(256)]}}}
    cache.validate_export_batch(raw,[row],req['model_binding'])
    raw['samples'][row['sample_id']]['score_grid'][0][0]=float('nan')
    with pytest.raises(ValueError):cache.validate_export_batch(raw,[row],req['model_binding'])

@pytest.fixture
def dispatch(tmp_path,monkeypatch):
    helpers=load('tests/test_local_operator_provider.py','cache_operator_pure_helpers')
    executor,one,path,reg,proof,events,options=helpers.fake_executor.__wrapped__(tmp_path,monkeypatch)
    from mnc_harness import local_patchcore_operator as op
    import mnc_harness.process_runner as process
    import mnc_harness.patchcore as core
    m=load('tools/run-patchcore-local-train-cache.py','explicit_TRAIN43_parent_fixture')
    monkeypatch.setattr(m,'ROOT',tmp_path/'export-owned');monkeypatch.setattr(m,'PROJECT',op.PROJECT)
    monkeypatch.setattr(m,'full_parent',op.full_parent)
    contract_path=op.PROJECT/'mnc_harness/patchcore_cache_export.py';contract_path.write_bytes((PROJECT/'mnc_harness/patchcore_cache_export.py').read_bytes())
    original=executor.registration_pin;proof.update(_research_report_pin=original.model_dump(mode='json'),
        metrics={'binding':{'model_sha256':'5'*64,'inference_policy_sha256':'6'*64},'model_bundle':{'recipe_sha256':'7'*64}})
    row=SimpleNamespace(image_path=path.name,image_sha256=op.file_sha(path),decoded_pixel_sha256=one['samples'][0]['decoded_pixel_sha256'],
        width=2448,height=2048)
    rows=[(row,'%064x'%i) for i in range(43)]
    manifest=SimpleNamespace(image_root=path.parent)
    monkeypatch.setattr(m,'fixed_train43',lambda:(manifest,rows))
    sources=(FilePin(path=Path(m.__file__),sha256=op.file_sha(m.__file__)),)
    monkeypatch.setattr(m,'source_profile',lambda:sources)
    class Job:
        def __init__(self):self.job=1;self.calls=0;self.evidence={k:v for k,v in helpers.good_resource().items() if k in
            ('pid','process_created_filetime','owner_sid','job_assigned_before_resume','breakaway_allowed')};self.evidence['process_group']='private_windows_job'
        def start(self,args,env,cwd,memory):
            assert args[1:4]==['-I','-S','-B'] and memory==4096;events.append('TRAIN43_suspended_start')
            req=json.loads((cwd/'request.json').read_bytes());meta=json.loads((cwd/'manifest.json').read_bytes())
            assert req['role']==cache.ROLE and 'operator_context' not in req and len(req['samples'])==43
            for rel,sha in meta['source_pins'].items():assert op.file_sha(cwd/rel)==sha
            assert all(Path(r['image_path']).read_bytes()==path.read_bytes() for r in req['samples'])
            grid=[[10.]*306 for _ in range(256)];batches=[];(cwd/'raw').mkdir()
            for i in range(7):
                subset=req['samples'][i*7:(i+1)*7]
                raw={'schema_version':1,'recipe_sha256':req['model_binding']['recipe_sha256'],'bank_sha256':req['model_binding']['bank_sha256'],
                    'source_labels_supplied_to_model':False,'score_kind':core.SCORE_KIND,'normalization':'none','samples':{
                        r['sample_id']:{'image_sha256':r['image_sha256'],'image_score':10.,'tile_scores':[10.]*63,'score_grid':grid} for r in subset}}
                p=cwd/'raw'/('batch-%02d.json'%i);p.write_bytes(canonical(raw));batches.append({**op.pin(p),'sample_ids':[r['sample_id'] for r in subset]})
            out=result(req,cwd);out['batches']=batches;(cwd/'result.json').write_bytes(canonical(out))
        def resume(self):events.append('TRAIN43_resume')
        def poll(self):self.calls+=1;return None if self.calls==1 else options['exit']
        def cleanup(self):events.append('TRAIN43_cleanup');self.job=None;return {'cleanup_verified':options['cleanup'],'remaining_processes':0 if options['cleanup'] else 1}
    monkeypatch.setattr(process,'_WindowsJob',Job)
    _,_,req=m.select_request(original,proof,str(uuid4()))
    state=SimpleNamespace(registration_pin=original,last_receipt=None)
    return m,req,rows,manifest,proof,sources,state,events,options

def test_real_parent_native_fake_job_all43_sources_request_byte_codec_and_cleanup(dispatch):
    m,req,rows,manifest,proof,sources,state,events,options=dispatch
    actual=m._execute_owned(state,req,rows,SimpleNamespace(source_pins=sources,image_root=manifest.image_root),proof)
    assert actual['result']['count']==43 and len(actual['result']['batches'])==7
    assert events.index('TRAIN43_suspended_start')<events.index('TRAIN43_resume')<events.index('TRAIN43_cleanup')
    assert actual['request']['role']==cache.ROLE and actual['report']['overall_verified'] is True

def test_real_main_fake_job_all_inputs_manifest_dispatch_and_attempt_dedup(dispatch,monkeypatch,capsys):
    m,req,rows,manifest,proof,sources,state,events,options=dispatch
    monkeypatch.setattr(m,'verify_research_model',lambda _:proof)
    m.full_parent().smoke().execution_lock=nullcontext
    original=state.registration_pin
    monkeypatch.setattr(m.sys,'argv',[str(m.__file__),'--execute','--development-report',str(original.path),
        '--development-report-sha256',original.sha256]);m.main()
    assert json.loads(capsys.readouterr().out)['overall_verified'] is True
    first=json.loads((m.ROOT/'attempt-index.json').read_bytes())
    with pytest.raises(SystemExit) as error:m.main()
    assert error.value.code==1
    assert json.loads(capsys.readouterr().out)['error_code']=='patchcore_cache_unchanged_attempt_already_recorded'
    assert json.loads((m.ROOT/'attempt-index.json').read_bytes())==first
    assert events.count('TRAIN43_suspended_start')==1

@pytest.mark.parametrize('condition',['worker_error','cleanup_unknown'])
def test_real_parent_failure_always_cleans_and_never_qualifies(dispatch,condition):
    m,req,rows,manifest,proof,sources,state,events,options=dispatch
    if condition=='worker_error':options['exit']=1
    else:options['cleanup']=False
    with pytest.raises(ValueError):m._execute_owned(state,req,rows,SimpleNamespace(source_pins=sources,image_root=manifest.image_root),proof)
    assert events[-1]=='TRAIN43_cleanup' and op_read(state.last_receipt)['overall_verified'] is False

def op_read(pin):
    from mnc_harness.local_patchcore_operator import read_pin
    return read_pin(pin,8*1024**2)

def test_worker_preserves_same_frozen_feature_matrix_image_math_and_slim_imports():
    a=ast.parse((PROJECT/'tools/patchcore-local-operator-worker.py').read_bytes())
    b=ast.parse((PROJECT/'tools/patchcore-local-train-cache-worker.py').read_bytes())
    calls=lambda tree,name:[ast.dump(n,include_attributes=False) for n in ast.walk(tree)
        if isinstance(n,ast.Call) and isinstance(n.func,ast.Name) and n.func.id==name]
    for name in ('TiledFeatures','MatrixBank','image_raw'):assert calls(a,name)==calls(b,name)
    assignments=lambda tree:{ast.unparse(n.targets[0]):ast.dump(n.value,include_attributes=False) for n in ast.walk(tree)
        if isinstance(n,ast.Assign) and len(n.targets)==1 and ast.unparse(n.targets[0]).startswith('torch.backends.')}
    assert assignments(a)==assignments(b)
    for node in b.body:
        if isinstance(node,ast.Import):assert all(n.name not in ('torch','torchvision','numpy','PIL') for n in node.names)
    assert not any(isinstance(n,ast.Import) and any(x.name in ('pydantic','fastapi') for x in n.names) for n in ast.walk(b))

@pytest.fixture
def packed_origin(tmp_path,monkeypatch):
    """717 tiny scalar grids test byte derivation only, never actual model proof.

    Actual fixed-native/export/pilot admission is covered independently above;
    the trusted dataset/origin seam is explicitly replaced for this pure pack.
    """
    from mnc_harness import patchcore as core
    from mnc_harness import local_patchcore_operator as op
    from mnc_harness.comparison_cache_packaging import package_phase
    cwd=tmp_path/'full';(cwd/'bank').mkdir(parents=True)
    def p(path,value):
        path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes(canonical(value));return op.pin(path)
    rows=[{'sample_id':'%064x'%i,'image_sha256':hashlib.sha256(str(i).encode()).hexdigest(),'width':8,'height':8} for i in range(717)]
    members={'fit':rows[:499],'dev':rows[542:]}
    monkeypatch.setattr(core,'load_cohort',lambda *_:('explicit-fixture-manifest','explicit-fixture-records'))
    monkeypatch.setattr(core,'membership',lambda *_:members)
    spool=cwd/'bank/normal-score-grid.f32';spool.write_bytes(b''.join(struct.pack('<f',float(i)) for i in range(499)))
    threshold=p(cwd/'bank/threshold-evidence.json',{'normal_grid_spool_sha256':op.file_sha(spool)})
    def batches(selected,folder):
        out=[]
        for i in range(0,len(selected),7):
            group=selected[i:i+7];raw={'samples':{r['sample_id']:{'image_sha256':r['image_sha256'],'image_score':float(int(r['sample_id'],16)),
                'tile_scores':[float(int(r['sample_id'],16))]*63,'score_grid':[[float(int(r['sample_id'],16))]]} for r in group}}
            pin=p(folder/('batch-%02d.json'%(i//7)),raw)
            out.append({**pin,'sample_ids':[r['sample_id'] for r in group]})
        return out
    export={'request':{'samples':rows[499:542]},'result':{'batches':batches(rows[499:542],tmp_path/'export')}}
    dev_batches=batches(rows[542:],cwd/'dev')
    full_pin=p(tmp_path/'full.json',{'explicit_fixture':True});export_pin=p(tmp_path/'export.json',{'explicit_fixture':True})
    metrics={'model_bundle':{'explicit_fixture_model_sha256':'a'*64},'inference_policy':{'explicit_fixture':True},
        'native_policy':{'fixture_counts_only':True},'common_clean_dev':{'fixture_counts_only':True},
        'scoring_proof_sha256':'b'*64,'binding':{'model_sha256':'a'*64,'inference_policy_sha256':'c'*64}}
    model={'report':{'cwd':str(cwd),'result':{'value':{'batches':dev_batches}}},'threshold':threshold,'metrics':metrics}
    lineage={'model_bundle':metrics['model_bundle'],'inference_policy':metrics['inference_policy'],
        'development_report_sha256':full_pin['sha256'],'TRAIN43_export_report_sha256':export_pin['sha256'],
        'normal_grid_spool_sha256':op.file_sha(spool),'dataset_manifest_sha256':cache.DATASET_SHA}
    lineage_sha=digest(lineage);phases={}
    for role,selected in (('TRAIN',rows[:542]),('DEV',rows[542:])):
        descriptors={r['sample_id']:r for r in selected}
        phase=package_phase(tmp_path/role,role=role,descriptors=descriptors,
            grids=((r['sample_id'],struct.pack('<f',float(int(r['sample_id'],16)))) for r in selected),
            bank_scopes={r['sample_id']:('own_support_excluded' if int(r['sample_id'],16)<499 else 'frozen_full_bank') for r in selected},
            lineage_sha256=lineage_sha)
        phases[role]={'index':{'path':str(phase.index.path),'sha256':phase.index.sha256},
            'data':{'path':str(phase.data.path),'sha256':phase.data.sha256}}
    value={'phases':phases,'lineage':lineage,'lineage_sha256':lineage_sha,'development_report':full_pin,'export_report':export_pin}
    return value,model,export

def test_real_717_pack_bytes_derive_exactly_from_499_spool_43_export_and175_raw(packed_origin):
    value,model,export=packed_origin;actual=cache.verify_phase_derivation(value,{},model,export)
    assert actual['model_execution_and_cleanup_verified'] is True and actual['DEV_labels_in_exporter'] is False
    assert actual['development_report']==value['development_report']
    assert actual['baseline_metrics']['binding']==model['metrics']['binding']

@pytest.mark.parametrize('mutation',['rebased_grid','normal_scope','GT_in_index','missing_sample'])
def test_fully_rehashed_pack_mutations_cannot_change_actual_source_or_role(packed_origin,mutation):
    value,model,export=packed_origin;entry=value['phases']['TRAIN'];index_path=Path(entry['index']['path'])
    index=json.loads(index_path.read_bytes());identity=min(index['samples'])
    if mutation=='rebased_grid':
        data=Path(entry['data']['path']);raw=data.read_bytes();data.write_bytes(struct.pack('<f',999.)+raw[4:])
        entry['data']['sha256']=hashlib.sha256(data.read_bytes()).hexdigest();index['data_sha256']=entry['data']['sha256']
        index['samples'][identity]['sha256']=hashlib.sha256(struct.pack('<f',999.)).hexdigest()
    elif mutation=='normal_scope':index['samples'][identity]['bank_scope']='frozen_full_bank'
    elif mutation=='GT_in_index':index['samples'][identity]['label']=1
    else:del index['samples'][identity]
    index_path.write_bytes(canonical(index));entry['index']['sha256']=hashlib.sha256(index_path.read_bytes()).hexdigest()
    with pytest.raises(ValueError):cache.verify_phase_derivation(value,{},model,export)
