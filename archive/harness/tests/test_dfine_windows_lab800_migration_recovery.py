"""No native queries or model execution: interrupted evidence and one-shot flow."""
import importlib.util,json
from contextlib import contextmanager
from copy import deepcopy
from pathlib import Path
from types import SimpleNamespace
import pytest

PROJECT=Path(__file__).resolve().parents[1]


def entry():
    spec=importlib.util.spec_from_file_location('_CPU800_recovery_test',PROJECT/'tools/run-dfine-windows-lab800-migration-recovery.py')
    value=importlib.util.module_from_spec(spec);spec.loader.exec_module(value);return value


def test_actual_interruption_evidence_is_not_a_success_or_training_receipt():
    m=entry();old,identities=m.evidence()
    assert len(identities)==3 and old['cleanup_verified'] is None and old['overall_verified'] is False
    proof=m.provenance()
    assert proof['prior_attempt_qualified'] is False and proof['original_complete_actual_cost_known'] is False
    assert proof['original_report_or_claim_rewritten'] is False


@pytest.mark.parametrize('damage',['same_reused_start','missing_member','one_pass','false_result_absence','qualified_old_report'])
def test_interruption_boundary_requires_complete_original_identity_evidence(monkeypatch,damage):
    m=entry();original=m.read
    def read(pin):
        value=deepcopy(original(pin))
        if pin==m.ABSENCE:
            if damage=='same_reused_start':value['native_audits'][0]['CPU_identities'][0]['current_start']=value['native_audits'][0]['CPU_identities'][0]['expected_start']
            elif damage=='missing_member':value['native_audits'][1]['CPU_identities'].pop()
            elif damage=='one_pass':value['native_audits'].pop()
            elif damage=='false_result_absence':value['native_audits'][0]['CPU_result_absent']=False
        if pin==m.ORIGINAL and damage=='qualified_old_report':value['overall_verified']=True
        return value
    monkeypatch.setattr(m,'read',read)
    with pytest.raises(ValueError):m.evidence()


@pytest.fixture
def controller(tmp_path,monkeypatch):
    m=entry();held=[];events=[];root=tmp_path/'cpu';qa=tmp_path/'qa';root.mkdir();qa.mkdir()
    provenance={'purpose':'explicit_fixture_recovery','entry':{'path':'fixture','sha256':'a'*64}}
    context={'recovery_provenance':provenance,'registration':{'sources':{'parent':{'sha256':'b'*64}}},
        'plan':{'source_checkpoint':{'updates':800}},'history':{'sha256':'c'*64}}
    @contextmanager
    def lock(name):
        held.append(name)
        try:yield
        finally:assert held.pop()==name
    state={'revision':22,'selected_backend':'lab_cuda','active':None,'latest':{'updates':800,'payload_sha256':'d'*64}}
    def cas(project,pin,proposed,**kw):
        assert held==['original','common'];assert proposed['latest']==state['latest'];events.append('reserve' if proposed['active'] else 'clear')
        state.clear();state.update(deepcopy(proposed));return deepcopy(state),'e'*64
    def read_owner(*a,**kw):return deepcopy(state),'e'*64
    owner=SimpleNamespace(compare_exchange=cas,read=read_owner)
    context['modules']={'support':SimpleNamespace(execution_lock=lambda:lock('common')),'backend_owner':owner}
    def write(path,value):Path(path).write_bytes(m.c.canonical(value))
    ns={'write':write,'qa':qa,'c':m.c,'target':SimpleNamespace(ok=True)}
    exec("def execute_owned(job,cwd,context):\n value={'job_id':job,'overall_verified':target.ok}\n path=qa/(job+'.json')\n write(path,value)\n return {'path':str(path),'sha256':c.digest(path.read_bytes()),'overall_verified':target.ok}\n",ns)
    parent=SimpleNamespace(ROOT=root,QA=qa,REGISTRATION_SHA='f'*64,same_lab_run_lock=lambda:lock('original'),unchanged=lambda _:None,
        backend_access=lambda _:{},backend_current=lambda *a:(deepcopy(state),'0'*64),lifecycle=lambda _:ns)
    monkeypatch.setattr(m,'PROJECT',tmp_path);monkeypatch.setattr(m,'prepare',lambda:context)
    monkeypatch.setattr(m,'provenance',lambda:provenance);monkeypatch.setattr(m,'evidence',lambda:({},[{'pid':1},{'pid':2}]))
    monkeypatch.setattr(m.c,'load',lambda *a,**kw:parent)
    monkeypatch.setattr(m,'native_closed',lambda identity:events.append(('native',identity['pid'])) or {'state':'PID_absent'})
    monkeypatch.setattr(m,'validate_success',lambda report,**kw:events.append('validated') or report)
    return SimpleNamespace(m=m,ns=ns,state=state,events=events,root=root,qa=qa,provenance=provenance)


def test_fresh_native_checks_precede_single_claim_and_native_CPU_success(controller):
    f=controller;result=f.m.execute();report=json.loads(Path(result['path']).read_bytes())
    assert f.events[:4]==[('native',1),('native',2),('native',1),('native',2)]
    assert f.events[4:]==['reserve','validated','clear'] and f.state['active'] is None
    assert report['recovery_provenance']==f.provenance
    claims=list(f.root.glob('*.claim.json'));assert len(claims)==1
    before=claims[0].read_bytes()
    with pytest.raises(FileExistsError):f.m.execute()
    assert claims[0].read_bytes()==before and len(list(f.qa.glob('*.json')))==1


def test_failed_CPU_renewal_keeps_active_owner_and_claim(controller):
    f=controller;f.ns['target'].ok=False;result=f.m.execute()
    assert result['overall_verified'] is False and f.state['active'] is not None
    assert 'validated' not in f.events and 'clear' not in f.events
    assert len(list(f.root.glob('*.claim.json')))==1


def test_active_unknown_owner_prevents_native_check_claim_or_CPU_start(controller):
    f=controller;f.state['active']={'unknown':'owner'}
    with pytest.raises(ValueError,match='stale_owner_recovery_required'):f.m.execute()
    assert f.events==[] and list(f.root.iterdir())==[]
