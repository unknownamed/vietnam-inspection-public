"""Read-only independent quiescence audit of fixed failed CPU inspection."""
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import time
from uuid import uuid4

PROJECT=Path(__file__).resolve().parent.parent
JOB='00000000-0000-4000-8000-6d081fcb6e20'
REPORT=PROJECT/'qa-output/dfine-checkpoint-inspection'/(JOB+'.json')
REPORT_SHA='0f9abc8d6fcd2a7734109bd895439ea7c9120501a5d1fa773078bc42cf8caebc'
PARENT=PROJECT/'tools/run-lab-dfine-checkpoint-inspection.py'
PARENT_SHA='eee9b7583b8d5808eb1bd2aedf58639dbb474c1a8745fafbacc3a1c6eb1b8046'
KEYS=r'''
module=load_guard();rows=[]
for raw in c['recorded_keys']:
    expected=tuple(raw)
    try:current=module.read_process_key(expected[0]);absent=current!=expected
    except(FileNotFoundError,ProcessLookupError):current=None;absent=True
    rows.append({'recorded_key':list(expected),'observed_key':None if current is None else list(current),
        'recorded_identity_absent':absent})
print(json.dumps({'identities':rows,'observed_monotonic':time.monotonic(),'signals_sent':False}))
'''


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--audit',action='store_true');args=parser.parse_args(argv)
    if not args.audit:print(json.dumps({'state':'not_executed'}));return 0
    raw=REPORT.read_bytes()
    if hashlib.sha256(raw).hexdigest()!=REPORT_SHA or hashlib.sha256(PARENT.read_bytes()).hexdigest()!=PARENT_SHA:
        raise ValueError('quiescence_fixed_sources_changed')
    loader=importlib.util.spec_from_file_location('_inspection_quiescence_parent',PARENT)
    parent=importlib.util.module_from_spec(loader);loader.loader.exec_module(parent)
    dev,contract,cuda,deps,guard,tiny=parent.tools();report=json.loads(raw)
    value=dict(report['spec']);command=dict(value.pop('command'))
    command['arguments']=tuple(command['arguments']);command['readonly_file_pins']=tuple(tuple(v) for v in command['readonly_file_pins'])
    spec=guard.JobSpec(**{**value,'policy':guard.GuardPolicy(**value['policy'])},command=guard.ReviewedCommand(**command))
    recorded=report['post_exit_audit']['receipt']['owned_identity_keys']
    if spec.job_id!=JOB or spec.gpu_uuid is not None or not recorded:raise ValueError('quiescence_fixed_cpu_job_required')
    constants=cuda.audit_constants(spec);constants['recorded_keys']=recorded
    result={'schema_version':1,'purpose':'independent_postfailure_owned_quiescence_not_original_cleanup_promotion',
        'original_report_sha256':REPORT_SHA,'original_cleanup_verified':report['cleanup_verified'],
        'source_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),'job_id':JOB,
        'original_report_modified':False,'run_ledger_modified':False,'model_called':False,
        'gpu_context_created':False,'signals_sent':False,'ssh_connection_closed':False,'observations':[]}
    client=None
    try:
        client=cuda.connect()
        for index in range(2):
            if index:time.sleep(.3)
            audit=cuda.remote_json(client,cuda.POST_AUDIT,constants,timeout=20)
            keys=cuda.remote_json(client,cuda.COMMON+KEYS,constants,timeout=15)
            snapshot=cuda.typed_snapshot(audit['snapshot']);oldkeys={tuple(v) for v in recorded}
            no_gpu=not any((p.pid,p.uid,p.start_ticks) in oldkeys for p in snapshot.gpu_processes)
            verified=(audit.get('unit_inactive') is True and audit.get('cgroup_members')==[]
                and audit.get('guardian_identity_absent') is True and audit.get('owned_cwd_processes')==[]
                and audit.get('proc_scan_complete') is True and audit.get('source_pins_unchanged') is True
                and snapshot.gpu_telemetry_complete is True and no_gpu
                and -.1<=keys['observed_monotonic']-snapshot.observed_monotonic<=2
                and len(keys['identities'])==len(recorded) and all(v['recorded_identity_absent'] is True for v in keys['identities']))
            result['observations'].append({'actual_audit':audit,'recorded_identity_observation':keys,
                'external_quiescence_verified':verified})
    finally:
        if client is not None:client.close();result['ssh_connection_closed']=True
        if REPORT.read_bytes()!=raw:raise ValueError('original_report_changed')
        target=PROJECT/'qa-output/lab-cleanup'/(JOB+'-external-'+str(uuid4())+'.json')
        target.parent.mkdir(parents=True,exist_ok=True)
        with target.open('x',encoding='utf-8') as stream:stream.write(json.dumps(result,indent=2,allow_nan=False)+'\n')
    valid=len(result['observations'])==2 and all(v['external_quiescence_verified'] for v in result['observations'])
    print(json.dumps({'path':str(target),'sha256':hashlib.sha256(target.read_bytes()).hexdigest(),
        'external_quiescence_verified':valid,'ssh_connection_closed':result['ssh_connection_closed'],
        'original_cleanup_verified':report['cleanup_verified'],'remaining_recorded_gpu_processes':0 if valid else None,
        'identity_observations':[v['recorded_identity_observation']['identities'] for v in result['observations']]}))
    return 0 if valid else 2


if __name__=='__main__':raise SystemExit(main())
