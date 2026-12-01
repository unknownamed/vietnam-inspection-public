"""Replay retained 9066 CPU diagnostic facts only; no payload/runtime rehash."""
from __future__ import annotations
import argparse
import ast
import hashlib
import json
import math
from pathlib import Path
from types import SimpleNamespace

PROJECT=Path(__file__).resolve().parents[1]
REPORT=PROJECT/'qa-output/dfine-windows-checkpoint-diagnostic-v1/00000000-0000-4000-8000-c5f4f9819f05.json'
REPORT_SHA='62b3601a5713cca555974337010c3fb1bdd237c80c0d4be98bc39f7e1f4ac3fd'
PARENT=PROJECT/'tools/run-dfine-windows-checkpoint-diagnostic.py'
PARENT_SHA='d1338b7f55a93304f14efaae7e6671f229607c504101e86a93b3de9fe7ebb2a4'
WORKER=PROJECT/'tools/diagnose-dfine-windows-checkpoint.py'
WORKER_SHA='c5fc70e531018c553b59bde0e24a800e46f717b3e8203d3d4d4cf8415bd44376'
ORIGINAL=PROJECT/'qa-output/dfine-local-fit-v1/00000000-0000-4000-8000-fca0b83e2bb4.json'
ORIGINAL_SHA='fa374ffc55f4a64e9f28c6b77e9957e9824e37b8f9090dea9ed195c3f554c232'
PAYLOAD_SHA='e86ed895fa935a65d95ba68ae918923d9995148cc652f3fce47439d589228b1d'
MANIFEST_SHA='4054c1e7a00ad657b4cad27fb3e4a7afcac9f9e0a383fcedf2272a9ba24f18a2'
FIT_PARENT_SHA='78aa248083f1ad228b29c61fedb741dfb747c3fcb477afd9823e53e321ca181e'
OUTPUT=REPORT.parent/'independent-9066-completion-replay.json'


def canonical(value):return json.dumps(value,ensure_ascii=False,sort_keys=True,separators=(',',':'),allow_nan=False).encode()
def sha(raw):return hashlib.sha256(raw).hexdigest()
def require(value,code):
    if value is not True:raise ValueError('dfine_cpu_replay_'+code)


def read(path,pin=None):
    path=Path(path).absolute();before=path.stat()
    require(not path.is_symlink() and before.st_nlink==1 and 0<before.st_size<=1024**2,'bounded_metadata_required')
    raw=path.read_bytes();after=path.stat()
    require((before.st_ino,before.st_size,before.st_mtime_ns)==(after.st_ino,after.st_size,after.st_mtime_ns),'metadata_changed')
    require(pin is None or sha(raw)==pin,'metadata_pin_changed')
    return raw,{'path':str(path),'sha256':sha(raw)}


def completion_predicate(report,parent_raw):
    """Extract exactly the frozen assignment; no parent function is invoked."""
    require(sha(parent_raw)==PARENT_SHA,'completion_source_changed')
    tree=ast.parse(parent_raw)
    function=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='execute_owned')
    assignments=[n for n in ast.walk(function) if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='verified' for t in n.targets)]
    require(len(assignments)==1,'completion_predicate_changed')
    leaf=report.get('diagnostic-result.json',{}).get('value',{})
    namespace={'report':report,'leaf':leaf,'attempts':leaf.get('load_attempts',[]),'error':report.get('error_code'),
        'worker':SimpleNamespace(FIT_REPORT_SHA=ORIGINAL_SHA,PAYLOAD_SHA=PAYLOAD_SHA,MANIFEST_SHA=MANIFEST_SHA),
        'runtime':SimpleNamespace(JOB_MEMORY_BYTES=8*1024**3)}
    return eval(compile(ast.Expression(assignments[0].value),'<exact-frozen-completion-predicate>','eval'),namespace)


