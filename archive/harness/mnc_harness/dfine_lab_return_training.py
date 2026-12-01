"""One fixed return-to-LAB TRAIN adapter. No execution/registration authority by import."""
from copy import deepcopy
from dataclasses import asdict
import ast,hashlib,json,math,sys
from pathlib import Path
from types import ModuleType

PROJECT=Path(__file__).resolve().parents[1]
CORE=('tools/run-lab-dfine-train-v5.py','1462272b3f213ef49d8da08b855b55b7f66cdc05d66167c274e95395a99f75c5')
SHARED=('mnc_harness/dfine_shared_quiescent_continuation.py','00f8243a8b5889914c216d22be8f6b9fb392ab5c9fcc96d07a660e0bb2dd5600')
OWNER=('mnc_harness/dfine_backend_owner.py','8130fbd879eacc00d6491986e02c03b4dfd600ce20b350f40c6daf5e0db012a1')
ORIGINAL=('qa-output/dfine-lab-training-v3/00000000-0000-4000-8000-45db37dc376a.json','99ff0db69c61c0c59c5e00cf88fe346eafa762972a8f24b450fa3a2dd8753bd9')
WARMUP=('tools/run-lab-quiescent-cuda-smoke-v4.py','dec2771d90208af734a41a11243cb62fc93b07c020ba3494838f998fdce82ae8')
WARMUP_REPORT=('qa-output/lab-quiescent-cuda-smoke-v4/00000000-0000-4000-8000-c8a66970dcc5.json','63f0dfa0eccd9d7568784c47610e2ef59b980f3cd51cbda2c0ef07a454ff5791')
WARMUP_GUARD=('profiles/dfine-shared-quiescent-v4/mnc_harness/lab_training_guard_v5.py','f493ab1f2921a9b7940ac2f66ecf7bf063eb1c3a2d081bee1030749d8856240f')
PROTOCOL=('mnc_harness/lab_gpu_quiescence_v2.py','fffb37fcb4cd3f8ea29104ee9494b5beac9dc16853e5272d83c840b3e1b5995b')
FRONTEND='mnc_harness/adapters/dfine_lab_quiescent_worker_v3.py'
GUARD='profiles/dfine-shared-return-v1/mnc_harness/lab_training_guard_v5.py'
MODE='resume_returned_windows_checkpoint'
PURPOSE='qualified_windows_tip_return_predecessor_v1'


def canonical(v):return json.dumps(v,sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False).encode()
def digest(raw):return hashlib.sha256(raw).hexdigest()
def require(ok,code):
    if ok is not True:raise ValueError('dfine_lab_return_training_'+code)
def read(root,pin,limit=8*1024**2):
    path=Path(root)/pin['path'];raw=path.read_bytes()
    require(type(pin['sha256']) is str and len(raw)<=limit and digest(raw)==pin['sha256'],'source_or_evidence_changed')
    return raw
def module(root,pin,name):
    raw=read(root,pin,512*1024);m=ModuleType(name);m.__file__=str(Path(root)/pin['path']);sys.modules[name]=m
    exec(compile(raw,m.__file__,'exec'),m.__dict__);return m
def pin(pair):return {'path':pair[0],'sha256':pair[1]}


def predecessor(context,job):
    """The return CPU UUID owns bytes; the prior TRAIN claim remains original6aa."""
    c=context['return_parent'].c;original=json.loads(read(PROJECT,pin(ORIGINAL)))
    receipt=original['post_exit_audit']['receipt'];cp=context['return_proof']['durable_checkpoint'];cwd=c.ROOT+'/'+job
    registration=context['registration'];report_raw=context['return_raw'];returned=context['return_report']
    docs={'return-original-lab-report.json':read(PROJECT,pin(ORIGINAL)),
        'return-cpu-report.json':report_raw,'return-contract.py':read(PROJECT,registration['sources']['return_contract']),
        'return-cpu-guard.py':c.read(PROJECT,c.CPU_GUARD,512*1024)}
    original_claim={k:receipt['training_claim'][k] for k in ('path','sha256')}
    original_approval={'path':original['spec']['cwd']+'/training-approval.json','sha256':original['training_approval_sha256']}
    row=lambda name:{'path':cwd+'/'+name,'sha256':digest(docs[name])}
    value={'schema_version':1,'purpose':PURPOSE,'training_run_id':c.RUN,'chunk_index':3,'original_job_id':original['job_id'],
        'expected_binding':cp['binding'],'runtime_registration':context['return_context']['plan']['runtime_registration'],
        'durable_checkpoint':cp,'original_report':row('return-original-lab-report.json'),'cpu_parent_report':row('return-cpu-report.json'),
        'original_claim':original_claim,'original_approval':original_approval,
        'cpu_recovery_receipt':{'path':c.ROOT+'/'+returned['job_id']+'/return-migration-result.json',
            'sha256':returned['post_exit_audit']['result_sha256']},'original_failure_rewritten':False}
    return value,docs


