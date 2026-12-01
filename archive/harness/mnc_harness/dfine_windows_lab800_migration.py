"""Source-bound LAB800 -> native Windows CPU state migration. No ML imports.

The old state fingerprint/rebind/reload code is reused unchanged. This file
defines the new 800 source and plan; it grants no training/performance authority.
"""
from __future__ import annotations
import ast
from copy import deepcopy
import hashlib,json,math,re,sys
from pathlib import Path
from types import ModuleType,FunctionType
from uuid import UUID

PROJECT=Path(__file__).resolve().parents[1]
OLD_CONTRACT=('mnc_harness/dfine_windows_checkpoint_migration_v5.py','66cd12f27bd75b8962a938d47beaad3494f4521eccab6f5f2d8a5512f3a6afc1')
OLD_WORKER=('tools/migrate-dfine-windows-checkpoint-v5.py','be2b8555b42f7b684dc7598281a18b2c0bc515b6d9d06571c3363453e60fc3c6')
OLD_PARENT=('tools/run-dfine-windows-checkpoint-migration-v5.py','546e582655439d86ddc4d528aeb288de7f401bc64919515d98d2ecab31d6dc2d')
RUNTIME_SOURCE='profiles/dfine-windows-training-v4/mnc_harness/dfine_windows_runtime.py'
PARENT_GUARD_SOURCE='profiles/dfine-windows-training-v4/mnc_harness/dfine_windows_parent_guard.py'
RUNTIME_SOURCE_SHA='a2326f8767dbbdd55622e9e83f3acd646317c1cb872c1265e64fe5caf8f94c64'
PARENT_GUARD_SHA='2343918a3a919e22e99fed3c9054f48bc541e47619e21a15154872590f3575cc'
BACKEND_SOURCE=('mnc_harness/dfine_backend_owner.py','8130fbd879eacc00d6491986e02c03b4dfd600ce20b350f40c6daf5e0db012a1')
DOWNLOAD_PATHS={'download_contract':'mnc_harness/dfine_lab800_checkpoint_transfer_v2.py','download_parent':'tools/run-dfine-lab800-checkpoint-transfer-v2.py'}
OWN_PATHS={'contract':'mnc_harness/dfine_windows_lab800_migration.py','worker':'tools/migrate-dfine-windows-lab800.py','parent':'tools/run-dfine-windows-lab800-migration.py'}
FIT_PATHS={'fit_contract':'mnc_harness/dfine_windows_fit_contract_v2.py','fit_parent':'tools/run-dfine-local-fit-v2.py'}
FIT_SOURCE_SHA={'fit_contract':'587136a83075cb9eda00395b1bfc7ab5b844b75c02de7ff6f322c09c7d04cbea','fit_parent':'b366ec087bc9bc0e9e3b1e9659c722e6c40ba31d7ec90ef3748d4b139f5d4353'}

def require(ok,code):
    if ok is not True:raise ValueError('dfine_windows_migration_'+code)
def digest(raw):return hashlib.sha256(raw).hexdigest()
def load(pair,name):
    path=PROJECT/pair[0];raw=path.read_bytes();require(digest(raw)==pair[1],'fixed_source_changed')
    m=ModuleType(name);m.__file__=str(path);sys.modules[name]=m;exec(compile(raw,str(path),'exec'),m.__dict__);return m

