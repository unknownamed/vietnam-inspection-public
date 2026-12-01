"""LAB800 to the same Windows run. No model or native operations on import.

V8's resource/math/cleanup validators are compiled from pinned bytes. Only the
predecessor, private stage root, and first native-vs-origin payload distinction
change. The original seven Windows rows and all three LAB rows stay immutable.
"""
from __future__ import annotations
import ast
from copy import deepcopy
import hashlib,json,math,re,sys
from pathlib import Path
from types import ModuleType
from uuid import UUID

PROJECT=Path(__file__).resolve().parents[1]
BASE=('mnc_harness/dfine_windows_training_contract_v8.py','e5feda9ee38b90988e7443507e70ab5030198c1bf8d1c67e15c15634d4488c82')
STAGE_ROOT='runtime/dfine-windows-lab-return-training-v1'
PURPOSE='reviewed_same_run_LAB800_to_windows_normal_continuation_v9'
MIGRATION_PARENT='tools/run-dfine-windows-lab800-migration-recovery.py'
SOURCE_PROGRESS={'updates':800,'committed_exposures':12680,'cursor':{'epoch':12,'index':704}}
ORIGIN={'path':'qa-output/dfine-lab-return-training-v1/00000000-0000-4000-8000-a56b2331b467.json',
    'sha256':'0d0b300d06e32a7cb3aa419b3e4027744016550bdb4f792531dd4fd8c0bdd71c'}
ORIGIN_PAYLOAD='0f0316de9525b942b09e92d5d62e78a7b0428d075e6e7c3442a6e832573740c2'

def verified_module(relative,pin,name):
    path=PROJECT/relative;raw=path.read_bytes()
    if len(raw)>512*1024 or hashlib.sha256(raw).hexdigest()!=pin:raise ValueError('dfine_windows_train_fixed_source_changed')
    value=ModuleType(name);value.__file__=str(path);sys.modules[name]=value
    exec(compile(raw,str(path),'exec'),value.__dict__);value.__verified_source_raw__=raw;return value

_base=verified_module(*BASE,'_fixed_v9_training_validators')
for _name in ('RUN','IDENTITY','A5_SHA','GEOMETRY_SHA','MIGRATION','RUNTIME_SHA','RUNTIME_SOURCE','RUNTIME_SOURCE_SHA',
    'GPU','PROTOCOL','NORMAL_POLICY','NORMAL_MEASUREMENT','LIMITS','FIXED_CONTROL_SOURCES','DIAGNOSTICS_SHA',
    'RESOURCE_OBSERVATION_SHA','LOCAL_PILOT_SHA','BACKEND_OWNER_SHA','INITIAL','RECOVERED'):
    globals()[_name]=deepcopy(getattr(_base,_name))
for _name in ('canonical','digest','fingerprint','sha','finite','require','load','native','snapshot',
    'checkpoint_memory_lifecycle','validate_stage_parent_guard','validate_publication','normal_measurement_state'):
    globals()[_name]=getattr(_base,_name)
SOURCES=deepcopy(_base.SOURCES)
SOURCES.update(contract='mnc_harness/dfine_windows_training_contract_v9.py',
    worker='mnc_harness/adapters/dfine_windows_training_worker_v9.py',parent='tools/run-dfine-windows-training-v9.py')
IO_SHA='25e40196950a87a2328da7f6b7c35a5ce0a31e6984ee2791a53d9e834fc368de'

def evidence_pin(value,*,path=None):
    require(type(value) is dict and set(value)=={'path','sha256'} and type(value.get('path')) is str
        and sha(value.get('sha256')),'exact_evidence_pin_required')
    relative=Path(value['path'])
    require(not relative.is_absolute() and '..' not in relative.parts and '\\' not in value['path']
        and ':' not in value['path'] and (path is None or value['path']==path),'fixed_evidence_path_required')
    return value

def registration(value):
    require(type(value) is dict and set(value)=={'schema_version','purpose','sources','migration_parent','migration_report',
        'native_migration_worker_sha256','origin_report','origin_payload_sha256','normal_policy'}
        and type(value.get('schema_version')) is int and value['schema_version']==1 and value.get('purpose')==PURPOSE
        and value.get('origin_report')==ORIGIN and value.get('origin_payload_sha256')==ORIGIN_PAYLOAD
        and value.get('normal_policy')==NORMAL_POLICY,'actual_lab800_migration_registration_required')
    require(type(value['sources']) is dict and set(value['sources'])==set(SOURCES),'exact_source_closure_required')
    for role,path in SOURCES.items():
        evidence_pin(value['sources'][role],path=path)
        fixed=(FIXED_CONTROL_SOURCES.get(role) or {'io':IO_SHA,'runtime':RUNTIME_SOURCE_SHA,'diagnostics':DIAGNOSTICS_SHA,
            'resource_observation':RESOURCE_OBSERVATION_SHA,'local_pilot':LOCAL_PILOT_SHA,'backend_owner':BACKEND_OWNER_SHA}.get(role))
        if fixed:require(value['sources'][role]['sha256']==fixed,'fixed_native_or_math_source_changed')
    evidence_pin(value['migration_parent'],path=MIGRATION_PARENT);evidence_pin(value['migration_report'])
    require(value['migration_report']['path'].startswith('qa-output/') and sha(value['native_migration_worker_sha256']),
        'actual_native_CPU_migration_required')
    return value

