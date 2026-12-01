"""Thin same-run normal TRAIN from the actual qualified1000, never950 replay."""
from __future__ import annotations
import ast,hashlib,json,sys
from pathlib import Path
PROJECT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(PROJECT))
from mnc_harness import dfine_windows_training_contract_v13 as c
REGISTRATION=PROJECT/'configs/dfine-windows-training-v13.json'
REGISTRATION_SHA='b97d4468b6681fe0e5aaaba1af099eefe1ef33626aeff919541bbc5d64c81223'
ROOT=PROJECT/c.STAGE_ROOT;QA=PROJECT/'qa-output/dfine-windows-training-v13'
BASE=('tools/run-dfine-windows-training-v12.py','5a76da2320ea45f6ecc49c250d9723873b45df85168fcbf8be5a294c1fbdcae1')
CONTROLLER=('tools/run-dfine-windows-training-v9.py','2b7e12a55d5f19b22d9d313d0a1bec817188cebee4c9c5c0d420af22c4d9a56b')


def unchanged(context):
    for path,pin in context['source_pins'].items():context['mc'].bounded_raw(path,pin,16*1024**2)


def prepare():
    c.require(c.sha(REGISTRATION_SHA),'actual_qualified1000_registration_pending')
    mc=c.load(PROJECT/c.MIGRATION['contract'][0],c.MIGRATION['contract'][1],'_V13_reader')
    value=mc.parse(mc.bounded_raw(REGISTRATION,REGISTRATION_SHA,65536))
    c.require('parent' not in value.get('sources',{}),'parent_identity_is_fixed_entrypoint_only')
    value['sources']['parent']={'path':c.SOURCES['parent'],'sha256':c.digest(Path(__file__).read_bytes())};reg=c.registration(value)
    auditor=c.load(PROJECT/c.SOURCES['stopped1000_auditor'],c.FIXED_CONTROL_SOURCES['stopped1000_auditor'],'_V13_actual1000_qualification')
    old=auditor.prepare();pin=reg['qualified1000_report'];report=mc.parse(mc.bounded_raw(PROJECT/pin['path'],pin['sha256']))
    stage_pin=report['CPU_report'];stage=mc.parse(mc.bounded_raw(stage_pin['path'],stage_pin['sha256']))
    proof=auditor.qualify(stage,context=old)
    c.require(report.get('state')=='stopped1000_CPU_and_original_GPU_qualified' and report.get('cleanup_verified') is True
        and report.get('qualification')==proof and proof.get('trial_completed') is True,'actual_complete1000_GPU_CPU_receipt_required')
    cp=proof['durable_checkpoint'];modules={role:c.load(PROJECT/reg['sources'][role]['path'],reg['sources'][role]['sha256'],'_V13_'+role)
        for role in ('io','parent_guard','control_publisher','local_pilot','backend_owner')}
    pins=dict(old['source_pins'])
    for evidence in (*reg['sources'].values(),pin,stage_pin,reg['predecessor_qualifier'],reg['predecessor_report'],reg['publication_report']):
        mc.bounded_raw(PROJECT/evidence['path'],evidence['sha256'],16*1024**2);pins[str(PROJECT/evidence['path'])]=evidence['sha256']
    pins.update({str(REGISTRATION):REGISTRATION_SHA,str(PROJECT/BASE[0]):BASE[1],str(PROJECT/CONTROLLER[0]):CONTROLLER[1]})
    context={**old,**modules,'pilot':modules['local_pilot'],'registration':reg,'source_pins':pins,
        'initial_resume':cp,'global_initial':cp,'initial_qualified_report':{'path':str(PROJECT/pin['path']),'sha256':pin['sha256']},
        'history_anchor':{'purpose':c.PURPOSE,'actual1000_qualification':pin,'original_GPU':auditor.GPU,
            'original_failed_V12_attempt':auditor.ATTEMPT,'original_failed_CPU':auditor.FAILED_CPU,
            'original_blocked_V12_ledger':auditor.LEDGER,'original_costs_not_reset':True,'source_checkpoint':cp}}
    unchanged(context);return context