old=load(OLD_CONTRACT,'_lab800_native_old_state_contract')
canonical=old.canonical;fingerprint=old.fingerprint;sha=old.sha;parse=old.parse
bounded_raw=old.bounded_raw;load_verified=old.load_verified;record=old.record;raw_record=old.raw_record
RUN=old.RUN;IDENTITY=old.IDENTITY;A5_SHA=old.A5_SHA;GEOMETRY_SHA=old.GEOMETRY_SHA
REFERENCE_SHA=old.REFERENCE_SHA;SETTINGS_SHA=old.SETTINGS_SHA;PROTOCOL=old.PROTOCOL
RUNTIME_SHA=old.RUNTIME_SHA;PRECISION=deepcopy(old.PRECISION)
PURPOSE='qualified_LAB800_to_windows_CPU_state_binding_migration_v1'
SOURCE_SHA='0f0316de9525b942b09e92d5d62e78a7b0428d075e6e7c3442a6e832573740c2'
SOURCE_BYTES=751602840
SOURCE_PATH='/tmp/mnc-harness-1015/00000000-0000-4000-8000-a56b2331b467/training/checkpoints/checkpoint-u00000800-af5c51a571784fa8adaaaeceabab254a.pth'
SOURCE_REPORT={'path':'qa-output/dfine-lab-return-training-v1/00000000-0000-4000-8000-a56b2331b467.json','sha256':'0d0b300d06e32a7cb3aa419b3e4027744016550bdb4f792531dd4fd8c0bdd71c'}
HISTORY_PATH='qa-output/dfine-lab-return-training-v1/00000000-0000-4000-8000-0c49907d730e-closed-three-row-ledger.json'
LAB_LEDGER_SHA='ffa3c757fc7aed8e3e747a8a27a899d297d8bcffb59c8826d5c7873ed25a6447'
WINDOWS_HISTORY={'path':'qa-output/dfine-windows-training-v7/closed-seven-row-failed-ledger.json','sha256':'0fbaa3ad64857669ba03ca0a7c7f8110765305dc5bccf0214c04cb5a13b6058c'}
LATE_JOURNAL={'path':'qa-output/dfine-lab-return-training-v1/closed-progress-retention/root-retention-receipt.json','sha256':'6a59216c92c5182f9a0ab7b58493eb998467706a43a2bf804dce998a5828bcd0'}
PROGRESS={'updates':800,'committed_exposures':12680,'cursor':{'epoch':12,'index':704}}
LIMIT=old.LIMIT;RATE=old.RATE;TIMEOUT=900
ROOT_RELATIVE='runtime/dfine-windows-lab800-migration-v1'
LOCAL_RELATIVE='runtime/dfine-development/local-windows-source-800-v1/payload/source-checkpoint.pth'
FROZEN_SOURCES={**old.FROZEN_SOURCES,OLD_CONTRACT[0]:OLD_CONTRACT[1],OLD_WORKER[0]:OLD_WORKER[1],OLD_PARENT[0]:OLD_PARENT[1],
    RUNTIME_SOURCE:RUNTIME_SOURCE_SHA,PARENT_GUARD_SOURCE:PARENT_GUARD_SHA,BACKEND_SOURCE[0]:BACKEND_SOURCE[1]}

def progress(value):
    require(type(value) is dict and all(type(value.get(k)) is type(v) and value[k]==v for k,v in PROGRESS.items())
        and set(value['cursor'])=={'epoch','index'} and all(type(v) is int for v in value['cursor'].values()),'exact_committed_800_required')
    return deepcopy(PROGRESS)
precision=old.precision
windows_binding=old.windows_binding

def validate_registration(v,*,project=PROJECT):
    require(type(v) is dict and set(v)=={'schema_version','purpose','sources','fresh_fit_report','download_report','review_ref'}
        and type(v.get('schema_version')) is int and v['schema_version']==1 and v.get('purpose')==PURPOSE
        and type(v.get('review_ref')) is str and v['review_ref'].startswith('repository:'),'lab800_registration_required')
    paths={**OWN_PATHS,**DOWNLOAD_PATHS,**FIT_PATHS}
    require(type(v.get('sources')) is dict and set(v['sources'])==set(paths),'source_roles_required')
    for role,path in paths.items():
        p=v['sources'][role];require(type(p) is dict and set(p)=={'path','sha256'} and p['path']==path and sha(p['sha256']),'source_pin_required')
        if role in FIT_SOURCE_SHA:require(p['sha256']==FIT_SOURCE_SHA[role],'unchanged_fresh_fit_source_required')
    for role in ('fresh_fit_report','download_report'):
        p=v[role];require(type(p) is dict and set(p)=={'path','sha256'} and sha(p['sha256']) and type(p['path']) is str
            and p['path'].startswith('qa-output/') and '\\' not in p['path'] and ':' not in p['path']
            and '..' not in Path(p['path']).parts and Path(p['path']).suffix=='.json','actual_report_pin_required')
    return v

