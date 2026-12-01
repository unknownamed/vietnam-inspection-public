"""Explicit LAB450 -> Windows CPU checkpoint migration; no ML imports.

This preserves saved state, not bit identity of subsequent training operations.
Neither this contract nor a fresh fit authorizes Windows TRAIN. The owner must
register actual fresh-fit and protected-transfer validators before execution.
The frozen A5 worker, Linux migration and original run ledger are read-only.
"""
from __future__ import annotations
import base64
from copy import deepcopy
import hashlib
import json
import math
from pathlib import Path, PurePosixPath
import re
from types import ModuleType
import sys
from uuid import UUID

PROJECT = Path(__file__).resolve().parents[1]
RUN = '00000000-0000-4000-8000-9b15371571e9'
IDENTITY = 'f0e02508a21e96002cfcdbfdfa006e6256069e3646776bc3bddedab643cf0fba'
LAB_LEDGER_SHA = '08f700a9f7afdf393c9349373acf2fb88587708f9ec5eb0e24846ac1052dea12'
LAB_JOB = '00000000-0000-4000-8000-45db37dc376a'
CPU_JOB = '00000000-0000-4000-8000-2f522fcf6d72'
CPU_REPORT = 'qa-output/dfine-observability-generation/' + CPU_JOB + '.json'
CPU_REPORT_SHA = '6b104154778985296e25a136e03be98203ba494893d2a2cb7d0745a67753304c'
CPU_RECEIPT_SHA = '606ef5f246767fb85e3378a631ba5c8364d88226f9242b7279fd7b3b80cffee2'
SOURCE_SHA = 'f5ca5b0cc4fd2d4dd94bea8b24ba3ff8039704cedd551c8fd02e7735b06219d9'
SOURCE_BYTES = 751602840
SOURCE_GENERATION = 'checkpoint-u00000450-bf7662ffb8244b5cac01812e0e893eed'
SOURCE_FOLDER = '/tmp/mnc-harness-1015/' + LAB_JOB + '/training'
SOURCE_PATH = SOURCE_FOLDER + '/checkpoints/' + SOURCE_GENERATION + '.pth'
RUNTIME_SHA = '4054c1e7a00ad657b4cad27fb3e4a7afcac9f9e0a383fcedf2272a9ba24f18a2'
A5_SHA = 'a5f6371291b8fd2758e13ffa64b8a3aa06252fc531915bd6c344c5578bf7ba9e'
GEOMETRY_SHA = '410f24573e136361edd9d264e4addbd09df9cd3a4198918f5454d3a15952eef2'
SETTINGS_SHA = '3d3cb8644798ebaa25d3a0905faaa26ca22cefecd6ad03b8b93fe9182d5399dc'
LAB_CONTRACT_SHA = 'db20721ec1b9885a33d307a9abcbf36f686744c55d93d8e073d1250256f03e51'
LAB_HELPER_SHA = '5e32f2b76cd7ce9c4c0107aad94580a53aef93c78b3376ef6e72a50e4375af81'
LAB_PARENT_SHA = '6d71e6efe490c2d82a66cc345c30098fb49819fbcd81da6603b58cb819ef51b0'
LAB_GUARD_SHA = '3aa7ee2b750655e01b2cb3e3dfac9448c0e986d91ec876eddbfebc7cec09c7d0'
REFERENCE_SHA = 'dec057c9613c836c8d5e9c93c944a9324af8f919cf6529b5541079ce2b20c6de'
PROTOCOL = 'immutable_generation_commit_pointer_v1'
PURPOSE = 'lab450_to_windows_owned_checkpoint_binding_migration_v1'
LIMIT = 2 * 1024**3
RATE = 64 * 1024**2
TIMEOUT = 900
PROGRESS = {'cursor': {'epoch': 7, 'index': 144}, 'updates': 450, 'committed_exposures': 7130}
PRECISION = {'precision_policy':'full_fp32_model_loss_backward_v1', 'runtime_precision_override':True,
    'settings_amp_declaration':'fp16', 'settings_amp_controls_runtime':False, 'scaler_enabled':False,
    'autocast_enabled':False, 'tf32_allowed':False, 'effective_grad_scaler_scale':1.0}
