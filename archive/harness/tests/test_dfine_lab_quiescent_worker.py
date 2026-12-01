"""Frontend installation only; fake Torch/worker/pacer, no entrypoint call."""
import ast
from io import StringIO
from pathlib import Path
from types import SimpleNamespace

import pytest

from mnc_harness.adapters import dfine_lab_quiescent_worker as frontend

PROJECT=Path(__file__).resolve().parents[1]
MATH=('train','_forward_loss','_make_model','_criterion','_optimizer','_restore_checkpoint',
    '_save_checkpoint','_configure_fp32_runtime','_train_mode')


@pytest.fixture
def installed(tmp_path):
    output=tmp_path/'training';output.mkdir();events=[];torch=object();vision=object();classes=object()
    result=(torch,vision,classes);batch_result=object();originals={}
    def make_function(name):
        def untouched(*args,**kwargs):return (name,args,kwargs)
        return untouched
    worker=SimpleNamespace(**{name:make_function(name) for name in MATH})
    originals.update({name:getattr(worker,name) for name in MATH})
    def imports(*args,**kwargs):events.append(('import',args,kwargs));return result
    def batch(*args,**kwargs):events.append(('batch',args,kwargs));return batch_result
    def phase(value):events.append(('phase',value))
    def plain(value):return value
    worker._import_runtime=imports;worker._batch=batch;worker._set_phase=phase;worker.plain=plain
    def boundary(stage,**kwargs):events.append(('boundary',stage,kwargs));return False
    pacer=SimpleNamespace(boundary=boundary)
    state=frontend.install(worker,pacer,expected_torch=torch,output=output)
    return SimpleNamespace(worker=worker,pacer=pacer,state=state,events=events,torch=torch,result=result,
        batch_result=batch_result,output=output,originals=originals)


def test_original_math_objects_code_and_no_rng_operations_are_retained(installed):
    f=installed
    assert all(getattr(f.worker,name) is value for name,value in f.originals.items())
    assert f.state['unchanged']() is True and f.state['original_train_code'] is f.originals['train'].__code__
    assert f.state['math_functions_replaced'] is False and f.state['rng_calls_added'] is False
    assert f.state['initialization_cuda_transfers_have_hard_burst_bound'] is False
    assert f.events==[]


def test_import_delegates_same_objects_then_forces_initial_drained_gate(installed):
    f=installed;args=(object(),object());kw={'weights':object()}
    assert f.worker._import_runtime(*args,**kw) is f.result
    assert f.events==[('import',args,kw),('boundary','initializing',{'force':True})]


def test_changed_torch_namespace_cannot_open_initial_gate(tmp_path):
    worker=SimpleNamespace(**{name:(lambda:None) for name in MATH})
    worker._import_runtime=lambda:(object(),object(),object());worker._batch=lambda:None
    worker._set_phase=lambda value:None;worker.plain=lambda value:value;calls=[]
    frontend.install(worker,SimpleNamespace(boundary=lambda *a,**kw:calls.append((a,kw))),expected_torch=object(),output=tmp_path)
    with pytest.raises(ValueError,match='torch_namespace_changed'):worker._import_runtime()
    assert calls==[]


def test_batch_is_gated_before_cuda_preparation_with_same_args_and_result(installed):
    f=installed;args=(f.torch,object(),object());kw={'seed':42,'epoch':7,'index':144,'augment':True}
    assert f.worker._batch(*args,**kw) is f.batch_result
    assert f.events==[('boundary','training',{}),('batch',args,kw)]


@pytest.mark.parametrize('value',['training_forward_loss','training_backward','training_clip_gradient'])
def test_existing_phase_is_announced_before_gate_without_changing_value(installed,value):
    f=installed;f.worker._set_phase(value)
    assert f.events==[('phase',value),('boundary','training',{})]


def test_unrelated_phase_does_not_introduce_a_gate(installed):
    f=installed;f.worker._set_phase('checkpoint_saved')
    assert f.events==[('phase','checkpoint_saved')]


