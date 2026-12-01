"""Wait on small V13 metadata, then immediately evaluate its completed epoch40.

The existing two TRAIN/local GPU locks serialize actual DEV. Waiting performs no
native query, preparation, dataset/model load, registration write or new TRAIN.
"""
from __future__ import annotations
import argparse,ast,hashlib,json,sys,time
from pathlib import Path
PROJECT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(PROJECT))
BASE=PROJECT/'tools/run-dfine-windows-dev-v4.py'
BASE_SHA='eca076053db93a98f4de22a509c2420a12962bf4a19c330a6e79c7f62fde2b21'
OWNER_SOURCE=('mnc_harness/dfine_backend_owner.py','8130fbd879eacc00d6491986e02c03b4dfd600ce20b350f40c6daf5e0db012a1')
TRAIN_RUN='00000000-0000-4000-8000-9b15371571e9'
TRAIN_IDENTITY='f0e02508a21e96002cfcdbfdfa006e6256069e3646776bc3bddedab643cf0fba'
TRAIN_PARENT_SHA='e6e02251b46a434e5270482a8d029fde7703b99835f025089f36e12bba2e0d0b'
TRAIN_REGISTRATION_SHA='0604726d7c6f976de889e58a8b6e6ac19e77a891ef8ddf4a2e9a4ca83f1f7399'


def build_parent():
    raw=BASE.read_bytes()
    if hashlib.sha256(raw).hexdigest()!=BASE_SHA:raise ValueError('dfine_windows_dev_fixed_V4_parent_changed')
    replacements={
        'dfine_windows_evaluation_v4':'dfine_windows_evaluation_v5',
        'configs/dfine-windows-dev-v4.json':'configs/dfine-windows-dev-v5.json',
        'runtime/dfine-windows-dev-v4':'runtime/dfine-windows-dev-v5',
        'qa-output/dfine-windows-dev-v4':'qa-output/dfine-windows-dev-v5',
        'reviewed_windows_dfine_V12_completed_DEV175_v4':'reviewed_windows_dfine_V13_completed_DEV175_v5',
        'waiting_for_completed_V12_training':'waiting_for_completed_V13_training',
        'completed_V12_ready_for_same_DEV':'completed_V13_ready_for_same_DEV',
        'repository:fixed_V12_complete_to_same_DEV175_then_clean157_native_admission':'repository:fixed_V13_complete_to_same_DEV175_then_clean157_native_admission'}
    seen=set()
    class Retarget(ast.NodeTransformer):
        def visit_Constant(self,node):
            if type(node.value) is str and node.value in replacements:
                seen.add(node.value);return ast.copy_location(ast.Constant(replacements[node.value]),node)
            return node
    tree=Retarget().visit(ast.parse(raw));ast.fix_missing_locations(tree)
    if seen!=set(replacements):raise ValueError('dfine_windows_dev_fixed_V4_parent_shape_changed')
    ns={'__file__':str(Path(__file__).resolve()),'__name__':'_fixed_V5_DEV_parent'}
    exec(compile(tree,str(BASE),'exec'),ns);parent=ns['_parent'];api=ns['training_api']
    def training_api(train):
        result=api(train);access=train._parent.get('backend_access')
        parent['c'].require(callable(access),'fixed_V13_backend_access_required')
        result.backend_access=access;return result
    parent['training_api']=training_api
    # Reuse exactly the frozen execute body, adding one final owner check inside
    # the existing original-run and local execution locks, after preparation.
    c=parent['c'];path=PROJECT/'tools/run-dfine-windows-dev-v2.py'
    raw=c.read(path,'61b9f81ad9ac90d589edc1f4b9e1377a7647aacbbe3676d057676d26214fb54e',512*1024)
    execute=next(n for n in ast.parse(raw).body if isinstance(n,ast.FunctionDef) and n.name=='execute')
    lock=next(n for n in execute.body if isinstance(n,ast.With))
    c.require(len(lock.items)==2 and ast.unparse(lock.body[0])=='context = prepare()','fixed_DEV_original_two_locks_required')
    lock.body.insert(1,ast.parse('global_final_owner(context)').body[0])
    tree=ast.Module(body=[execute],type_ignores=[]);ast.fix_missing_locations(tree)
    scope=parent['execute'].__globals__;scope['global_final_owner']=global_final_owner
    exec(compile(tree,str(path),'exec'),scope);parent['execute']=scope['execute']
    return parent


