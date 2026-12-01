"""Pure adapter proof tests; no ML, OS worker or LAB execution."""
from pathlib import Path
from types import SimpleNamespace
import hashlib
import sys
import pytest
from mnc_harness import dinov3_L_train_contract_v1 as contract
from mnc_harness import dinov3_L_train_state_v1 as state

ROOT=Path(__file__).resolve().parents[1]
@pytest.fixture(scope='module')
def registered():
    manifest,groups=contract.load_training_inputs(ROOT)
    return contract.phase_plan(manifest['samples'],groups,'final')

def test_import_and_original_transport_derivative_are_inert(registered):
    path=ROOT/'mnc_harness/adapters/dfine_worker_v5.py'
    before=hashlib.sha256(path.read_bytes()).hexdigest()
    protocol=state.transport_namespace(path,registered,contract)
    assert before==state.PROTOCOL_SOURCE_SHA==hashlib.sha256(path.read_bytes()).hexdigest()
    assert all(name not in sys.modules for name in ('torch','torchvision','transformers'))
    protocol._checkpoint_counts({'epoch':0,'index':8},1,8)
    protocol._checkpoint_counts({'epoch':12,'index':0},6396,51084)
    assert protocol._precision_matches(protocol._precision_evidence()) is True
    for cursor,steps,forwards in (({'epoch':0,'index':7},1,7),({'epoch':12,'index':8},6397,51092),({'epoch':12,'index':0},6395,51084)):
        with pytest.raises(ValueError):protocol._checkpoint_counts(cursor,steps,forwards)

class Tensor:
    def __init__(self,dtype='float32',device='cpu',finite=True):self.dtype=dtype;self.device=SimpleNamespace(type=device);self.finite=finite

@pytest.fixture
def proof(registered):
    fp={'explicit_fake_typed_fingerprint':True}
    typed=SimpleNamespace(__file__=str(ROOT/'mnc_harness/dfine_checkpoint_migration.py'),fingerprint_state=lambda *args:fp)
    torch=SimpleNamespace(Tensor=Tensor,float32='float32',uint8='uint8',isfinite=lambda t:SimpleNamespace(all=lambda:t.finite))
    evidence={'candidate_id':state.CANDIDATE,'held_out_fold':None,'proposal_recipe_sha256':state.RECIPE_SHA,
        'DEV_labels_used':False,'backbone_optimizer_parameters':0,'optimizer_steps':1,'tile_forwards':8,'epochs_completed':0}
    value={'schema_version':1,'purpose':'DINOv3_supervised_head_training_resume_v1','candidate_id':state.CANDIDATE,
        'proposal_recipe_sha256':state.RECIPE_SHA,'backbone_sha256':state.BACKBONE_SHA,'schedule_sha256':registered['schedule_sha256'],
        'held_out_fold':None,'next_cursor':{'epoch':0,'visit_index':8},'head':{'head.weight':Tensor()},'optimizer':{},
        'python_rng':(),'torch_rng':Tensor('uint8'),'cuda_rng':[Tensor('uint8')],'evidence':evidence,'positive_images':[],
        'gradients_pending':False,'state_fingerprint':fp}
    return value,torch,typed

@pytest.mark.parametrize('bad',['DEV','backbone','wrong_schedule','pending_gradient','wrong_cursor','wrong_step','nonfinite_head','CUDA_head','backbone_tensor','missing_RNG','wrong_RNG_dtype','typed_mismatch'])
def test_wrong_phase_resume_or_uncommitted_state_is_rejected(registered,proof,bad):
    value,torch,typed=proof
    assert state.validate_state(value,registered,contract,torch,typed)['optimizer_steps']==1
    if bad=='DEV':value['evidence']['DEV_labels_used']=True
    elif bad=='backbone':value['backbone_sha256']='0'*64
    elif bad=='wrong_schedule':value['schedule_sha256']='0'*64
    elif bad=='pending_gradient':value['gradients_pending']=True
    elif bad=='wrong_cursor':value['next_cursor']['visit_index']=7
    elif bad=='wrong_step':value['evidence']['optimizer_steps']=2
    elif bad=='nonfinite_head':value['head']['head.weight'].finite=False
    elif bad=='CUDA_head':value['head']['head.weight'].device.type='cuda'
    elif bad=='backbone_tensor':value['head']['backbone.encoder.x']=Tensor()
    elif bad=='missing_RNG':value['cuda_rng']=[]
    elif bad=='wrong_RNG_dtype':value['cuda_rng']=[Tensor('float32')]
    elif bad=='typed_mismatch':value['state_fingerprint']={}
    with pytest.raises(ValueError):state.validate_state(value,registered,contract,torch,typed)

