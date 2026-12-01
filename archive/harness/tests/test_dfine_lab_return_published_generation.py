"""Metadata replay of completed CPU evidence only; no native, model or network."""
from copy import deepcopy
import hashlib,json,runpy,socket,subprocess
from pathlib import Path
from types import SimpleNamespace
import pytest

ROOT=Path(__file__).resolve().parents[1]
SOURCE=ROOT/'tools/qualify-lab-dfine-return-published-generation.py'


def module():return SimpleNamespace(**runpy.run_path(str(SOURCE)))


@pytest.fixture(scope='module')
def qualified():
    p=module();return p,p.prepare()


def test_default_never_qualifies_or_starts_ANY_work(capsys,monkeypatch):
    p=module();monkeypatch.setitem(p.main.__globals__,'qualify',lambda:pytest.fail('default must not qualify'))
    assert p.main([])==0 and json.loads(capsys.readouterr().out)['CPU_SSH_GPU_model_or_payload_work'] is False


def test_completed_frozen_CPU_is_800_while_strict819_failure_and_all_costs_remain(qualified):
    p,c=qualified;proof=p.proof(c);old=c['previous_context'];before={path:old['c'].read(path,pin) for path,pin in c['source_pins'].items()}
    assert proof['state']=='return_pressure_published800_CPU_and_cleanup_verified'
    cp=proof['durable_checkpoint'];assert (cp['updates'],cp['committed_exposures'],cp['cursor'])==(800,12680,{'epoch':12,'index':704})
    assert cp['sha256']==old['previous_checkpoint']['sha256'] and cp['pointer']!=old['previous_checkpoint']['pointer']
    assert proof['strict819_adapter_originally_qualified'] is False and c['failed_outer']['state']=='return_pressure_generation_not_qualified'
    assert proof['cpu_elapsed_wall_seconds']==463.41319155693054 and proof['cpu_stage_elapsed_wall_seconds']==454.71118903160095
    assert proof['failure_observations']['training']=={'directory_present':True,'failure_files':[],'numeric':None}
    assert proof['checkpoint_deserialized'] is proof['training_resume_authorized'] is proof['new_CPU_SSH_payload_or_GPU_work_performed'] is False
    p.unchanged(c);assert all(old['c'].read(path)==raw for path,raw in before.items())


def test_loss_is_provisional_and_unknown_partial_tail_is_not_zero(qualified):
    p,c=qualified;loss=p.proof(c)['loss_record']
    assert loss['observed_unsaved_optimizer_updates']==19 and loss['observed_committed_crop_delta']==294
    assert loss['observed_counts_are_provisional'] is True and loss['observation_basis']=='pinned_observation_without_original_journal_SHA'
    assert loss['journal_raw_hash_recorded'] is False and loss['observed_progress_is_checkpoint_qualification'] is False
    assert loss['partial_forward_or_accumulation_tail']=='unknown' and loss['discarded_exposure_completeness']=='unknown'
    assert loss['exact_total_discarded_exposures'] is None


@pytest.mark.parametrize('change',['outer_promoted','outer_code','cost','cleanup','receipt_raw','observed819','partial_as_exact'])
def test_changed_actual_context_cannot_promote_strict_failure_or_invent_new_generation(qualified,change):
    p,c=qualified;cpu=deepcopy(c['cpu_report']);failed=deepcopy(c['failed_outer']);observation=deepcopy(c['observation'])
    if change=='outer_promoted':failed['state']='return_pressure_generation_CPU819_and_cleanup_verified'
    elif change=='outer_code':failed['error_code']=None
    elif change=='cost':failed['cpu_elapsed_wall_seconds']=True
    elif change=='cleanup':cpu['cleanup_verified']=None
    elif change=='receipt_raw':cpu['post_exit_audit']['generation_recovery_receipt']['durable_checkpoint']['updates']=819
    elif change=='observed819':observation['last_optimizer_commit']['updates']=820
    else:observation['progress_is_not_qualification']=False
    with pytest.raises(ValueError):p.verify_completed(c['previous_context'],cpu,failed,observation)


def test_tiny_owned_metadata_publication_is_one_shot_and_has_independent_replay(qualified,tmp_path,monkeypatch):
    p,c=qualified;path=tmp_path/'qualification.json';monkeypatch.setitem(p.validate_success.__globals__,'OUTPUT',path)
    value={'schema_version':1,'purpose':'completed_CPU_published_generation_metadata_qualification_v1','proof':p.proof(c),
        'source_pins':c['source_pins'],'metadata_qualification_elapsed_wall_seconds':.01}
    path.write_bytes(p.canonical(value));result=p.validate_success(value,context=c)
    assert result['cpu_qualification_report']=={'path':str(path),'sha256':hashlib.sha256(path.read_bytes()).hexdigest()}
    changed=deepcopy(value);changed['proof']['loss_record']['exact_total_discarded_exposures']=294
    path.write_bytes(p.canonical(changed))
    with pytest.raises(ValueError):p.validate_success(changed,context=c)
    # Publication cannot overwrite a prior record or alter existing failure cost.
    monkeypatch.setitem(p.qualify.__globals__,'prepare',lambda:c)
    with pytest.raises(FileExistsError):p.qualify()


def test_real_prepare_replay_requires_no_payload_process_network_or_live_current_state(qualified,monkeypatch):
    p,c=qualified
    original=Path.read_bytes
    def safe_read(path):
        assert path.suffix!='.pth' and path.name not in ('dfine-backend-owner-v1.json','training-run.json')
        return original(path)
    monkeypatch.setattr(Path,'read_bytes',safe_read)
    monkeypatch.setattr(socket,'create_connection',lambda *a,**k:pytest.fail('no network'))
    old_socket=socket.socket
    class ClosedSocket(old_socket):
        def __init__(self,*a,**k):pytest.fail('no socket constructor')
    monkeypatch.setattr(socket,'socket',ClosedSocket)
    monkeypatch.setattr(subprocess,'run',lambda *a,**k:pytest.fail('no process'))
    old_popen=subprocess.Popen
    class ClosedPopen(old_popen):
        def __init__(self,*a,**k):pytest.fail('no process constructor')
    monkeypatch.setattr(subprocess,'Popen',ClosedPopen)
    new=p.prepare();assert p.proof(new)==p.proof(c)
