"""One first update after the exact failed119.875s attempt's separate cleanup.

The original failed terminal remains failed. Only its later owned-exit evidence
can replace the stale claim; all ordinary claim and computation code is frozen.
"""
from __future__ import annotations
import ast,hashlib,json,sys
from copy import deepcopy
from pathlib import Path
from types import ModuleType

BASE=('tools/lab-dinov3-7b-train-v3.py','fd4c540a0294e67816da56012a8fa82c9ab316f5d41e025fb3b779babeac81c9')
RUN='00000000-0000-4000-8000-aef4a21cff09';FAILED='00000000-0000-4000-8000-e328996df3ef'
ORIGINAL_LEDGER_SHA='995fe93e50d4e870cde948a652c2f49801ab45b968781ff30996c7e142e7af88'
RECONCILED_LEDGER_SHA='43b95fc4eb30d8020dbd23a53452592b1ae3e773b8a3269cfea2df3eafd920df'
REGISTRATION_SHA='7174bde64b8bfd7d12ab73e1171aa62ac84d96b5196f6eba7296265ffd91f865'
CLAIM_SHA='9e66e5a98146fef9d815f9ed91972b7627576f556a64836bf989c622eaa51241'
PROOFS={
 'previous-terminal.json':('qa-output/dinov3-7b-train-v2/'+FAILED+'.json','79a15c38ef0abd2ae26c90403807719ec896909ec5419f573af8e00e24a62539'),
 'prior-failed-qualification.json':('qa-output/dinov3-7b-train-v2/'+FAILED+'-qualification.json','055534d692d945489f0e558b43e997600d8d5e66e25f289a0ce6e513ca1ffb0b'),
 'prior-separate-exit.json':('qa-output/dinov3-7b-train-v2/1a2581ac-root-two-fresh-exit-absence.json','9ebf9c89220014eb98fc9aff2e67d229c4958e4aacfb25c053c30948d3cbd3af'),
 'prior-owner-closure.json':('qa-output/dinov3-7b-train-v2/1a2581ac-root-owner-closed-by-separate-exit-proof.json','f30e884df0fcbc291bdd4803c2d61e652e81146e3f42b0573d6b6746a46cae27')}
_NAMESPACE=None

def canonical(v):return json.dumps(v,sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False).encode()
def sha(v):return hashlib.sha256(v).hexdigest()
def require(ok,code):
    if ok is not True:raise ValueError('DINO_7B_retry5_'+code)

def cleanup_supplement():
    return {'schema_version':1,'purpose':'externally_verified_exit_after_failed_7B_attempt_not_original_cleanup_success_v5',
        'run_id':RUN,'failed_attempt_id':FAILED,'original_ledger_sha256':ORIGINAL_LEDGER_SHA,
        'reconciled_ledger_sha256':RECONCILED_LEDGER_SHA,'original_failed_row_elapsed_seconds':119.875,
        'cumulative_failed_elapsed_seconds':122.125,'original_raw_worker_cleanup_false_preserved':True,
        'original_failed_outcome_and_report_preserved':True,'authority':{name:{'path':path,'sha256':pin} for name,(path,pin) in PROOFS.items()},
        'cleanup_status_means':'later_external_owned_exit_verified_not_original_worker_success',
        'qualified_optimizer_steps':0,'next_attempt_index':2,'next_max_updates':1,'automatic_followup_updates':False}

def validate_retry_prefix(ledger,registration,*,reserved=False):
    require(sha(canonical(registration))==REGISTRATION_SHA and registration['run_id']==RUN,'original_registration_required')
    value=deepcopy(ledger)
    require(value['run_id']==RUN and len(value['attempts'])==(3 if reserved else 2),'exact_attempt_prefix_required')
    if reserved:
        row=value['attempts'].pop();zero={'optimizer_steps':0,'next_cursor':{'epoch':0,'index':0},'tile_forwards':0,'complete':False}
        require(row['status']=='reserved' and row['phase']=='final' and row['operation']=='fit' and row['max_updates']==1
            and row['requested_wall_seconds']==3600 and row['predecessor_sha256'] is None and row['predecessor_progress']==zero
            and value['active']=={'attempt_id':row['attempt_id'],'phase':'final','owner_sha256':row['owner_sha256']},'first_actual_update_only')
        value['chunks_reserved']=2;value['active']=None
        value['ledger_sha256']=sha(canonical({k:v for k,v in value.items() if k!='ledger_sha256'}))
    require(sha(canonical(value))==RECONCILED_LEDGER_SHA,'reconciled_prefix_cost_claim_or_state_changed')
    return True

