"""Real pinned CPU validator to TRAIN admission; telemetry is an inert fixture."""
import base64
from copy import deepcopy
import hashlib
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from mnc_harness import dfine_generation_recovery as contract
from mnc_harness import lab_training_guard_v5 as guard
from test_dfine_generation_recovery import cpu_report, generation, registration
from test_dfine_checkpoint_transaction import store


@pytest.mark.parametrize('mutation',[None,'origin','policy','runtime_after','metadata'])
def test_resource_predecessor_consumes_actual_pinned_cpu_validator_and_publication_closure(cpu_report,monkeypatch,mutation):
    t=cpu_report
    replacements={'6'*64:guard.GENERATION_YIELD_HELPER_SHA256,
        '7'*64:guard.GENERATION_YIELD_CONTRACT_SHA256,'8'*64:guard.GENERATION_YIELD_PARENT_SHA256}
    def rep(value):
        if type(value) is str:return replacements.get(value,value)
        if type(value) in (list,tuple):return type(value)(rep(x) for x in value)
        if type(value) is dict:return {rep(k):rep(v) for k,v in value.items()}
        return value
    report=rep(t.report);audit=report['post_exit_audit'];value=audit['generation_recovery_result']
    phase=audit['generation_helper_phase'];phase['sha256']=contract.fingerprint(phase['value'])
    phase['bytes']=len(contract.canonical(phase['value']))
    original=json.loads(base64.b64decode(report['original_training_report_raw_base64']))
    durable=value['durable_checkpoint'];binding=durable['binding'];cwd=contract.ROOT+'/00000000-0000-4000-8000-bd7662a5eeb4'
    documents={}
    def doc(name,body):
        path=cwd+'/'+name;documents[path]=deepcopy(body)
        return {'path':path,'sha256':contract.fingerprint(body)}
    origin=doc('resource-yield-original-report.json',original)
    wrapper={'purpose':'verified_resource_yield_generation_predecessor_v1','training_run_id':original['training_run_id'],
        'chunk_index':1,'original_job_id':original['job_id'],'expected_binding':binding,
        'runtime_registration':original['spec']['command']['runtime_registration'],'original_report':origin,
        'source_registration':doc('yield-source-registration.json',t.kwargs['source_registration']),
        'durable_checkpoint':durable}
    approval={'prior_chunk_report':None,'resource_yield_origin_job_id':original['job_id'],
        'training_run_id':original['training_run_id'],'chunk_index':2,'binding':binding,
        'runtime_registration':wrapper['runtime_registration'],
        'resume_checkpoint':{k:durable[k] for k in ('path','sha256','receipt','pointer','commit')}}
    if mutation=='origin':approval['resource_yield_origin_job_id']='00000000-0000-4000-8000-b454f82c5857'
    if mutation=='runtime_after':value['runtime_after']['state']='metadata_only'
    if mutation=='metadata':value['related_metadata_before']=[]
    audit['generation_recovery_receipt']=deepcopy(value);raw=contract.canonical(value)
    audit['generation_recovery_receipt_sha256']=contract.digest(raw)
    audit['generation_recovery_receipt_raw_base64']=base64.b64encode(raw).decode()
    wrapper['cpu_parent_report']=doc('resource-yield-cpu-report.json',report)
    approval['prior_chunk_report']=doc('predecessor.json',wrapper)
    for record in [*value['metadata_before'].values(),*value['related_metadata_before']]:
        documents[record['path']]=record['value']
    project=Path(__file__).parents[1]
    sources={cwd+'/yield-generation-contract.py':project/'mnc_harness/dfine_generation_recovery.py',
        cwd+'/yield-cpu-guard.py':project/'mnc_harness/lab_owned_worker_reap_guard.py'}
    pins={path:contract.fingerprint(body) for path,body in documents.items()}
    pins.update({path:hashlib.sha256(local.read_bytes()).hexdigest() for path,local in sources.items()})
    pins[durable['path']]=durable['sha256']
    policy=deepcopy(original['spec']['policy'])
    if mutation=='policy':policy['gpu_budget_mib']-=1
    spec=SimpleNamespace(cwd=cwd,approved_root=contract.ROOT,own_uid=1015,
        guardian_sha256=t.kwargs['source_registration']['training_guard_sha256'],
        policy=guard.GuardPolicy(**policy),command=SimpleNamespace(readonly_file_pins=tuple(pins.items())))
    reads=[]
    def raw_source(path,uid,*,limit,expected_sha256):
        name=str(path).replace('\\','/');name=name[name.index(contract.ROOT):]
        data=sources[name].read_bytes();assert uid==1015 and len(data)<=limit
        assert hashlib.sha256(data).hexdigest()==expected_sha256;reads.append(name);return data
    monkeypatch.setattr(guard,'_runtime_bytes',raw_source)
    def read_json(spec,pin):
        guard._training_pin(spec,pin);body=documents[pin['path']]
        assert contract.fingerprint(body)==pin['sha256'];return deepcopy(body)
    if mutation:
        with pytest.raises((ValueError,KeyError)):guard.validate_resource_yield_predecessor(spec,approval,read_json=read_json)
    else:
        assert guard.validate_resource_yield_predecessor(spec,approval,read_json=read_json)==approval['resume_checkpoint']
        assert len(reads)==2
