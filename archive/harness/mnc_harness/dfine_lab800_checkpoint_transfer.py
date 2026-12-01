"""Exact qualified LAB800 byte transfer; no model or binding migration authority.

Reuses the frozen450 transport/native/publication primitives. The new remote
CPU worker adds one retained source FD and full before/after hashes, without
repeating environment, training-input or generation discovery audits.
"""
from __future__ import annotations
from copy import deepcopy
import hashlib,json,math
from pathlib import Path
import sys
from types import ModuleType

PROJECT=Path(__file__).resolve().parents[1]
TRANSPORT=('mnc_harness/dfine_checkpoint_transfer_v3.py','7dd6c8281a8b694776f1cfd632d32229eea142032823a23829261bb8128867ad')
PREVIOUS_PARENT=('tools/run-dfine-checkpoint-transfer-v3.py','9a662e30f06c246fa6acde363026a42adfbe0d4b479a4c5dde3515b9d47e9173')
TRAIN_PARENT=('tools/run-lab-dfine-train-return-pressure-v2.py','5fb5f66dadda18886d0f856b6e99579971303b160bf1eff2df3647781fa1406e')
SOURCE=('qa-output/dfine-lab-return-training-v1/00000000-0000-4000-8000-a56b2331b467.json','0d0b300d06e32a7cb3aa419b3e4027744016550bdb4f792531dd4fd8c0bdd71c')
STOP=('qa-output/dfine-lab-return-training-v1/00000000-0000-4000-8000-0c49907d730e.json','6c04b121c8422648068739a970ffdeaa284effcaaf6ef283ca7445a318dfce3d')
HISTORY=('qa-output/dfine-lab-return-training-v1/00000000-0000-4000-8000-0c49907d730e-closed-three-row-ledger.json','ffa3c757fc7aed8e3e747a8a27a899d297d8bcffb59c8826d5c7873ed25a6447')
PREFIX=('qa-output/dfine-lab-return-pressure-continuation-v1/36927-closed-two-row-ledger-with-CPU-link.json','26f09bd55d29cc3a7c7891b978f65552768ce8ecf044e8c919275a305934dc7c')
CPU_GUARD=('mnc_harness/lab_owned_worker_reap_guard.py','3aa7ee2b750655e01b2cb3e3dfac9448c0e986d91ec876eddbfebc7cec09c7d0')
UTILITY=('tools/run-lab-runtime-metadata-probe-v2.py','37db3af7a04e3a8b3692df0e6a0106422731109c9de9371968c9d5a4840f8d3f')
DONOR_PROOF=('qa-output/dfine-lab-return-training-v1/b62cc615-independent-donor800-qualification.json','0e551a1412d7556f907626d5f7bd0b870e09906e7c19d8c421bd0088a249e3df')
PAYLOAD_SHA='0f0316de9525b942b09e92d5d62e78a7b0428d075e6e7c3442a6e832573740c2'
PAYLOAD_BYTES=751602840
PURPOSE='qualified_LAB800_owned_FD_CPU_protected_readonly_transfer_v1'
DESTINATION='runtime/dfine-development/local-windows-source-800-v1/payload/source-checkpoint.pth'
REMOTE_SECONDS=540
PARENT_SECONDS=600

def require(ok,code):
    if ok is not True:raise ValueError('lab800_transfer_'+code)

def load(pair,name):
    path=PROJECT/pair[0];raw=path.read_bytes();require(hashlib.sha256(raw).hexdigest()==pair[1],'fixed_source_changed')
    m=ModuleType(name);m.__file__=str(path);sys.modules[name]=m;exec(compile(raw,str(path),'exec'),m.__dict__);return m

t=load(TRANSPORT,'_lab800_fixed_transfer_primitives')
canonical=t.canonical;digest=t.digest;read=t.read;plain=t.plain;key=t.key;write_new=t.write_new;parse=t.parse
transfer=t.transfer;publish=t.publish;host_resources=t.host_resources;check_host=t.check_host;native_owner=t.native_owner
JOB_MEMORY=t.JOB_MEMORY;RATE=t.RATE;TIMEOUT=t.TIMEOUT