FROZEN_SOURCES = {
    'mnc_harness/__init__.py':'77372cdb1edaaf7e62ef46d5878ae7679b3c2362545fb6309cb6abc71c9ce520',
    'mnc_harness/dfine_checkpoint_migration.py': REFERENCE_SHA,
    'mnc_harness/dfine_observability_recovery.py': LAB_CONTRACT_SHA,
    'mnc_harness/lab_owned_worker_reap_guard.py': LAB_GUARD_SHA,
    'mnc_harness/adapters/dfine_worker_v5.py': A5_SHA,
    'mnc_harness/dfine_training.py': GEOMETRY_SHA,
    'mnc_harness/dfine_windows_runtime.py': 'a920207e2aac10daa17906ed7f5761d9e3ba1b34a18be82fe2ea68a39f1a0c2d',
    'mnc_harness/dfine_windows_parent_guard.py':'9490b9cedae37349080fdc0b3ef5bf83398a25479c154e03fd7e19c3e5d8d4b8',
    'mnc_harness/dfine_windows_control_publish.py':'df21c0e424fdbc98373668faab6765b356ba0b99aa93bea530e404b142135aae',
    'mnc_harness/process_runner.py':'320e9d40174fde5062920100ad7a49206dc35ad654323da05d08a379f8d55fe6',
    'mnc_harness/local_gpu_job.py':'7bcd7c991368d0e36b2b7621164f46fe9b9ffafb8c6f13ca9943d28336058fde',
    'mnc_harness/dfine_checkpoint_transfer.py':'ca21ebc229ac56ee15f1b8802f37f650766ff35aeefe8cdabc601eeff02f30b1',
    'mnc_harness/dfine_checkpoint_transfer_v3.py':'7dd6c8281a8b694776f1cfd632d32229eea142032823a23829261bb8128867ad',
    'tools/run-patchcore-local-feature-smoke-v3.py':'1006f8afe78b9c8f6cd25a629572f5933281beac8c2d4feedd4667eebc0d272b'}
REGISTERED_SOURCES = {
    'contract':'mnc_harness/dfine_windows_checkpoint_migration_v5.py',
    'worker':'tools/migrate-dfine-windows-checkpoint-v5.py',
    'parent':'tools/run-dfine-windows-checkpoint-migration-v5.py',
    'fit_contract':'mnc_harness/dfine_windows_fit_contract.py',
    'fit_parent':'tools/run-dfine-local-fit.py',
    'transfer_parent':'tools/run-dfine-checkpoint-transfer-v3.py',
    'transfer_worker':'tools/download-dfine-checkpoint-450-v3.py'}
# A corrected, separately reviewed fit may use a new filename. The exact path
# AND raw SHA are still bound by the owner's immutable registration, never CLI.
# This admits no arbitrary source root, callback, model, command or executable.
VERSIONED_FIT_SOURCES = {
    'fit_contract':r'mnc_harness/dfine_windows_fit_contract(?:_v[1-9][0-9]*)?\.py',
    'fit_parent':r'tools/run-dfine-local-fit(?:-v[1-9][0-9]*)?\.py'}


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=False, allow_nan=False).encode()


def digest(raw): return hashlib.sha256(raw).hexdigest()
def fingerprint(value): return digest(canonical(value))
def sha(value): return type(value) is str and re.fullmatch('[0-9a-f]{64}', value) is not None


def require(value, code):
    if value is not True: raise ValueError('dfine_windows_migration_' + code)


def parse(raw):
    def pairs(items):
        value = {}
        for key, item in items:
            require(key not in value, 'duplicate_json_key'); value[key] = item
        return value
    return json.loads(raw, object_pairs_hook=pairs,
        parse_constant=lambda _: (_ for _ in ()).throw(ValueError('dfine_windows_migration_nonfinite_json')))


def progress(value):
    require(type(value) is dict and all(type(value.get(k)) is type(v) and value[k] == v for k,v in PROGRESS.items())
        and type(value['cursor']) is dict and set(value['cursor']) == {'epoch','index'}
        and all(type(v) is int for v in value['cursor'].values()), 'exact_committed_450_required')
    return deepcopy(PROGRESS)


def precision(value):
    require(type(value) is dict and all(type(value.get(k)) is type(v) and value[k] == v for k,v in PRECISION.items()),
        'fp32_precision_changed')


