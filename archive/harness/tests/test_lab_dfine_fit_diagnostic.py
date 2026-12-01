"""Pure exception/parent contracts, with explicit fake functions only."""

import ast
from copy import deepcopy
from dataclasses import asdict
import importlib.util
import json
from pathlib import Path
import sys
from types import SimpleNamespace

import pytest


def load(name,path):
    spec=importlib.util.spec_from_file_location(name,Path(__file__).parents[1]/path)
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module);return module


worker=load('fixed_diagnostic_worker_fixture','tools/lab-dfine-fit-diagnostic.py')
parent=load('fixed_diagnostic_parent_fixture','tools/run-lab-dfine-fit-diagnostic.py')


@pytest.mark.parametrize('error,category,details',[
    (RuntimeError('CUDA out of memory secret-private-value'),'CudaOrHostOutOfMemory',{}),
    (RuntimeError('non-finite gradient secret-private-value'),'NonfiniteValueOrGradient',{}),
    (RuntimeError('modified by an inplace operation secret-private-value'),'AutogradInplace',{}),
    (RuntimeError('The size of tensor a (300) must match the size of tensor b (0)'),'ShapeMismatch',{'numeric_shapes':[[300],[0]]}),
    (TypeError("x() got an unexpected keyword argument 'weight_format'"),'OtherRuntimeException',{'unexpected_keyword_identifier':'weight_format'}),
    (TypeError("x() missing 1 required positional argument: 'targets'"),'OtherRuntimeException',{'missing_argument_identifiers':['targets']}),
    (AttributeError("'DFINE' object has no attribute 'decoder'"),'MissingAttribute',{'class_identifier':'DFINE','attribute_identifier':'decoder'}),
    (KeyError('loss_ddf'),'MissingKey',{'key_identifier':'loss_ddf'}),
    (KeyError('/private/credential.txt'),'MissingKey',{}),
    (ValueError('dfine_decoded_pixels_changed'),'ReviewedWorkerContractViolation',{}),
])
def test_finite_categories_and_structured_metadata_never_publish_raw_messages(error,category,details):
    result=worker.exception_diagnostic(error)
    assert result['exception_chain'][0]['category']==category
    assert result['exception_chain'][0]['details']==details
    assert 'secret-private-value' not in json.dumps(result) and '/private/credential.txt' not in json.dumps(result)
    assert result['raw_messages_saved'] is False and result['locals_saved'] is False


def test_exact_train_global_is_wrapped_without_changing_arguments_or_exception(tmp_path,monkeypatch):
    records=[];monkeypatch.setattr(worker,'publish',lambda folder,value:records.append(value))
    monkeypatch.setattr(worker,'runtime_supplement',lambda:{'state':'unavailable'})
    namespace={};code="""
calls=[]
error=TypeError("model() got an unexpected keyword argument 'targets'")
def train(args,*,probe):
    calls.append((args,probe))
    raise error
def main():
    try: return train('unchanged',probe=True)
    except Exception: return 1
"""
    exec(compile(code,str(worker.WORKER),'exec'),namespace)
    assert worker.invoke_fixed_train(namespace,tmp_path,{'purpose':'fixture'})==1
    assert namespace['calls']==[('unchanged',True)]
    result=records[-1];row=result['exception_chain'][0]
    assert result['state']=='exception_captured' and row['exception_type']=='TypeError'
    assert row['frames'][-1]['source']=='worker/dfine_worker.py' and row['frames'][-1]['function']=='train'
    assert records[-2]['state']=='exception_captured'  # Core exists before optional stats.
    assert 'raw_message' not in row


def test_chain_and_frames_are_bounded_and_unknown_paths_are_omitted():
    namespace={}
    exec(compile("def f(n):\n if n: return f(n-1)\n raise RuntimeError('private-path')",str(worker.ASSETS/'source/src/model.py'),'exec'),namespace)
    try:namespace['f'](40)
    except RuntimeError as error:result=worker.exception_diagnostic(error)
    row=result['exception_chain'][0]
    assert len(row['frames'])==24 and row['omitted_frame_count']>=17
    assert all(frame['source']=='official/src/model.py' for frame in row['frames'])
    assert str(worker.ASSETS) not in json.dumps(result)


def test_optional_stats_never_import_a_package_or_request_a_new_context(monkeypatch):
    monkeypatch.delitem(sys.modules,'torch',raising=False)
    assert worker.runtime_supplement()['state']=='unavailable'
    calls=[]
    fake=SimpleNamespace(__version__='2.9.1+cu128',version=SimpleNamespace(cuda='12.8'),cuda=SimpleNamespace(
        is_initialized=lambda:False,max_memory_allocated=lambda:pytest.fail('new context'),max_memory_reserved=lambda:pytest.fail('new context')))
    monkeypatch.setitem(sys.modules,'torch',fake)
    result=worker.runtime_supplement();assert result['new_cuda_context_requested'] is False and 'peak_allocated_bytes' not in result
    fake.cuda=SimpleNamespace(is_initialized=lambda:True,max_memory_allocated=lambda:123,max_memory_reserved=lambda:456)
    assert worker.runtime_supplement()['peak_reserved_bytes']==456


def test_default_wrapper_and_parent_are_inert_without_any_owned_metadata(tmp_path,monkeypatch,capsys):
    monkeypatch.setattr(sys,'argv',['lab-dfine-fit-diagnostic.py'])
    monkeypatch.setattr(worker,'verified_worker',lambda:pytest.fail('source execution'))
    assert worker.main()==0
    monkeypatch.setattr(parent,'QA',tmp_path/'qa')
    monkeypatch.setattr(parent.cuda,'connect',lambda:pytest.fail('SSH/credentials'))
    monkeypatch.setattr(parent.cuda,'read_json',lambda *a:pytest.fail('metadata read'))
    assert parent.main([])==0 and not (tmp_path/'qa').exists()