def pin(pair):return {'path':pair[0],'sha256':pair[1]}
def raw(pair):return t.read(PROJECT/pair[0],16*1024**2,pair[1])

def prepare():
    parent=load(TRAIN_PARENT,'_lab800_qualified_source_parent');p=parent.prepare();b=p['base_context'];core=b['core'];g=b['guard']
    source=json.loads(raw(SOURCE));stopped=json.loads(raw(STOP));prefix=json.loads(raw(PREFIX));history=json.loads(raw(HISTORY))
    parent.history(p,prefix)  # Actual retained prefix, never a fabricated live ledger.
    require(history['attempts'][:2]==prefix['attempts'] and len(history['attempts'])==3
        and all(history.get(k)==v for k,v in prefix.items() if k not in ('attempts','state','reserved_chunk_index'))
        and history['state']=='blocked' and history.get('active_job_id') is None,'closed_three_row_history_changed')
    for report,row in ((source,history['attempts'][0]),(stopped,history['attempts'][2])):
        require(row['job_id']==report['job_id'] and row['report_sha256']==(SOURCE[1] if report is source else STOP[1])
            and row['elapsed_wall_seconds']==report['elapsed_wall_seconds'] and type(row['elapsed_wall_seconds']) in (int,float)
            and math.isfinite(row['elapsed_wall_seconds']) and row['elapsed_wall_seconds']>0
            and report.get('ssh_connection_closed') is True and report.get('cleanup_verified') is True,'original_cost_and_cleanup_required')
        spec=core.reconstruct_spec(report['spec'],g)
        require(core.cuda.evaluate_cleanup(report['post_exit_audit'],spec).get('cleanup_verified') is True,'typed_cleanup_required')
        state,cp,reason=core.classify_chunk(report,spec,b['context']['fit_evidence'])
        require(cp==report['durable_checkpoint'] and cp['updates']==800 and cp['committed_exposures']==12680
            and cp['cursor']=={'epoch':12,'index':704} and cp['sha256']==PAYLOAD_SHA and cp['bytes']==PAYLOAD_BYTES,'full_checkpoint800_required')
        require(report.get('lab_return_source_profile')==p['base'].source_profile(b),'original_profile_required')
        if report is source:require(state==report['state']=='training_chunk_paused_and_cleanup_verified'
            and report['initial_resume']==b['return_proof']['durable_checkpoint'],'actual_qualified_source800_required')
        else:
            require(state==report['state']=='training_chunk_stopped_and_cleanup_verified' and reason=='no_new_durable_optimizer_update'
                and report.get('lab_return_pressure_profile')==parent.profile(p)
                and report['post_exit_audit']['receipt']['state']=='cooperative_quiescence_yield_ours_first'
                and report.get('expanded_post_exit_audit_verified') is True,'stopped_source_not_promoted')
            require(all(report['source_pins'].get(path)==sha for path,sha in b['source_pins'].items()),'actual_stop_source_closure_changed')
    cp=source['durable_checkpoint'];audit=source['post_exit_audit'];facts={v['path']:v for v in audit['checkpoint_related_metadata']}
    metadata=[{k:row[k] for k in ('path','sha256','bytes','identity')} for row in facts.values()]
    payload=next(v for v in audit['checkpoint_related_payloads'] if v['path']==cp['path'])
    require(payload['bytes']==PAYLOAD_BYTES and len(metadata)>=3,'source_inventory_changed')
    # Same original path, not b62's byte-identical copied generation.
    require(cp['path']=='/tmp/mnc-harness-1015/00000000-0000-4000-8000-a56b2331b467/training/checkpoints/checkpoint-u00000800-af5c51a571784fa8adaaaeceabab254a.pth','exact_donor_path_required')
    def unit(report):
        guard=report['post_exit_audit']['receipt'];return {'source_unit':'mnc-harness-'+report['job_id']+'.service',
            'source_cgroup':guard['guardian']['cgroup'],'cwd':report['spec']['cwd'],'owned_identity_keys':guard['owned_identity_keys']}
    origin=unit(source);terminal=unit(stopped)
    context={'plan':{'payload':{'remote_path':cp['path'],'sha256':PAYLOAD_SHA,'bytes':PAYLOAD_BYTES,
            'local_destination':str(PROJECT/DESTINATION)}},'metadata':metadata,'payload_identity':payload['identity'],
        'source_unit':origin['source_unit'],'source_cgroup':origin['source_cgroup'],'source_cwd':origin['cwd'],
        'owned_identity_keys':sorted({tuple(v) for v in [*origin['owned_identity_keys'],*terminal['owned_identity_keys']]}),
        'additional_quiescent_unit':terminal,'audit_guard_path':source['spec']['guardian_path'],
        'audit_guard_sha256':source['spec']['guardian_sha256']}
    context=json.loads(canonical(context))
    retained=parse(raw(DONOR_PROOF));loss=retained['additional_late_journal_retention']
    require(retained['donor']['original_qualified_report']==pin(SOURCE)
        and retained['donor']['original_qualified_checkpoint']==cp
        and retained['history']['LAB_closed_three_row_ledger']['sha256']==HISTORY[1]
        and retained['history']['Windows_closed_seven_rows_independently_pinchecked'] is True
        and loss['exact_all_physical_forwards_claimed'] is False,'retained_loss_and_Windows_history_required')
    windows=retained['history']['Windows_closed_seven_row_ledger'];t.read(PROJECT/windows['path'],16*1024**2,windows['sha256'])
    retention=loss['receipt'];t.read(PROJECT/retention['path'],1024**2,retention['sha256'])
    pins={str(PROJECT/pair[0]):pair[1] for pair in (TRANSPORT,PREVIOUS_PARENT,TRAIN_PARENT,SOURCE,STOP,HISTORY,PREFIX,CPU_GUARD,UTILITY,DONOR_PROOF)}
    pins[str(PROJECT/windows['path'])]=windows['sha256']
    pins[str(PROJECT/retention['path'])]=retention['sha256']
    pins.update(b['source_pins'])
    return {'parent':parent,'pressure_context':p,'base_context':b,'transfer_context':context,'source_checkpoint':cp,
        'source_report':pin(SOURCE),'b62_terminal_report':pin(STOP),'closed_three_row_history':pin(HISTORY),
        'history':history,'source_pins':pins,'source_registration':{'purpose':PURPOSE,'source_report':pin(SOURCE),
            'terminal_report':pin(STOP),'closed_history':pin(HISTORY),'training_parent':pin(TRAIN_PARENT),
            'CPU_guard':pin(CPU_GUARD),'transport':pin(TRANSPORT),'donor_and_loss_retention':pin(DONOR_PROOF),
            'Windows_seven_row_history':windows,'late_journal_retention_receipt':retention,'late_journal_loss_record_sha256':digest(canonical(loss)),
            'new_CPU_or_generation_qualification_claimed':False}}