def global_final_owner(context):
    c=context['train'].c;checkpoint=context['checkpoint'];pin=context['registration']['training_report']
    owner,_=context['base']['backend_owner'].require_latest(PROJECT,
        expected_source_report_sha256=pin['sha256'],expected_payload_sha256=checkpoint['sha256'],
        progress={k:checkpoint[k] for k in ('updates','committed_exposures','cursor')},
        requested_backend='windows_cuda',**context['train'].backend_access(context['base']))
    c.require(owner['active'] is None and Path(owner['latest']['source_report']['path']).resolve()==(PROJECT/pin['path']).resolve(),
        'final_TRAIN_global_owner_or_report_changed')


_parent=build_parent()
for _name in ('prepare','unchanged','completed_train_registration','execute','protected_stage','c','REGISTRATION','REGISTRATION_SHA','ROOT','QA'):
    globals()[_name]=_parent[_name]


def completion_observation():
    """Advisory metadata only; a ready observation cannot qualify any result."""
    state=c.parse(c.read(PROJECT/'runtime/dfine-windows-training-v13/run.json',limit=8*1024**2))
    c.require(state.get('training_run_id')==TRAIN_RUN and state.get('identity_sha256')==TRAIN_IDENTITY
        and state.get('state') in ('active','paused','completed'),'V13_wait_failed_unknown_or_different_run')
    owner_module=c.load(PROJECT/OWNER_SOURCE[0],OWNER_SOURCE[1],'_DEV5_wait_owner_schema')
    owner=owner_module.validate(c.parse(c.read(PROJECT/owner_module.RELATIVE,limit=16384)))
    c.require(owner['training_run_id']==TRAIN_RUN and owner['identity_sha256']==TRAIN_IDENTITY,
        'V13_wait_global_run_or_identity_changed')
    c.require(owner['selected_backend']=='windows_cuda','V13_wait_backend_changed')
    active=owner['active']
    c.require(active is None or (active['parent_source_sha256']==TRAIN_PARENT_SHA
        and active['registration_sha256']==TRAIN_REGISTRATION_SHA),'V13_wait_active_source_changed')
    if state['state']!='completed':return 'waiting'
    c.require(all(state.get(k) is None for k in ('active_job_id','active_stage_job_id','active_stage_role')),
        'V13_wait_completed_with_active_stage')
    if active is not None:return 'waiting'  # Final atomic owner publication can follow the ledger.
    c.require(owner['latest']['updates']==2520 and owner['latest']['committed_exposures']==39920
        and owner['latest']['cursor']=={'epoch':40,'index':0},'V13_wait_final_tip_changed')
    return 'completed'


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--execute',action='store_true')
    parser.add_argument('--from-completed-train',action='store_true');parser.add_argument('--wait-for-training',action='store_true')
    args=parser.parse_args(argv)
    if not args.execute:return _parent['main']([])
    actual_admission_entered=False
    try:
        if args.wait_for_training:
            c.require(args.from_completed_train,'wait_requires_actual_completion_binding')
            while completion_observation()!='completed':time.sleep(30)
        command=['--execute']+(['--from-completed-train'] if args.from_completed_train else [])
        actual_admission_entered=True
        return _parent['main'](command)
    except BaseException as error:
        print(json.dumps({'state':'not_started_or_held','error_type':type(error).__name__,
            'new_TRAIN':False,'DEV_started':None if actual_admission_entered else False,
            'actual_admission_entered':actual_admission_entered}));return 2


if __name__=='__main__':raise SystemExit(main())
