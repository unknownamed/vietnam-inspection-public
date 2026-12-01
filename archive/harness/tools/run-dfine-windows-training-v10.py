"""Same72403 full950->1000 measured16GiB trial. Default closed.

The old V9 GPU failure, changed controller, original CPU audit, claims, costs,
and all ancestral journals remain immutable. No final TRAIN/DEV qualification.
"""
from __future__ import annotations
import argparse,ast,hashlib,json,sys
from pathlib import Path
PROJECT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(PROJECT))
from mnc_harness import dfine_windows_training_contract_v10 as c

BASE_PARENT=('tools/run-dfine-windows-training-v9.py','2b7e12a55d5f19b22d9d313d0a1bec817188cebee4c9c5c0d420af22c4d9a56b')
OWNED_PARENT=('tools/run-dfine-windows-training-v8.py','470026c071f455a07e39eeedfc1284251d1774cd7a30ee90eb3bd3684d5c3f75')
REGISTRATION=PROJECT/'configs/dfine-windows-training-v10.json'
REGISTRATION_SHA='2f6ab0d883f8588862c731293306fb07ccb1f0d01b3e3fd8015ccc434cba56de'
ROOT=PROJECT/c.STAGE_ROOT
QA=PROJECT/'qa-output/dfine-windows-training-v10'


def native_parent():
    parent=c.previous.verified_module(*OWNED_PARENT,'_v10_fixed_owned_stage')
    parent.c=c;parent.PROJECT=PROJECT;parent.ROOT=ROOT;parent.QA=QA;parent.unchanged=unchanged
    tree=ast.parse(parent.__verified_source_raw__)
    own=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='own_stage');count=0
    for node in ast.walk(own):
        if isinstance(node,ast.Call) and ast.unparse(node.func)=='child.start':
            c.require(len(node.args)==4 and isinstance(node.args[3],ast.Constant) and node.args[3].value==12288,
                'fixed12GiB_native_Job_start_shape_changed')
            node.args[3]=ast.Constant(16384);count+=1
    c.require(count==1,'single_owned_native_Job_start_required')
    tree=ast.Module(body=[own],type_ignores=[]);ast.fix_missing_locations(tree)
    exec(compile(tree,str(PROJECT/OWNED_PARENT[0]),'exec'),parent.__dict__);return parent


def unchanged(context):
    for path,pin in context['source_pins'].items():context['mc'].bounded_raw(path,pin,16*1024**2)


def prepare():
    c.require(c.sha(REGISTRATION_SHA),'actual950_trial_registration_pending')
    mc=c.load(PROJECT/c.MIGRATION['contract'][0],c.MIGRATION['contract'][1],'_v10_fixed_reader')
    value=mc.parse(mc.bounded_raw(REGISTRATION,REGISTRATION_SHA,65536))
    c.require(type(value) is dict and 'parent' not in value.get('sources',{}),'parent_identity_is_fixed_entrypoint_only')
    parent_raw=mc.bounded_raw(Path(__file__),limit=512*1024)
    value['sources']={**value['sources'],'parent':{'path':c.SOURCES['parent'],'sha256':c.digest(parent_raw)}}
    registration=c.registration(value)
    predecessor=c.load(PROJECT/c.QUALIFIER['path'],c.QUALIFIER['sha256'],'_v10_frozen950_qualifier')
    retained=mc.parse(mc.bounded_raw(PROJECT/c.ORIGIN['path'],c.ORIGIN['sha256']))
    replay=predecessor.qualify()
    publication=mc.parse(mc.bounded_raw(PROJECT/c.PUBLICATION['path'],c.PUBLICATION['sha256']))
    initial=c.validate_predecessor(retained,replay,publication)
    old=c.previous.verified_module(*BASE_PARENT,'_v10_retained_V9_history');base=old.prepare()
    pins=dict(base['source_pins'])
    tail=c.retained_tail(mc.bounded_raw(PROJECT/c.ORIGINAL_PROGRESS['path'],c.ORIGINAL_PROGRESS['sha256'],2*1024**2))
    for pin in (c.QUALIFIER,c.ORIGIN,c.PUBLICATION,c.ORIGINAL_PROGRESS,retained['CPU_report'],retained['original_failed_outer_report'],
        retained['original_GPU_failure'],retained['original_TRAIN_attempt'],retained['original_TRAIN_ledger'],
        retained['original_claim'],retained['original_owner_snapshot'],retained['original_launch'],
        *retained['source_captures'].values(),retained['metadata_recovery_adapter']['frozen_core'],
        retained['launch_stdout_evidence_chain']['stdout']):pins[str(PROJECT/pin['path'])]=pin['sha256']
    pins[str(PROJECT/'tools/run-dfine-windows-v9-stopped-checkpoint-audit.py')]=retained['source_captures']['changed']['sha256']
    for role in ('pointer','commit','receipt'):pins[initial[role]['path']]=initial[role]['sha256']
    pins.update({str(PROJECT/BASE_PARENT[0]):BASE_PARENT[1],str(PROJECT/OWNED_PARENT[0]):OWNED_PARENT[1],
        str(REGISTRATION):REGISTRATION_SHA,str(Path(__file__).resolve()):c.digest(parent_raw)})
    for pin in registration['sources'].values():pins[str(PROJECT/pin['path'])]=pin['sha256']
    modules={role:c.load(PROJECT/pin['path'],pin['sha256'],'_v10_fixed_'+role) for role,pin in registration['sources'].items()
        if role in ('io','runtime','parent_guard','control_publisher','local_pilot','backend_owner')}
    modules['runtime'].verify_base_python()
    context={**base,**modules,'registration':registration,'pilot':modules['local_pilot'],
        'binding':initial['binding'],'initial_resume':initial,'global_initial':initial,'source_pins':pins,
        'history_anchor':{'purpose':c.PURPOSE,'predecessor_report':c.ORIGIN,'publication_report':c.PUBLICATION,
            'original_history':base['history_anchor'],'original_failed_GPU':retained['original_GPU_failure'],
            'original_failed_attempt':retained['original_TRAIN_attempt'],'original_failed_ledger':retained['original_TRAIN_ledger'],
            'original_failed_outer':retained['original_failed_outer_report'],'original_CPU_cost_inclusive_seconds':retained['original_outer_elapsed_seconds_including_CPU_stage'],
            'CPU_cost_not_counted_again':True,'controller_source_change_preserved':True,
            'source_checkpoint':initial,'memory_cause':'12GiB_host_Job_cap_pressure_GPU_OOM_not_proven',
            'retained_uncommitted_tail':tail,
            'same_model_math_RNG_TRAIN_and_GPU_policy':True,'trial_target_updates':1000}}
    worker=c.load(PROJECT/c.SOURCES['worker'],registration['sources']['worker']['sha256'],'_v10_worker_preflight')
    worker.build_worker()['verified_assets_code'](mc,PROJECT/'runtime/dfine-windows-assets-v1',context['assets_code_pins'])
    unchanged(context);return context


