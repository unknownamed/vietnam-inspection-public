"""Exact 3cdc no-launch retry, helper ABI and owned-running CPU reserve.
No prior TRAIN occurred. Preserve its failed row/cost and resume the same run
with exactly one actual optimizer update. No synthetic capability or rehash.
"""
from __future__ import annotations
import ast,hashlib,json,sys
from pathlib import Path
from types import ModuleType

ROOT=Path(__file__).resolve().parents[1]
BASE=('tools/run-lab-dinov3-7b-train-v2.py','7d6c30a73f6b23919df3843d1a059076648634f4278ffbd29848074b71bcbdc2')
WORKER=('tools/lab-dinov3-7b-train-v3.py','fd4c540a0294e67816da56012a8fa82c9ab316f5d41e025fb3b779babeac81c9')
GUARD=('mnc_harness/dinov3_7b_train_guard_v3.py','0b007bccfe352ee9683ac7708a047ead832d445e342c24f5e811c36c456d63b2')
NO_START=('qa-output/dinov3-7b-train-v2/00000000-0000-4000-8000-1c3ad210d656.json','74970bfaa610622ae27b2659f28ee9eeda3f71fbe83e81db966784249363cb33')
NO_START_OUTER=('qa-output/dinov3-7b-train-v2/00000000-0000-4000-8000-1c3ad210d656-qualification.json','604ecbf84c28dae6c21999b8743f6634791b91fc2d85054ec976cca912f1efcf')

def load(pin,name):
    path=ROOT/pin[0];raw=path.read_bytes()
    if hashlib.sha256(raw).hexdigest()!=pin[1]:raise ValueError('direct_7B_v3_frozen_source_changed')
    module=ModuleType(name);module.__file__=str(path);sys.modules[name]=module
    exec(compile(raw,str(path),'exec'),module.__dict__)
    return module

def adapt_execute(function_source):
    tree=ast.parse(function_source);function=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='execute')
    changes={'gate':0,'claim':0,'first_limit':0}
    for node in ast.walk(function):
        if isinstance(node,ast.Call) and isinstance(node.func,ast.Name) and node.func.id=='require':
            if len(node.args)==2 and isinstance(node.args[1],ast.Constant) and node.args[1].value=='prior_failure_or_owner_requires_reviewed_recovery':
                node.args[0]=ast.BoolOp(op=ast.Or(),values=[node.args[0],ast.Call(func=ast.Name(id='exact_no_start_retry',ctx=ast.Load()),
                    args=[ast.Name(id='c',ctx=ast.Load()),ast.Name(id='ledger',ctx=ast.Load()),ast.Name(id='registration',ctx=ast.Load()),ast.Name(id='tips',ctx=ast.Load())],keywords=[])])
                changes['gate']+=1
        if isinstance(node,ast.If) and ast.dump(node.test)==ast.dump(ast.parse("ledger['attempts']",mode='eval').body):
            node.test=ast.parse("ledger['attempts'] and not exact_no_start_retry(c,ledger,registration,tips)",mode='eval').body
            changes['claim']+=1
        if isinstance(node,ast.keyword) and node.arg=='max_updates':
            expected=ast.parse("0 if operation=='finalize' else 1 if not ledger['attempts'] else 500",mode='eval').body
            if ast.dump(node.value)==ast.dump(expected):
                node.value=ast.parse("0 if operation=='finalize' else 1 if not ledger['attempts'] or exact_no_start_retry(c,ledger,registration,tips) else 500",mode='eval').body
                changes['first_limit']+=1
    if changes!={'gate':1,'claim':1,'first_limit':1}:raise ValueError('direct_7B_v3_exact_three_execute_sites_required')
    return ast.fix_missing_locations(ast.Module(body=[function],type_ignores=[]))

def exact_no_start_retry(c,ledger,registration,tips):
    return (ledger.get('active') is None and len(ledger.get('attempts',[]))==1
        and c['worker'].known_no_start(ledger,registration['run_id'],c['no_start_proof'])
        and set(tips)==set(c['contract'].PHASES) and all(v is None for v in tips.values()))

def namespace():
    base=load(BASE,'_fixed_7B_v2_body_for_v3');base.WORKER=WORKER;base.GUARD=GUARD
    base.__file__=str(Path(__file__).resolve())
    original_prepare=base.prepare;original_documents=base.documents;original_validate=base.validate_chunk
    def prepare():
        c=original_prepare();proof=json.loads(c['p'].local(ROOT/NO_START[0],NO_START[1],128*1024))
        outer=json.loads(c['p'].local(ROOT/NO_START_OUTER[0],NO_START_OUTER[1],128*1024))
        if not (outer['job_id']==proof['job_id'] and outer['state']=='not_qualified' and outer['cleanup_verified'] is True
            and outer['elapsed_wall_seconds']==2.25 and outer['error_type']=='KeyError'):
            raise ValueError('direct_7B_v3_original_failed_no_start_cost_required')
        c['no_start_proof']=proof;c['no_start_raw']=(ROOT/NO_START[0]).read_bytes()
        for path,pin in (BASE,WORKER,GUARD,NO_START,NO_START_OUTER):c['sources'][str(ROOT/path)]=pin
        c['sources'][str(Path(__file__).resolve())]=hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
        return c
    def documents(c,*args):
        docs,approval,request=original_documents(c,*args)
        docs['first-no-launch-stage.json']=c['no_start_raw']
        return docs,approval,request
    def validate_chunk(c,record,*args):
        if record.get('execution_attempted') is not True:
            raise ValueError('DINO_7B_TRAIN_current_attempt_not_started')
        return original_validate(c,record,*args)
    base.prepare=prepare;base.documents=documents;base.validate_chunk=validate_chunk;base.exact_no_start_retry=exact_no_start_retry
    raw=(ROOT/BASE[0]).read_bytes()
    exec(compile(adapt_execute(raw.decode()),str(ROOT/BASE[0]),'exec'),base.__dict__)
    return base

def main(argv=None):
    args=sys.argv[1:] if argv is None else argv
    if not args:
        print(json.dumps({'state':'not_executed','TRAIN_model_or_GPU_started':False}));return 0
    return namespace().main(args)

if __name__=='__main__':raise SystemExit(main())