def build_parent():
    raw=(PROJECT/BASE[0]).read_bytes();c.require(c.digest(raw)==BASE[1],'fixed_V12_parent_required')
    tree=ast.parse(raw)
    for node in ast.walk(tree):
        if isinstance(node,ast.Constant) and node.value=='dfine_windows_training_contract_v12':node.value='dfine_windows_training_contract_v13'
        if isinstance(node,ast.Constant) and node.value=='qa-output/dfine-windows-training-v12':node.value='qa-output/dfine-windows-training-v13'
    # The V12 wrapper spells the new contract as a name inside its AST adapter.
    for node in ast.walk(tree):
        if isinstance(node,ast.Constant) and node.value=='mnc_harness.dfine_windows_training_contract_v12':
            node.value='mnc_harness.dfine_windows_training_contract_v13'
    ast.fix_missing_locations(tree);ns={'__file__':str(Path(__file__).resolve()),'__name__':'_V13_retained_normal_body'}
    exec(compile(tree,str(PROJECT/BASE[0]),'exec'),ns)
    execution=ns['execute'].__globals__;execution.update(c=c,PROJECT=PROJECT,ROOT=ROOT,QA=QA,REGISTRATION=REGISTRATION,
        REGISTRATION_SHA=REGISTRATION_SHA,prepare=prepare,unchanged=unchanged)
    # V12's native-stage closure must use the new guard/source/root binding too.
    for name in ('native_parent','own_stage'):
        scope=execution[name].__globals__;scope.update(c=c,PROJECT=PROJECT,ROOT=ROOT,QA=QA,unchanged=unchanged)
    raw=(PROJECT/CONTROLLER[0]).read_bytes();c.require(c.digest(raw)==CONTROLLER[1],'fixed_normal_controller_required')
    nodes=[n for n in ast.parse(raw).body if isinstance(n,ast.FunctionDef) and n.name in ('ledger','latest','execute')]
    counts={'initial':0,'lineage':0,'migration':0,'manifest':0}
    class Native1000(ast.NodeTransformer):
        def visit_Dict(self,node):
            if ast.unparse(node)=="{'path': str(PROJECT / c.ORIGIN['path']), 'sha256': c.ORIGIN['sha256']}":
                counts['initial']+=1;return ast.parse("context['initial_qualified_report']",mode='eval').body
            if any(isinstance(k,ast.Constant) and k.value=='soft_deadline_monotonic' for k in node.keys):
                counts['manifest']+=1;node.keys.append(ast.Constant('trial_target_updates'));node.values.append(ast.Constant(None))
            return self.generic_visit(node)
        def visit_Constant(self,node):
            if node.value=='same_run_LAB800_migration':counts['lineage']+=1;return ast.copy_location(ast.Constant('same_run_stopped950_recovery'),node)
            if node.value=='migration_report':counts['migration']+=1;return ast.copy_location(ast.Constant('predecessor_report'),node)
            return node
    tree=Native1000().visit(ast.Module(body=nodes,type_ignores=[]));ast.fix_missing_locations(tree)
    c.require(counts=={'initial':2,'lineage':1,'migration':1,'manifest':1},'fixed_normal1000_controller_shape_required')
    exec(compile(tree,str(Path(__file__)),'exec'),execution);return execution


_parent=build_parent()
for _name in ('execute','ledger','latest','validate_success','own_stage','native_parent'):
    globals()[_name]=_parent[_name]


def registration_template(qualified1000_report):
    old=c.load(PROJECT/c.SOURCES['stopped1000_auditor'],c.FIXED_CONTROL_SOURCES['stopped1000_auditor'],'_V13_profile_template').prepare()
    return {**old['registration'],'purpose':c.PURPOSE,'sources':{role:{'path':path,'sha256':c.digest((PROJECT/path).read_bytes())}
        for role,path in c.SOURCES.items() if role!='parent'},'qualified1000_report':qualified1000_report}


def main(argv=None):
    import argparse
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--execute',action='store_true');parser.add_argument('--continue-until-complete',action='store_true');args=parser.parse_args(argv)
    if not args.execute:print(json.dumps({'state':'not_executed','model_imported':False}));return 0
    try:value=execute(args.continue_until_complete)
    except BaseException as error:print(json.dumps({'state':'held','error_type':type(error).__name__}));return 1
    print(json.dumps(value));return 0 if value['state'] in ('paused','completed','already_completed','waiting_resources') else 1
if __name__=='__main__':raise SystemExit(main())
