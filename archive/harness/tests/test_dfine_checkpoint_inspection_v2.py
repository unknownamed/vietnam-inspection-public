"""Versioned integer schema and bounded failure persistence; inert only."""
import ast
from pathlib import Path
from types import SimpleNamespace
import importlib.util
import hashlib
import json
import pytest
from mnc_harness import dfine_checkpoint_inspection_v2 as contract

PROJECT=Path(__file__).resolve().parent.parent

def load():
    path=PROJECT/'tools/inspect-dfine-training-checkpoint-v2.py';s=importlib.util.spec_from_file_location('_inspection_v2_pure',path)
    m=importlib.util.module_from_spec(s);s.loader.exec_module(m);return m


def test_old_actual_inspection_sources_and_failures_remain_unchanged():
    pins={'mnc_harness/dfine_checkpoint_inspection.py':'e73fde831f28692b79d7ba6fbb3fb8066166e53316e572b2a5b55497392d8b0b',
        'tools/inspect-dfine-training-checkpoint.py':'47986c10cdb0751c2b9932b3c2b2d899c64ee6ab520c463bc2adc6ea83265889',
        'tools/run-lab-dfine-checkpoint-inspection.py':'eee9b7583b8d5808eb1bd2aedf58639dbb474c1a8745fafbacc3a1c6eb1b8046',
        'qa-output/dfine-checkpoint-inspection/00000000-0000-4000-8000-6d081fcb6e20.json':'0f9abc8d6fcd2a7734109bd895439ea7c9120501a5d1fa773078bc42cf8caebc'}
    assert all(hashlib.sha256((PROJECT/p).read_bytes()).hexdigest()==sha for p,sha in pins.items())


def test_only_source_proven_two_integer_exceptions_and_inert_import():
    m=load()
    assert contract.INTEGER_PARAMETER_EXCEPTIONS==[{'key':key,'dtype':'torch.int64','shape':[1],'value':8,'source_constructor_verified':True}
        for key in ('decoder.reg_scale','decoder.decoder.reg_scale')]
    tree=ast.parse(Path(m.__file__).read_text(encoding='utf-8'),feature_version=(3,10))
    assert not [n for n in tree.body if isinstance(n,ast.Import) and any(a.name=='torch' for a in n.names)]


def test_bounded_mismatch_is_persisted_before_exception_without_values(monkeypatch):
    m=load();writes=[];monkeypatch.setattr(m,'_DIAGNOSTICS',SimpleNamespace(write=lambda name,value:writes.append((name,value))))
    value=SimpleNamespace(shape=(1,256),dtype='torch.int64',is_complex=lambda:False,is_quantized=False)
    ref=SimpleNamespace(shape=(80,256),dtype='torch.float16')
    with pytest.raises(ValueError) as caught:m._model_mismatch('decoder.enc_score_head.weight',value,(1,256),'torch.float32',ref)
    assert writes==[('inspection-mismatch.json',caught.value.inspection_context)]
    context=writes[0][1]
    assert context['actual_dtype']=='torch.int64' and context['expected_dtype']=='torch.float32'
    assert context['reference_shape']==[80,256] and context['tensor_values_saved'] is False
    assert len(json.dumps(context).encode())<=2048 and 'actual_values' not in context


def test_unregistered_name_is_not_copied_into_diagnostic(monkeypatch):
    m=load();value=SimpleNamespace(shape=(1,),dtype='private representation',is_complex=lambda:False,is_quantized=False)
    with pytest.raises(ValueError) as caught:m._model_mismatch('unexpected/path/or message',value,(1,),'torch.float32',value)
    context=caught.value.inspection_context
    assert context['key']=='unregistered_key' and context['actual_dtype']=='other_dtype'


from mnc_harness import lab_retired_child_guard as historical_guard
from copy import deepcopy


def provenance_raws():
    paths=['qa-output/dfine-checkpoint-inspection/00000000-0000-4000-8000-6d081fcb6e20.json',
        'qa-output/lab-cleanup/00000000-0000-4000-8000-6d081fcb6e20-external-00000000-0000-4000-8000-3e7f510b6b4a.json',
        'qa-output/lab-worker-reap-diagnostic/00000000-0000-4000-8000-70b8cba054cd.json']
    return [(PROJECT/p).read_bytes() for p in paths]