def bounded_raw(path, expected=None, limit=8*1024**2):
    """No aliases or multi-link metadata; compare common Windows FD/path facts."""
    import os, stat
    path = Path(path).absolute()
    for p in (path, *path.parents):
        s = p.lstat()
        require(not stat.S_ISLNK(s.st_mode) and not getattr(s,'st_file_attributes',0)&0x400, 'path_alias')
    before = path.stat(); key = lambda s: (s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_nlink)
    require(stat.S_ISREG(before.st_mode) and before.st_nlink == 1 and 0 < before.st_size <= limit, 'bounded_file_required')
    with path.open('rb') as stream:
        opened = os.fstat(stream.fileno()); raw = stream.read(limit+1); after = os.fstat(stream.fileno())
    require(all(key(s)==key(before) for s in (opened,after,path.stat())) and len(raw)<=limit
        and opened.st_ctime_ns==after.st_ctime_ns, 'metadata_changed')
    if expected is not None: require(sha(expected) and digest(raw)==expected, 'source_or_raw_pin_changed')
    return raw


def load_verified(path, pin, name):
    raw=bounded_raw(path,pin,512*1024); module=ModuleType(name); module.__file__=str(Path(path).absolute())
    sys.modules[name]=module; exec(compile(raw,str(path),'exec'),module.__dict__); return module


def raw_record(record, *, limit=8*1024**2):
    require(type(record) is dict and set(record)=={'path','sha256','bytes','raw_base64','value'}, 'raw_record_required')
    raw=base64.b64decode(record['raw_base64'],validate=True)
    require(type(record['bytes']) is int and 0<len(raw)<=limit and len(raw)==record['bytes']
        and digest(raw)==record['sha256'] and canonical(parse(raw))==canonical(record['value']), 'raw_record_changed')
    return raw


def record(path, raw):
    return {'path':str(path),'sha256':digest(raw),'bytes':len(raw),'raw_base64':base64.b64encode(raw).decode(),'value':parse(raw)}


def qualified_lab_source(raw, *, contract, guard):
    require(type(raw) is bytes and digest(raw)==CPU_REPORT_SHA, 'actual_lab_cpu_report_required')
    report=parse(raw); plan=report['observability_generation_plan']
    value=contract.validate_cpu_report(report, guard=guard, source_registration=plan['source_registration'],
        expected_helper_sha256=LAB_HELPER_SHA, expected_contract_sha256=LAB_CONTRACT_SHA, expected_parent_sha256=LAB_PARENT_SHA)
    durable=value['durable_checkpoint']; progress(durable); precision(durable)
    require(report['job_id']==CPU_JOB and report['post_exit_audit']['observability_generation_receipt_sha256']==CPU_RECEIPT_SHA
        and value['training_run_id']==RUN and value['original_job_id']==LAB_JOB and durable['path']==SOURCE_PATH
        and durable['sha256']==SOURCE_SHA and type(durable['bytes']) is int and durable['bytes']==SOURCE_BYTES,
        'qualified_lab_450_changed')
    ledger_raw=base64.b64decode(report['training_ledger_before']['raw_base64'],validate=True); ledger=parse(ledger_raw)
    require(ledger['identity_sha256']==IDENTITY and ledger['training_run_id']==RUN and len(ledger['attempts'])==4,
        'original_four_attempts_required')
    return {'durable_checkpoint':deepcopy(durable),'metadata':deepcopy(value['metadata_before']),
        'related_metadata':deepcopy(value['related_metadata_before']),'related_payloads':deepcopy(value['related_payloads_before']),
        'original_ledger':record('retained_lab_ledger',ledger_raw),'cpu_report_sha256':CPU_REPORT_SHA,
        'cpu_receipt_sha256':CPU_RECEIPT_SHA,'lab_tensor_contents_reverified':False}


def windows_binding(old, project):
    require(type(old) is dict and old.get('settings_sha256')==SETTINGS_SHA, 'source_binding_required')
    new=deepcopy(old); root=Path(project).absolute()/'runtime/dfine-windows-assets-v1/code/mnc_harness'
    new['runtime_pins_fingerprint']=fingerprint([
        {'path':str(root/'adapters/dfine_worker.py'),'sha256':A5_SHA}, {'path':str(root/'dfine_training.py'),'sha256':GEOMETRY_SHA}])
    require(new['runtime_pins_fingerprint']!=old.get('runtime_pins_fingerprint'), 'distinct_windows_binding_required')
    return new