def diagnostic_audit():
    from test_lab_dfine_fit_v2_client import spec
    value=asdict(spec());cwd=value['cwd'];value['command']['entrypoint']=cwd+'/lab-dfine-fit-diagnostic.py'
    value['command']['entrypoint_sha256']=parent.DIAGNOSTIC_WRAPPER_SHA
    owned=parent.reconstruct_spec(value)
    body={'schema_version':1,'purpose':parent.DIAGNOSTIC_PURPOSE,'job_id':owned.job_id,
        'worker_path':str(parent.CORRECTION_ROOT)+'/code/mnc_harness/adapters/dfine_worker.py','worker_sha256':parent.WORKER_SHA,
        'diagnostic_only':True,'fit_promotion_allowed':False,'training_completed':False,'numeric_algorithm_modified':False,
        'raw_messages_saved':False,'locals_saved':False,'source_text_saved':False,'state':'exception_captured',
        'exception_chain':[{'exception_type':'TypeError','category':'OtherRuntimeException',
            'details':{'unexpected_keyword_identifier':'targets'},'frames':[{'source':'official/src/model.py','function':'forward','line':100}],
            'omitted_frame_count':1}],'chain_limit':3,'frames_per_exception_limit':24}
    return {'fit_diagnostic':{'value':body,'sha256':parent.cuda.fingerprint(body),'bytes':len(json.dumps(body))}},owned


@pytest.mark.parametrize('field,value',[('worker_sha256','0'*64),('fit_promotion_allowed',True),
    ('numeric_algorithm_modified',True),('diagnostic_only',False),('raw_messages_saved',True),('raw_message','private-secret')])
def test_diagnostic_gate_rejects_promotion_algorithm_changes_or_raw_data(field,value):
    audit,spec=diagnostic_audit();assert parent.diagnostic_verified(audit,spec)
    audit['fit_diagnostic']['value'][field]=value
    audit['fit_diagnostic']['sha256']=parent.cuda.fingerprint(audit['fit_diagnostic']['value'])
    assert parent.diagnostic_verified(audit,spec) is False


def test_parent_rejects_absolute_frame_traversal_and_arbitrary_detail_fields():
    for source in ('/etc/private.py','official/../../private.py'):
        audit,spec=diagnostic_audit();audit['fit_diagnostic']['value']['exception_chain'][0]['frames'][0]['source']=source
        audit['fit_diagnostic']['sha256']=parent.cuda.fingerprint(audit['fit_diagnostic']['value'])
        assert parent.diagnostic_verified(audit,spec) is False
    audit,spec=diagnostic_audit();audit['fit_diagnostic']['value']['exception_chain'][0]['details']['raw_message']='secret'
    audit['fit_diagnostic']['sha256']=parent.cuda.fingerprint(audit['fit_diagnostic']['value'])
    assert parent.diagnostic_verified(audit,spec) is False


def test_actual_failed83_origin_and_correction_gates_are_local_sha_linked():
    evidence=parent.corrected_failure_evidence()
    assert evidence['job_id']=='00000000-0000-4000-8000-7a9d73966109' and evidence['cleanup_verified'] is True
    assert evidence['report_sha256']=='9175f35adad396d565df294d8b7c3ccedaa717f292747bc55cfb72e4d5d2805c'
    assets=parent.asset_evidence(parent.completed_parent_report(parent.ASSET_SUCCESS,parent.PROJECT/'qa-output/lab-guard'),parent.fixed_plan())
    assert parent.correction_evidence(parent.completed_correction_report(),parent.correction_plan(),assets)['receipt_sha256'].startswith('26dd')


def test_same_diagnostic_cannot_repeat_even_if_previous_origin_report_sha_changes(tmp_path,monkeypatch):
    monkeypatch.setattr(parent,'QA',tmp_path)
    (tmp_path/'00000000-0000-4000-8000-bd7662a5eeb4.json').write_text(json.dumps({'execution_attempted':True,
        'attempt_signature':'old','diagnostic_wrapper_sha256':parent.DIAGNOSTIC_WRAPPER_SHA}))
    with pytest.raises(ValueError,match='same_diagnostic_already_attempted'):parent.reject_duplicate_attempt('new')


def test_remote_diagnostic_postread_is_owned_bounded_no_model_import_and_frozen_sources_preserved():
    tree=ast.parse('c="{}"\n'+parent.POST_AUDIT,feature_version=(3,10))
    imports={alias.name for node in ast.walk(tree) if isinstance(node,ast.Import) for alias in node.names}
    assert not imports&{'torch','torchvision','numpy'}
    assert "content(diagnostic_path,32768)" in parent.POST_AUDIT and "diagnostic_path=folder/'fit-diagnostic.json'" in parent.POST_AUDIT
    assert parent.cuda.hash_file(parent.DIAGNOSTIC_WRAPPER)==parent.DIAGNOSTIC_WRAPPER_SHA
    assert parent.cuda.hash_file(parent.PROJECT/'tools/run-lab-dfine-fit-v2.py')=='20a460a9d587ddbca97c8752bff47e4f14fb1a1f689783d32c8346327ee71d82'
    assert parent.cuda.hash_file(parent.PROJECT/'mnc_harness/adapters/dfine_worker_v2.py')==parent.WORKER_SHA
