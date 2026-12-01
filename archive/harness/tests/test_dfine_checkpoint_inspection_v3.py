"""Version3 minimal profile and actual main upload seam; no SSH/model."""
import ast
import hashlib
import importlib.util
import io
import json
from pathlib import Path
from types import SimpleNamespace
import pytest
from mnc_harness import dfine_checkpoint_inspection_v3 as contract,lab_owned_worker_reap_guard as guard
PROJECT=Path(__file__).resolve().parent.parent


def parent():
    p=PROJECT/'tools/run-lab-dfine-checkpoint-inspection-v3.py';s=importlib.util.spec_from_file_location('_inspection_v3_test_parent',p)
    m=importlib.util.module_from_spec(s);s.loader.exec_module(m);return m


def raws(m):return [p.read_bytes() for p in (m.PREVIOUS_INSPECTION,m.PREVIOUS_QUIESCENCE,m.REAP_DIAGNOSTIC,m.PRELAUNCH_FAILURE)]


def test_actual_485_failure_cost_and_clean_prelaunch_stay_preserved():
    m=parent();v=contract.validate_provenance(*raws(m),guard=guard);attempt=v['previous_prelaunch_attempt']
    assert attempt['execution_attempted'] is False and attempt['cleanup_verified'] is True
    assert attempt['elapsed_wall_seconds']==0.7883458137512207
    assert attempt['report_sha256']=='a84afd77ff14c44401f5bf7e19e1c53857bb385fe51d847cdd542863ee2514e4'
    assert v['previous_inspection']['original_cleanup_verified'] is False

@pytest.mark.parametrize('field,value',[('execution_attempted',True),('cleanup_verified',None),('ssh_connection_closed',False),('elapsed_wall_seconds',0)])
def test_new_prelaunch_provenance_cannot_drop_cost_or_promote_execution(monkeypatch,field,value):
    m=parent();items=raws(m);v=json.loads(items[3]);v[field]=value;items[3]=contract.canonical(v)
    monkeypatch.setattr(contract,'PRELAUNCH_FAILURE_SHA',contract.digest(items[3]))
    with pytest.raises(ValueError):contract.validate_provenance(*items,guard=guard)


def test_all_model_schema_optimizer_rng_and_resource_functions_match_executed_v2():
    files=[('mnc_harness/dfine_checkpoint_inspection_v2.py','mnc_harness/dfine_checkpoint_inspection_v3.py',
        ('fixed_plan','validate_plan','validate_progress','validate_result','validate_resource_clearance','validate_live_proof')),
        ('tools/inspect-dfine-training-checkpoint-v2.py','tools/inspect-dfine-training-checkpoint-v3.py',
        ('inspect_state','inspect_optimizer','inspect_python_rng','finite','tensor','expected_anchors','prepare_weights_only_cpu_torch','bounded_load','verify_zip','system_python_hash'))]
    for a,b,names in files:
        defs=lambda p:{n.name:ast.dump(n) for n in ast.parse((PROJECT/p).read_text(encoding='utf-8')).body if isinstance(n,ast.FunctionDef)}
        old,new=defs(a),defs(b)
        for name in names:assert old[name]==new[name],name


