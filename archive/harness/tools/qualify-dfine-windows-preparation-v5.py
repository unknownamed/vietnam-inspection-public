"""Read-only metadata qualification of exact completed Windows preparation V5.

No preparation/model/GPU/network starts, and no multi-GB runtime rehash. The
recorded protected install inventory is bound by its actual raw manifest SHA;
the future admitted fit must freshly verify payload bytes under its own limits.
"""
from __future__ import annotations
import argparse
import ast
import copy
import hashlib
import json
from pathlib import Path,PurePosixPath
import stat
import sys
from types import ModuleType

PROJECT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(PROJECT))
JOB='00000000-0000-4000-8000-aa50ef6c287e'
REPORT=PROJECT/'qa-output/dfine-windows-preparation-v5'/(JOB+'.json')
REPORT_SHA='31d63417630b77de5e70822498f0cb4c915187f5766c51e93a3a87ebc851478d'
PARENT=PROJECT/'tools/run-dfine-windows-runtime-preparation-v5.py'
PARENT_SHA='704f76bf4fd25811b1b0182053ef9d19752a46858e9c9e9b2ac0144556fec255'
FREEZE=PROJECT/'qa-output/dfine-windows-preparation-v5-source-freeze.json'
FREEZE_SHA='7ab7b96665f65398b1246918234b6b62925a1ecf15286f8714aba982280066ff'
OFFLINE=PROJECT/'qa-output/dfine-windows-preparation-v5-all41-offline-audit.json'
OFFLINE_SHA='037028d2a8d3154e5867b48fc809f261b1104c54d970e040c175a53d9b46bf55'


def canonical(v):return json.dumps(v,sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False).encode()
def sha(raw):return hashlib.sha256(raw).hexdigest()
def require(value,code):
    if value is not True:raise ValueError('dfine_preparation_qualification_'+code)


def raw_pin(path,expected=None,limit=8*1024**2):
    path=Path(path).absolute()
    for p in (path,*path.parents):
        info=p.lstat()
        require(not stat.S_ISLNK(info.st_mode) and not(getattr(info,'st_file_attributes',0)&0x400),'path_alias')
    before=path.stat();key=lambda s:(s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_nlink)
    require(stat.S_ISREG(before.st_mode) and before.st_nlink==1 and 0<before.st_size<=limit,'bounded_metadata_required')
    raw=path.read_bytes();require(key(path.stat())==key(before),'metadata_identity_changed')
    if expected is not None:require(sha(raw)==expected,'pinned_bytes_changed')
    return raw,{'path':str(path),'sha256':sha(raw),'bytes':len(raw)}


def record(path,expected=None,limit=8*1024**2):
    raw,pin=raw_pin(path,expected,limit);return json.loads(raw),pin


