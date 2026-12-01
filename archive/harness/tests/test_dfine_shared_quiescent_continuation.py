"""Metadata/source fixtures only; no Torch/SSH/model/process execution."""
from copy import deepcopy
import hashlib
import importlib.util
import json
from pathlib import Path
import sys
from types import SimpleNamespace
from uuid import uuid4

import pytest

from mnc_harness import dfine_shared_quiescent_continuation as r

ROOT=Path(__file__).resolve().parents[1]


def test_actual450_cpu_receipt_and_old_original_are_kept_distinct():
    proof=r.recovery(ROOT)
    assert proof['durable_checkpoint']['updates']==450 and proof['durable_checkpoint']['committed_exposures']==7130
    assert proof['durable_checkpoint']['cursor']=={'epoch':7,'index':144}
    assert r.digest(proof['report_raw'])==r.CPU450_SHA
    assert proof['report']['gpu_used'] is False and proof['report']['checkpoint_deserialized'] is False
    assert proof['original_report']['cleanup_verified'] is True
    assert proof['original_report']['spec']['guardian_sha256']!=r.GUARD_SHA
    assert proof['receipt']['positive_resource_cause_observed'] is False


@pytest.mark.parametrize('mutation',['remove_attempt','gpu_cost','normal_cpu_cost','workflow_state'])
def test_same_run_four_rows_all_costs_and_old_wait_cannot_be_reset(mutation):
    value=json.loads(r.read(ROOT,r.HISTORY,r.HISTORY_SHA));r.validate_history(ROOT,value)
    if mutation=='remove_attempt':value['attempts'].pop(0)
    elif mutation=='gpu_cost':value['attempts'][2]['elapsed_wall_seconds']=0
    elif mutation=='normal_cpu_cost':value['normal_deadline_recoveries'][0]['protected_cpu_elapsed_wall_seconds']=0
    else:
        key=next(k for k,v in value['resource_yield_workflows'].items() if v['state']=='awaiting_observability_adapter_registration')
        value['resource_yield_workflows'][key]['state']='ready_for_successor_claim'
    with pytest.raises(ValueError):r.validate_history(ROOT,value)


def test_new_successor_reuses_cpu450_and_keeps_original_workflow_without_running_cpu():
    profile={'warmup_report':{'path':'explicit-fixture.json','sha256':'b'*64}}
    job=str(uuid4());value=r.pending_recovery(ROOT,job,profile)
    assert value['successor_intent']['job_id']==job
    assert value['successor_intent']['cpu_report']['sha256']==r.CPU450_SHA
    assert value['status']['active_protected_job_id'] is None
    assert value['status']['reused_completed_cpu_proof'] is True and value['status']['old_workflow_state_unchanged'] is True
    assert type(value['status']['yield_id']) is str and len(value['status']['yield_id'])==64
    assert value['successor_intent']['durable_checkpoint']==value['receipt']['durable_checkpoint']


def test_source_patch_retains_exact_original_train_and_only_adds_owned_profile_slot():
    raw=r.read(ROOT,r.CORE,r.CORE_SHA);patched=r.patch_run_chunk(raw)
    assert "quiescence_profile_pin=(cwd+'/quiescence-profile.json'" in patched
    assert "selected=select_training_gpu(preflight,policy,evidence)" in patched
    assert 'verify_fresh_gpu_observation(preflight,policy,selected)' in patched
    assert patched.index('ledger.reserve(job,index)')<patched.index('client=cuda.connect()')
    assert 'for name,raw in runtime_uploads.items():upload(name,raw)' in patched
    assert r.PURPOSE in patched


def test_explicit_new_predecessor_does_not_claim_per_pid_sample_resolution():
    value=r.pending_recovery(ROOT,str(uuid4()),{'warmup_report':{'path':'fixture','sha256':'a'*64}})
    evidence={'binding':value['durable_checkpoint']['binding'],'registration':value['original_report']['runtime_registration']}
    prior,docs=r.predecessor(ROOT,value,str(uuid4()),evidence,{'warmup_report':{'path':'fixture','sha256':'a'*64}})
    assert prior['purpose']==r.PURPOSE and prior['per_process_sm_observation_resolved'] is False
    assert prior['positive_resource_cause_observed'] is False
    assert prior['gpu_sharing_observation_method']=='selected_aggregate_cuda_drained_quiet_windows_v2'
    assert prior['gpu_admission_report']==prior['gpu_warmup_report']
    assert prior['legacy_gpu_admission_field_contains']=='quiescent_warmup_proof_not_per_pid_resolution'
    assert prior['original_claim']=={k:value['original_report']['post_exit_audit']['receipt']['training_claim'][k] for k in ('path','sha256')}
    assert docs['resource-yield-cpu-report.json']==value['report_raw']
    assert docs['resource-yield-original-report.json']==value['original_raw']


def load_wrapper():
    path=ROOT/r.WRAPPER;spec=importlib.util.spec_from_file_location('_fixture_quiescent_parent',path)
    m=importlib.util.module_from_spec(spec);sys.modules[spec.name]=m;spec.loader.exec_module(m);return m


def test_default_cli_is_inert_without_profile_and_pending_source_fails_closed(capsys):
    m=load_wrapper();assert m.main([])==0
    assert json.loads(capsys.readouterr().out)=={'state':'not_executed','execution_attempted':False,'model_loaded':False,'gpu_used':False}
    assert m.main(['--execute'])==2
    value=json.loads(capsys.readouterr().out)
    assert value['state']=='quiescent_training_profile_not_ready' and value['execution_attempted'] is False


