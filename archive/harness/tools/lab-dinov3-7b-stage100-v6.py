"""Stable final-phase continuation to100 updates with explicit checkpoint lineage.

Original clean prior-claim checks and all TRAIN math stay frozen. The execution
uses new source bytes; saved optimizer/RNG lineage remains the actual first1.
"""
from __future__ import annotations
import ast,hashlib,json,math,sys
from copy import deepcopy
from pathlib import Path
from types import ModuleType

BASE=('tools/lab-dinov3-7b-train-v3.py','fd4c540a0294e67816da56012a8fa82c9ab316f5d41e025fb3b779babeac81c9')
RUN='00000000-0000-4000-8000-aef4a21cff09';FIRST='00000000-0000-4000-8000-4ca406afcbfc'
REG_SHA='7174bde64b8bfd7d12ab73e1171aa62ac84d96b5196f6eba7296265ffd91f865'
BASELINE_SHA='a8456acb5c71efdf6dbf0cbc2c9eed2740fd35a46810d4ca03afff6126b20a95'
SUPPLEMENT_SHA='41f053e5abd0031f1deca0b70132d5969923c6ed52ee11524e00019f127be299'
LINEAGE={'worker_sha256':'83f14870a790d6da2a52bfd8c753c1ef8fb61eead5ebeadda0f364f8f40c3bde',
 'guard_sha256':'722cec56108de0bbdd84777847e3a5a63bcba523f5fc419fa15e0e32472473f1'}
CEILING=100;STAGE_SECONDS=7200;GUARD_SECONDS=1800;COMPUTE_SECONDS=1050
_NAMESPACE=None

def canonical(v):return json.dumps(v,sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False).encode()
def sha(v):return hashlib.sha256(v).hexdigest()
def require(ok,code):
    if ok is not True:raise ValueError('DINO_7B_stage100_'+code)

def stage_limits(ledger,registration,baseline,*,reserved=False):
    require(sha(canonical(registration))==REG_SHA and sha(canonical(baseline))==BASELINE_SHA,'actual_first1_baseline_required')
    require(ledger['run_id']==RUN and ledger['attempts'][:3]==baseline['attempts'] and ledger['chunks_reserved']==len(ledger['attempts']),
        'failed_history_and_first1_preserved')
    value=deepcopy(ledger);active=None
    if reserved:
        require(len(value['attempts'])>=4,'continuation_after_actual_first1_only');active=value['attempts'].pop()
        require(value['active']=={'attempt_id':active['attempt_id'],'phase':'final','owner_sha256':active['owner_sha256']}
            and active['status']=='reserved' and active['phase']=='final' and active['operation']=='fit','same_reserved_continuation_required')
    else:require(value['active'] is None,'active_or_unknown_attempt_held')
    steps=1;spent=0.
    for row in value['attempts'][3:]:
        require(row['status']=='finished' and row['outcome']=='paused' and row['cleanup_verified'] is True
            and row['phase']=='final' and row['operation']=='fit' and row['predecessor_progress']['optimizer_steps']==steps
            and row['max_updates']==CEILING-steps and row['requested_wall_seconds']==GUARD_SECONDS,'only_clean_paused_stage_chunks_required')
        next_steps=row['progress']['optimizer_steps'];require(type(next_steps) is int and steps<next_steps<=CEILING,'bounded_new_progress_required')
        seconds=row['elapsed_wall_seconds'];require(type(seconds) in (int,float) and math.isfinite(seconds) and seconds>=0,'finite_stage_cost_required')
        steps=next_steps;spent+=seconds
    require(value['tips']['final']['progress']['optimizer_steps']==steps and all(value['tips'][p] is None for p in ('fold0','fold1','fold2'))
        and math.isclose(value['elapsed_wall_seconds']-baseline['elapsed_wall_seconds'],spent,abs_tol=1e-8),'latest_same_phase_tip_and_cost_required')
    remaining=CEILING-steps;require(0<=remaining<=99 and spent<=STAGE_SECONDS,'stage_ceiling_or_wall_exhausted')
    if reserved:
        require(remaining>0 and active['max_updates']==remaining and active['requested_wall_seconds']==GUARD_SECONDS
            and active['predecessor_progress']==value['tips']['final']['progress'] and active['predecessor_sha256']==value['tips']['final']['checkpoint_sha256']
            and spent+GUARD_SECONDS<=STAGE_SECONDS,'remaining_updates_and_newstage_two_hour_budget_required')
    return {'optimizer_steps':steps,'remaining_updates':remaining,'elapsed_stage_seconds':spent,
        'can_reserve':remaining>0 and spent+GUARD_SECONDS<=STAGE_SECONDS}

