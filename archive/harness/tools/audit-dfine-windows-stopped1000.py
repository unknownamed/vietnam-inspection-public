"""One CPU-only audit of the actual V12 update1000 payload; never TRAIN.

Original GPU/CPU/attempt/journal bytes and costs remain immutable. A new claim,
owned CPU Job and separately qualified receipt supplement the failed attempt.
"""
from __future__ import annotations
import argparse,ast,hashlib,json,os,sys,time
from pathlib import Path
from uuid import uuid4
PROJECT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(PROJECT))
from mnc_harness import dfine_windows_stopped1000_contract as c
CONTRACT_SHA='74146639fe967eb1613c42da45fa4c3303f3277ba5714ccaf01f9950ec024bfe'
WORKER_SHA='602316852fc7b7f40b4a30000c8dbbdf259c9ec68ae4da61102ee1fc72af6986'
GPU={'path':'qa-output/dfine-windows-training-v12/00000000-0000-4000-8000-56e39480dd31.json','sha256':'e308ddcea95050984cc681376a47d644c81eac8d666dbbe2b143e11dd249f618'}
ATTEMPT={'path':'qa-output/dfine-windows-training-v12/00000000-0000-4000-8000-f34dd97377c7-attempt.json','sha256':'8139a64dd2ffde9d3b2bd2b57e4fd34bf5d8edecb1ea7ac7e2ebf71c8e0e09c8'}
FAILED_CPU={'path':'qa-output/dfine-windows-training-v12/00000000-0000-4000-8000-d12124827334.json','sha256':'821bce91bd10bc6301bc577b138e711dbbccc34779317aafdf9e30e5aba463db'}
LEDGER={'path':'runtime/dfine-windows-training-v12/run.json','sha256':'0db6f855b74c96f878fb771299bbbef1af64a8283d472a58039e5a3106530ad6'}
ROOT=PROJECT/c.STAGE_ROOT;QA=PROJECT/'qa-output/dfine-windows-stopped1000-audit-v1'


def write(path,value):
    raw=c.canonical(value);tmp=path.with_suffix('.tmp')
    with tmp.open('xb') as stream:stream.write(raw);stream.flush();os.fsync(stream.fileno())
    tmp.replace(path)


def unchanged(context):
    for path,pin in context['source_pins'].items():context['mc'].bounded_raw(path,pin,16*1024**2)


