"""Default-closed activation and narrow safe-global successor; no Torch/Job."""
import ast
from contextlib import contextmanager
import hashlib
import importlib.util
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

PROJECT=Path(__file__).parents[1]


def module(relative):
    path=PROJECT/relative;spec=importlib.util.spec_from_file_location('_migration_activation_fixture_'+path.stem.replace('-','_'),path)
    value=importlib.util.module_from_spec(spec);spec.loader.exec_module(value);return value


def test_old_three_sources_stay_closed_and_exact():
    for path,pin in (('mnc_harness/dfine_windows_checkpoint_migration.py','7332d4dd45c1aa90c15b92d6ae165425877cbee0a302dfab4620ef05580cfd50'),
        ('tools/migrate-dfine-windows-checkpoint.py','1ba46f9a59f84eea15be6c7db6d18276b4a268afde2a6ba0eccda5a642b4273c'),
        ('tools/run-dfine-windows-checkpoint-migration.py','44ab6a0016991a91ed8c965217857e9d66845022d02f9656c62de020b869ae93')):
        assert hashlib.sha256((PROJECT/path).read_bytes()).hexdigest()==pin
    assert module('tools/run-dfine-windows-checkpoint-migration.py').REGISTRATION_SHA is None
    assert module('tools/run-dfine-windows-checkpoint-migration-v2.py').REGISTRATION_SHA is None


def test_v2_worker_only_source_bindings_and_safe_allowlist_clear_change():
    original=(PROJECT/'tools/migrate-dfine-windows-checkpoint.py').read_text(encoding='utf-8')
    source=(PROJECT/'tools/migrate-dfine-windows-checkpoint-v2.py').read_text(encoding='utf-8')
    source=source.replace('dfine_windows_checkpoint_migration_v2','dfine_windows_checkpoint_migration').replace('migrate-dfine-windows-checkpoint-v2.py','migrate-dfine-windows-checkpoint.py').replace('dfine-windows-checkpoint-migration-v2','dfine-windows-checkpoint-migration-v1')
    tree=ast.parse(source)
    class RemoveTightening(ast.NodeTransformer):
        def visit_Expr(self,node):
            return None if isinstance(node.value,ast.Call) and ast.unparse(node.value.func)=='torch.serialization.clear_safe_globals' else self.generic_visit(node)
    assert ast.dump(RemoveTightening().visit(tree),include_attributes=False)==ast.dump(ast.parse(original),include_attributes=False)


@pytest.mark.parametrize('cuda_initialized',[False,True])
def test_exact_import_guard_clears_only_user_allowlist_before_cpu_weights_only(cuda_initialized,tmp_path):
    path=PROJECT/'tools/migrate-dfine-windows-checkpoint-v2.py';run=next(n for n in ast.parse(path.read_bytes()).body if isinstance(n,ast.FunctionDef) and n.name=='run')
    index=next(i for i,n in enumerate(run.body) if isinstance(n,ast.Import) and any(a.name=='torch' for a in n.names))
    nodes=run.body[index+1:index+3];events=[];defaults=[object(),object()];env=tmp_path/'env'
    def clear():events.append('clear');defaults.clear()
    fake=SimpleNamespace(__version__='2.9.1+cu128',__file__=str(env/'Lib/site-packages/torch/__init__.py'),
        cuda=SimpleNamespace(is_initialized=lambda:cuda_initialized),serialization=SimpleNamespace(clear_safe_globals=clear,get_safe_globals=lambda:defaults))
    code=compile(ast.Module(body=nodes,type_ignores=[]),str(path),'exec');ns={'torch':fake,'env':env,'Path':Path}
    if cuda_initialized:
        with pytest.raises(ValueError,match='cpu_weights_only_torch_required'):exec(code,ns)
    else:exec(code,ns)
    assert defaults==[] and events==['clear']


def test_activation_pending_blocks_before_core_loading_outputs_or_execution(tmp_path,monkeypatch,capsys):
    wrapper=module('tools/run-dfine-windows-checkpoint-migration-activated.py');wrapper.REGISTRATION_SHA=None
    monkeypatch.setattr(wrapper,'source_module',lambda *a,**k:pytest.fail('registration first'))
    assert wrapper.main([])==0 and wrapper.main(['--execute'])==2
    assert 'activation_registration_pending' in capsys.readouterr().out and not list(tmp_path.iterdir())