def validate_prior_exit(original,outer,exit_proof,closure):
    require(original['job_id']==outer['job_id']==exit_proof['job_id']==closure['job_id']==FAILED
        and outer['state']=='not_qualified' and outer['cleanup_verified'] is False and outer['elapsed_wall_seconds']==119.875
        and original['execution_attempted'] is True and original['ssh_connection_closed'] is True,'original_failed_attempt_required')
    require(original['spec']['guardian_sha256']=='9912639fab02cc965500873dcca2cc9988fb1f0af1faf7b94e210f367759884f'
        and original['spec']['command']['entrypoint_sha256']==BASE[1]
        and original['spec']['gpu_uuid']=='GPU-00000000-0000-4000-8000-0e268598bb1e'
        and outer['run_id']==RUN and outer['request']['max_updates']==1 and outer['request']['predecessor'] is None,
        'original_source_and_first_update_bound_required')
    audits=original['audits'];require(len(audits)==2,'two_original_failed_audits_required')
    claim=audits[-1]['receipt']['training_claim']
    require(sha(canonical(claim))==CLAIM_SHA and all(a['receipt']['training_claim']==claim
        and a['receipt']['worker_cleanup_verified'] is False for a in audits),'actual_original_claim_and_failed_cleanup_required')
    require(exit_proof['run_id']==closure['run_id']==RUN and exit_proof['original_failed_report_sha256']==PROOFS['previous-terminal.json'][1]
        and exit_proof['original_failed_outer_sha256']==PROOFS['prior-failed-qualification.json'][1]
        and exit_proof['original_failed_outcome_preserved'] is True and exit_proof['original_cleanup_false_preserved'] is True
        and exit_proof['original_failed_elapsed_seconds']==119.875 and exit_proof['SSH_closed'] is True
        and exit_proof['signals_sent'] is False and exit_proof['model_GPU_or_training_calls'] is False
        and exit_proof['new_admission'] is False,'separate_exit_not_original_success_required')
    summaries=exit_proof['two_fresh_POST_AUDIT_summaries'];observations=exit_proof['raw_observations']
    require(exit_proof['recorded_original_identity_keys']==[[2498024,1015,756857986],[2498035,1015,756858056]],'exact_original_owned_identities_required')
    for name in ('local_controller_absence_before','local_controller_absence_after'):
        a=exit_proof[name];require(a['PID']==17328 and a['present'] is False and a['signals_sent'] is False,'actual_local_controller_absence_required')
    require(len(summaries)==len(observations)==2 and summaries[0]['observed_monotonic']<summaries[1]['observed_monotonic'],'two_fresh_exit_observations_required')
    for s,r in zip(summaries,observations):
        require(s['guardian_identity_absent'] is True and s['unit_inactive'] is True and s['proc_scan_complete'] is True
            and s['source_pins_unchanged'] is True and s['own_cgroup_and_cwd_process_count']==s['remaining_original_GPU_processes']==0
            and r['guardian_identity_absent'] is True and r['unit_inactive'] is True and r['proc_scan_complete'] is True
            and r['source_pins_unchanged'] is True and r['owned_cwd_processes']==r['cgroup_members']==[], 'actual_two_owned_exit_absences_required')
    require(closure['state']=='separate_current_owner_closed_original_failed_TRAIN_unchanged'
        and closure['original_ledger_sha256_unchanged']==ORIGINAL_LEDGER_SHA
        and closure['original_registration_sha256_unchanged']==REGISTRATION_SHA
        and closure['original_phase_pointers_sha256_unchanged']=='4b78f8798eb560b9fdd3736e02430a6cb0e3551b8097983ea0ee2cad58c4a1f4'
        and closure['new_owner_sha256']=='82371f07cc0217f4741e91c7b653ee1ade89b3b6173a3e33d27a1fd1cde7d31c'
        and closure['original_raw_cleanup_false_and_ledger_cleanup_unknown_preserved'] is True
        and closure['original_total_elapsed_seconds']==122.125 and closure['original_failed_row_elapsed_seconds']==119.875
        and closure['original_two_locks_held'] is True and closure['local_controller_PID_absent']==17328
        and closure['signals_sent'] is False and closure['foreign_processes_touched'] is False
        and closure['LAB_GPU_or_model_admission_started'] is False
        and closure['separate_exit_proof']=={'path':PROOFS['prior-separate-exit.json'][0],'sha256':PROOFS['prior-separate-exit.json'][1]},'exact_owner_closure_cost_and_source_required')
    return claim