def registration_template():
    """Read source bytes only; Root binds the acyclic config and fixed entry."""
    return {'schema_version':1,'purpose':c.PURPOSE,
        'sources':{role:{'path':path,'sha256':c.digest((PROJECT/path).read_bytes())}
            for role,path in c.SOURCES.items() if role!='parent'},
        'predecessor_qualifier':c.QUALIFIER,'predecessor_report':c.ORIGIN,
        'publication_report':c.PUBLICATION,'normal_policy':c.NORMAL_POLICY}


def build_parent():
    """Reuse V9's exact two locks, registry CAS, durable journal and finally cleanup."""
    old=c.previous.verified_module(*BASE_PARENT,'_v10_fixed_continuation_body')
    nodes=[];counts={'lineage':0,'registration':0,'trial_manifest':0,'normal_gate':0}
    for node in ast.parse(old.__verified_source_raw__).body:
        if isinstance(node,ast.FunctionDef) and node.name not in ('prepare','unchanged','native_parent','main'):nodes.append(node)
    class Trial(ast.NodeTransformer):
        current_function=None
        def visit_FunctionDef(self,node):
            previous=self.current_function;self.current_function=node.name
            node=self.generic_visit(node);self.current_function=previous;return node
        def visit_Constant(self,node):
            if node.value=='same_run_LAB800_migration':counts['lineage']+=1;return ast.copy_location(ast.Constant('same_run_stopped950_recovery'),node)
            if node.value=='migration_report':counts['registration']+=1;return ast.copy_location(ast.Constant('predecessor_report'),node)
            return node
        def visit_Dict(self,node):
            if any(isinstance(k,ast.Constant) and k.value=='soft_deadline_monotonic' for k in node.keys):
                counts['trial_manifest']+=1;node.keys.append(ast.Constant('trial_target_updates'))
                node.values.append(ast.parse("1000 if initial['updates']<1000 else None",mode='eval').body)
            return self.generic_visit(node)
        def visit_Assign(self,node):
            if self.current_function=='execute' and ast.unparse(node)=="state = ledger(context)":
                counts['normal_gate']+=1
                return [node,*ast.parse("""
if continuous:
    c.require(latest(context,state)[0]['updates']>=1000 and any(read_report(context,row['report']).get('qualification',{}).get('trial_completed') is True for row in state['attempts']), 'actual_qualified1000_trial_before_normal_continuation_required')
elif latest(context,state)[0]['updates']>=1000 and state['state']!='completed':
    return {'state':'trial_complete_awaiting_normal_mode','new_execution':False}
""").body]
            return self.generic_visit(node)
    tree=Trial().visit(ast.Module(body=nodes,type_ignores=[]));ast.fix_missing_locations(tree)
    c.require(counts=={'lineage':1,'registration':1,'trial_manifest':1,'normal_gate':1},'fixed_V9_continuation_shape_changed')
    namespace=dict(old.__dict__);namespace.update(globals());exec(compile(tree,str(Path(__file__)),'exec'),namespace)
    return namespace


_parent=build_parent()
for _name in ('own_stage','prelaunch_admission','backend_access','write','ledger','latest','validate_success','execute'):
    globals()[_name]=_parent[_name]


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--execute',action='store_true')
    parser.add_argument('--continue-until-complete',action='store_true');args=parser.parse_args(argv)
    if not args.execute:print(json.dumps({'state':'not_executed','model_imported':False,'gpu_used':False}));return 0
    try:value=execute(args.continue_until_complete)
    except BaseException as error:
        print(json.dumps({'state':'held','error_type':type(error).__name__}));return 1
    print(json.dumps(value,ensure_ascii=True));return 0 if value['state'] in ('paused','completed','already_completed','waiting_resources','trial_complete_awaiting_normal_mode') else 1


if __name__=='__main__':raise SystemExit(main())