def test_actual_retained_472_external_two_observations_and_8ccf_schema():
    result=contract.validate_provenance(*provenance_raws(),guard=historical_guard)
    assert result['previous_inspection']['original_cleanup_verified'] is False
    assert result['worker_exit_diagnostic']['self_cleanup_verified'] is False
    assert result['worker_exit_diagnostic']['prior_inspection_causality_proven'] is False
    assert result['observed_payload_sha256']==contract.ACTUAL_PAYLOAD_SHA
    assert contract.inspection_plan()['inspection_provenance']==result

@pytest.mark.parametrize('fault',['old_cleanup_promoted','actual_sha','external_one','external_live','external_nvml','external_identity','diagnostic_promoted','diagnostic_causality','diagnostic_one'])
def test_provenance_cannot_promote_failure_or_skip_actual_absence_proof(monkeypatch,fault):
    raw=provenance_raws();prior,external,diagnostic=[json.loads(v) for v in raw]
    index=1;name='EXTERNAL_QUIESCENCE_SHA'
    if fault=='old_cleanup_promoted':prior['cleanup_verified']=True;index=0;name='PRIOR_INSPECTION_SHA'
    if fault=='actual_sha':prior['post_exit_audit']['checkpoint_digest']['value']['sha256']='0'*64;index=0;name='PRIOR_INSPECTION_SHA'
    if fault=='external_one':external['observations']=external['observations'][:1]
    if fault=='external_live':external['observations'][0]['actual_audit']['unit_inactive']=False
    if fault=='external_nvml':external['observations'][0]['actual_audit']['snapshot']['gpu_telemetry_complete']=False
    if fault=='external_identity':external['observations'][0]['recorded_identity_observation']['identities'][0]['recorded_identity_absent']=False
    if fault.startswith('diagnostic_'):index=2;name='REAP_DIAGNOSTIC_SHA'
    if fault=='diagnostic_promoted':diagnostic['cleanup_verified']=True
    if fault=='diagnostic_causality':diagnostic['protocol_cause_proven_for_prior_attempt']=True
    if fault=='diagnostic_one':diagnostic['independent_quiescence']=diagnostic['independent_quiescence'][:1]
    raw[index]=contract.canonical([prior,external,diagnostic][index]);monkeypatch.setattr(contract,name,contract.digest(raw[index]))
    with pytest.raises((ValueError,KeyError,TypeError)):contract.validate_provenance(*raw,guard=historical_guard)


def test_unregistered_live_guard_recipe_is_closed_before_validator(monkeypatch):
    for name in ('CPU_GUARD_SHA','LIVE_PARENT_SHA','LIVE_PROOF_SHA'):monkeypatch.setattr(contract,name,None)
    with pytest.raises(ValueError,match='reviewed_live_guard_proof_pending'):
        contract.validate_live_proof(b'{}',guard=historical_guard,validator=lambda *a,**kw:pytest.fail('must remain closed'))


def test_new_parent_is_inert_and_does_not_touch_frozen_helper(monkeypatch,capsys):
    path=PROJECT/'tools/run-lab-dfine-checkpoint-inspection-v2.py';s=importlib.util.spec_from_file_location('_inspection_parent_v2_inert',path)
    parent=importlib.util.module_from_spec(s);s.loader.exec_module(parent)
    monkeypatch.setattr(parent,'tools',lambda:pytest.fail('no files or credentials'))
    assert parent.main([])==0 and json.loads(capsys.readouterr().out)['state']=='not_executed'


def test_old_canonical_data_and_resource_guards_remain_ast_identical():
    old=ast.parse((PROJECT/'mnc_harness/dfine_checkpoint_inspection.py').read_text(encoding='utf-8'))
    new=ast.parse((PROJECT/'mnc_harness/dfine_checkpoint_inspection_v2.py').read_text(encoding='utf-8'))
    defs=lambda tree:{n.name:n for n in tree.body if isinstance(n,ast.FunctionDef)}
    for name in ('fixed_plan','validate_plan','validate_progress','validate_resource_clearance'):
        assert ast.dump(defs(old)[name])==ast.dump(defs(new)[name])


from test_dfine_checkpoint_inspection import inspection as previous_inspection,helper,parent,v2,legacy_cpu,plan
from mnc_harness import lab_guard as fixture_guard
import base64