def validate_history(raw,source=None):
    require(type(raw) is bytes and digest(raw)==LAB_LEDGER_SHA,'closed_three_history_changed');v=parse(raw)
    require(v.get('training_run_id')==RUN and v.get('identity_sha256')==IDENTITY and v.get('state')=='blocked'
        and v.get('active_job_id') is None and type(v.get('attempts')) is list and len(v['attempts'])==3,'closed_three_required')
    return {'sha256':digest(raw),'bytes':len(raw),'training_run_id':RUN,'attempt_count':3,'record':record(HISTORY_PATH,raw),
        'Windows_closed_seven_row_ledger':deepcopy(WINDOWS_HISTORY),'late_closed_journal_retention':deepcopy(LATE_JOURNAL),
        'original_histories_preserved':True}

def runtime_expected(manifest):
    require(manifest.get('purpose')=='dfine_windows_private_runtime_inventory_v1' and manifest.get('schema_version')==1,'runtime_manifest_required')
    result={'manifest_sha256':RUNTIME_SHA,'actual_all_file_sha256_verified':True,'pth_executed':False,'model_imported_by_verifier':False}
    for out,key in (('environment','files'),('base_python','base_python_files')):
        rows=manifest.get(key);require(type(rows) is list and bool(rows),'full_runtime_inventory_required')
        require(all(type(r) is dict and type(r.get('bytes')) is int and r['bytes']>=0 and sha(r.get('sha256')) for r in rows),'runtime_inventory_rows_required')
        result[out]={'file_count':len(rows),'bytes':sum(r['bytes'] for r in rows),'inventory_sha256':fingerprint(rows)}
    return result

def make_plan(source,fit_raw,download_raw,registration,*,fit_validator,download_validator,download_context,manifest,project=PROJECT):
    validate_registration(registration,project=project)
    require(digest(fit_raw)==registration['fresh_fit_report']['sha256'] and digest(download_raw)==registration['download_report']['sha256'],'actual_report_bytes_required')
    fit=fit_validator(parse(fit_raw),expected_parent_sha256=FIT_SOURCE_SHA['fit_parent'])
    transfer=download_validator(parse(download_raw),context=download_context)
    cp=source['source_checkpoint'];progress(cp);precision(cp)
    new=windows_binding(cp['binding'],project)
    require(cp['path']==SOURCE_PATH and cp['sha256']==SOURCE_SHA and type(cp['bytes']) is int and cp['bytes']==SOURCE_BYTES
        and source['source_report']==SOURCE_REPORT and cp['settings_sha256']==SETTINGS_SHA,'exact_original_donor800_required')
    require(fit.get('state')=='fresh_coco_fit_and_cleanup_verified' and fit.get('fit_probe_verified') is True
        and fit.get('cleanup_verified') is True and fit.get('gpu_cleanup_verified') is True and fit.get('binding')==new
        and fit.get('runtime_manifest_sha256')==RUNTIME_SHA and fit.get('probe_checkpoint_reuse_allowed') is False,'unchanged_actual_native_fit_required')
    local=transfer.get('published');require(type(local) is dict and set(local)=={'path','sha256','bytes','identity'}
        and Path(local['path'])==Path(project).absolute()/LOCAL_RELATIVE and local['sha256']==SOURCE_SHA
        and type(local['bytes']) is int and local['bytes']==SOURCE_BYTES and type(local['identity']) is list and len(local['identity'])>=5
        and transfer.get('source_checkpoint')==cp and transfer.get('source_report')==SOURCE_REPORT
        and transfer.get('cleanup_verified') is True and transfer.get('binding_migrated') is False,'actual_protected_transfer_required')
    plan={'schema_version':1,'purpose':PURPOSE,'training_run_id':RUN,'training_identity_sha256':IDENTITY,
        'source_checkpoint':deepcopy(cp),'origin_report':deepcopy(SOURCE_REPORT),'local_checkpoint':deepcopy(local),
        'old_binding':deepcopy(cp['binding']),'new_binding':new,'settings_sha256':SETTINGS_SHA,**deepcopy(PROGRESS),
        'precision':deepcopy(PRECISION),'checkpoint_protocol':PROTOCOL,'runtime_manifest_sha256':RUNTIME_SHA,
        'runtime_audit_expected':runtime_expected(manifest),'fresh_fit_report_sha256':digest(fit_raw),'download_report_sha256':digest(download_raw),
        'migration_worker_sha256':registration['sources']['worker']['sha256'],'source_registration_sha256':fingerprint(registration),
        'source_run_ledger_sha256':LAB_LEDGER_SHA,'Windows_closed_seven_row_ledger':deepcopy(WINDOWS_HISTORY),
        'late_closed_journal_retention':deepcopy(LATE_JOURNAL),'allowed_state_changes':['binding.runtime_pins_fingerprint'],
        'rng_reset_allowed':False,'training_resume_authorized':False,'backend_training_bitwise_identity_claimed':False}
    validate_plan(plan,project=project);return plan