def validate_registration(value, *, project=PROJECT):
    expected={'schema_version','purpose','review_ref','runtime_manifest_sha256','sources','fresh_fit_report','transfer_report'}
    require(type(value) is dict and set(value)==expected and type(value.get('schema_version')) is int and value['schema_version']==1
        and value['purpose']=='reviewed_local_windows_checkpoint_migration_sources_v1'
        and type(value.get('review_ref')) is str and value['review_ref'].startswith('repository:')
        and value['runtime_manifest_sha256']==RUNTIME_SHA, 'registration_required')
    require(type(value['sources']) is dict and set(value['sources'])==set(REGISTERED_SOURCES), 'registered_source_closure_required')
    for key, relative in REGISTERED_SOURCES.items():
        pin=value['sources'][key]
        require(type(pin) is dict and set(pin)=={'path','sha256'} and type(pin.get('path')) is str and sha(pin['sha256'])
            and (re.fullmatch(VERSIONED_FIT_SOURCES[key],pin['path']) is not None if key in VERSIONED_FIT_SOURCES else pin['path']==relative),
            'actual_fit_transfer_and_sources_not_registered')
    for key in ('fresh_fit_report','transfer_report'):
        pin=value[key]
        require(type(pin) is dict and set(pin)=={'path','sha256'} and sha(pin['sha256']) and type(pin['path']) is str,
            'actual_fit_transfer_reports_not_registered')
        p=PurePosixPath(pin['path'])
        require(not p.is_absolute() and str(p)==pin['path'] and '..' not in p.parts and '\\' not in pin['path']
            and p.parts[:1]==('qa-output',) and ':' not in pin['path'], 'relative_qa_report_required')
    return value


def validate_history(raw, source):
    require(type(raw) is bytes and 0<len(raw)<=2*1024**2 and digest(raw)==LAB_LEDGER_SHA,
        'same_run_history_and_all_recorded_costs_required')
    value=parse(raw); original=source['original_ledger']['value']
    require(value.get('training_run_id')==RUN and value.get('identity_sha256')==IDENTITY
        and value.get('active_job_id') is None and value.get('active_protected_job_id') is None
        and value.get('attempts')==original['attempts'] and value.get('state')=='blocked', 'same_four_costs_and_quiescence_required')
    for key in ('recoveries','resource_yields','normal_deadline_recoveries'):
        previous=original.get(key)
        if previous is not None:
            current=value.get(key)
            if isinstance(previous,list): require(type(current) is list and current[:len(previous)]==previous,'history_prefix_changed')
            elif isinstance(previous,dict): require(type(current) is dict and all(current.get(k)==v for k,v in previous.items()),'history_prefix_changed')
            else: require(current==previous,'history_prefix_changed')
    return {'sha256':digest(raw),'bytes':len(raw),'training_run_id':RUN,'attempt_count':4,
        'known_original_gpu_seconds':sum(row['elapsed_wall_seconds'] for row in value['attempts']), 'record':record('original_run_ledger',raw)}