@pytest.fixture
def v2_cpu(previous_inspection,monkeypatch):
    t=previous_inspection;value=t.result;report=t.report;spec=report['spec'];cwd=spec['cwd'];command=spec['command']
    helper_path=PROJECT/'tools/inspect-dfine-training-checkpoint-v2.py';parent_path=PROJECT/'tools/run-lab-dfine-checkpoint-inspection-v2.py'
    helper_sha=hashlib.sha256(helper_path.read_bytes()).hexdigest();contract_sha=hashlib.sha256(Path(contract.__file__).read_bytes()).hexdigest()
    parent_sha=hashlib.sha256(parent_path.read_bytes()).hexdigest();retirement=value['recovery_history']['retirement_validation']
    for name,item in {'CPU_GUARD_SHA':spec['guardian_sha256'],'HISTORICAL_GUARD_SHA':spec['guardian_sha256'],
        'TINY_PARENT_SHA':'a'*64,'RETIREMENT_PROOF_SHA':retirement['report_sha256'],'LIVE_PARENT_SHA':'b'*64}.items():monkeypatch.setattr(contract,name,item)
    live_raw=contract.canonical({'purpose':'explicit_inert_live_guard_validation_fixture'})
    monkeypatch.setattr(contract,'LIVE_PROOF_SHA',contract.digest(live_raw))
    def live_validator(value,*,guard,expected_parent_sha256):
        assert expected_parent_sha256=='b'*64
        return {'state':'owned_main_popen_reap_repair_live_verified','production_guard_sha256':contract.CPU_GUARD_SHA,
            'parent_sha256':contract.LIVE_PARENT_SHA,'known_main_worker_zombie_reaped_before_retirement':True,'candidate_accepted_as_retired':False,
            'owner_cleanup_reaped_worker':True,'cleanup_verified':True,'external_quiescence_verified':True,'training_qualification_allowed':False,
            'original_inspection_failure_cause_proven':False}
    live=contract.validate_live_proof(live_raw,guard=fixture_guard,validator=live_validator)
    command.update(entrypoint=cwd+'/inspect-dfine-training-checkpoint-v2.py',entrypoint_sha256=helper_sha,
        arguments=('--execute','--plan',cwd+'/recovery-plan.json','--plan-sha256',contract.FIXED_PLAN_SHA,'--source-sha256',helper_sha,
            '--contract-sha256',contract_sha,'--inspection-plan',cwd+'/inspection-plan.json','--inspection-plan-sha256',contract.fingerprint(contract.inspection_plan())))
    pins=dict(command['readonly_file_pins']);pins.pop(cwd+'/checkpoint-inspection-contract.py')
    pins.update({cwd+'/checkpoint-inspection-contract-v2.py':contract_sha,cwd+'/inspection-plan.json':contract.fingerprint(contract.inspection_plan()),
        cwd+'/historical-retirement-guard.py':contract.HISTORICAL_GUARD_SHA,cwd+'/live-guard-validator.py':contract.LIVE_PARENT_SHA,
        cwd+'/live-guard-proof.json':contract.LIVE_PROOF_SHA,cwd+'/previous-inspection.json':contract.PRIOR_INSPECTION_SHA,
        cwd+'/previous-inspection-quiescence.json':contract.EXTERNAL_QUIESCENCE_SHA,cwd+'/worker-exit-diagnostic.json':contract.REAP_DIAGNOSTIC_SHA})
    command['readonly_file_pins']=list(pins.items())
    value.update(source_sha256=helper_sha,contract_sha256=contract_sha,inspection_plan=contract.inspection_plan(),
        inspection_provenance=contract.inspection_provenance(),live_guard_validation=live)
    value['checkpoint'].update(sha256=contract.ACTUAL_PAYLOAD_SHA,payload_sha256_before=contract.ACTUAL_PAYLOAD_SHA,payload_sha256_after=contract.ACTUAL_PAYLOAD_SHA)
    value['checkpoint']['content_inspection']['integer_parameter_exceptions']=contract.INTEGER_PARAMETER_EXCEPTIONS
    report.update(source_pins={str(parent_path):parent_sha},live_guard_validation=live,inspection_provenance=contract.inspection_provenance(),inspection_plan=contract.inspection_plan())
    phase=t.audit['inspection_helper_phase'];phase['value']['source_sha256']=helper_sha
    phase.update(sha256=contract.fingerprint(phase['value']),bytes=len(contract.canonical(phase['value'])))
    t.audit.update(inspection_model_mismatch=None)
    t.helper_sha=helper_sha;t.contract_sha=contract_sha;t.parent_sha=parent_sha;t.live_validator=live_validator
    return t