def validate_prepared_download(raw,proof,registration):
    """Bind the parent's typed download qualification to its actual raw leaf.

    Does not reconstruct the .venv-only donor assembler in a direct-base child.
    The full typed validator runs in parent.prepare; this checks the immutable
    source-bound handoff, not a second remote/native cleanup qualification.
    """
    require(digest(raw)==registration['download_report']['sha256'],'actual_download_raw_pin_required');v=parse(raw)
    require(type(proof) is dict and proof.get('cleanup_verified') is True and proof.get('binding_migrated') is False
        and proof.get('checkpoint_deserialized') is False and proof.get('training_resume_authorized') is False
        and proof.get('source_report')==SOURCE_REPORT and v.get('parent_source_sha256')==registration['sources']['download_parent']['sha256']
        and v.get('state')=='LAB800_checkpoint_bytes_and_owned_cleanup_verified' and v.get('overall_verified') is True
        and v.get('cleanup_verified') is True and type(v.get('remaining_processes')) is int and v['remaining_processes']==0
        and type(v.get('exit_code')) is int and v['exit_code']==0,'prepared_actual_download_required')
    row=v.get('transfer-result.json') or {};leaf=row.get('value') or {}
    require(row.get('sha256')==fingerprint(leaf) and leaf.get('published')==proof.get('published')
        and leaf.get('ssh_connection_closed') is True and leaf.get('remote_cleanup_verified') is True
        and leaf.get('source_registration')==proof.get('source_registration'),'prepared_download_raw_leaf_changed')
    return proof

def validate_plan(p,*,project=PROJECT):
    fields={'schema_version','purpose','training_run_id','training_identity_sha256','source_checkpoint','origin_report','local_checkpoint',
        'old_binding','new_binding','settings_sha256','updates','committed_exposures','cursor','precision','checkpoint_protocol',
        'runtime_manifest_sha256','runtime_audit_expected','fresh_fit_report_sha256','download_report_sha256','migration_worker_sha256',
        'source_registration_sha256','source_run_ledger_sha256','Windows_closed_seven_row_ledger','late_closed_journal_retention',
        'allowed_state_changes','rng_reset_allowed','training_resume_authorized','backend_training_bitwise_identity_claimed'}
    require(type(p) is dict and set(p)==fields and type(p.get('schema_version')) is int and p['schema_version']==1
        and p.get('purpose')==PURPOSE and p.get('training_run_id')==RUN and p.get('training_identity_sha256')==IDENTITY,'exact_plan_required')
    progress(p);precision(p['precision']);cp=p['source_checkpoint'];progress(cp);precision(cp)
    require(cp.get('path')==SOURCE_PATH and cp.get('sha256')==SOURCE_SHA and type(cp.get('bytes')) is int and cp['bytes']==SOURCE_BYTES
        and cp.get('binding')==p['old_binding'] and p['new_binding']==windows_binding(p['old_binding'],project)
        and p['settings_sha256']==SETTINGS_SHA and p['origin_report']==SOURCE_REPORT and p['runtime_manifest_sha256']==RUNTIME_SHA
        and p['checkpoint_protocol']==PROTOCOL and p['source_run_ledger_sha256']==LAB_LEDGER_SHA
        and p['Windows_closed_seven_row_ledger']==WINDOWS_HISTORY and p['late_closed_journal_retention']==LATE_JOURNAL
        and p['allowed_state_changes']==['binding.runtime_pins_fingerprint'] and all(p[k] is False for k in
        ('rng_reset_allowed','training_resume_authorized','backend_training_bitwise_identity_claimed')),'source_or_state_scope_changed')
    local=p['local_checkpoint'];require(type(local) is dict and set(local)=={'path','sha256','bytes','identity'}
        and Path(local['path'])==Path(project).absolute()/LOCAL_RELATIVE and local['sha256']==SOURCE_SHA
        and type(local['bytes']) is int and local['bytes']==SOURCE_BYTES and type(local['identity']) is list and len(local['identity'])>=5,'local_payload_changed')
    for k in ('fresh_fit_report_sha256','download_report_sha256','migration_worker_sha256','source_registration_sha256'):require(sha(p[k]),'plan_pin_required')
    e=p['runtime_audit_expected'];require(type(e) is dict and set(e)=={'manifest_sha256','environment','base_python','actual_all_file_sha256_verified','pth_executed','model_imported_by_verifier'}
        and e['manifest_sha256']==RUNTIME_SHA and e['actual_all_file_sha256_verified'] is True and e['pth_executed'] is False
        and e['model_imported_by_verifier'] is False,'complete_runtime_proof_required')
    for k in ('environment','base_python'):
        row=e[k];require(type(row) is dict and set(row)=={'file_count','bytes','inventory_sha256'} and type(row['file_count']) is int
            and row['file_count']>0 and type(row['bytes']) is int and row['bytes']>0 and sha(row['inventory_sha256']),'complete_runtime_rows_required')
    return p