def test_progress_write_precedes_crop_boundary_and_returns_original_length():
    stream=StringIO();seen=[];raw='{"event":"crop_exposed","loss":1.25}\n'
    wrapper=frontend.ProgressStream(stream,lambda value:seen.append((value,stream.getvalue())))
    assert wrapper.write(raw)==len(raw)
    assert seen==[(raw,raw)] and wrapper.tell()==len(raw)


def test_only_own_output_progress_file_is_wrapped(installed,tmp_path):
    f=installed;wrapped=f.worker.plain(f.output)
    with (wrapped/'progress.jsonl').open('w',encoding='utf8') as stream:
        assert isinstance(stream,frontend.ProgressStream)
        stream.write('{"event":"attempt_started"}\n');stream.flush()
        assert f.events==[]
        stream.write('{"event":"crop_exposed","index":144}\n');stream.flush()
    assert f.events==[('boundary','training',{})]
    with (wrapped/'other.jsonl').open('w',encoding='utf8') as stream:
        assert not isinstance(stream,frontend.ProgressStream)
        stream.write('{"event":"crop_exposed"}\n')
    other=tmp_path/'unrelated';other.mkdir();assert f.worker.plain(other) is other
    with (f.worker.plain(other)/'progress.jsonl').open('w',encoding='utf8') as stream:
        assert not isinstance(stream,frontend.ProgressStream)
        stream.write('{"event":"crop_exposed"}\n')
    assert f.events==[('boundary','training',{})]


def test_gate_failure_preserves_already_written_progress_and_original_error(installed):
    f=installed;error=ValueError('explicit_fixture_gate_stale')
    def fail(*args,**kwargs):raise error
    f.pacer.boundary=fail;raw='{"event":"crop_exposed","index":144}\n'
    with pytest.raises(ValueError) as raised:
        with (f.worker.plain(f.output)/'progress.jsonl').open('w',encoding='utf8') as stream:stream.write(raw)
    assert raised.value is error and (f.output/'progress.jsonl').read_text(encoding='utf8')==raw
    assert f.state['unchanged']() is True


def function(path,name):
    tree=ast.parse(path.read_bytes());node=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name==name)
    return node


def test_frontend_accepts_actual_frozen_training_arguments_not_hypothetical_mode_flag():
    # Execute only the two reviewed argument-construction functions, without
    # importing their parent or connecting to any model/server runtime.
    fit_fn=function(PROJECT/'tools/run-lab-dfine-fit-v5.py','fit_arguments')
    fit_scope={'FP32_ROOT':'/tmp/mnc-harness-1015/assets/dfine-transaction-v6',
        'ASSET_ROOT':'/tmp/mnc-harness-1015/assets/dfine-train-seed42-v2'}
    exec(compile(ast.Module(body=[fit_fn],type_ignores=[]),'frozen_fit_argument_function','exec'),fit_scope)
    train_fn=function(PROJECT/'tools/run-lab-dfine-train-v5.py','training_arguments')
    train_scope={'fit':SimpleNamespace(fit_arguments=fit_scope['fit_arguments'])}
    exec(compile(ast.Module(body=[train_fn],type_ignores=[]),'frozen_train_argument_function','exec'),train_scope)
    args=train_scope['training_arguments']('/tmp/mnc-harness-1015/00000000-0000-4000-8000-11e594f48195',
        {'path':'/tmp/fit-receipt.json','sha256':'a'*64})
    assert args[:2]==('train','--assets') and '--mode' not in args
    run=function(Path(frontend.__file__),'run_entrypoint')
    condition=next(n for n in ast.walk(run) if isinstance(n,ast.Compare) and isinstance(n.left,ast.Subscript)
        and isinstance(n.left.value,ast.Attribute) and n.left.value.attr=='arguments')
    assert ast.literal_eval(condition.comparators[0])==args[:2]
