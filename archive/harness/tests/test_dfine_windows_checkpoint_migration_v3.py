"""Empty-runtime-only repair, fixed activation and retained actual failure.

No Torch, native process/Job, GPU, SSH, payload load or whole-runtime hashing.
"""
import ast
from copy import deepcopy
import hashlib
import importlib.util
import json
from pathlib import Path
import sys
from types import SimpleNamespace

import pytest

PROJECT=Path(__file__).resolve().parents[1]


def module(relative):
    path=PROJECT/relative
    spec=importlib.util.spec_from_file_location('_migration_v3_test_'+path.stem.replace('-','_'),path)
    value=importlib.util.module_from_spec(spec);spec.loader.exec_module(value);return value


def normalize(source):
    return source.replace('dfine_windows_checkpoint_migration_v3','dfine_windows_checkpoint_migration_v2').replace(
        'migrate-dfine-windows-checkpoint-v3.py','migrate-dfine-windows-checkpoint-v2.py').replace(
        'dfine-windows-checkpoint-migration-v3','dfine-windows-checkpoint-migration-v2')


@pytest.mark.parametrize('relative',[
    'mnc_harness/dfine_windows_checkpoint_migration_v3.py',
    'tools/run-dfine-windows-checkpoint-migration-v3.py'])
def test_contract_and_parent_change_only_fixed_version_paths(relative):
    old=relative.replace('_v3.py','_v2.py').replace('-v3.py','-v2.py')
    assert ast.dump(ast.parse(normalize((PROJECT/relative).read_text(encoding='utf8'))),include_attributes=False)==ast.dump(
        ast.parse((PROJECT/old).read_bytes()),include_attributes=False)


def test_worker_changes_only_two_runtime_methods_and_their_binding():
    old=ast.parse((PROJECT/'tools/migrate-dfine-windows-checkpoint-v2.py').read_bytes())
    new=ast.parse(normalize((PROJECT/'tools/migrate-dfine-windows-checkpoint-v3.py').read_text(encoding='utf8')))
    class RemoveRepair(ast.NodeTransformer):
        def visit_ImportFrom(self,node):
            if node.module=='pathlib':node.names=[n for n in node.names if n.name!='PurePosixPath']
            return node
        def visit_FunctionDef(self,node):
            if node.name in ('bind_runtime','runtime_hash'):return None
            return self.generic_visit(node)
        def visit_Assign(self,node):
            if len(node.targets)==1 and isinstance(node.targets[0],ast.Attribute) and ast.unparse(node.targets[0])=='self.runtime_files':
                return None
            if ast.unparse(node.targets[0])=='runtime.file_hash' and ast.unparse(node.value)=='files.runtime_hash':
                node.value=ast.parse('files.hash',mode='eval').body
            return node
        def visit_Expr(self,node):
            if isinstance(node.value,ast.Call) and ast.unparse(node.value.func)=='files.bind_runtime':return None
            return self.generic_visit(node)
    assert ast.dump(RemoveRepair().visit(new),include_attributes=False)==ast.dump(old,include_attributes=False)


def test_actual_manifest_empty_inventory_is_expected_without_reading_payloads(monkeypatch):
    worker=module('tools/migrate-dfine-windows-checkpoint-v3.py')
    from mnc_harness import dfine_windows_checkpoint_migration_v3 as c
    env=PROJECT/'runtime/environments/dfine-cuda-cp312-v1';manifest=env/'installed-runtime-manifest.json'
    raw=c.bounded_raw(manifest,c.RUNTIME_SHA);value=c.parse(raw)
    summary={name:{'empty':sum(r['bytes']==0 for r in value[name]),'max':max(r['bytes'] for r in value[name])}
        for name in ('files','base_python_files')}
    assert summary=={'files':{'empty':333,'max':902919680},'base_python_files':{'empty':5,'max':8003376}}
    assert all(r['sha256']==hashlib.sha256(b'').hexdigest() for name in summary for r in value[name] if r['bytes']==0)
    monitor=SimpleNamespace(sample=lambda:None)
    files=worker.Files(c,monitor,'explicit-no-owned-read',[],clock=lambda:10**9,sleep=lambda _:None)
    # Metadata preparation must not open any environment/base payload file.
    opener=Path.open
    def only_manifest(path,*args,**kwargs):
        assert path.absolute()==manifest.absolute()
        return opener(path,*args,**kwargs)
    monkeypatch.setattr(Path,'open',only_manifest)
    # Avoid real delay; retain actual checked/raw/inventory parsing.
    monkeypatch.setattr(files,'tick',lambda count:None)
    files.bind_runtime(manifest,env)
    assert len(files.runtime_files)==20413+780
    assert sum(size==0 for size in files.runtime_files.values())==338
    assert all(0<=size<=c.LIMIT for size in files.runtime_files.values())


def test_old_actual_sources_raw_and_claim_remain_unchanged():
    wrapper=module('tools/run-dfine-windows-checkpoint-migration-activated-v3.py')
    for relative,pin in wrapper.PREVIOUS_SOURCES.items():
        assert hashlib.sha256((PROJECT/relative).read_bytes()).hexdigest()==pin
    assert hashlib.sha256(wrapper.PREVIOUS_REPORT.read_bytes()).hexdigest()==wrapper.PREVIOUS_REPORT_SHA
    report=json.loads(wrapper.PREVIOUS_REPORT.read_bytes())
    assert report['overall_verified'] is False and report['cleanup_verified'] is True
    assert report['history_before']['sha256']==report['history_after']['sha256']=='08f700a9f7afdf393c9349373acf2fb88587708f9ec5eb0e24846ac1052dea12'
    assert module('tools/run-dfine-windows-checkpoint-migration-v2.py').REGISTRATION_SHA is None


