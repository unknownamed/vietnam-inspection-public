"""Read the frozen basic cleanup probe; never launch, resume or modify jobs."""
from pathlib import Path
import argparse
import hashlib
import importlib.util
import json
import time
from uuid import uuid4

PROJECT=Path(__file__).resolve().parent.parent
JOB='00000000-0000-4000-8000-5b95028fe82a'
SOURCE=PROJECT/'tools/run-lab-dfine-train-v3.py'
SOURCE_SHA='64944abc05337424102f0ecd095600f9d9f6a066e29ad208a89b3e98892e5abf'


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--audit',action='store_true')
    args=parser.parse_args()
    if not args.audit:
        print(json.dumps({'state':'not_executed'}));return 0
    if hashlib.sha256(SOURCE.read_bytes()).hexdigest()!=SOURCE_SHA:raise ValueError('fixed_training_source_changed')
    loader=importlib.util.spec_from_file_location('mnc_readonly_training_cleanup_probe',SOURCE)
    train=importlib.util.module_from_spec(loader);loader.loader.exec_module(train);train.load_fit_parent()
    path=train.QA/(JOB+'.json');raw=path.read_bytes();report=json.loads(raw)
    spec=train.reconstruct_spec(report['spec'],train.guard_module())
    if report['job_id']!=JOB or report.get('execution_attempted') is not True:raise ValueError('fixed_training_job_changed')
    constants=train.post_constants(spec,train.fit.fixed_plan())
    result={'schema_version':1,'job_id':JOB,'original_report_sha256':hashlib.sha256(raw).hexdigest(),
        'source_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),'model_called':False,
        'gpu_context_created':False,'signals_sent':False,'training_promotion_allowed':False,
        'bulk_checkpoint_or_runtime_bytes_read':False,'audits':[],'ssh_closed':None}
    client=None
    try:
        client=train.cuda.connect()
        for index in range(2):
            if index:time.sleep(.3)
            audit=train.cuda.remote_json(client,train.cuda.POST_AUDIT,constants,timeout=15,limit=2*1024**2)
            result['audits'].append({'audit':audit,'typed_cleanup':train.cuda.evaluate_cleanup(audit,spec)})
    finally:
        if client is not None:client.close();result['ssh_closed']=True
        if path.read_bytes()!=raw:raise ValueError('original_training_report_changed')
        destination=PROJECT/'qa-output/lab-cleanup'/(JOB+'-basic-'+str(uuid4())+'.json')
        destination.parent.mkdir(parents=True,exist_ok=True)
        with destination.open('x',encoding='utf-8') as stream:
            stream.write(json.dumps(result,indent=2,ensure_ascii=True,allow_nan=False)+'\n')
    print(json.dumps({'path':str(destination),'job_id':JOB,'ssh_closed':result['ssh_closed'],
        'audits':[{'state':(r['audit'].get('receipt') or {}).get('state'),**r['typed_cleanup'],
            'unit_inactive':r['audit'].get('unit_inactive'),'proc_scan_complete':r['audit'].get('proc_scan_complete'),
            'memory_psi_full_avg10':r['audit']['snapshot'].get('memory_psi_full_avg10'),
            'memory_available_bytes':r['audit']['snapshot'].get('memory_available_bytes')}
            for r in result['audits']]},ensure_ascii=True))
    return 0 if len(result['audits'])==2 and all(r['typed_cleanup'].get('cleanup_verified') is True for r in result['audits']) else 2


if __name__=='__main__':raise SystemExit(main())