def test_core_parent_loaded_from_verified_bytes_keeps_registration_closed(monkeypatch):
    wrapper=module('tools/run-dfine-windows-checkpoint-migration-activated.py')
    monkeypatch.setattr(wrapper,'REGISTRATION_SHA',None)
    before=set(__import__('sys').modules);parent=wrapper.core_parent(registered=False)
    assert parent.REGISTRATION_SHA is None and parent.ROOT==PROJECT/'runtime/dfine-windows-checkpoint-migration-v2'
    assert not {'torch','torchvision','paramiko'}&(set(__import__('sys').modules)-before)


def test_activation_adds_own_provenance_only_to_parent_reports(tmp_path,monkeypatch):
    wrapper=module('tools/run-dfine-windows-checkpoint-migration-activated.py');saved=[]
    profile={'entrypoint_sha256':'a'*64,'registration':{'sha256':'b'*64}}
    parent=SimpleNamespace(QA=tmp_path/'qa',write=lambda path,value:saved.append((path,value)),c=SimpleNamespace(require=lambda ok,code:None if ok else (_ for _ in ()).throw(ValueError(code))))
    report={'job_id':'explicit-pure-fixture','plan':{'unchanged':True},'state':'fixture_not_real_execution'}
    def execute():
        parent.write(parent.QA/'job.json',report);parent.write(tmp_path/'manifest.json',{'plan':report['plan']})
        return {'explicit_fixture':True}
    parent.execute=execute;monkeypatch.setattr(wrapper,'core_parent',lambda:parent);monkeypatch.setattr(wrapper,'activation_provenance',lambda p:profile)
    assert wrapper.execute()=={'explicit_fixture':True}
    assert saved[0][1]=={**report,'activation_provenance':profile} and 'activation_provenance' not in saved[1][1]
    assert 'activation_provenance' not in report


def test_registered_prepare_rederives_actual_450_fit_transfer_without_payload_read(monkeypatch):
    wrapper=module('tools/run-dfine-windows-checkpoint-migration-activated.py');before=set(__import__('sys').modules)
    original_open=Path.open
    def no_tensor_payload_open(path,*args,**kwargs):
        if path.name=='source-checkpoint.pth':pytest.fail('metadata preparation must not read checkpoint contents')
        return original_open(path,*args,**kwargs)
    monkeypatch.setattr(Path,'open',no_tensor_payload_open)
    context=wrapper.prepare();plan=context['plan']
    assert plan['updates']==450 and plan['committed_exposures']==7130 and plan['cursor']=={'epoch':7,'index':144}
    assert plan['fresh_fit_report_sha256']=='7f519b7c93a53a6e182e8f09dd15183eb283b1ae1e8608b9270850bd12082523'
    assert plan['transfer_report_sha256']=='f4ea2768dadec6f5cea7aa98e32dab4f8cd037bfa5e069d00dca166b19ef7490'
    assert plan['migration_worker_sha256']=='fbcad101f3e1f89589199a0dba7c41c1904ce0ec09bcbe0f7ee3dd7673f6c8fa'
    assert context['activation_provenance']['registration']['sha256']==wrapper.REGISTRATION_SHA
    assert context['history']['attempt_count']==4 and context['history']['sha256']=='08f700a9f7afdf393c9349373acf2fb88587708f9ec5eb0e24846ac1052dea12'
    assert not {'torch','torchvision','paramiko'}&(set(__import__('sys').modules)-before)


@pytest.mark.parametrize('change',['config_pin','root_proof_pin','root_proof_cleanup','root_proof_wrong_report'])
def test_wrong_activation_evidence_holds_before_any_process_or_outputs(tmp_path,monkeypatch,capsys,change):
    wrapper=module('tools/run-dfine-windows-checkpoint-migration-activated.py')
    if change=='config_pin':wrapper.REGISTRATION_SHA='a'*64
    elif change=='root_proof_pin':wrapper.TRANSFER_ROOT_PROOF_SHA='a'*64
    else:
        proof=json.loads(wrapper.TRANSFER_ROOT_PROOF.read_bytes())
        if change=='root_proof_cleanup':proof['cleanup_verified']=None
        else:proof['report_sha256']='a'*64
        raw=json.dumps(proof).encode();wrapper.TRANSFER_ROOT_PROOF=tmp_path/'controlled-proof.json';wrapper.TRANSFER_ROOT_PROOF.write_bytes(raw)
        wrapper.TRANSFER_ROOT_PROOF_SHA=hashlib.sha256(raw).hexdigest()
    assert wrapper.main(['--execute'])==2
    assert json.loads(capsys.readouterr().out)['state']=='not_started_or_interrupted'