def original6aa_metadata():
    """Reconstruct actual immutable bytes from frozen source; assert raw pins."""
    prior=r.old(ROOT);historical=prior.historical(ROOT)
    wrapper=r.module(ROOT,historical.WRAPPER,'951e6bde6c6e5c74de7459f8a4812e30a0e850a3727c1c7bed597916c3740146','_fixture_original6aa_wrapper')
    core,old,profile,_=wrapper.prepare(ROOT/prior.PREVIOUS_PROFILE,prior.PREVIOUS_PROFILE_SHA)
    context=core.parent_evidence();proof=old.recovery(ROOT);original=r.recovery(ROOT)['original_report']
    guard=core.guard_module();spec=core.reconstruct_spec(original['spec'],guard)
    previous,_=old.predecessor(ROOT,proof,original['job_id'],context['fit_evidence'])
    pin=hashlib.sha256(old.canonical(previous)).hexdigest()
    approval=core.approval(original['job_id'],prior.RUN,3,spec.gpu_uuid,spec.policy,context['fit_evidence'],context['plan'],
        hashlib.sha256(old.canonical(context['fit_report'])).hexdigest(),prior=previous,prior_sha=pin)
    approval_raw=old.canonical(approval);assert r.digest(approval_raw)==original['training_approval_sha256']
    original_receipt=original['post_exit_audit']['receipt'];previous_claim=proof['original_report']['post_exit_audit']['receipt']['training_claim']
    claim={'schema_version':1,'scope':guard.TRAINING_SCOPE,'claim_key':guard.training_claim_key(approval),
        'training_run_id':prior.RUN,'chunk_index':3,'job_id':original['job_id'],'approval_sha256':original['training_approval_sha256'],
        'guardian':original_receipt['guardian'],'binding':approval['binding'],'lineage_binding':approval['lineage_binding'],
        'previous_claim':{k:previous_claim[k] for k in ('path','sha256')},'binding_migration':None,
        'prior_chunk_report':approval['prior_chunk_report'],'normal_deadline_recovery':{k:previous[k] for k in (
            'original_report','cpu_parent_report','cpu_recovery_receipt','original_claim','original_approval')},'state':'reserved_pending_external_cleanup'}
    raw=old.canonical(claim);assert r.digest(raw)==original_receipt['training_claim']['sha256']
    return core,context,approval,approval_raw,claim,raw


def test_real_frozen_claim_callback_retains_exact_warmup_alias_without_missing_field(tmp_path,monkeypatch):
    core,context,old_approval,old_approval_raw,claim,claim_raw=original6aa_metadata()
    guard=r.module(ROOT,r.GUARD,r.GUARD_SHA,'_fixture_actual_quiescent_claim_callback')
    job=str(uuid4());recovery=r.pending_recovery(ROOT,job,{'warmup_report':{'path':'explicit-fixture','sha256':'a'*64}})
    previous,docs=r.predecessor(ROOT,recovery,job,context['fit_evidence'],{'warmup_report':{'path':'explicit-fixture','sha256':'a'*64}})
    approval={**old_approval,'job_id':job,'chunk_index':4,'training_mode':guard.SAFE_OBSERVATION_MODE,
        'resource_yield_origin_job_id':claim['job_id'],'normal_deadline_origin_job_id':None,'binding_migration':None,
        'resume_checkpoint':{k:recovery['durable_checkpoint'][k] for k in ('path','sha256','receipt','pointer','commit')},
        'prior_chunk_report':{'path':core.ROOT+'/'+job+'/prior-chunk-report.json','sha256':r.digest(r.canonical(previous))}}
    identity=guard.ProcessIdentity(pid=501,uid=1015,start_ticks=4001,pgid=501,cwd=core.ROOT+'/'+job,cgroup='/fixture/'+('mnc-harness-'+job+'.service'))
    spec=SimpleNamespace(job_id=job,own_uid=1015,cwd=identity.cwd,unit='mnc-harness-'+job+'.service',
        command=SimpleNamespace(training_approval_pin=(identity.cwd+'/training-approval.json','c'*64)))
    folder=tmp_path/'claims';folder.mkdir();(folder/'active.json').write_bytes(claim_raw)
    original_pin=previous['original_claim'];monkeypatch.setattr(guard,'_training_ledger_directory',lambda *a:folder)
    monkeypatch.setattr(guard,'_read_claim',lambda *a:claim)
    monkeypatch.setattr(guard,'_plain',lambda path:Path(path))
    def exact_raw(path,uid,*,limit,expected_sha256):
        assert expected_sha256==r.digest(claim_raw) and len(claim_raw)<=limit;return claim_raw
    monkeypatch.setattr(guard,'_runtime_bytes',exact_raw)
    # The fixed remote original path is a private Linux-FD fixture here; only
    # hash/data matching is exercised, not actual claim directory ownership.
    previous['original_claim']={'path':str(folder/('chunk-000003-'+claim['job_id']+'.json')),'sha256':r.digest(claim_raw)}
    monkeypatch.setattr(guard,'_training_json',lambda s,pin:previous)
    result=guard.claim_training_chunk(spec,approval,identity_reader=lambda pid:identity)
    written=json.loads(Path(result['path']).read_bytes())
    assert written['previous_claim']==previous['original_claim']
    assert written['safety_observation_yield']['gpu_admission_report']==previous['gpu_warmup_report']
    assert written['safety_observation_yield']['original_report']==previous['original_report']
    assert written['binding']==claim['binding'] and written['lineage_binding']==claim['lineage_binding']
