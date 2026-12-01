"""Fixed V9 epoch40 -> original DEV175/clean157. No arbitrary checkpoint.

V2 owned stages, postexit CPU auditing, all seven batches and scorer are reused.
Only final TRAIN admission, private roots and post-setup baseline ordering differ.
"""
from __future__ import annotations
import argparse,ast,hashlib,json,os,re,sys,time
from pathlib import Path
from uuid import UUID,uuid4

PROJECT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(PROJECT))
from mnc_harness import dfine_windows_evaluation_v3 as c

BASE=('tools/run-dfine-windows-dev-v2.py','61b9f81ad9ac90d589edc1f4b9e1377a7647aacbbe3676d057676d26214fb54e')
REGISTRATION=PROJECT/'configs/dfine-windows-dev-v3.json'
REGISTRATION_SHA=None
ROOT=PROJECT/'runtime/dfine-windows-dev-v3'
QA=PROJECT/'qa-output/dfine-windows-dev-v3'


def build_parent():
    raw=c.read(PROJECT/BASE[0],BASE[1],512*1024);tree=ast.parse(raw)
    nodes=[n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name not in ('prepare','unchanged')]
    stage=next(n for n in nodes if n.name=='protected_stage');body=next(n for n in stage.body if isinstance(n,ast.Try)).body
    first=second=None;kept=[]
    for node in body:
        if isinstance(node,ast.If) and ast.unparse(node.test)=='gpu':
            text=ast.unparse(node)
            if 'first = support.checked_snapshot' in text:first=node;continue
            if 'second = support.checked_snapshot' in text:second=node;continue
        kept.append(node)
    c.require(first is not None and second is not None,'fixed_DEV_gpu_baseline_shape_changed')
    index=next(i for i,n in enumerate(kept) if isinstance(n,ast.Assign) and ast.unparse(n.targets[0])=="result['execution_attempted']")
    first.body.append(ast.parse('sampler.assert_fresh()').body[0])
    second.body.insert(0,ast.parse('time.sleep(.1)').body[0]);second.body.append(ast.parse('sampler.assert_fresh()').body[0])
    kept[index:index]=[first,second];next(n for n in stage.body if isinstance(n,ast.Try)).body=kept
    assembled=ast.Module(body=nodes,type_ignores=[]);ast.fix_missing_locations(assembled)
    namespace=dict(globals());exec(compile(assembled,str(PROJECT/BASE[0]),'exec'),namespace)
    return namespace


def prepare():
    c.require(c.sha(REGISTRATION_SHA),'actual_completed_train_registration_pending')
    value=c.parse(c.read(REGISTRATION,REGISTRATION_SHA,65536))
    c.require('parent' not in value.get('sources',{}),'parent_identity_is_fixed_entrypoint_only')
    value['sources']['parent']={'path':c.SOURCES['parent'],'sha256':c.digest(c.read(__file__,limit=512*1024))}
    registration=c.registration(value);c.sources_unchanged(registration);deps=registration['dependencies']
    train=c.load(PROJECT/deps['train_parent']['path'],deps['train_parent']['sha256'],'_DEV_V3_actual_V9_parent')
    base=train.prepare();pin=registration['training_report'];report=c.parse(c.read(PROJECT/pin['path'],pin['sha256']))
    proof=train.validate_success(report,context=base);checkpoint=c.completed_training(proof);state=train.ledger(base)
    c.require(state['state']=='completed' and all(state.get(k) is None for k in ('active_job_id','active_stage_job_id','active_stage_role'))
        and state['attempts'][-1]['report']=={'path':str(PROJECT/pin['path']),'sha256':pin['sha256']},
        'latest_final_V9_GPU_CPU_audited_training_required')
    source_helper=c.load(PROJECT/deps['train_worker']['path'],deps['train_worker']['sha256'],'_DEV_V3_fixed_assets_helper')
    assets=source_helper.verified_assets_code(base['mc'],PROJECT/'runtime/dfine-windows-assets-v1',base['assets_code_pins'])
    from mnc_harness import dfine_evaluation as shared
    from mnc_harness.development_data import DevelopmentDataPolicy,load_development_dataset
    dataset=load_development_dataset(PROJECT/c.DATASET_PATH,policy=DevelopmentDataPolicy(allow_provisional_grouping=True))
    members=shared._development_members(dataset)
    geometry=c.load(PROJECT/'mnc_harness/dfine_training.py',c.GEOMETRY_SHA,'_DEV_V3_original_train_geometry')
    original=geometry.validate_original_training_manifest(c.parse(base['train_raw']))
    c.require(not {s['image_sha256'] for s in original['samples']}&{s['image_sha256'] for s in members.values()}
        and not {s['decoded_pixel_sha256'] for s in original['samples']}&{s['decoded_pixel_sha256'] for s in members.values()},'train_dev_overlap')
    modules={name:c.load(PROJECT/deps[role]['path'],deps[role]['sha256'],'_DEV_V3_'+name)
        for name,role in (('parent_guard','parent_guard'),('control_publisher','control_publisher'))}
    return {'registration':registration,'train':train,'base':base,'dataset':dataset,'checkpoint':checkpoint,
        'runtime':base['runtime'],'support':base['support'],'mc':base['mc'],'binding':checkpoint['binding'],
        'train_raw':base['train_raw'],'settings_raw':base['settings_raw'],'fit_receipt_raw':base['fit_receipt_raw'],
        'assets_code_pins':base['assets_code_pins'],'assets_code_preflight':assets,**modules,
        'policy':c.parse(c.read(PROJECT/c.POLICY_PATH,c.POLICY_SHA))}


