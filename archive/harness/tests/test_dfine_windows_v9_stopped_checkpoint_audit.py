"""Typed synthetic CPU audit fixtures only: no TRAIN, CUDA or native queries."""
import importlib.util
from copy import deepcopy
from pathlib import Path
import pytest
from mnc_harness import dfine_windows_evaluation_v2 as ev
from mnc_harness import dfine_windows_checkpoint_migration_v5 as mc
import test_dfine_windows_training_v9 as old
import test_dfine_windows_training_v4 as typed

PROJECT=Path(__file__).resolve().parents[1]


def entry():
    spec=importlib.util.spec_from_file_location('_stopped950_audit_fixture',PROJECT/'tools/run-dfine-windows-v9-stopped-checkpoint-audit.py')
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module);return module


@pytest.fixture
def sample(tmp_path,monkeypatch):
    f=old.sample.__wrapped__(tmp_path,monkeypatch);m=entry();m.PROJECT=tmp_path
    m.SELECTED=tmp_path/m.c.STAGE_ROOT/m.GPU_JOB/'training'
    stage=deepcopy(f.report['audit_stage']);body=stage['result.json']['value'];cp=body['durable_checkpoint']
    cp.update(deepcopy(m.EXPECTED),path=str(m.SELECTED/'checkpoints/fixture950.pth'),purpose='training',gradients_pending=False)
    cp.update(deepcopy(ev.PRECISION))
    cp['pointer']={'path':str(m.SELECTED/'latest.checkpoint.json'),'sha256':m.POINTER['sha256']}
    cp['commit']={'path':str(m.SELECTED/'checkpoints/fixture950.commit.json'),'sha256':'5'*64}
    cp['receipt']={'path':str(m.SELECTED/'checkpoints/fixture950.receipt.json'),'sha256':'6'*64}
    body.update(gpu_stage_job_id=m.GPU_JOB,source_pins_unchanged=True)
    typed.decorate(stage,f.registration,tmp_path/m.c.STAGE_ROOT)
    manifest={'role':'post_exit_cpu_audit','resume':f.initial,'selected_output':str(m.SELECTED),
        'gpu_stage_job_id':m.GPU_JOB,'gpu_stage_externally_cleaned':True,'source_registration':f.registration,
        'source_registration_sha256':m.c.fingerprint(f.registration),'parent_guard':stage['parent_guard']['header']}
    cwd=Path(stage['cwd']);cwd.mkdir(parents=True,exist_ok=True)
    stage['invocation']={'manifest_sha256':m.c.fingerprint(manifest)}
    (cwd/'manifest.json').write_bytes(m.c.canonical(manifest))
    def resign():
        stage['result.json']['sha256']=m.c.fingerprint(body)
        Path(stage['result.json']['path']).write_bytes(m.c.canonical(body))
        typed.v2.marker(stage,f.registration)
    resign()
    context={'base':{'registration':f.registration,'binding':f.initial['binding'],'initial_resume':f.initial,'mc':mc},
        'evaluation':ev,'io':old.io,'source_commit':{'receipt':{'sha256':'6'*64},'payload':{'path':'checkpoints/fixture950.pth'}},
        'source_receipt':deepcopy(ev.PRECISION),'gpu_commit_sha256':'5'*64}
    return m,stage,context,resign


def test_typed_native_CPU_audit_accepts_exact950_and_not_800(sample):
    m,stage,context,_=sample;proof=m.validate_cpu(stage,context=context)
    assert proof['updates']==950 and proof['committed_exposures']==15050 and proof['cursor']=={'epoch':15,'index':80}
    assert stage['gpu_used'] is stage['gpu_queried'] is False


@pytest.mark.parametrize('damage',['old800','cleanup','runtime','precision','payload','publisher','CPU_role','binding','raw_tamper','manifest'])
def test_any_unqualified_CPU_or_lineage_boundary_holds(sample,damage):
    m,stage,context,resign=sample;body=stage['result.json']['value'];cp=body['durable_checkpoint']
    if damage=='old800':cp.update(updates=800,committed_exposures=12680,cursor={'epoch':12,'index':704})
    elif damage=='cleanup':stage['cleanup_verified']=False
    elif damage=='runtime':body['runtime']['actual_all_file_sha256_verified']=False
    elif damage=='precision':cp['autocast_enabled']=True
    elif damage=='payload':cp['sha256']='9'*64
    elif damage=='publisher':body['publication_source_sha256']='9'*64
    elif damage=='CPU_role':body['gpu_used']=True
    elif damage=='binding':cp['binding']['settings_sha256']='9'*64
    elif damage=='manifest':stage['invocation']['manifest_sha256']='9'*64
    resign()
    if damage=='raw_tamper':Path(stage['result.json']['path']).write_bytes(b'{}')
    with pytest.raises((ValueError,KeyError)):m.validate_cpu(stage,context=context)


def test_default_import_and_CLI_never_create_GPU_or_claim(tmp_path,monkeypatch):
    m=entry();monkeypatch.setattr(m,'ROOT',tmp_path/'absent')
    monkeypatch.setattr(m,'prepare',lambda:pytest.fail('default CLI cannot inspect or reserve anything'))
    assert m.main([])==0 and list(tmp_path.iterdir())==[]