def verify_records(report,original,parent_raw):
    require(completion_predicate(report,parent_raw) is True and report.get('overall_verified') is True
        and report.get('state')=='cpu_diagnostic_and_cleanup_verified_not_fit_qualified','frozen_completion_failed')
    require(original.get('overall_verified') is False and original.get('fit_probe_verified') is False
        and original.get('cleanup_verified') is True and original.get('gpu_cleanup_verified') is True,'original_failure_changed')
    require(report.get('parent_source_sha256')==PARENT_SHA and report['profile']['worker_sha256']==WORKER_SHA
        and report['profile']['failed_fit_parent_sha256']==FIT_PARENT_SHA,'source_profile_changed')
    require(report['profile']['source_fit_report_sha256']==ORIGINAL_SHA and report['profile']['source_payload_sha256']==PAYLOAD_SHA
        and report['profile']['source_payload_bytes']==751602648 and report['profile']['runtime_manifest_sha256']==MANIFEST_SHA,'input_profile_changed')
    require(report.get('process_group')=='private_windows_job' and report.get('job_assigned_before_resume') is True
        and report.get('breakaway_allowed') is False and type(report.get('remaining_processes')) is int
        and report['remaining_processes']==0 and report.get('exit_code')==0,'native_cleanup_changed')
    members=report.get('observed_owned_members');require(type(members) is list and len(members)==2,'owned_member_inventory_changed')
    identities=set()
    for member in members:
        require(set(member)=={'pid','owner_sid','process_created_filetime'} and type(member['pid']) is int and member['pid']>0
            and type(member['process_created_filetime']) is int and member['process_created_filetime']>0
            and member['owner_sid']==report['owner_sid'],'native_member_identity_changed')
        identities.add((member['pid'],member['process_created_filetime']))
    require(len(identities)==len(members) and (report['pid'],report['process_created_filetime']) in identities,'native_leader_changed')
    require(report['controls']['cpu_count']==4 and report['controls']['cpu_affinity_mask'].bit_count()==4
        and report['controls']['priority_class_value']==0x4000 and report['controls']['priority_class']=='BELOW_NORMAL','CPU_controls_changed')
    monitor=report['resource_monitor'];require(type(monitor.get('checks')) is int and monitor['checks']>0
        and type(monitor.get('max_gap_seconds')) in (int,float) and math.isfinite(monitor['max_gap_seconds'])
        and 0<=monitor['max_gap_seconds']<=5,'monitor_changed')
    leaf=report['diagnostic-result.json']['value'];payload=leaf['payload_before'];runtime=leaf['runtime_prepost']['before']
    require(payload==leaf['payload_after'] and payload['sha256']==PAYLOAD_SHA and payload['bytes']==751602648
        and payload['identity'][2:4]==[1,751602648] and payload['read_limit_bytes_per_second']==64*1024**2,'payload_prepost_changed')
    require(runtime==leaf['runtime_prepost']['after'] and runtime['manifest_sha256']==MANIFEST_SHA
        and runtime['actual_all_file_sha256_verified'] is True and runtime['pth_executed'] is False
        and runtime['environment']['file_count']==20413 and runtime['base_python']['file_count']==780,'runtime_prepost_changed')
    side=original['fit-probe_probe-roundtrip.receipt.json']['value']
    for attempt in leaf['load_attempts']:
        require(attempt.get('outcome')=='loaded' and attempt.get('stage')=='completed' and attempt.get('pickle_allowlist_extended') is False,'actual_load_outcome_changed')
        state=attempt['state'];require(state['binding']==side['binding'] and state['cursor']==side['cursor']
            and type(state['updates']) is int and state['updates']==1 and type(state['committed_exposures']) is int
            and state['committed_exposures']==2 and state['purpose']=='fit_probe_discarded' and state['model_tensor_count']==1441
            and state['all_model_state_on_cpu'] is True and state['tensor_finiteness_newly_verified'] is False,'actual_loaded_metadata_changed')
    require(leaf['safe_globals_added']==0 and leaf['safe_globals_removed']==2 and leaf['torch_version']=='2.9.1+cu128','weights_only_policy_changed')
    require(all(report.get(k) is False for k in ('fit_qualified','training_qualified','performance_qualified','gpu_used','gpu_queried','network_used','original_fit_report_modified')),'qualification_or_role_changed')
    return {'frozen_completion_predicate_replayed':True,'retained_native_job_cleanup_verified':True,'recorded_native_members':2,
        'retained_runtime_and_payload_prepost_verified':True,'runtime_environment_files':20413,'runtime_base_python_files':780,
        'actual_CPU_path_and_owned_handle_loads_succeeded':True,'model_state_tensors':1441,
        'original_fit_remains_unqualified':True,'original_failure_cause_proven':False,
        'interpretation':'Both CPU loads succeeded without the failed fit process resident model/optimizer allocations; neither a path fix nor the original cause is established.'}