def pilot_modules(value):
    return (load(PROJECT/SOURCES['local_pilot'],LOCAL_PILOT_SHA,'_v9_fixed_pilot'),
        load(PROJECT/SOURCES['backend_owner'],BACKEND_OWNER_SHA,'_v9_fixed_owner'))

def validate_lineage(report,value,initial):
    require(report.get('same_run_LAB800_migration')==value['migration_report']
        and report.get('original_history_preserved') is True and report.get('migration_did_not_advance_global_tip') is True
        and report.get('mode')=='continue_training','same_run_native_return_lineage_required')
    global_initial=report.get('global_initial_checkpoint') or {}
    require(all(global_initial.get(k)==initial.get(k) for k in SOURCE_PROGRESS)
        and sha(global_initial.get('sha256')),'global_and_native_progress_must_match')
    if initial['updates']==800:
        pin=report.get('initial_qualified_report') or {};path=Path(pin.get('path',''))
        require(global_initial['sha256']==ORIGIN_PAYLOAD and pin.get('sha256')==ORIGIN['sha256']
            and '..' not in path.parts and (path if path.is_absolute() else PROJECT/path).resolve()==(PROJECT/ORIGIN['path']).resolve(),
            'original_800_tip_must_not_be_relabelled')
    else:require(global_initial==initial,'later_native_tip_must_be_exact')

def build_validators():
    """Exact five history checks replaced; all native/math checks retained."""
    tree=ast.parse(_base.__verified_source_raw__);namespace=dict(_base.__dict__)
    namespace.update(PROJECT=PROJECT,SOURCES=SOURCES,registration=registration,pilot_modules=pilot_modules,
        validate_lineage=validate_lineage)
    nodes={n.name:n for n in tree.body if isinstance(n,ast.FunctionDef)}
    removed={'retained_exact_startup_failure_required','retained_actual_pilot_predecessor_required',
        'separate_stopped_checkpoint_recovery_link_required','retained_bootstrap_failure_required','retained_memory_trial_failure_required'}
    classifier=deepcopy(nodes['classify']);kept=[];seen=set()
    for node in classifier.body:
        code=None
        if isinstance(node,ast.Expr) and isinstance(node.value,ast.Call) and isinstance(node.value.func,ast.Name) and node.value.func.id=='require':
            tail=node.value.args[-1]
            if isinstance(tail,ast.Constant):code=tail.value
        if code in removed:seen.add(code);continue
        if isinstance(node,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='recovery' for t in node.targets):continue
        kept.append(node)
    require(seen==removed,'fixed_V8_predecessor_shape_changed')
    kept.insert(1,ast.parse('validate_lineage(report, registration_value, initial_resume)').body[0]);classifier.body=kept
    measurements=deepcopy(nodes['validate_normal_measurements']);replaced=0
    for node in ast.walk(measurements):
        if isinstance(node,ast.Compare) and ast.unparse(node)=="value['latest']['payload_sha256'] == initial_resume['sha256']":
            node.comparators=[ast.parse("report['global_initial_checkpoint']['sha256']",mode='eval').body];replaced+=1
    require(replaced==1,'fixed_global_origin_payload_comparison_changed')
    publication=deepcopy(nodes['validate_stage_publication'])
    class StagePath(ast.NodeTransformer):
        def visit_Constant(self,node):
            if node.value=='runtime/dfine-windows-training-v2':return ast.copy_location(ast.Constant(STAGE_ROOT),node)
            return node
    assembled=StagePath().visit(ast.Module(body=[publication,measurements,classifier],type_ignores=[]));ast.fix_missing_locations(assembled)
    exec(compile(assembled,str(Path(__file__)),'exec'),namespace)
    return namespace

_validators=build_validators()
validate_stage_publication=_validators['validate_stage_publication']
validate_normal_measurements=_validators['validate_normal_measurements']
classify=_validators['classify']