def bound_old(name):
    """Exact old function bytecode; only explicit new plan/source globals change."""
    f=getattr(old,name);bound=FunctionType(f.__code__,{**old.__dict__,**globals()},f.__name__,f.__defaults__,f.__closure__)
    bound.__kwdefaults__=f.__kwdefaults__;return bound
def rebind_state(*args,**kwargs):return bound_old('rebind_state')(*args,**kwargs)
def verify_reload(*args,**kwargs):return bound_old('verify_reload')(*args,**kwargs)

def adapted_function(pair,name,replacements,namespace):
    raw=bounded_raw(PROJECT/pair[0],pair[1],512*1024);tree=ast.parse(raw)
    nodes=[n for n in tree.body if isinstance(n,(ast.FunctionDef,ast.AsyncFunctionDef)) and n.name==name]
    require(len(nodes)==1,'frozen_function_missing');node=nodes[0]
    for before,after,count in replacements:
        found=0
        for n in ast.walk(node):
            if isinstance(n,ast.Constant) and type(n.value) is type(before) and n.value==before:n.value=after;found+=1
        require(found==count,'declared_source_adaptation_changed')
    exec(compile(ast.fix_missing_locations(ast.Module(body=[node],type_ignores=[])),str(PROJECT/pair[0]),'exec'),namespace)
    return namespace[name]

def validate_destination(value,plan):
    ns={**old.__dict__,**globals()}
    fn=adapted_function(OLD_CONTRACT,'validate_destination',[
        ('checkpoint-u00000450-[0-9a-f]{32}','checkpoint-u00000800-[0-9a-f]{32}',1),
        ('runtime/dfine-windows-checkpoint-migration-v5',ROOT_RELATIVE,1)],ns)
    return fn(value,plan)

def validate_result(value,plan):
    bound_old('validate_result')(value,plan)
    require(value['runtime_prepost']['before']==value['runtime_prepost']['after']==plan['runtime_audit_expected'],'full_expected_runtime_required')
    native=value['native_controls_before'];require(native.get('job_memory_max_bytes')==12*1024**3 and native.get('cpu_count')==4,'native12_cpu4_required')
    fp=value['state_equality']['source'];require(type(fp) is dict and set(fp)=={'algorithm','sha256','tensor_count','tensor_bytes','container_count','scalar_count'}
        and fp['algorithm']=='typed_containers_and_exact_cpu_tensor_bytes_sha256_v1' and sha(fp['sha256'])
        and all(type(fp[k]) is int and fp[k]>0 for k in ('tensor_count','tensor_bytes','container_count','scalar_count')),'complete_typed_state_fingerprint_required')
    return value
