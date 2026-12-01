"""Parent-validated LAB800 metadata handoff for the direct-base owned CPU child.

Full historical qualification remains in the unchanged frozen .venv parent.
The child verifies the immutable request and every retained source/raw pin;
it does not rerun a metadata assembler that requires the parent environment.
"""
from pathlib import Path
from types import ModuleType
import hashlib,json,sys

PROJECT=Path(__file__).resolve().parents[1]
BASE=('mnc_harness/dfine_lab800_checkpoint_transfer.py','ed72c76d51029caa9332a758b2a50072863e07fc1e9ccf0567b1106bcb936f2f')
_path=PROJECT/BASE[0];_raw=_path.read_bytes()
if hashlib.sha256(_raw).hexdigest()!=BASE[1]:raise ValueError('lab800_transfer_original_contract_changed')
base=ModuleType('_LAB800_v2_fixed_original_contract');base.__file__=str(_path);sys.modules[base.__name__]=base
exec(compile(_raw,str(_path),'exec'),base.__dict__)
for _name,_value in vars(base).items():
    if not _name.startswith('_'):globals()[_name]=_value

FAILED=('qa-output/dfine-lab800-checkpoint-transfer-v1/00000000-0000-4000-8000-982dc9483940.json','d63745f0fc69a6a76185028688121ae22b0c151e4b77802dc0094f21431881ef')
RECOVERY=('qa-output/dfine-lab800-checkpoint-transfer-v1/eeec-root-owner-recovery.json','472ad5a8d1fc0a0b32de7c498c2f6f7f40e1abc304ffb621ad00450dfb17ed6b')
DIAGNOSTIC=('qa-output/dfine-lab800-bootstrap-diagnostic-v1/00000000-0000-4000-8000-8c5991429d02.json','222a8e97a7d20ed4cf3250a239b9e5346fdc72cf4e5bd35d497b16773a3f2c97')
METADATA_ROUTE='fixed_venv_parent_qualification_then_owned_child_raw_pin_reverification_v2'


def prepare():
    context=base.prepare()
    for pair in (BASE,FAILED,RECOVERY,DIAGNOSTIC):
        raw(pair);context['source_pins'][str(PROJECT/pair[0])]=pair[1]
    context['bootstrap_repair']={'original_failed_attempt':pin(FAILED),'separate_owner_cleanup':pin(RECOVERY),
        'actual_bootstrap_diagnostic':pin(DIAGNOSTIC),'metadata_route':METADATA_ROUTE,
        'original_parent_environment_gate_unchanged':True}
    return context


def metadata_document(context):
    return {key:context[key] for key in ('source_registration','transfer_context','source_pins','bootstrap_repair')}


def verify_prepared_metadata(document):
    """No ancestor preparation, native query, payload read or authority promotion."""
    require(type(document) is dict and set(document)=={'source_registration','transfer_context','source_pins','bootstrap_repair'},'prepared_metadata_shape_required')
    repair={'original_failed_attempt':pin(FAILED),'separate_owner_cleanup':pin(RECOVERY),
        'actual_bootstrap_diagnostic':pin(DIAGNOSTIC),'metadata_route':METADATA_ROUTE,
        'original_parent_environment_gate_unchanged':True}
    require(document['bootstrap_repair']==repair,'actual_bootstrap_repair_required')
    pins=document['source_pins'];require(type(pins) is dict and 1<=len(pins)<=128,'source_manifest_required')
    required=(BASE,TRANSPORT,PREVIOUS_PARENT,TRAIN_PARENT,SOURCE,STOP,HISTORY,PREFIX,CPU_GUARD,UTILITY,DONOR_PROOF,FAILED,RECOVERY,DIAGNOSTIC)
    require(all(pins.get(str(PROJECT/path))==sha for path,sha in required),'retained_source_manifest_required')
    require(all(Path(path).is_absolute() and type(sha) is str and len(sha)==64 for path,sha in pins.items()),'source_manifest_pin_required')
    unchanged(document)
    source=parse(raw(SOURCE));terminal=parse(raw(STOP));history=parse(raw(HISTORY));retained=parse(raw(DONOR_PROOF))
    cp=source['durable_checkpoint'];transfer=document['transfer_context'];registration=document['source_registration']
    require(cp['sha256']==PAYLOAD_SHA and cp['bytes']==PAYLOAD_BYTES and cp['updates']==800
        and cp['committed_exposures']==12680 and cp['cursor']=={'epoch':12,'index':704},'qualified800_metadata_required')
    require(registration=={'purpose':PURPOSE,'source_report':pin(SOURCE),'terminal_report':pin(STOP),'closed_history':pin(HISTORY),
        'training_parent':pin(TRAIN_PARENT),'CPU_guard':pin(CPU_GUARD),'transport':pin(TRANSPORT),'donor_and_loss_retention':pin(DONOR_PROOF),
        'Windows_seven_row_history':retained['history']['Windows_closed_seven_row_ledger'],
        'late_journal_retention_receipt':retained['additional_late_journal_retention']['receipt'],
        'late_journal_loss_record_sha256':digest(canonical(retained['additional_late_journal_retention'])),
        'new_CPU_or_generation_qualification_claimed':False},'prepared_source_registration_changed')
    facts=source['post_exit_audit'];payload=next(v for v in facts['checkpoint_related_payloads'] if v['path']==cp['path'])
    def unit(report):
        receipt=report['post_exit_audit']['receipt']
        return {'source_unit':'mnc-harness-'+report['job_id']+'.service','source_cgroup':receipt['guardian']['cgroup'],
            'cwd':report['spec']['cwd'],'owned_identity_keys':receipt['owned_identity_keys']}
    origin=unit(source);end=unit(terminal)
    expected={'plan':{'payload':{'remote_path':cp['path'],'sha256':PAYLOAD_SHA,'bytes':PAYLOAD_BYTES,
        'local_destination':str(PROJECT/DESTINATION)}},
        'metadata':[{k:v[k] for k in ('path','sha256','bytes','identity')} for v in facts['checkpoint_related_metadata']],
        'payload_identity':payload['identity'],'source_unit':origin['source_unit'],'source_cgroup':origin['source_cgroup'],
        'source_cwd':origin['cwd'],'owned_identity_keys':sorted({tuple(v) for v in [*origin['owned_identity_keys'],*end['owned_identity_keys']]}),
        'additional_quiescent_unit':end,'audit_guard_path':source['spec']['guardian_path'],'audit_guard_sha256':source['spec']['guardian_sha256']}
    require(transfer==parse(canonical(expected)),'prepared_transfer_context_changed')
    require(history.get('active_job_id') is None and len(history['attempts'])==3 and history['state']=='blocked','closed_history_required')
    return document