def verify_v2(t):
    cp=t.result['checkpoint'];observed={'schema_version':1,'purpose':'actual_legacy_checkpoint_digest_not_qualification','path':cp['path'],'bytes':cp['bytes'],
        'sha256':cp['sha256'],'original_sidecar_declared_sha256':contract.CHECKPOINT_SHA,'sidecar_matches_payload':cp['stale_sidecar_matches_payload'],
        'resume_authorized':False,'guard_job_id':t.report['job_id']}
    raw=contract.canonical(t.result);t.audit.update(checkpoint_digest={'value':observed,'sha256':contract.fingerprint(observed),'bytes':len(contract.canonical(observed))},
        checkpoint_inspection_result=deepcopy(t.result),checkpoint_inspection_receipt=deepcopy(t.result),checkpoint_inspection_receipt_sha256=contract.digest(raw),
        checkpoint_inspection_receipt_raw_base64=base64.b64encode(raw).decode())
    return contract.validate_cpu_report(t.report,guard=fixture_guard,expected_helper_sha256=t.helper_sha,expected_contract_sha256=t.contract_sha,
        expected_parent_sha256=t.parent_sha,retirement_validator=t.live_validator,historical_guard=fixture_guard,historical_retirement_validator=t.validator)


def test_v2_cpu_proof_requires_separate_current_live_and_historical_validators(v2_cpu):
    value=verify_v2(v2_cpu);assert value['checkpoint']['sha256']==contract.ACTUAL_PAYLOAD_SHA
    assert value['inspection_provenance']['previous_inspection']['original_cleanup_verified'] is False

@pytest.mark.parametrize('fault',['live_proof','historical_proof','mismatch','integer_exception','known_digest','new_guard_pin','prior_report_pin','source','cleanup','provenance'])
def test_v2_cpu_receipt_mutations_hold_without_relabelling_prior_failure(v2_cpu,fault):
    t=v2_cpu
    if fault=='live_proof':t.result['live_guard_validation']['proof']={}
    if fault=='historical_proof':t.result['recovery_history']['retirement_validation']['proof']={}
    if fault=='mismatch':t.audit['inspection_model_mismatch']={'key':'decoder.reg_scale'}
    if fault=='integer_exception':t.result['checkpoint']['content_inspection']['integer_parameter_exceptions']=[]
    if fault=='known_digest':t.result['checkpoint'].update(sha256='0'*64,payload_sha256_before='0'*64,payload_sha256_after='0'*64)
    if fault=='new_guard_pin':t.report['spec']['command']['readonly_file_pins']=[r for r in t.report['spec']['command']['readonly_file_pins'] if not r[0].endswith('/live-guard-validator.py')]
    if fault=='prior_report_pin':t.report['spec']['command']['readonly_file_pins']=[r for r in t.report['spec']['command']['readonly_file_pins'] if not r[0].endswith('/previous-inspection.json')]
    if fault=='source':t.report['source_pins']={}
    if fault=='cleanup':t.report['cleanup_verified']=None
    if fault=='provenance':t.result['inspection_provenance']['previous_inspection']['original_cleanup_verified']=True
    with pytest.raises((ValueError,KeyError,TypeError)):verify_v2(t)



def test_actual_registered_known_popen_repair_proof_uses_production_namespace():
    from mnc_harness import lab_owned_worker_reap_guard as production
    path=PROJECT/'tools/run-lab-worker-reap-validation.py';spec=importlib.util.spec_from_file_location('_actual_live_repair_validator',path)
    validator=importlib.util.module_from_spec(spec);spec.loader.exec_module(validator)
    assert hashlib.sha256(Path(production.__file__).read_bytes()).hexdigest()==contract.CPU_GUARD_SHA
    assert hashlib.sha256(path.read_bytes()).hexdigest()==contract.LIVE_PARENT_SHA
    raw=(PROJECT/'qa-output/lab-worker-reap-validation/00000000-0000-4000-8000-1263fdd37ca9.json').read_bytes()
    proof=contract.validate_live_proof(raw,guard=production,validator=validator.validate_success)
    assert proof['proof']['production_guard_sha256']==contract.CPU_GUARD_SHA
    assert proof['proof']['cleanup_verified'] is True and proof['proof']['training_qualification_allowed'] is False