def make_plan(source, fit_raw, transfer_raw, registration, *, fit_validator, transfer_validator, project=PROJECT):
    validate_registration(registration,project=project)
    fit_report=parse(fit_raw); transfer_report=parse(transfer_raw)
    require(digest(fit_raw)==registration['fresh_fit_report']['sha256'] and digest(transfer_raw)==registration['transfer_report']['sha256'],
        'actual_registered_report_bytes_required')
    fit=fit_validator(fit_report,expected_parent_sha256=registration['sources']['fit_parent']['sha256'])
    transfer=transfer_validator(transfer_report,expected_parent_sha256=registration['sources']['transfer_parent']['sha256'])
    new=windows_binding(source['durable_checkpoint']['binding'],project)
    require(fit.get('state')=='fresh_coco_fit_and_cleanup_verified' and fit.get('fit_probe_verified') is True
        and fit.get('cleanup_verified') is True and fit.get('gpu_cleanup_verified') is True
        and fit.get('runtime_manifest_sha256')==RUNTIME_SHA and fit.get('binding')==new
        and fit.get('probe_checkpoint_reuse_allowed') is False and fit.get('training_qualified') is False,
        'actual_fresh_windows_fit_required')
    # The pinned transfer V2 parent independently replays frozen ca21's full
    # stream/ownership/remote quiescence/fit/cleanup contract. Its return is the
    # actual published byte pin, not a declaration of migration authority.
    local={k:transfer.get(k) for k in ('path','sha256','bytes')}
    expected=Path(project).absolute()/'runtime/dfine-development/local-windows-source-450-v1/payload/source-checkpoint.pth'
    require(set(transfer)=={'path','sha256','bytes','identity'} and Path(local['path'])==expected
        and local['sha256']==SOURCE_SHA and type(local['bytes']) is int and local['bytes']==SOURCE_BYTES
        and type(transfer.get('identity')) is list and len(transfer['identity'])>=5,
        'exact_owned_transferred_payload_required')
    return {'schema_version':1,'purpose':PURPOSE,'training_run_id':RUN,'training_identity_sha256':IDENTITY,
        'source_checkpoint':deepcopy(source['durable_checkpoint']),'source_metadata':deepcopy(source['metadata']),
        'source_cpu_report_sha256':CPU_REPORT_SHA,'source_cpu_receipt_sha256':CPU_RECEIPT_SHA,'local_checkpoint':deepcopy(local),
        'source_run_ledger_sha256':LAB_LEDGER_SHA,
        'old_binding':deepcopy(source['durable_checkpoint']['binding']),'new_binding':new,'settings_sha256':SETTINGS_SHA,
        **deepcopy(PROGRESS),'precision':dict(PRECISION),'checkpoint_protocol':PROTOCOL,
        'runtime_manifest_sha256':RUNTIME_SHA,'fresh_fit_report_sha256':digest(fit_raw),'transfer_report_sha256':digest(transfer_raw),
        'migration_worker_sha256':registration['sources']['worker']['sha256'],'mathematical_worker_sha256':A5_SHA,
        'source_registration_sha256':fingerprint(registration),'source_backend':'linux_cuda','destination_backend':'windows_cuda',
        'allowed_state_changes':['binding.runtime_pins_fingerprint'],'original_files_modified':False,'run_ledger_modified':False,
        'rng_reset_allowed':False,'training_resume_authorized':False,'backend_training_bitwise_identity_claimed':False}


def validate_plan(plan, *, project=PROJECT):
    fields={'schema_version','purpose','training_run_id','training_identity_sha256','source_checkpoint','source_metadata',
        'source_cpu_report_sha256','source_cpu_receipt_sha256','source_run_ledger_sha256','local_checkpoint','old_binding',
        'new_binding','settings_sha256','cursor','updates','committed_exposures','precision','checkpoint_protocol',
        'runtime_manifest_sha256','fresh_fit_report_sha256','transfer_report_sha256','migration_worker_sha256','mathematical_worker_sha256',
        'source_registration_sha256','source_backend','destination_backend','allowed_state_changes','original_files_modified',
        'run_ledger_modified','rng_reset_allowed','training_resume_authorized','backend_training_bitwise_identity_claimed'}
    require(type(plan) is dict and set(plan)==fields,'exact_plan_fields_required')
    progress(plan); precision(plan.get('precision'))
    require(plan.get('purpose')==PURPOSE and type(plan.get('schema_version')) is int and plan['schema_version']==1
        and plan.get('training_run_id')==RUN and plan.get('training_identity_sha256')==IDENTITY
        and plan.get('source_checkpoint',{}).get('sha256')==SOURCE_SHA and plan['source_checkpoint'].get('bytes')==SOURCE_BYTES
        and plan['source_checkpoint'].get('path')==SOURCE_PATH and plan.get('source_cpu_report_sha256')==CPU_REPORT_SHA
        and plan.get('source_cpu_receipt_sha256')==CPU_RECEIPT_SHA and plan.get('settings_sha256')==SETTINGS_SHA
        and plan.get('source_run_ledger_sha256')==LAB_LEDGER_SHA
        and plan.get('runtime_manifest_sha256')==RUNTIME_SHA and plan.get('checkpoint_protocol')==PROTOCOL
        and plan.get('new_binding')==windows_binding(plan.get('old_binding'),project)
        and plan['source_checkpoint'].get('binding')==plan['old_binding']
        and all(sha(plan.get(k)) for k in ('fresh_fit_report_sha256','transfer_report_sha256','source_registration_sha256','migration_worker_sha256'))
        and plan.get('mathematical_worker_sha256')==A5_SHA
        and plan.get('source_backend')=='linux_cuda' and plan.get('destination_backend')=='windows_cuda'
        and plan.get('allowed_state_changes')==['binding.runtime_pins_fingerprint']
        and all(plan.get(k) is False for k in ('original_files_modified','run_ledger_modified','rng_reset_allowed',
            'training_resume_authorized','backend_training_bitwise_identity_claimed')), 'exact_plan_required')
    local=plan.get('local_checkpoint',{})
    require(local=={'path':str(Path(project).absolute()/'runtime/dfine-development/local-windows-source-450-v1/payload/source-checkpoint.pth'),
        'sha256':SOURCE_SHA,'bytes':SOURCE_BYTES},'transferred_payload_path_changed')
    return plan