def unchanged(c):
    for path,sha in c['source_pins'].items():require(digest(t.read(path,16*1024**2))==sha,'source_changed')

def remote_observation_source():
    text=t.REMOTE_OBSERVATION
    old="cwd=root/'00000000-0000-4000-8000-45db37dc376a'";require(text.count(old)==1,'fixed_transport_shape_changed')
    text=text.replace(old,"cwd=pathlib.Path(c['source_cwd'])",1)
    old='keys={tuple(v) for v in c[\'owned_identity_keys\']}';require(text.count(old)==1,'fixed_transport_shape_changed')
    extra="""extra=c['additional_quiescent_unit']
shown_extra=subprocess.run(['/usr/bin/systemctl','--user','show',extra['source_unit'],'--property=ActiveState,LoadState,ControlGroup'],env=env,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,text=True,timeout=1)
extra_fields=dict(v.split('=',1) for v in shown_extra.stdout.splitlines() if '=' in v)
if shown_extra.returncode not in (0,1) or extra_fields.get('ActiveState') not in ('inactive','failed') or extra_fields.get('LoadState') not in ('loaded','not-found','masked') or extra_fields.get('ControlGroup','') not in ('',extra['source_cgroup']):raise ValueError('owned_transfer_terminal_unit_not_quiescent')
extra_group=pathlib.Path('/sys/fs/cgroup')/extra['source_cgroup'].lstrip('/')
if not extra['source_cgroup'].endswith('/'+extra['source_unit']) or '/user-1015.slice/' not in extra['source_cgroup']:raise ValueError('owned_transfer_terminal_cgroup_changed')
if extra_group.exists() and (extra_group/'cgroup.procs').read_text().split():raise ValueError('owned_transfer_terminal_cgroup_not_empty')
"""
    text=text.replace(old,extra+old,1)
    text=text.replace("where==str(cwd) or where is not None and where.startswith(str(cwd)+'/')",
        "where in (str(cwd),extra['cwd']) or where is not None and any(where.startswith(v+'/') for v in (str(cwd),extra['cwd']))",1)
    return text