def qualify():
    initial_ml={name for name in ('torch','torchvision','numpy','PIL') if name in sys.modules}
    report,report_pin=record(REPORT,REPORT_SHA);freeze,freeze_pin=record(FREEZE,FREEZE_SHA);offline,offline_pin=record(OFFLINE,OFFLINE_SHA)
    for relative,expected in freeze['source_pins'].items():raw_pin(PROJECT/relative,expected)
    raw,parent_pin=raw_pin(PARENT,PARENT_SHA)
    parent=ModuleType('_fixed_readonly_windows_preparation_V5');parent.__file__=str(PARENT);sys.modules[parent.__name__]=parent
    exec(compile(raw,str(PARENT),'exec'),parent.__dict__)
    worker,native,members,support=parent.metadata()  # Verified sources/base DLLs only; no Job or model start.
    cwd=parent.ROOT/JOB
    require(report['job_id']==JOB and report['cwd']==str(cwd) and report['parent_source_sha256']==PARENT_SHA,'job_source_binding')
    require(report['state']=='private_runtime_prepared_and_cpu_cleanup_verified' and report['overall_verified'] is True
        and report['source_pins_unchanged'] is True and report['execution_attempted'] is True
        and type(report['exit_code']) is int and report['exit_code']==0 and report['cleanup_verified'] is True
        and type(report['remaining_processes']) is int and report['remaining_processes']==0,'completed_cleanup_required')
    require(report['process_group']=='private_windows_job' and report['job_assigned_before_resume'] is True
        and report['breakaway_allowed'] is False and type(report['pid']) is int and report['pid']>0
        and type(report['process_created_filetime']) is int and report['process_created_filetime']>0,'native_ownership_required')
    require(all(report[k] is False for k in ('model_imported','gpu_used','gpu_queried','source_environment_modified')),'CPU_only_flags')
    require(any(m['pid']==report['pid'] and m['owner_sid']==report['owner_sid']
        and m['process_created_filetime']==report['process_created_filetime'] for m in report['observed_owned_members']),'owned_history_missing')
    require(report['prior_failed_preparation']==parent.prior_failure(),'failure_cost_history_changed')
    source={'installer':parent.WORKER_SHA,'runtime_controls':parent.RUNTIME_SHA,'native_job':parent.NATIVE_SHA,
        'native_members':parent.OWNED_MEMBERS_SHA,'python':parent.PYTHON_SHA,'dependency_lock':worker.LOCK_SHA,'wheel_planner':worker.PLANNER_SHA}
    require(report['source_pins']==source,'source_registration_changed')
    leaf={};audit={};artifacts={}
    for name in ('preparation-result.json','preparation-progress.json','wheel-audit.json'):
        pin=report[name];require(pin['path']==str(cwd/name),'owned_artifact_path_changed')
        value,verified=record(pin['path'],pin['sha256'],1024**2);require(canonical(value)==canonical(pin['value']),'artifact_copy_changed')
        artifacts[name]=verified
        if name=='preparation-result.json':leaf=value
        elif name=='wheel-audit.json':audit=value
        else:require(value['phase']=='completed','progress_not_completed')
    require(not(cwd/'preparation-failure.json').exists(),'unexpected_failure_artifact')
    manifest=worker.ENV/'installed-runtime-manifest.json'
    # Replay the exact frozen completion expression without execute() or any
    # mocked authority. Its only calls are metadata/base/file SHA readbacks.
    execute=next(n for n in ast.parse(raw).body if isinstance(n,ast.FunctionDef) and n.name=='execute')
    assignments=[n for n in ast.walk(execute) if isinstance(n,ast.Assign) and isinstance(n.value,ast.BoolOp)
        and any(isinstance(t,ast.Name) and t.id=='positive' for t in n.targets)]
    require(len(assignments)==1,'frozen_positive_expression_missing')
    expression=ast.Module(body=[copy.deepcopy(assignments[0])],type_ignores=[]);ast.fix_missing_locations(expression)
    context={**parent.__dict__,'result':report,'leaf':leaf,'audit':audit,'cwd':cwd,'manifest':manifest,'worker':worker}
    exec(compile(expression,str(PARENT),'exec'),context)
    require(context['positive'] is True,'frozen_completion_validator_rejected')
    inventory,manifest_pin=record(manifest,leaf['manifest_sha256'])
    lock,lock_pin=record(worker.LOCK,worker.LOCK_SHA)
    expected={r['name']:r for r in lock['packages']}
    require(len(expected)==41 and inventory['packages']=={name:r['version'] for name,r in expected.items()},'exact41_distribution_set_changed')
    require(inventory['environment']==str(worker.ENV) and inventory['purpose']=='dfine_windows_private_runtime_inventory_v1'
        and inventory['schema_version']==1 and inventory['lock_sha256']==worker.LOCK_SHA
        and inventory['installer_source_sha256']==parent.WORKER_SHA and inventory['pre_environment_wheel_audit']==leaf['pre_environment_wheel_audit'],
        'manifest_registration_changed')
    require(all(inventory[k] is False for k in ('hardlinks_allowed','python_pth_execution_allowed','model_imported','gpu_used'))
        and inventory['fresh_environment_not_clone'] is True,'manifest_runtime_scope_changed')
    for name,count in [('files',leaf['file_count']),('base_python_files',leaf['base_python_file_count'])]:
        rows=inventory[name];require(len(rows)==count and sha(canonical(rows))==inventory[name+'_sha256'],'inventory_metadata_digest_changed')
        seen=set()
        for row in rows:
            relative=PurePosixPath(row['path'])
            require(not relative.is_absolute() and str(relative)==row['path'] and '..' not in relative.parts
                and '\\' not in row['path'] and ':' not in row['path'] and row['path'].casefold() not in seen
                and type(row['bytes']) is int and row['bytes']>=0,'inventory_path_or_size_changed')
            seen.add(row['path'].casefold())
    require(len(inventory['wheel_proofs'])==41 and set(r['name'] for r in audit['packages'])==set(expected),'audit_exact41_changed')
    proofs={p['filename']:p for p in inventory['wheel_proofs']}
    offline_rows={r['name']:r for r in offline['wheels']}
    for row in audit['packages']:
        locked=expected[row['name']];proof=proofs[locked['filename']]
        require(row['version']==locked['version'] and row['wheel_sha256']==locked['sha256']==proof['sha256']
            and row['plan_sha256']==proof['plan_sha256'] and row['metadata_sha256']==proof['wheel_dependency_metadata_readback']['metadata_sha256'],
            'wheel_audit_record_changed')
        prior=offline_rows[row['name']]
        require(row['wheel_sha256']==prior['whole_archive_sha256'] and row['plan_sha256']==prior['strict_plan_sha256']
            and row['metadata_sha256']==prior['metadata']['metadata_sha256'],'independent_offline_audit_changed')
    base=parent.runtime.verify_base_python()
    require(leaf['base_python']==base and inventory['base_python_root']==str(sys.base_prefix),'base_python_pins_changed')
    launcher=worker.ENV/'Scripts/python.exe';_,launcher_pin=raw_pin(launcher,leaf['environment_launcher_sha256'],1024**2)
    require(next(r for r in inventory['files'] if r['path']=='Scripts/python.exe')['sha256']==launcher_pin['sha256'],'environment_launcher_changed')
    raw_pin(REPORT,REPORT_SHA);raw_pin(PARENT,PARENT_SHA);raw_pin(manifest,manifest_pin['sha256'])
    require(not({name for name in ('torch','torchvision','numpy','PIL') if name in sys.modules}-initial_ml),'unexpected_ML_import')
    return {'schema_version':1,'purpose':'independent_completed_windows_DFINE_preparation_V5_metadata_qualification',
        'state':'prepared_runtime_manifest_metadata_and_recorded_cleanup_qualified_not_model_probed','report':report_pin,
        'frozen_parent':parent_pin,'source_freeze':freeze_pin,'independent_all41_offline_audit':offline_pin,'source_pins':source,
        'artifacts':artifacts,'environment_manifest':manifest_pin,'environment':str(worker.ENV),'file_count':leaf['file_count'],
        'base_python_file_count':leaf['base_python_file_count'],'package_count':41,'base_python':base,'environment_launcher':launcher_pin,
        'recorded_cleanup_verified':True,'recorded_private_job_remaining_processes':0,'actual_exit_code':0,
        'actual_elapsed_wall_seconds':report['elapsed_wall_seconds'],'prior_failures_and_cost_preserved':True,
        'frozen_completion_expression_replayed':True,'all41_audit_and_RECORD_plan_metadata_rechecked':True,
        'installed_runtime_payloads_freshly_rehashed':False,'actual_installer_recorded_full_inventory_hash':True,
        'fresh_native_process_observation_performed':False,'fit_probe_passed':False,'training_qualified':False,'performance_qualified':False,
        'model_imported':False,'GPU_queried':False,'SSH_used':False,'network_used':False,'runtime_mutated':False,
        'factory_qualified':False,'confidence':None}


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--qualify',action='store_true');args=parser.parse_args(argv)
    if not args.qualify:print(json.dumps({'state':'not_qualified','model_imported':False,'GPU_queried':False}));return 0
    print(json.dumps(qualify(),ensure_ascii=False));return 0


if __name__=='__main__':raise SystemExit(main())