@pytest.mark.parametrize('through_spec',[False,True])
def test_actual_main_guard_upload_reads_current_production_file_before_any_remote_work(tmp_path,monkeypatch,through_spec):
    m=parent();monkeypatch.setattr(m,'HELPER_SHA',m.sha(m.HELPER));monkeypatch.setattr(m,'CONTRACT_SHA',m.sha(m.CONTRACT))
    values=m.tools();dev,cuda,current=values[0],values[2],values[4];monkeypatch.setattr(m,'tools',lambda:values);monkeypatch.setattr(m,'QA',tmp_path/'qa')
    uploaded=[];closed=[];requests=[];preflight=json.loads(m.PREVIOUS_INSPECTION.read_bytes())['preflight']
    class Sink(io.BytesIO):
        def __init__(self,name):super().__init__();self.name=name
        def __exit__(self,*args):uploaded.append((self.name,self.getvalue()));self.close()
    class Sftp:
        def mkdir(self,path,mode):assert path.startswith(contract.ROOT+'/') and mode==0o700
        def file(self,path,mode):assert mode=='wx';return Sink(path)
        def chmod(self,path,mode):
            assert mode==0o600
            if not through_spec:raise RuntimeError('explicit fixture stops after actual owned guard bytes upload')
        def close(self):closed.append('sftp')
    class Client:
        def open_sftp(self):return Sftp()
        def get_transport(self):
            def stopped(**kwargs):raise RuntimeError('explicit fixture stops before guardian dispatch')
            return SimpleNamespace(is_active=lambda:True,open_session=stopped)
        def close(self):closed.append('ssh_fixture')
    def remote(client,source,*args,**kwargs):
        requests.append(source)
        if source==cuda.SETUP:return {'own_uid':1015,'root':contract.ROOT,'python_sha256':contract.PYTHON_SHA,'python_version':[3,10,12],'isolated':True,'no_site':True}
        if through_spec and source==cuda.PREFLIGHT:return preflight
        if source==cuda.NO_LAUNCH_AUDIT:return {'explicit_inert_no_launch_fixture':True}
        pytest.fail('no preflight, worker or network operation permitted')
    monkeypatch.setattr(cuda,'connect',lambda:Client());monkeypatch.setattr(cuda,'remote_json',remote)
    monkeypatch.setattr(cuda,'evaluate_no_launch',lambda *a,**k:{'cleanup_verified':True})
    if through_spec:
        def post(ssh,spec,cuda,record_basic=None):
            value={'unit_inactive':True,'snapshot':preflight['current'],'observed_monotonic':preflight['observed_monotonic']}
            if record_basic is not None:record_basic(value)
            return value
        monkeypatch.setattr(m,'post_audit',post);monkeypatch.setattr(cuda,'evaluate_cleanup',lambda *a,**k:{'cleanup_verified':True})
    assert m.main(['--execute'])==2
    assert (len(uploaded)>10 if through_spec else len(uploaded)==1) and uploaded[0][1]==m.GUARD_SOURCE.read_bytes()
    assert hashlib.sha256(uploaded[0][1]).hexdigest()==contract.CPU_GUARD_SHA
    assert uploaded[0][1]!=(PROJECT/'mnc_harness/lab_retired_child_guard.py').read_bytes()
    assert requests==([cuda.SETUP,cuda.PREFLIGHT] if through_spec else [cuda.SETUP,cuda.NO_LAUNCH_AUDIT]) and closed==['sftp','ssh_fixture']
    report=json.loads(next((tmp_path/'qa').glob('*.json')).read_bytes())
    assert report['error_type']=='RuntimeError' and report['execution_attempted'] is through_spec
    assert report['ssh_connection_closed'] is True and not (tmp_path/'qa/success.json').exists()
    if through_spec:
        by_path=dict(uploaded);spec=report['spec']
        assert json.loads(by_path[spec['cwd']+'/spec.json'])==spec
        assert hashlib.sha256(by_path[spec['guardian_path']]).hexdigest()==spec['guardian_sha256']==contract.CPU_GUARD_SHA
        assert spec['command']['entrypoint'].endswith('/inspect-dfine-training-checkpoint-v3.py')
        assert hashlib.sha256(by_path[spec['command']['entrypoint']]).hexdigest()==spec['command']['entrypoint_sha256']
        for path,pin in spec['command']['readonly_file_pins']:assert hashlib.sha256(by_path[path]).hexdigest()==pin,path


def test_actual_executed_v2_source_bytes_remain_unchanged():
    pins={'mnc_harness/dfine_checkpoint_inspection_v2.py':'2b7de14be96d24e2d3ccb19fa3d1c0a2107ff61b26f0788150286421756ef3f3',
        'tools/inspect-dfine-training-checkpoint-v2.py':'ff8b3e20545e54b8108d826f1d7451a1019830c0831ce0a5521f52adf8f613fd',
        'tools/run-lab-dfine-checkpoint-inspection-v2.py':'172e64fa3ee76d86f5de5f2163c2b2b2ff0f6307a5790857199914d4bcacb2ab'}
    assert all(hashlib.sha256((PROJECT/p).read_bytes()).hexdigest()==sha for p,sha in pins.items())