def execution_binding(spec):
    require(spec.command.entrypoint_sha256==sha(Path(__file__).read_bytes()),'actual_execution_worker_required')
    return {'actual_execution':{'worker_sha256':spec.command.entrypoint_sha256,'guard_sha256':spec.guardian_sha256},
        'checkpoint_lineage':deepcopy(LINEAGE),'checkpoint_source_bytes_rewritten':False,'run_id':RUN,'phase':'final'}

def bridge_state(state,spec):
    token=execution_binding(spec);prior=getattr(state,'_stage100_explicit_lineage',None)
    if prior is not None:require(prior==token,'state_execution_pair_changed');return
    original=state.make_binding
    def make_binding(registration,phase_plan,*,worker_sha256,guard_sha256,state_source_sha256,contract_source_sha256):
        pair={'worker_sha256':worker_sha256,'guard_sha256':guard_sha256}
        require(registration['run_id']==RUN and phase_plan['phase']=='final'
            and pair in (token['actual_execution'],LINEAGE),'explicit_execution_or_saved_lineage_required')
        return original(registration,phase_plan,worker_sha256=LINEAGE['worker_sha256'],guard_sha256=LINEAGE['guard_sha256'],
            state_source_sha256=state_source_sha256,contract_source_sha256=contract_source_sha256)
    state.make_binding=make_binding;state._stage100_explicit_lineage=token

def namespace():
    global _NAMESPACE
    if _NAMESPACE is not None:return _NAMESPACE
    here=Path(__file__).absolute();path=here.with_name('stage100-worker-basis.py')
    if not path.exists():path=here.parents[1]/BASE[0]
    raw=path.read_bytes();require(sha(raw)==BASE[1],'frozen_worker_basis_changed')
    m=ModuleType('_fixed_7B_stage100_worker');m.__file__=str(path);sys.modules[m.__name__]=m;exec(compile(raw,str(path),'exec'),m.__dict__)
    m.MAX_COMPUTE_SECONDS=COMPUTE_SECONDS;m.execution_binding=execution_binding;_NAMESPACE=m
    tree=ast.parse(raw);approval=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='validate_approval')
    count=0
    for n in ast.walk(approval):
        if isinstance(n,ast.Constant) and type(n.value) is int and n.value==3600:n.value=GUARD_SECONDS;count+=1
    require(count==2,'exact_two_worker_wall_limits_required')
    run=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='run_entrypoint');count=0
    for n in ast.walk(run):
        if isinstance(n,ast.Call) and isinstance(n.func,ast.Name) and n.func.id=='immutable' and len(n.args)==2 and isinstance(n.args[1],ast.Dict):
            if any(isinstance(k,ast.Constant) and k.value=='saved_reloaded_all_state_equal' for k in n.args[1].keys):
                n.args[1].keys.append(ast.Constant(value='execution_source_binding'));n.args[1].values.append(ast.parse('execution_binding(spec)',mode='eval').body);count+=1
    require(count==1,'exact_one_result_lineage_field_required')
    exec(compile(ast.fix_missing_locations(ast.Module(body=[approval,run],type_ignores=[])),str(here),'exec'),m.__dict__)
    original_packages=m.packages;original_approval=m.validate_approval
    def packages(spec):
        values=original_packages(spec);bridge_state(values['dinov3_7b_train_state_v1'],spec);return values
    def validate_approval(spec,*,guard,monitor=None):
        value=original_approval(spec,guard=guard,monitor=monitor);cwd=Path(spec.cwd);pins=dict(spec.command.readonly_file_pins)
        require(pins.get(str(cwd/'stage100-baseline-ledger.json'))==BASELINE_SHA
            and pins.get(str(cwd/'externally-verified-exit-supplement.json'))==SUPPLEMENT_SHA,'actual_history_source_pins_required')
        baseline=json.loads(m.read(cwd/'stage100-baseline-ledger.json',128*1024,BASELINE_SHA))
        m.read(cwd/'externally-verified-exit-supplement.json',32768,SUPPLEMENT_SHA)
        stage_limits(value['ledger'],value['registration'],baseline,reserved=True)
        require(value['phase']=='final' and value['source_binding']['worker_source_sha256']==LINEAGE['worker_sha256']
            and value['source_binding']['guard_source_sha256']==LINEAGE['guard_sha256'],'original_checkpoint_lineage_required')
        return value
    m.packages=packages;m.validate_approval=validate_approval;return m

def __getattr__(name):
    if name.startswith('__'):raise AttributeError(name)
    return getattr(namespace(),name)
