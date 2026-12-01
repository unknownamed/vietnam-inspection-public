"""Read only bounded artifacts of the fixed failed CPU recovery; default inert."""
import argparse
from dataclasses import asdict
import hashlib
import importlib.util
import json
from pathlib import Path
import sys

PROJECT=Path(__file__).resolve().parent.parent
JOB='00000000-0000-4000-8000-b7f35452c18b'
REPORT=PROJECT/('qa-output/dfine-training-recovery/'+JOB+'.json')
REPORT_SHA='2ade01221c00e50dafadd7bf15c84178c5a8d050ace8768b980b8346612999f9'
PARENT=PROJECT/'tools/run-lab-dfine-training-recovery.py'
PARENT_SHA='b920db3f6fb961c6af9d0bae2d879c8b1406f56d2d034c7e7c8b9cc5d9118b0b'

READ=r'''
folder=pathlib.Path(c['cwd']);directory(folder)
rows={}
for name in ('recovery-runtime-receipt.json','recovery-runtime-result.json',
             'recovery-runtime-receipt.new','recovery-runtime-result.new'):
    path=folder/name
    try:info=path.lstat()
    except FileNotFoundError:rows[name]={'exists':False};continue
    row={'exists':True,'bytes':info.st_size,'uid':info.st_uid,'nlink':info.st_nlink,'mode':oct(stat.S_IMODE(info.st_mode))}
    if info.st_uid!=1015 or not stat.S_ISREG(info.st_mode) or stat.S_IMODE(info.st_mode)!=0o600 or info.st_size>1024**2:
        row['read']='identity_or_size_rejected'
    elif info.st_nlink!=1:row['read']='metadata_only_non_single_link'
    else:
        raw=content(path,1024**2);value=json.loads(raw)
        row.update(sha256=hashlib.sha256(raw).hexdigest(),read='bounded_private_json',
                   fields={k:value.get(k) for k in ('state','purpose','source_sha256','guard_job_id','original_job_id')})
    rows[name]=row
print(json.dumps({'artifacts':rows,'model_imported':False,'gpu_context_created':False,'qualification_allowed':False}))
'''


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--audit',action='store_true');args=parser.parse_args(argv)
    if not args.audit:print(json.dumps({'state':'not_executed'}));return 0
    raw=REPORT.read_bytes();assert hashlib.sha256(raw).hexdigest()==REPORT_SHA
    assert hashlib.sha256(PARENT.read_bytes()).hexdigest()==PARENT_SHA
    loader=importlib.util.spec_from_file_location('_fixed_cpu_recovery_probe_parent',PARENT)
    parent=importlib.util.module_from_spec(loader);sys.modules[loader.name]=parent;loader.loader.exec_module(parent)
    dev,contract,cuda,_dependencies=parent.tools();original=dev.parse(raw)
    assert original['cleanup_verified'] is True and original['job_id']==JOB and original['ssh_connection_closed'] is True
    value=dict(original['spec']);command=dict(value.pop('command'))
    command['arguments']=tuple(command['arguments']);command['readonly_file_pins']=tuple(tuple(row) for row in command['readonly_file_pins'])
    spec=cuda.JobSpec(**{**value,'policy':cuda.GuardPolicy(**value['policy'])},command=cuda.ReviewedCommand(**command))
    assert spec.gpu_uuid is None and spec.cwd==cuda.ROOT+'/'+JOB
    result={'schema_version':1,'original_report_sha256':REPORT_SHA,'job_id':JOB,'qualification_allowed':False,
            'original_report_modified':False,'run_ledger_modified':False,'ssh_connection_closed':False}
    client=None
    try:
        client=cuda.connect();constants=cuda.audit_constants(spec)
        before=cuda.remote_json(client,cuda.POST_AUDIT,constants)
        assert cuda.evaluate_cleanup(before,spec)['cleanup_verified'] is True
        result['before_cleanup']=before
        result['bounded_metadata']=cuda.remote_json(client,cuda.COMMON+READ,constants)
        after=cuda.remote_json(client,cuda.POST_AUDIT,constants)
        result['after_cleanup']=after;result.update(cuda.evaluate_cleanup(after,spec))
    finally:
        if client is not None:client.close();result['ssh_connection_closed']=True
    assert hashlib.sha256(REPORT.read_bytes()).hexdigest()==REPORT_SHA
    target=PROJECT/('qa-output/lab-cleanup/'+JOB+'-diagnostic-artifacts.json')
    assert not target.exists()
    target.parent.mkdir(parents=True,exist_ok=True);target.write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({'path':str(target),'sha256':hashlib.sha256(target.read_bytes()).hexdigest(),
                      'cleanup_verified':result.get('cleanup_verified'),'artifacts':result['bounded_metadata']['artifacts']}))
    return 0


if __name__=='__main__':raise SystemExit(main())
