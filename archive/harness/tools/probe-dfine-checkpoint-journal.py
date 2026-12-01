"""Bounded read-only journal and filename inventory; --audit required, no ML."""
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
from uuid import uuid4

PROJECT = Path(__file__).resolve().parent.parent
JOB = '00000000-0000-4000-8000-5b95028fe82a'
METADATA_TOOL = PROJECT / 'tools/audit-lab-dfine-training-metadata.py'
REPORT_SHA = '577cd779e12555557a7d8a598a5a3fd2ab4b1bb7d7aed7423dfe57608224cdf3'

READ = r'''
import re,signal
signal.alarm(15)
folder=pathlib.Path(c['cwd'])/'training';directory(folder)
def key(s):return (s.st_dev,s.st_ino,s.st_mode,s.st_uid,s.st_nlink,s.st_size,s.st_mtime_ns,s.st_ctime_ns)
def summary(st):return dict(zip(('dev','inode','mode','uid','nlink','bytes','mtime_ns','ctime_ns'),key(st)))
names=sorted(p.name for p in folder.iterdir())
if len(names)>64:raise ValueError('bounded_training_inventory_limit')
rows=[]
for name in names:
    if not re.fullmatch(r'(?:latest|epoch-(?:10|20|40))\.(?:pth|receipt\.json)(?:\.[0-9a-f]{32}\.tmp)?',name):continue
    path=folder/name;st=path.lstat()
    if not stat.S_ISREG(st.st_mode) or st.st_uid!=1015 or st.st_nlink!=1 or stat.S_IMODE(st.st_mode)!=0o600:
        raise ValueError('private_inventory_file_required')
    row={'name':name,'stat':summary(st),'payload_read':False}
    if re.fullmatch(r'(?:latest|epoch-(?:10|20|40))\.receipt\.json(?:\.[0-9a-f]{32}\.tmp)?',name):
        raw=content(path,131072);value=json.loads(raw,parse_constant=lambda _:(_ for _ in ()).throw(ValueError('nonfinite_metadata')))
        row.update(sha256=hashlib.sha256(raw).hexdigest(),metadata=value)
    rows.append(row)
journal=folder/'progress.jsonl';st=journal.lstat()
if (not stat.S_ISREG(st.st_mode) or st.st_uid!=1015 or st.st_nlink!=1
    or stat.S_IMODE(st.st_mode)!=0o600 or not 0<st.st_size<=32*1024**2):
    raise ValueError('private_bounded_journal_required')
offset=max(0,st.st_size-65536)
fd=os.open(journal,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
with os.fdopen(fd,'rb') as stream:
    if key(st)!=key(os.fstat(stream.fileno())):raise ValueError('journal_open_changed')
    stream.seek(offset);raw=stream.read(65537)
    if len(raw)>65536 or key(st)!=key(os.fstat(stream.fileno())) or key(st)!=key(journal.lstat()):
        raise ValueError('journal_read_changed')
lines=raw.split(b'\n');partial_tail_bytes=len(lines.pop())
if offset:lines=lines[1:]
events=[]
for line in lines:
    if not line:raise ValueError('empty_journal_row')
    value=json.loads(line,parse_constant=lambda _:(_ for _ in ()).throw(ValueError('nonfinite_journal')))
    if type(value) is not dict or value.get('event') not in ('attempt_started','crop_exposed','optimizer_committed'):
        raise ValueError('journal_event_unknown')
    events.append(value)
commits=[v for v in events if v['event']=='optimizer_committed']
last=events[-1] if events else None
if last is not None:last={k:last[k] for k in ('event','attempt_id','epoch','index','updates','cursor','committed_exposures','group_size') if k in last}
print(json.dumps({'schema_version':1,'purpose':'bounded_checkpoint_pair_observation_not_qualification',
 'inventory':rows,'journal':{'stat':summary(st),'offset':offset,'bytes_read':len(raw),
 'tail_sha256':hashlib.sha256(raw).hexdigest(),'partial_tail_bytes':partial_tail_bytes,
 'retained_complete_rows':len(events),'last_event':last,'last_commits':commits[-4:]},
 'checkpoint_payload_read':False,'model_or_optimizer_constructed':False,'cuda_context_created':False,
 'qualification_allowed':False},allow_nan=False))
'''


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--audit',action='store_true');args=parser.parse_args(argv)
    if not args.audit:print(json.dumps({'state':'not_executed'}));return 0
    loader=importlib.util.spec_from_file_location('_fixed_metadata_parent',METADATA_TOOL)
    metadata=importlib.util.module_from_spec(loader);loader.loader.exec_module(metadata)
    train,guard=metadata.load_parent();context=metadata.retained_job(JOB,train,guard)
    if hashlib.sha256(context['raw']).hexdigest()!=REPORT_SHA:raise ValueError('original_report_changed')
    constants=metadata.audit_constants(context,train);spec=context['spec']
    result={'schema_version':1,'job_id':JOB,'original_report_sha256':REPORT_SHA,
        'source_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        'metadata_tool_sha256':hashlib.sha256(METADATA_TOOL.read_bytes()).hexdigest(),
        'run_ledger_sha256':context['ledger_sha256'],'original_files_modified':False,
        'qualification_allowed':False,'ssh_connection_closed':False}
    client=None
    try:
        client=train.cuda.connect()
        before=train.cuda.remote_json(client,train.cuda.POST_AUDIT,constants,timeout=20)
        result['before_cleanup']=before
        if train.cuda.evaluate_cleanup(before,spec)['cleanup_verified'] is not True:raise ValueError('prior_cleanup_required')
        result['observation']=train.cuda.remote_json(client,train.cuda.COMMON+READ,constants,timeout=20)
    finally:
        if client is not None:
            try:
                after=train.cuda.remote_json(client,train.cuda.POST_AUDIT,constants,timeout=20)
                result['after_cleanup']=after;result.update(train.cuda.evaluate_cleanup(after,spec))
            finally:client.close();result['ssh_connection_closed']=True
        if context['path'].read_bytes()!=context['raw']:raise ValueError('original_report_changed')
        target=PROJECT/'qa-output/dfine-checkpoint-journal'/(str(uuid4())+'.json')
        target.parent.mkdir(parents=True,exist_ok=True)
        with target.open('x',encoding='utf-8') as stream:stream.write(json.dumps(result,indent=2,allow_nan=False)+'\n')
    observed=result['observation']
    print(json.dumps({'path':str(target),'sha256':hashlib.sha256(target.read_bytes()).hexdigest(),
        'cleanup_verified':result.get('cleanup_verified'),'ssh_closed':result['ssh_connection_closed'],
        'inventory':observed['inventory'],'journal':observed['journal']}))
    return 0 if result.get('cleanup_verified') is True else 2


if __name__=='__main__':raise SystemExit(main())