def unchanged(context):
    c.read(REGISTRATION,REGISTRATION_SHA,65536);c.sources_unchanged(context['registration'])
    context['train'].unchanged(context['base'])
    pin=context['registration']['training_report'];c.read(PROJECT/pin['path'],pin['sha256'])


_parent=build_parent()
for _name in ('write','publication_evidence','parent_error_diagnostic','parent_kernel_job_memory','protected_stage','actual_stage','execute'):
    globals()[_name]=_parent[_name]


def completed_train_registration():
    """Read-only handoff; no reservation or output while V9 remains unfinished."""
    train=c.load(PROJECT/c.DEPENDENCIES['train_parent'],c.FIXED_DEPENDENCIES['train_parent'],'_DEV_V3_completion_handoff')
    path=PROJECT/train.c.STAGE_ROOT/'run.json'
    if not path.exists():return {'state':'waiting_for_completed_V9_training','new_execution':False}
    state=c.parse(c.read(path,limit=8*1024**2))
    if state.get('state')!='completed':return {'state':'waiting_for_completed_V9_training','new_execution':False}
    base=train.prepare();state=train.ledger(base)
    c.require(all(state.get(k) is None for k in ('active_job_id','active_stage_job_id','active_stage_role'))
        and bool(state['attempts']),'completed_V9_without_active_stage_required')
    pin=state['attempts'][-1]['report'];report=c.parse(c.read(pin['path'],pin['sha256']))
    proof=train.validate_success(report,context=base);c.completed_training(proof)
    relative=Path(pin['path']).relative_to(PROJECT).as_posix()
    value={'schema_version':1,'purpose':'reviewed_windows_dfine_V9_completed_DEV175_v3',
        'review_ref':'repository:fixed_V9_complete_to_same_DEV175_then_clean157_native_admission',
        'sources':{role:{'path':p,'sha256':c.digest(c.read(PROJECT/p,limit=512*1024))}
            for role,p in c.SOURCES.items() if role!='parent'},
        'dependencies':{role:{'path':p,'sha256':c.FIXED_DEPENDENCIES[role]} for role,p in c.DEPENDENCIES.items()},
        'training_report':{'path':relative,'sha256':pin['sha256']},'limits':c.LIMITS}
    effective={**value,'sources':{**value['sources'],'parent':{'path':c.SOURCES['parent'],
        'sha256':c.digest(c.read(__file__,limit=512*1024))}}}
    c.registration(effective);c.sources_unchanged(effective)
    return {'state':'completed_V9_ready_for_same_DEV','registration':value,'registration_sha256':c.fingerprint(value),
        'training_report':value['training_report'],'new_execution':False}


def main(argv=None):
    global REGISTRATION_SHA
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--execute',action='store_true')
    parser.add_argument('--from-completed-train',action='store_true');args=parser.parse_args(argv)
    if not args.execute:
        print(json.dumps({'state':'not_executed','model_imported':False,'gpu_used':False}));return 0
    try:
        if args.from_completed_train:
            handoff=completed_train_registration()
            if handoff['state']!='completed_V9_ready_for_same_DEV':print(json.dumps(handoff));return 0
            raw=c.canonical(handoff['registration']);pin=handoff['registration_sha256']
            if REGISTRATION.exists():c.require(c.read(REGISTRATION,pin,65536)==raw,'retained_DEV_registration_changed')
            else:
                with REGISTRATION.open('xb') as stream:stream.write(raw);stream.flush();os.fsync(stream.fileno())
            REGISTRATION_SHA=pin;_parent['REGISTRATION_SHA']=pin
        result=execute()
    except BaseException as error:
        code=str(error) if type(error) is ValueError else ''
        print(json.dumps({'state':'not_started_or_held','error_type':type(error).__name__,
            'error_code':code if len(code)<=160 and re.fullmatch(r'dfine_windows_[a-z0-9_]+',code) else None}));return 2
    print(json.dumps(result));return 0 if result['state'] in ('completed','already_completed') else 2


if __name__=='__main__':raise SystemExit(main())