def prepare():
    c.require(c.digest((PROJECT/c.SOURCES['contract']).read_bytes())==CONTRACT_SHA
        and c.digest((PROJECT/c.SOURCES['worker']).read_bytes())==WORKER_SHA,'fixed_CPU_adapter_sources_required')
    mc=c.load(PROJECT/c.MIGRATION['contract'][0],c.MIGRATION['contract'][1],'_stopped1000_reader')
    frozen=c.load(PROJECT/'mnc_harness/dfine_windows_training_contract_v12.py',
        '51c5703ce0f8a53e312d796f025638525c031d7ac351d20538b4788ad7c90209','_stopped1000_original_GPU_contract')
    raw=lambda pin:mc.bounded_raw(PROJECT/pin['path'],pin['sha256'],16*1024**2)
    gpu=mc.parse(raw(GPU));attempt=mc.parse(raw(ATTEMPT));failed=mc.parse(raw(FAILED_CPU));ledger=mc.parse(raw(LEDGER))
    c.require(ledger.get('state')=='blocked' and ledger['attempts'][-1]['report']['sha256']==ATTEMPT['sha256']
        and all(ledger.get(k) is None for k in ('active_job_id','active_stage_job_id','active_stage_role')),
        'original_blocked_V12_ledger_and_cost_preserved')
    frozen.native(gpu,gpu=True);frozen.native(failed,gpu=False)
    original_manifest=mc.parse(mc.bounded_raw(Path(gpu['cwd'])/'manifest.json',gpu['invocation']['manifest_sha256']))
    oldreg=frozen.registration(original_manifest['source_registration'])
    c.require(c.fingerprint(oldreg)==gpu['source_registration_sha256'] and attempt.get('gpu_stage')==gpu
        and attempt.get('audit_stage')==failed and attempt.get('state')=='not_qualified'
        and attempt.get('error_code')=='dfine_windows_train_actual_gpu_and_cpu_results_required'
        and failed.get('result.json') is None and failed.get('cleanup_verified') is True,'original_failed_CPU_and_GPU_records_required')
    leaf=gpu['result.json']['value'];frozen.validate_stage_parent_guard(gpu,leaf,oldreg);frozen.validate_stage_publication(gpu,oldreg)
    for name in ('result.json','training/training-result.json'):
        artifact=gpu[name];c.require(mc.parse(mc.bounded_raw(artifact['path'],artifact['sha256']))==artifact['value'],'original_GPU_raw_leaf_required')
    cp=leaf['durable_checkpoint'];c.require(cp['updates']==1000 and cp['committed_exposures']==15850
        and cp['cursor']=={'epoch':15,'index':880} and cp['sha256']=='34642e0c9e141b368c4a6b5ba4486ec3b05d616f95189bd7e10e4031ffdfd1a1'
        and cp['bytes']==751602840 and leaf.get('stop_requested')==c.STOP_REASON,'actual1000_only_no950_retraining_required')
    fixed={**c.FIXED_CONTROL_SOURCES,'io':c.IO_SHA,'runtime':c.RUNTIME_SOURCE_SHA,'diagnostics':c.DIAGNOSTICS_SHA,
        'resource_observation':c.RESOURCE_OBSERVATION_SHA,'local_pilot':c.LOCAL_PILOT_SHA,'backend_owner':c.BACKEND_OWNER_SHA,
        'contract':CONTRACT_SHA,'worker':WORKER_SHA,'parent':c.digest(Path(__file__).read_bytes())}
    reg={**oldreg,'purpose':c.PURPOSE,'sources':{role:{'path':path,'sha256':fixed[role]} for role,path in c.SOURCES.items()}}
    c.registration(reg);pins={str(PROJECT/pin['path']):pin['sha256'] for pin in reg['sources'].values()}
    for pin in (*oldreg['sources'].values(),GPU,ATTEMPT,FAILED_CPU,LEDGER):pins[str(PROJECT/pin['path'])]=pin['sha256']
    pins[str(Path(gpu['cwd'])/'manifest.json')]=gpu['invocation']['manifest_sha256']
    for role in ('pointer','commit','receipt'):mc.bounded_raw(cp[role]['path'],cp[role]['sha256']);pins[cp[role]['path']]=cp[role]['sha256']
    runtime=c.load(PROJECT/c.RUNTIME_SOURCE,c.RUNTIME_SOURCE_SHA,'_stopped1000_native_runtime')
    modules={role:c.load(PROJECT/reg['sources'][role]['path'],reg['sources'][role]['sha256'],'_stopped1000_'+role)
        for role in ('io','parent_guard','control_publisher','local_pilot','backend_owner')}
    locks=c.load(PROJECT/c.MIGRATION['parent'][0],c.MIGRATION['parent'][1],'_stopped1000_original_locks')
    support=c.load(PROJECT/'tools/run-patchcore-local-feature-smoke-v3.py','1006f8afe78b9c8f6cd25a629572f5933281beac8c2d4feedd4667eebc0d272b','_stopped1000_native_owner')
    train_raw=mc.bounded_raw(Path(gpu['cwd'])/'train-manifest.json');settings_raw=mc.bounded_raw(Path(gpu['cwd'])/'settings.json',cp['settings_sha256'])
    fit_raw=mc.bounded_raw(Path(gpu['cwd'])/'fit-receipt.json',original_manifest['fit_receipt_sha256'])
    for name,data in (('train-manifest.json',train_raw),('settings.json',settings_raw),('fit-receipt.json',fit_raw)):pins[str(Path(gpu['cwd'])/name)]=c.digest(data)
    context={'mc':mc,'frozen':frozen,'registration':reg,'original_registration':oldreg,'gpu':gpu,'original_attempt':attempt,
        'checkpoint':cp,'initial_resume':attempt['initial_resume'],'binding':cp['binding'],'runtime':runtime,'support':support,
        'migration':locks,'pilot':modules['local_pilot'],**modules,'train_raw':train_raw,'settings_raw':settings_raw,
        'fit_receipt_raw':fit_raw,'assets_code_pins':original_manifest['assets_code_pins'],'source_pins':pins}
    unchanged(context);return context


def validator_tree(contract,context):
    path=PROJECT/'mnc_harness/dfine_windows_training_contract_v10.py'
    raw=context['mc'].bounded_raw(path,'c1f9b0eda49b2bbd5925811f6b125938bc5e2b438da67459ff8e592e3274372c',512*1024)
    build=next(n for n in ast.parse(raw).body if isinstance(n,ast.FunctionDef) and n.name=='build_validators')
    # Derive exactly the already fixed AST without executing a validator factory.
    build.body=[n for n in build.body if not (isinstance(n,ast.Expr) and isinstance(n.value,ast.Call) and ast.unparse(n.value.func)=='exec')]
    build.body[-1]=ast.Return(ast.Name('assembled',ast.Load()));ast.fix_missing_locations(build)
    ns=dict(contract._fixed.__dict__);exec(compile(ast.Module(body=[build],type_ignores=[]),str(path),'exec'),ns)
    return ns['build_validators']()