def rebind_state(original, plan, torch, monitor, *, reference, project=PROJECT):
    validate_plan(plan,project=project); preserved=reference.preserved_state(original); progress(original); precision(original)
    require(set(original)==reference.PRESERVED_FIELDS|{'binding','checkpoint_protocol'}
        and original['binding']==plan['old_binding'] and original['checkpoint_protocol']==PROTOCOL
        and fingerprint(original['settings'])==SETTINGS_SHA and original['gradients_pending'] is False
        and type(original['model']) is dict and len(original['model'])>0 and type(original['optimizer']) is dict
        and set(original['optimizer'])=={'state','param_groups'} and type(original['python_rng']) is tuple
        and type(original['cuda_rng']) is list and len(original['cuda_rng'])==1,
        'original_training_state_or_rng_invalid')
    python_rng=original['python_rng']
    require(len(python_rng)==3 and type(python_rng[0]) is int and python_rng[0]==3
        and type(python_rng[1]) is tuple and len(python_rng[1])==625
        and all(type(v) is int and 0<=v<2**32 for v in python_rng[1][:-1])
        and type(python_rng[1][-1]) is int and 0<=python_rng[1][-1]<=624
        and (python_rng[2] is None or type(python_rng[2]) is float and math.isfinite(python_rng[2])), 'python_rng_structure_invalid')
    for rng in (original['torch_rng'],*original['cuda_rng']):
        require(isinstance(rng,torch.Tensor) and rng.device.type=='cpu' and str(rng.dtype)=='torch.uint8'
            and len(rng.shape)==1 and type(rng.shape[0]) is int and rng.shape[0]>0,'saved_rng_bytes_invalid')
    before=reference.fingerprint_state(preserved,torch,monitor)
    migrated=dict(original); migrated['binding']=deepcopy(plan['new_binding'])
    require(reference.fingerprint_state(reference.preserved_state(migrated),torch,monitor)==before,'state_changed_during_rebind')
    return migrated,before


def verify_reload(original, migrated, reloaded, plan, torch, monitor, *, reference, project=PROJECT):
    validate_plan(plan,project=project)
    require(type(reloaded) is dict and set(reloaded)==set(original) and reloaded.get('binding')==plan['new_binding']
        and reloaded.get('checkpoint_protocol')==PROTOCOL, 'reload_binding_or_protocol_changed')
    rows=[reference.fingerprint_state(reference.preserved_state(v),torch,monitor) for v in (original,migrated,reloaded)]
    require(rows[0]==rows[1]==rows[2], 'model_optimizer_rng_cursor_not_byte_equal')
    return {'source':rows[0],'before_serialization':rows[1],'after_cpu_reload':rows[2],
        'all_preserved_fields_equal':True,'allowed_changes':['binding.runtime_pins_fingerprint'],
        'rng_restored':False,'backend_training_bitwise_identity_claimed':False}


