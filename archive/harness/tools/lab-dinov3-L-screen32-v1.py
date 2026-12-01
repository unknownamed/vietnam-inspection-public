"""Read-only483 screening adapter over the frozen DINO prediction worker.

No TRAIN, optimizer restore, RNG restore, final-fit export, or policy tuning.
The exact previously CPU-qualified resume supplies only its saved FP32 head.
"""
from __future__ import annotations
import ast,hashlib,json,sys
from pathlib import Path
from types import ModuleType

BASE=('tools/lab-dinov3-comparison-v1.py','92da3cf026deb901397cec04386eca5cc69c1dedb802f7654b88299a26eac4f5')
SCOPE='dinov3_L_CPUqualified483_readonly_DEV_screen32_v1'
PAYLOAD='8e8a732904136b520335ed7d8ebd36e84bb230fc4fc2fae6947dc336670af320'
POINTER='1aa7f9fbccc890aba268ce39735df976f66beb0dde9ccc42a017cb6d419bd02c'
CPU_PROOF='0a99d4ededd9c1c4cff3c7d3801a2b66d9fda07c4cd69e560a3ad557e3ae6460'
RUN='00000000-0000-4000-8000-bcd81b68f633'
_NAMESPACE=None

def load_intermediate_head(torch,model,h,head,registration):
    require=namespace().require
    torch.serialization.clear_safe_globals();require(torch.serialization.get_safe_globals()==[],'empty_safe_globals_required')
    with head._checkpoint_reader(h['path'],PAYLOAD) as stream:value=torch.load(stream,map_location='cpu',weights_only=True)
    require(type(value) is dict and set(value)=={'schema_version','purpose','binding','state'}
        and value['purpose']=='DINOv3_L_bound_supervised_TRAIN_resume_v1' and value['binding']==h['checkpoint_binding'],'exact_CPUqualified_resume_binding_required')
    saved=value['state'];e=saved['evidence']
    require(saved['candidate_id']==model._dinov3_candidate_id and saved['backbone_sha256']==h['backbone_sha256']
        and saved['proposal_recipe_sha256']==head.RECIPE_SHA and saved['held_out_fold'] is None and saved['gradients_pending'] is False
        and saved['next_cursor']=={'epoch':0,'visit_index':3864} and e['optimizer_steps']==483 and e['tile_forwards']==3864
        and e.get('fit_complete',False) is False and registration['CPU_qualification_sha256']==CPU_PROOF,'partial483_not_completed_fit_required')
    fingerprint=head.state_fingerprint(saved['head']);require(fingerprint==h['head_fingerprint'],'same_CPUqualified_head_tensors_required')
    head._load_head_state(model,saved['head']);e=dict(e);e['fit_complete']=False
    return {'head_fingerprint':fingerprint,'training_evidence':e,'optimizer_or_RNG_restored':False,'screening_only':True}

def validate_approval(spec,*,guard,monitor=None):
    n=namespace();cwd=Path(spec.cwd);expected=guard.EVALUATION_REGISTRATION_SHA256;pins=dict(spec.command.readonly_file_pins)
    n.require(n.pin(expected) and pins.get(str(cwd/'evaluation-registration.json'))==expected
        and spec.command.training_scope==SCOPE,'explicit_screening_registration_required')
    r=json.loads(n.read(cwd/'evaluation-registration.json',1024**2,expected));h=r['heads']['final']
    n.require(r['candidate_id']=='dinov3-l-lvd-same-boxhead-control-v1' and r['candidate_id']==guard.EVALUATION_CANDIDATE_ID
        and r['intermediate_checkpoint_CPU_qualified'] is True and r['CPU_qualification_sha256']==CPU_PROOF
        and r['training_run_id']==RUN and r['DEV_used_in_training'] is False and r['four_actual_completed_phase_heads_qualified'] is False
        and h['sha256']==PAYLOAD and h['pointer_sha256']==POINTER and h['backbone_sha256']==n.CANDIDATES[r['candidate_id']]['backbone']
        and h['path']=='/tmp/mnc-harness-1015/dinov3-L-train-v1/'+RUN+'/final/checkpoints/checkpoint-u00000483-8312f1f073a447d186f4a5cfaa912ad9.pth'
        and h['checkpoint_binding']['run_id']==RUN and h['checkpoint_binding']['guard_source_sha256']=='cca2f11c1254256091c6fd36591b2ef413c95c08fe125508fbc70b423043eb6d'
        and len(r['inputs']['final'])==32 and set(r['heads'])==set(r['inputs'])=={'final'},'exact_intermediate_checkpoint_and32_inputs_required')
    a=json.loads(n.read(cwd/'training-approval.json',65536,spec.command.training_approval_pin[1]))
    n.require(set(a)=={'schema_version','purpose','training_run_id','chunk_index','request_sha256'} and a['schema_version']==1
        and a['purpose']==SCOPE and a['training_run_id']==r['evaluation_run_id'],'screening_approval_required')
    request=json.loads(n.read(cwd/'prediction-request.json',128*1024,a['request_sha256']));n.validate_request(request,r)
    n.require(request['phase']=='final' and request['job_id']==spec.job_id and request['batch_index']==a['chunk_index']
        and request['registration_sha256']==expected,'exact_screening_job_required')
    if monitor is not None and (cwd/'prediction-index.json').exists():n.postexit(spec,request,r,guard,monitor)
    return a

def namespace():
    global _NAMESPACE
    if _NAMESPACE is not None:return _NAMESPACE
    here=Path(__file__).absolute();path=here.with_name('comparison-worker-basis.py')
    if not path.exists():path=here.parents[1]/BASE[0]
    raw=path.read_bytes()
    if hashlib.sha256(raw).hexdigest()!=BASE[1]:raise ValueError('DINO_screen_worker_basis_changed')
    m=ModuleType('_fixed_DINO_screen_worker');m.__file__=str(path);sys.modules[m.__name__]=m;exec(compile(raw,str(path),'exec'),m.__dict__)
    m.SCOPE=SCOPE;m.validate_approval=validate_approval;m.load_intermediate_head=load_intermediate_head;_NAMESPACE=m
    fn=next(n for n in ast.parse(raw).body if isinstance(n,ast.FunctionDef) and n.name=='run_entrypoint')
    calls=[n for n in ast.walk(fn) if isinstance(n,ast.Call) and isinstance(n.func,ast.Attribute) and isinstance(n.func.value,ast.Name)
        and n.func.value.id=='head' and n.func.attr=='load_head']
    if len(calls)!=1:raise ValueError('DINO_screen_one_partial_head_load_site_required')
    target=calls[0];target.func=ast.Name(id='load_intermediate_head',ctx=ast.Load());target.args=[ast.Name(id=k,ctx=ast.Load()) for k in ('torch','model','h','head','registration')];target.keywords=[]
    sites=[n for n in ast.walk(fn) if isinstance(n,ast.Compare) and isinstance(n.left,ast.Subscript) and ast.unparse(n.left)=="loaded['training_evidence']['fit_complete']"]
    if len(sites)!=1:raise ValueError('DINO_screen_one_incomplete_fit_gate_required')
    sites[0].comparators=[ast.Constant(value=False)]
    exec(compile(ast.fix_missing_locations(ast.Module(body=[fn],type_ignores=[])),str(here),'exec'),m.__dict__);return m

def __getattr__(name):
    if name.startswith('__'):raise AttributeError(name)
    return getattr(namespace(),name)