def original_GPU_and_common_validator(context):
    """Only CPU source/native checks move to the separately registered auditor."""
    frozen=context['frozen'];tree=validator_tree(frozen,context)
    classifier=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='classify')
    removed=0;loops=0;kept=[]
    for node in classifier.body:
        if isinstance(node,ast.Expr) and ast.unparse(node)=="native(report['audit_stage'], gpu=False)":removed+=1;continue
        if isinstance(node,ast.For) and ast.unparse(node.target)=='(stage, role, used)':
            c.require(ast.unparse(node.iter)=="((gpu, 'train_gpu', True), (audit, 'post_exit_cpu_audit', False))",'fixed_original_stage_loop_required')
            node.iter.elts=node.iter.elts[:1];loops+=1
        kept.append(node)
    c.require(removed==1 and loops==1,'exact_new_CPU_validation_substitution_required');classifier.body=kept
    ns=dict(frozen.classify.__globals__);tree=ast.Module(body=[classifier],type_ignores=[]);ast.fix_missing_locations(tree)
    exec(compile(tree,str(Path(__file__)),'exec'),ns);return ns['classify']


def validate_new_CPU_stage(stage,context):
    classifier=next(n for n in validator_tree(c,context).body if isinstance(n,ast.FunctionDef) and n.name=='classify')
    loop=next(n for n in classifier.body if isinstance(n,ast.For) and ast.unparse(n.target)=='(stage, role, used)')
    function=ast.parse("def validate_new_CPU_stage(stage, registration_value):\n    role='post_exit_cpu_audit'\n    used=False").body[0]
    function.body.extend(loop.body);tree=ast.Module(body=[function],type_ignores=[]);ast.fix_missing_locations(tree)
    ns=dict(c.classify.__globals__);exec(compile(tree,str(Path(__file__)),'exec'),ns)
    ns['validate_new_CPU_stage'](stage,context['registration'])


def qualify(stage,*,context):
    c.native(stage,gpu=False);c.require(stage.get('exit_code')==0 and stage.get('error_type') is None
        and not any(k.endswith('_error_type') for k in stage) and stage.get('failure.json') is None
        and stage.get('gpu_used') is False and stage.get('gpu_queried') is False,'actual_new_CPU_only_success_required')
    reg=context['registration'];artifact=stage['result.json'];body=artifact['value'];mc=context['mc']
    c.require(stage['source_registration_sha256']==c.fingerprint(reg) and stage['cwd']==str(ROOT/stage['job_id'])
        and artifact['path']==str(ROOT/stage['job_id']/'result.json') and c.fingerprint(body)==artifact['sha256']
        and mc.parse(mc.bounded_raw(artifact['path'],artifact['sha256']))==body,'actual_new_CPU_result_and_registration_required')
    manifest=mc.parse(mc.bounded_raw(ROOT/stage['job_id']/'manifest.json',stage['invocation']['manifest_sha256']))
    c.require(manifest['source_registration']==reg and manifest['source_registration_sha256']==c.fingerprint(reg)
        and manifest['role']=='post_exit_cpu_audit' and manifest['resume']==context['initial_resume']
        and manifest['selected_output']==str(Path(context['gpu']['cwd'])/'training')
        and manifest['gpu_stage_job_id']==context['gpu']['job_id'] and manifest['gpu_stage_externally_cleaned'] is True,
        'exact_new_CPU_manifest_for_original1000_required')
    c.validate_stage_parent_guard(stage,body,reg);c.validate_stage_publication(stage,reg)
    validate_new_CPU_stage(stage,context)
    c.require(body['durable_checkpoint']==context['checkpoint'] and body.get('publication_source_sha256')==c.IO_SHA
        and body.get('selected_payload_bytes_reverified') is True and body.get('source_pins_unchanged') is True
        and body.get('native_before')==body.get('native_after') and body['native_before']['pid']==stage['pid']
        and body['native_before']['owner_sid']==stage['owner_sid']
        and body['native_before']['process_created_filetime']==stage['process_created_filetime']
        and body['native_before']['job_memory_max_bytes']==16*1024**3 and body['native_before']['gpu_uuid'] is None,
        'whole_payload_and_unchanged_owned_CPU_identity_required')
    report={**context['original_attempt'],'audit_stage':stage}
    proof=original_GPU_and_common_validator(context)(report,registration_value=context['original_registration'],
        initial_resume=context['initial_resume'],io=context['io'])
    c.require(proof.get('trial_completed') is True and proof['durable_checkpoint']==context['checkpoint'],'actual1000_trial_qualification_required')
    return {**proof,'recovery_state':'original_GPU1000_and_separate_CPU_audit_qualified','original_GPU_report':GPU,
        'original_failed_attempt':ATTEMPT,'original_failed_CPU_report':FAILED_CPU,'original_reports_rewritten':False,
        'new_TRAIN_or_GPU_execution':False,'old616_375_seconds_preserved_new_CPU_cost_separate':True}