def verify():
    raw,report_pin=read(REPORT,REPORT_SHA);report=json.loads(raw)
    parent_raw,parent_pin=read(PARENT,PARENT_SHA);_,worker_pin=read(WORKER,WORKER_SHA)
    original_raw,original_pin=read(ORIGINAL,ORIGINAL_SHA);original=json.loads(original_raw)
    artifacts=[]
    for key in ('diagnostic-result.json','diagnostic-phase.json'):
        record=report[key];path=Path(report['cwd'])/key;require(record['path']==str(path),'artifact_path_changed')
        artifact,pin=read(path,record['sha256']);require(json.loads(artifact)==record['value'],'artifact_value_changed');artifacts.append(pin)
    result=verify_records(report,original,parent_raw)
    require(report['diagnostic-phase.json']['value']['phase']=='completed','terminal_phase_changed')
    source_pins=[]
    # Small reviewed code bytes only; never read model, runtime inventory or DB.
    for relative,pin in [('mnc_harness/dfine_windows_runtime.py','a920207e2aac10daa17906ed7f5761d9e3ba1b34a18be82fe2ea68a39f1a0c2d'),
        ('tools/run-dfine-local-fit.py',FIT_PARENT_SHA),('mnc_harness/process_runner.py','320e9d40174fde5062920100ad7a49206dc35ad654323da05d08a379f8d55fe6'),
        ('mnc_harness/local_gpu_job.py','7bcd7c991368d0e36b2b7621164f46fe9b9ffafb8c6f13ca9943d28336058fde')]:
        _,code_pin=read(PROJECT/relative,pin);source_pins.append(code_pin)
    read(REPORT,REPORT_SHA);read(ORIGINAL,ORIGINAL_SHA)
    return {'schema_version':1,'purpose':'independent_retained_9066_CPU_diagnostic_completion_replay_v1',
        'report':report_pin,'parent_source':parent_pin,'worker_source':worker_pin,'original_failed_fit':original_pin,
        'artifacts':artifacts,'reviewed_ancestor_sources':source_pins,**result,
        'diagnostic_elapsed_wall_seconds':report['elapsed_wall_seconds'],'original_fit_elapsed_seconds':original['elapsed_wall_seconds'],
        'payload_or_runtime_tree_rehashed':False,'Torch_imported':False,'new_process_or_GPU_or_network_used':False,
        'live_fourth_cycle_files_or_DB_opened':False,'fresh_process_observation_performed':False,'fit_or_training_or_performance_qualified':False}


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--verify',action='store_true');args=parser.parse_args(argv)
    if not args.verify:print(json.dumps({'state':'not_verified','Torch_imported':False}));return 0
    result=verify();result['verifier_source']={'path':str(Path(__file__)),'sha256':sha(Path(__file__).read_bytes())}
    raw=canonical(result);require(len(raw)<=12288,'bounded_summary_required')
    with OUTPUT.open('xb') as stream:stream.write(raw)
    print(json.dumps({'state':'retained_CPU_diagnostic_independently_verified','proof':str(OUTPUT),'sha256':sha(raw),
        'original_fit_qualified':False,'original_failure_cause_proven':False}));return 0


if __name__=='__main__':raise SystemExit(main())