def test_closed_v3_parent_and_pending_activation_are_inert_before_output_or_loading(tmp_path,monkeypatch,capsys):
    parent=module('tools/run-dfine-windows-checkpoint-migration-v3.py')
    assert parent.REGISTRATION_SHA is None
    monkeypatch.setattr(parent,'ROOT',tmp_path/'root');monkeypatch.setattr(parent,'QA',tmp_path/'qa')
    assert parent.main([])==0 and parent.main(['--execute'])==2
    wrapper=module('tools/run-dfine-windows-checkpoint-migration-activated-v3.py')
    monkeypatch.setattr(wrapper,'REGISTRATION_SHA',None)
    monkeypatch.setattr(wrapper,'source_module',lambda *a,**k:pytest.fail('registration gate first'))
    assert wrapper.main([])==0 and wrapper.main(['--execute'])==2
    assert not list(tmp_path.iterdir()) and 'activation_registration_pending' in capsys.readouterr().out


def test_registered_prepare_uses_new_worker_with_actual_prerequisites_and_failed_cost(monkeypatch):
    wrapper=module('tools/run-dfine-windows-checkpoint-migration-activated-v3.py')
    before=set(sys.modules);opener=Path.open
    def no_checkpoint_open(path,*args,**kwargs):
        if path.suffix=='.pth':pytest.fail('prepare must not read checkpoints')
        return opener(path,*args,**kwargs)
    monkeypatch.setattr(Path,'open',no_checkpoint_open)
    context=wrapper.prepare();parent=wrapper.core_parent();plan=context['plan']
    assert parent.ROOT==PROJECT/'runtime/dfine-windows-checkpoint-migration-v3'
    assert context['registration']['sources']['worker']['path']=='tools/migrate-dfine-windows-checkpoint-v3.py'
    assert plan['migration_worker_sha256']==context['registration']['sources']['worker']['sha256']
    assert (plan['updates'],plan['committed_exposures'],plan['cursor'])==(450,7130,{'epoch':7,'index':144})
    assert context['history']['attempt_count']==4 and context['history']['sha256']=='08f700a9f7afdf393c9349373acf2fb88587708f9ec5eb0e24846ac1052dea12'
    prior=context['activation_provenance']['prior_failed_attempt']
    assert prior['elapsed_wall_seconds']==0.6870000000053551 and prior['original_overall_verified'] is False
    assert prior['report']['sha256']==wrapper.PREVIOUS_REPORT_SHA and prior['original_claim_reused_or_reset'] is False
    assert not {'torch','torchvision','paramiko'}&(set(sys.modules)-before)


@pytest.mark.parametrize('change',['cleanup','cost','error_code','phase','source','qualified'])
def test_prior_failed_lineage_is_revalidated_and_cannot_be_promoted(tmp_path,monkeypatch,change):
    wrapper=module('tools/run-dfine-windows-checkpoint-migration-activated-v3.py')
    parent=wrapper.core_parent(registered=False);value=json.loads(wrapper.PREVIOUS_REPORT.read_bytes())
    if change=='cleanup':value['cleanup_verified']=None
    elif change=='cost':value['elapsed_wall_seconds']=0
    elif change=='error_code':value['migration-failure.json']['value']['error_code']='unknown'
    elif change=='phase':value['migration-failure.json']['value']['diagnostic']['phase']='later_phase'
    elif change=='source':value['parent_source_sha256']='0'*64
    else:value['overall_verified']=True
    raw=parent.c.canonical(value);path=tmp_path/'controlled-failure.json';path.write_bytes(raw)
    monkeypatch.setattr(wrapper,'PREVIOUS_REPORT',path);monkeypatch.setattr(wrapper,'PREVIOUS_REPORT_SHA',hashlib.sha256(raw).hexdigest())
    with pytest.raises(ValueError,match='actual_previous_empty_runtime_failure_required'):
        wrapper.prior_failure_provenance(parent.c)


def test_activation_adds_lineage_only_to_report_not_manifest(tmp_path,monkeypatch):
    wrapper=module('tools/run-dfine-windows-checkpoint-migration-activated-v3.py');saved=[]
    provenance={'purpose':'explicit-fake-no-authority','prior_failed_attempt':{'cost_preserved':True}}
    parent=SimpleNamespace(QA=tmp_path/'qa',write=lambda path,value:saved.append((path,value)),
        c=SimpleNamespace(require=lambda ok,code:None if ok else (_ for _ in ()).throw(ValueError(code))))
    report={'job_id':'explicit-pure-test','plan':{'same':True}}
    def execute():
        parent.write(parent.QA/'test.json',report);parent.write(tmp_path/'manifest.json',{'plan':report['plan']});return {'fake':True}
    parent.execute=execute;monkeypatch.setattr(wrapper,'core_parent',lambda:parent)
    monkeypatch.setattr(wrapper,'activation_provenance',lambda _:provenance)
    assert wrapper.execute()=={'fake':True}
    assert saved[0][1]['activation_provenance']==provenance and 'activation_provenance' not in saved[1][1]
    assert 'activation_provenance' not in report