def separate_exit_allowed(spec,approval,previous,terminal,prior):
    n=namespace();validate_retry_prefix(approval['ledger'],approval['registration'],reserved=True)
    require(approval['chunk_index']==2 and approval['phase']=='final' and approval['predecessor'] is None,'exact_third_attempt_required')
    docs={}
    for name,(_,pin) in PROOFS.items():
        path=str(Path(spec.cwd)/name);require(dict(spec.command.readonly_file_pins).get(path)==pin,'prior_exit_source_pin_required')
        docs[name]=json.loads(n.read(path,256*1024,pin))
    claim=validate_prior_exit(*(docs[x] for x in PROOFS))
    path=str(Path(spec.cwd)/'externally-verified-exit-supplement.json');supplement=cleanup_supplement()
    require(dict(spec.command.readonly_file_pins).get(path)==sha(canonical(supplement))
        and json.loads(n.read(path,32768,sha(canonical(supplement))))==supplement,'explicit_external_cleanup_authority_required')
    require(terminal==docs['previous-terminal.json'] and previous==claim
        and prior=={'path':str(n.ROOT/'dinov3-7b-train-v1'/RUN/'claims'/(FAILED+'.json')),
            'sha256':CLAIM_SHA,'terminal_report_sha256':PROOFS['previous-terminal.json'][1]},'real_prior_claim_not_synthetic_required')
    return True

def namespace():
    global _NAMESPACE
    if _NAMESPACE is not None:return _NAMESPACE
    here=Path(__file__).absolute();path=here.with_name('worker-retry-basis.py')
    if not path.exists():path=here.parents[1]/BASE[0]
    raw=path.read_bytes();require(sha(raw)==BASE[1],'frozen_worker_basis_changed')
    m=ModuleType('_fixed_7B_pressure_retry5_worker');m.__file__=str(path);sys.modules[m.__name__]=m
    exec(compile(raw,str(path),'exec'),m.__dict__);m.separate_exit_allowed=separate_exit_allowed;_NAMESPACE=m
    tree=ast.parse(raw);fn=next(x for x in tree.body if isinstance(x,ast.FunctionDef) and x.name=='claim_chunk');sites={'insert':0,'terminal':0,'absence':0}
    for parent in ast.walk(fn):
        for field,children in ast.iter_fields(parent):
            if not isinstance(children,list):continue
            for i,node in list(enumerate(children)):
                if isinstance(node,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='terminal' for t in node.targets):
                    children.insert(i+1,ast.parse('separate=separate_exit_allowed(spec,approval,previous,terminal,prior)').body[0]);sites['insert']+=1
    for node in ast.walk(fn):
        if isinstance(node,ast.Call) and isinstance(node.func,ast.Name) and node.func.id=='require' and len(node.args)==2 and isinstance(node.args[1],ast.Constant):
            key={'verified_prior_terminal_required':'terminal','two_prior_owned_absences_required':'absence'}.get(node.args[1].value)
            if key:node.args[0]=ast.BoolOp(op=ast.Or(),values=[node.args[0],ast.Name(id='separate',ctx=ast.Load())]);sites[key]+=1
    require(sites=={'insert':1,'terminal':1,'absence':1},'exact_three_prior_claim_sites_required')
    exec(compile(ast.fix_missing_locations(ast.Module(body=[fn],type_ignores=[])),str(here),'exec'),m.__dict__);return m

def __getattr__(name):
    if name.startswith('__'):raise AttributeError(name)
    return getattr(namespace(),name)