def approval(core,context,original,job,run,index,selected,policy,evidence,plan,fit_sha,prior=None,prior_sha=None):
    value=original(job,run,index,selected,policy,evidence,plan,fit_sha,prior=prior,prior_sha=prior_sha)
    value['normal_deadline_origin_job_id']=None
    historical=context['shared'].old(PROJECT).historical(PROJECT)
    value['runtime_audit_profile']={'base_guard_sha256':historical.BASE_GUARD_SHA,'profile_guard_sha256':core.GUARD_SHA,
        'metadata_probe_parent_sha256':historical.META_PARENT_SHA,
        'metadata_probe_report':{'path':core.ROOT+'/'+job+'/runtime-metadata-proof.json','sha256':historical.META_REPORT_SHA}}
    if prior is not None and prior.get('purpose')==PURPOSE:
        require(index==4 and prior['original_job_id']==Path(ORIGINAL[0]).stem,'first_return_claim_must_follow_actual_LAB6aa')
        value.update(training_mode=MODE,resource_yield_origin_job_id=None,
            binding_migration={'previous_claim':prior['original_claim'],'previous_approval':prior['original_approval'],
                'migration_parent_report':prior['cpu_parent_report']})
    return value


def runtime_documents(context,job,policy):
    shared=context['shared'];root=PROJECT;r=context['registration'];cwd='/tmp/mnc-harness-1015/'+job
    docs={name:read(root,r['sources'][key]) for name,key in (
        ('quiescence-protocol.py','protocol'),('quiescence-frontend.py','frontend'),
        ('quiescence-gpu-validator.py','warmup_parent'),('quiescence-warmup-guard.py','warmup_guard'))}
    for name,source in (('quiescence-cpu-validator.py',shared.CPU_VALIDATOR),('quiescence-cpu-guard.py',shared.old(root).CPU_GUARD),
            ('quiescence-cpu-protocol-report.json',shared.CPU_REPORT)):
        expected=shared.CPU_VALIDATOR_SHA if name=='quiescence-cpu-validator.py' else shared.CPU_REPORT_SHA if name.endswith('report.json') else shared.old(root).CPU_GUARD_SHA
        docs[name]=read(root,{'path':source,'sha256':expected})
    docs['quiescence-gpu-warmup-report.json']=read(root,r['warmup_report'])
    docs.update(shared.old(root).historical(root).runtime_documents(root))
    docs['quiescence-profile.json']=canonical({'schema_version':1,'purpose':'reviewed_lab_selected_gpu_quiescence_profile_v2',
        'execution_scope':'same_run_training','protocol_sha256':r['sources']['protocol']['sha256'],
        'frontend_sha256':r['sources']['frontend']['sha256'],'base_a5_sha256':'a5f6371291b8fd2758e13ffa64b8a3aa06252fc531915bd6c344c5578bf7ba9e',
        'gpu_uuid':'GPU-00000000-0000-4000-8000-10eaa1d94080','policy_sha256':policy.fingerprint,
        'cpu_protocol_parent_sha256':shared.CPU_VALIDATOR_SHA,
        'cpu_protocol_report':{'path':cwd+'/quiescence-cpu-protocol-report.json','sha256':shared.CPU_REPORT_SHA},
        'gpu_warmup_parent_sha256':r['sources']['warmup_parent']['sha256'],
        'gpu_warmup_report':{'path':cwd+'/quiescence-gpu-warmup-report.json','sha256':r['warmup_report']['sha256']}})
    return docs


def patch_run_chunk(shared,raw):
    tree=ast.parse(shared.patch_run_chunk(raw));node=tree.body[0]
    text=ast.unparse(node)
    # Only new fixed predecessor dispatch, source uploads and honest provenance.
    old="if prior is not None and prior.get('purpose') == 'verified_recovery_pending':"
    new="if prior is not None and prior.get('purpose') == 'qualified_return_pending':\n            prior, recovery_uploads = returned_predecessor(job)\n        el"+old
    require(text.count(old)==1,'fixed_return_dispatch_shape_changed');text=text.replace(old,new,1)
    old="elif recovery_uploads:\n            report['resource_yield_provenance']"
    new="elif recovery_uploads and prior.get('purpose') == 'qualified_windows_tip_return_predecessor_v1':\n            report['qualified_windows_return'] = {'original_LAB_job': prior['original_job_id'], 'cpu_report': prior['cpu_parent_report'], 'old_history_preserved': True}\n        "+old
    require(text.count(old)==1,'fixed_return_provenance_shape_changed');text=text.replace(old,new,1)
    old="else:\n                        readonly += [(row['path'], row['sha256']) for row in yield_recovery['receipt']['related_metadata_before']]"
    new="elif prior.get('purpose') == 'qualified_windows_tip_return_predecessor_v1':\n                        readonly += [(row['path'], row['sha256']) for row in (prior['original_claim'], prior['original_approval'])]\n                    "+old
    require(text.count(old)==1,'fixed_return_readonly_shape_changed');text=text.replace(old,new,1)
    old="QA / (RECOVERY_ORIGINAL_JOB + '.json')"
    require(text.count(old)==1,'fixed_original_failure_snapshot_shape_changed')
    text=text.replace(old,"HISTORICAL_QA / (RECOVERY_ORIGINAL_JOB + '.json')",1)
    ast.parse(text);return text