def test_completed_epoch12_finalization_never_calls_fit_or_optimizer(registered,proof):
    value,torch,typed=proof
    value['next_cursor']={'epoch':12,'visit_index':0};value['positive_images']=registered['selected_positive_ids']
    value['evidence'].update(optimizer_steps=6396,tile_forwards=51084,epochs_completed=12,positive_nonzero_regression_backward_microbatches=1)
    events=[];model=SimpleNamespace(_dinov3_candidate_id=state.CANDIDATE,_dinov3_backbone_sha256=state.BACKBONE_SHA)
    head=SimpleNamespace(_load_head_state=lambda actual,weights:events.append((actual,weights)),head_state=lambda actual:value['head'],
        state_fingerprint=lambda actual:{'explicit_fake_head_state':True},digest=contract.digest)
    result=state.finalize_completed_state(value,model,registered,contract,torch,typed,head)
    assert events==[(model,value['head'])] and result['optimizer_steps']==6396
    assert result['completed_checkpoint_finalized_without_optimizer_steps_or_cursor_rewind'] is True and result['fit_complete'] is True
    assert value['next_cursor']=={'epoch':12,'visit_index':0}

def test_partial_checkpoint_cannot_enter_completed_finalization(registered,proof):
    value,torch,typed=proof
    with pytest.raises(ValueError,match='completed_same_model_phase_required'):
        state.finalize_completed_state(value,None,registered,contract,torch,typed,None)

def test_no_unpinned_payload_scan_or_unbound_phase_selection(registered):
    class Protocol:
        def resolve_training_checkpoint(self,*args,**kwargs):raise AssertionError('no unpinned selection')
    head=SimpleNamespace(__file__=str(ROOT/'mnc_harness/dinov3_detection_candidate.py'))
    store=state.PhaseStore(ROOT,Protocol(),{},'1'*64,registered,contract,None,None,head)
    for pin in (None,'','0'):
        with pytest.raises(ValueError,match='explicit_previous_pointer_pin_required'):store.selected(expected_pointer_sha256=pin)

def test_exact_A5_publish_and_resolve_consume_normalized_index_cursor(registered,tmp_path,monkeypatch):
    """Only Linux filesystem seams are replaced; real publication/reader schema runs."""
    protocol=state.transport_namespace(ROOT/'mnc_harness/adapters/dfine_worker_v5.py',registered,contract)
    monkeypatch.setattr(protocol,'_checkpoint_checked',lambda path,**kwargs:Path(path).stat())
    monkeypatch.setattr(protocol,'_checkpoint_sync_directory',lambda path:None)
    monkeypatch.setattr(protocol,'_checkpoint_hash',lambda path:(hashlib.sha256(Path(path).read_bytes()).hexdigest(),Path(path).stat().st_size))
    def metadata_read(path,limit,expected=None):
        raw=Path(path).read_bytes();assert len(raw)<=limit
        assert expected is None or hashlib.sha256(raw).hexdigest()==expected
        return raw
    monkeypatch.setattr(protocol,'_checkpoint_read',metadata_read)
    monkeypatch.setattr(protocol.os,'O_NOFOLLOW',0,raising=False)
    monkeypatch.setattr(protocol.os,'O_NONBLOCK',0,raising=False)
    normalized=contract.validate_progress({'candidate_id':state.CANDIDATE,'optimizer_steps':1,'gradients_pending':False,
        'next_cursor':{'epoch':0,'visit_index':8}},registered)
    assert normalized['next_cursor']=={'epoch':0,'index':8}
    selected=protocol.publish_training_checkpoint(tmp_path,lambda stream:stream.write(b'explicit_non_model_cursor_schema_fixture'),
        binding={'explicit_fake_metadata_binding':True},settings_sha256='a'*64,cursor=normalized['next_cursor'],updates=1,exposures=8)
    restored=protocol.resolve_training_checkpoint(tmp_path/'latest.checkpoint.json',expected_binding={'explicit_fake_metadata_binding':True},
        expected_settings_sha256='a'*64,expected_pointer_sha256=selected['pointer_sha256'])
    assert selected['receipt']['cursor']==restored['receipt']['cursor']==normalized['next_cursor']
    assert restored['receipt']['updates']==1 and restored['receipt']['committed_exposures']==8