def validate_FD_proof(value,c,*,job):
    x=c['transfer_context'];require(type(value) is dict and value.get('state')=='owned_FD_fullhash_before_and_after_verified'
        and value.get('job_id')==job and value.get('source_registration_sha256')==digest(canonical(c['source_registration']))
        and value.get('path')==x['plan']['payload']['remote_path'] and value.get('bytes')==PAYLOAD_BYTES
        and value.get('sha256_before')==value.get('sha256_after')==PAYLOAD_SHA
        and value.get('payload_identity')==x['payload_identity'] and value.get('same_open_FD_retained') is True
        and value.get('before_stat_key')==value.get('after_stat_key') and type(value.get('before_stat_key')) is list
        and len(value['before_stat_key'])==8 and value.get('rate_limit_bytes_per_second')==RATE
        and all(value.get(k) is False for k in ('checkpoint_deserialized','GPU_used','source_modified')),'remote_FD_hash_proof_required')
    return value

def validate_leaf(leaf,c):
    require(leaf.get('state')=='readonly_LAB800_checkpoint_bytes_verified' and leaf.get('ssh_connection_closed') is True
        and leaf.get('remote_cleanup_verified') is True
        and leaf.get('source_registration')==c['source_registration']
        and all(leaf.get(k) is False for k in ('checkpoint_deserialized','model_imported','gpu_used','remote_source_files_modified','training_ledger_modified','binding_migrated')),'readonly_leaf_required')
    proof=leaf['stream'];x=c['transfer_context'];t.validate_observation(proof['before'],x);t.validate_observation(proof['after'],x)
    require(proof['bytes']==PAYLOAD_BYTES and proof['sha256']==PAYLOAD_SHA and proof['sftp_single_stream'] is True
        and proof['before']['payload_stat_key']==proof['after']['payload_stat_key']
        and proof['before']['python_stat_key']==proof['after']['python_stat_key']
        and proof['before']['python_byte_sha_verified'] is proof['after']['python_byte_sha_verified'] is True
        and proof['rate_limit_bytes_per_second']==RATE and type(proof['host_pressure_checks']) is int and proof['host_pressure_checks']>=2
        and type(proof['observed_max_source_check_gap_seconds']) in (int,float) and math.isfinite(proof['observed_max_source_check_gap_seconds'])
        and 0<=proof['observed_max_source_check_gap_seconds']<=t.MAX_OBSERVATION_GAP
        and type(proof['elapsed_seconds']) in (int,float) and math.isfinite(proof['elapsed_seconds'])
        and PAYLOAD_BYTES/RATE<=proof['elapsed_seconds']<=TIMEOUT,'full_stream_proof_required')
    validate_FD_proof(leaf['remote_FD_proof'],c,job=leaf['remote_guard_job_id'])
    require(leaf['remote_FD_proof']['before_stat_key']==proof['before']['payload_stat_key']
        and leaf['remote_FD_proof']['after_stat_key']==proof['after']['payload_stat_key'],'same_open_source_during_download_required')
    published=leaf['published'];require(published['path']==x['plan']['payload']['local_destination']
        and published['sha256']==PAYLOAD_SHA and published['bytes']==PAYLOAD_BYTES,'exact_publication_required')
    return published