def own_stage(context,job):
    parent=c.load(PROJECT/'tools/run-dfine-windows-training-v12.py','5a76da2320ea45f6ecc49c250d9723873b45df85168fcbf8be5a294c1fbdcae1','_stopped1000_owned_stage').native_parent()
    parent.c=c;parent.ROOT=ROOT;parent.QA=QA;parent.unchanged=unchanged
    return parent.own_stage(context,{'role':'post_exit_cpu_audit','mode':'continue_training','resume':context['initial_resume'],
        'selected_output':str(Path(context['gpu']['cwd'])/'training'),'gpu_stage_externally_cleaned':True,
        'gpu_stage_job_id':context['gpu']['job_id']},gpu=False,job_id=job)


def execute():
    context=prepare();owner=context['backend_owner'];started=time.monotonic()
    with context['migration'].same_lab_run_lock(),context['support'].execution_lock():
        unchanged(context);ROOT.mkdir(parents=True,exist_ok=True);QA.mkdir(parents=True,exist_ok=True)
        native=c.load(PROJECT/'tools/run-dfine-windows-training-v12.py','5a76da2320ea45f6ecc49c250d9723873b45df85168fcbf8be5a294c1fbdcae1','_stopped1000_registry_access').native_parent()
        access=native.backend_access(context);value,pin=owner.require_latest(PROJECT,expected_source_report_sha256=c.ORIGIN['sha256'],
            expected_payload_sha256=c.ORIGIN_PAYLOAD,progress=c.SOURCE_PROGRESS,requested_backend='windows_cuda',**access)
        c.require(value['active'] is None,'existing_owner_holds');attempt=str(uuid4());job=str(uuid4());path=QA/(attempt+'.json')
        signature=c.fingerprint({'sources':context['source_pins'],'original_GPU':GPU});claim=ROOT/(signature+'.claim.json')
        with claim.open('xb') as stream:
            stream.write(c.canonical({'attempt_id':attempt,'job_id':job,'source_signature':signature,'report':str(path)}));stream.flush();os.fsync(stream.fileno())
        proposed=json.loads(c.canonical(value));proposed.update(revision=value['revision']+1,previous_sha256=pin,
            active={'backend':'windows_cuda','attempt_id':attempt,'parent_source_sha256':context['registration']['sources']['parent']['sha256'],
                'registration_sha256':c.fingerprint(context['registration'])})
        reservation,reserved=owner.compare_exchange(PROJECT,pin,proposed,locks_held=True,**access)
        result={'state':'CPU_audit_not_qualified','attempt_id':attempt,'reserved_CPU_job_id':job,'original_GPU_report':GPU,
            'original_failed_attempt':ATTEMPT,'original_failed_CPU_report':FAILED_CPU,'original_reports_rewritten':False,'new_TRAIN_or_GPU_execution':False};clean=False
        try:
            stage,stage_pin=own_stage(context,job);result.update(CPU_report=stage_pin);c.native(stage,gpu=False);clean=True
            unchanged(context);result.update(qualification=qualify(stage,context=context),state='stopped1000_CPU_and_original_GPU_qualified')
        except BaseException as error:result['error_type']=type(error).__name__
        finally:
            result.update(elapsed_wall_seconds=time.monotonic()-started,cleanup_verified=clean);write(path,result)
            if clean:
                current,current_pin=owner.read(PROJECT,**access);c.require(current==reservation and current_pin==reserved,'CPU_owner_changed')
                update=json.loads(c.canonical(current));update.update(revision=current['revision']+1,previous_sha256=current_pin,active=None)
                if 'qualification' in result:
                    cp=context['checkpoint'];update['latest']={'source_report':{'path':str(path),'sha256':c.fingerprint(result)},'payload_sha256':cp['sha256'],
                        **{k:cp[k] for k in c.SOURCE_PROGRESS},'scope':owner.SCOPE}
                owner.compare_exchange(PROJECT,current_pin,update,locks_held=True,cleanup_verified=True,**access)
        return {'state':result['state'],'report':{'path':str(path),'sha256':c.fingerprint(result)},'new_TRAIN_or_GPU_execution':False}


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--execute',action='store_true');args=parser.parse_args(argv)
    if not args.execute:print(json.dumps({'state':'not_executed','new_TRAIN_or_GPU_execution':False}));return 0
    try:value=execute()
    except BaseException as error:print(json.dumps({'state':'held','error_type':type(error).__name__}));return 1
    print(json.dumps(value));return 0 if value['state']=='stopped1000_CPU_and_original_GPU_qualified' else 1
if __name__=='__main__':raise SystemExit(main())