def validate_destination(value, plan):
    """Recompute A5's new generation closure; no incomplete/orphan promotion."""
    cp=value.get('durable_checkpoint') or {}; rows={k:value.get(k) for k in ('checkpoint_pointer','checkpoint_commit','checkpoint_receipt')}
    for row in rows.values():raw_record(row,limit=16384)
    pointer=rows['checkpoint_pointer']['value'];commit=rows['checkpoint_commit']['value'];side=rows['checkpoint_receipt']['value']
    folder=Path(rows['checkpoint_pointer']['path']).parent;generation=pointer.get('generation_id')
    require(type(generation) is str and re.fullmatch('checkpoint-u00000450-[0-9a-f]{32}',generation) is not None,'generation_required')
    require(folder.name=='training' and str(UUID(folder.parent.name))==folder.parent.name
        and folder.parent.parent==PROJECT/'runtime/dfine-windows-checkpoint-migration-v5','owned_generation_path_required')
    paths={'checkpoint_pointer':folder/'latest.checkpoint.json','checkpoint_commit':folder/'checkpoints'/(generation+'.commit.json'),
        'checkpoint_receipt':folder/'checkpoints'/(generation+'.receipt.json')}
    for k,p in paths.items():require(rows[k]['path']==str(p),'generation_metadata_path_changed')
    require(pointer=={'schema_version':1,'purpose':'dfine_training_checkpoint_pointer_v1','checkpoint_protocol':PROTOCOL,
        'selection':'latest','generation_id':generation,'commit':{'path':'checkpoints/'+generation+'.commit.json',
            'sha256':rows['checkpoint_commit']['sha256'],'bytes':rows['checkpoint_commit']['bytes']}},'pointer_commit_changed')
    for row in (commit,side):
        progress(row);precision(row)
        require(row.get('checkpoint_protocol')==PROTOCOL and row.get('generation_id')==generation
            and row.get('settings_sha256')==SETTINGS_SHA and row.get('gradients_pending') is False
            and row.get('publication_source_sha256')==plan['migration_worker_sha256']
            and sha(row.get('migration_attestation_sha256')),'generation_binding_changed')
    require(commit.get('purpose')=='dfine_training_checkpoint_commit_v1' and commit.get('previous_commit') is None
        and commit.get('binding_sha256')==fingerprint(plan['new_binding']) and side.get('purpose')=='training'
        and side.get('binding')==plan['new_binding'] and side.get('path')==generation+'.pth'
        and side.get('migration_attestation_sha256')==commit.get('migration_attestation_sha256')
        and Path(cp.get('path',''))==folder/'checkpoints'/(generation+'.pth') and sha(cp.get('sha256'))
        and type(cp.get('bytes')) is int and 0<cp['bytes']<=LIMIT and side.get('sha256')==cp['sha256'] and side.get('bytes')==cp['bytes']
        and commit.get('payload')=={'path':'checkpoints/'+generation+'.pth','sha256':cp['sha256'],'bytes':cp['bytes']}
        and commit.get('receipt')=={'path':'checkpoints/'+generation+'.receipt.json','sha256':rows['checkpoint_receipt']['sha256'],
            'bytes':rows['checkpoint_receipt']['bytes']},'published_generation_changed')
    for key in ('receipt','commit','pointer'):
        require(cp.get(key)=={k:rows['checkpoint_'+key][k] for k in ('path','sha256')},'durable_metadata_pin_changed')
    progress(cp);precision(cp);require(cp.get('binding')==plan['new_binding'] and cp.get('checkpoint_protocol')==PROTOCOL,'durable_binding_changed')
    return cp


def validate_result(value, plan):
    validate_plan(plan); progress(value); precision(value);validate_destination(value,plan)
    equality=value.get('state_equality',{}); runtime=value.get('runtime_prepost',{})
    require(value.get('state')=='windows_checkpoint_migrated_and_cpu_reloaded' and value.get('purpose')==PURPOSE
        and value.get('plan_sha256')==fingerprint(plan) and value.get('training_run_id')==RUN
        and value.get('old_binding')==plan['old_binding'] and value.get('new_binding')==plan['new_binding']
        and equality.get('source')==equality.get('before_serialization')==equality.get('after_cpu_reload')
        and sha((equality.get('source') or {}).get('sha256')) and equality.get('all_preserved_fields_equal') is True
        and value.get('source_sha256_before')==SOURCE_SHA==value.get('source_sha256_after')
        and value.get('source_run_ledger_sha256_before')==LAB_LEDGER_SHA==value.get('source_run_ledger_sha256_after')
        and runtime.get('before')==runtime.get('after') and runtime.get('before',{}).get('manifest_sha256')==RUNTIME_SHA
        and runtime['before'].get('actual_all_file_sha256_verified') is True
        and value.get('native_controls_before')==value.get('native_controls_after')
        and value.get('native_controls_before',{}).get('gpu_uuid','missing') is None
        and value.get('checkpoint_protocol')==PROTOCOL and value.get('torch_cpu_imported') is True
        and all(value.get(k) is False for k in ('gpu_used','gpu_queried','model_constructed','optimizer_constructed','rng_restored',
            'training_started','original_files_modified','run_ledger_modified','training_resume_authorized',
            'backend_training_bitwise_identity_claimed','power_loss_directory_durability_claimed')),
        'completed_cpu_equality_proof_required')
    return value
