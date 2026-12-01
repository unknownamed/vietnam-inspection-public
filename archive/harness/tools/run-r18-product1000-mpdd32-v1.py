"""One missing saved1000 MPDD32 CPU transfer; inert until --execute.

Pinned native512 worker helpers load the model once in one private CPU Job.
Semantic scoring starts after cleanup. No training, image copying or tuning.
"""
from __future__ import annotations
import argparse, ctypes, hashlib, importlib.util, json, os, sys, time
from ctypes import wintypes
from uuid import uuid4
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
QA = ROOT/'qa-output/r18-product1000-mpdd32-v1'
STAGE = ROOT/'runtime/r18-product1000-mpdd32-v1'
FREEZE = QA/'source-freeze.json'
WORKER = ROOT/'tools/r18-product1000-mpdd32-worker-v1.py'
PYTHON = ROOT/'runtime/environments/rtdetr-cpu/Scripts/python.exe'
PLAN = (ROOT/'configs/comparison/mpdd-r18-product1000-v1.plan.json', '6bfdb89c3f301c44bb94a70a0ff095efb89671894ca0f09bd0fa95dc426a3b58')
COHORT = (ROOT/'qa-output/cross-product-transfer-2026-10-17/mpdd-bracket-white32-v1.cohort.json', '50adde4f5235168b334eb7a332caacd83a87df525d92e0ae5d9df2ffda56d713')
INTEGRITY = (COHORT[0].with_name('mpdd-bracket-white32-v1.selected-integrity.json'), '94f2624c1cbe0dfec4a71d99a8366d697d21d6eecd4ca2c1fb292a9905869a3f')
INPUTS = (ROOT/'runtime/cross-product-transfer/mpdd-white32-r18-v1/request.json', '6823622f611453358cc8d8d134c35f88430394349b92b2448ae794e141dbda3c')
MODEL = (ROOT/'configs/models/rtdetr_r18_focus1000_development_v1.json', '5ad8471bccda4659347a4a4a6f38bf784c4ff8e634ef7f02ee35bd9857a89d96')
SCORER = (ROOT/'tools/run-mpdd-white32-rtdetr-transfer-v1.py', 'ead1f8a67e7d42c47e1f8fd8977875428f4fca3e08f80861a926e4b06212d388')
CP_SHA = '35bdcda122e0d332d4cf641239d3c3c43e13c48fc01a413734238f3fdc444f42'


def require(ok, code):
    if not ok: raise ValueError('product1000_MPDD32_'+code)


def digest(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as stream:
        for block in iter(lambda: stream.read(4*1024**2), b''): h.update(block)
    return h.hexdigest()


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=False, allow_nan=False).encode('utf-8')


def read(path, expected=None):
    path = Path(path); before = path.stat()
    require(path.is_file() and not path.is_symlink() and 0 < before.st_size < 2*1024**2, 'small_metadata_required')
    raw = path.read_bytes()
    require(path.stat().st_mtime_ns == before.st_mtime_ns and (expected is None or hashlib.sha256(raw).hexdigest() == expected), 'metadata_pin_changed')
    return json.loads(raw)


def write(path, value):
    raw = canonical(value)
    with Path(path).open('xb') as stream: stream.write(raw)
    return {'path': str(Path(path).resolve()), 'sha256': hashlib.sha256(raw).hexdigest(), 'bytes': len(raw)}


def module(name, spec):
    require(digest(spec[0]) == spec[1], 'reviewed_module_changed')
    definition = importlib.util.spec_from_file_location(name, spec[0])
    value = importlib.util.module_from_spec(definition); definition.loader.exec_module(value)
    return value


def verify_sources(freeze):
    require(freeze['schema_version'] == 1 and Path(freeze['parent']['path']).resolve() == Path(__file__).resolve()
            and freeze['parent']['sha256'] == digest(__file__), 'frozen_parent_required')
    require(Path(freeze['plan']['path']).resolve() == PLAN[0] and freeze['plan']['sha256'] == PLAN[1], 'fixed_plan_reference')
    for spec in freeze['source_pins']:
        path = Path(spec['path'])
        require(path.stat().st_size == spec['bytes'] and digest(path) == spec['sha256'], 'selected_small_source_changed')


def prepare(freeze=None):
    freeze = read(FREEZE) if freeze is None else freeze
    verify_sources(freeze)
    plan, cohort, integrity, cached, model = (read(*spec) for spec in (PLAN, COHORT, INTEGRITY, INPUTS, MODEL))
    require(plan['plan_id'] == 'mpdd-r18-product1000-v1' and model['policy'] == plan['policy']
            and model['artifacts']['checkpoint']['sha256'] == CP_SHA, 'actual_product1000_fixed_policy')
    require(cohort['membership_and_label_sha256'] == plan['data']['membership_and_label_sha256'], 'original_membership_and_GT')
    rows = cohort['members']; known = {row['sample_id']: row for row in integrity['records']}
    neutral = {row['sample_id']: row for row in cached['samples']}
    require(len(rows) == len(known) == len(neutral) == 32 and len({row['sample_id'] for row in rows}) == 32
            and sum(row['image_defective'] for row in rows) == 16 and set(neutral) == set(known), 'fixed16positive16normal')
    for row in rows:
        selected, image = known[row['sample_id']], neutral[row['sample_id']]
        require(selected['image_sha256'] == row['image_sha256'] and selected['dimensions'] == [1024, 1024]
                and image['image_width'] == image['image_height'] == 1024
                and Path(image['image_path']).resolve().is_relative_to(ROOT/'runtime/cross-product-transfer/mpdd-white32-r18-v1/neutral-images')
                and Path(image['image_path']).is_file(), 'same_original_pixels_existing_native_cache')
    for spec in (SCORER,):
        require(digest(spec[0]) == spec[1], 'existing_qualified_CPU_or_GT_source_changed')
    return freeze, plan, cohort, rows, neutral



def update(path,value):
    path=Path(path);temporary=path.with_name(path.name+'.tmp')
    with temporary.open('wb') as stream:stream.write(canonical(value));stream.flush();os.fsync(stream.fileno())
    os.replace(temporary,path)


def reference(path):
    p=Path(path);return {'path':str(p.resolve()),'sha256':digest(p),'bytes':p.stat().st_size}


def identity(path):
    s=Path(path).stat();return (s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns)


def host():
    class Memory(ctypes.Structure):
        _fields_=[('length',wintypes.DWORD),('load',wintypes.DWORD)]+[(key,ctypes.c_ulonglong) for key in ('total','available','commit','available_commit','virtual','available_virtual','extended')]
    value=Memory();value.length=ctypes.sizeof(value)
    require(bool(ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(value))),'host_memory_unknown')
    return {'available_ram_bytes':value.available,'available_commit_bytes':value.available_commit}


def affinity(child):
    k=child.api.kernel;size=ctypes.c_size_t;current,system=size(),size()
    k.GetProcessAffinityMask.argtypes=[wintypes.HANDLE,ctypes.POINTER(size),ctypes.POINTER(size)];k.GetProcessAffinityMask.restype=wintypes.BOOL
    k.SetProcessAffinityMask.argtypes=[wintypes.HANDLE,size];k.SetProcessAffinityMask.restype=wintypes.BOOL
    child.api.checked(k.GetProcessAffinityMask(child.process,ctypes.byref(current),ctypes.byref(system)))
    bits=[bit for bit in range(64) if current.value&(1<<bit)];require(len(bits)>=4,'four_CPUs_required')
    chosen=bits[4:8] if len(bits)>=8 else bits[:4];mask=sum(1<<bit for bit in chosen)
    child.api.checked(k.SetProcessAffinityMask(child.process,mask))
    child.api.checked(k.GetProcessAffinityMask(child.process,ctypes.byref(current),ctypes.byref(system)))
    require(current.value==mask,'owned_CPU_affinity')
    return {'cpu_affinity_mask':mask,'logical_CPUs':chosen,'threads':4,'other_processes_changed':False}


def execute():
    require(os.name=='nt','owned_Windows_CPU_job_required')
    freeze,plan,cohort,rows,neutral=prepare()
    require(Path(freeze['worker']['path']).resolve()==WORKER and digest(WORKER)==freeze['worker']['sha256'],'frozen_batch_worker')
    require(plan['execution']['whole_attempt_wall_seconds'] is None and plan['execution']['maximum_CPU_jobs']==1,'finite_work_no_total_wall_cutoff')
    QA.mkdir(parents=True,exist_ok=True);STAGE.mkdir(parents=True,exist_ok=True)
    import msvcrt
    sys.path.insert(0,str(ROOT))
    from mnc_harness.process_runner import _WindowsJob,CpuWorkerExecutor
    from mnc_harness.local_gpu_job import observe_job_members,remember_members
    with (STAGE/'execution.lock').open('a+b') as lock:
        if lock.tell()==0:lock.write(b'0');lock.flush()
        lock.seek(0);msvcrt.locking(lock.fileno(),msvcrt.LK_NBLCK,1)
        if (STAGE/'run.json').exists():return {'state':'existing_attempt_preserved_no_duplicate','ML_started':False}
        run_id=str(uuid4());cwd=STAGE/run_id;cwd.mkdir();began=time.monotonic();child=None;resumed=False;history={}
        report={'schema_version':1,'run_id':run_id,'state':'reserved','cwd':str(cwd),'parent':freeze['parent'],'worker':freeze['worker'],
            'source_freeze':reference(FREEZE),'plan':reference(PLAN[0]),'cohort':reference(COHORT[0]),'neutral_inputs':reference(INPUTS[0]),
            'model_checkpoint_sha256':CP_SHA,'device':'cpu','new_optimizer_updates':0,'maximum_CPU_jobs':1,'maximum_photos':32,
            'maximum_forwards':288,'arbitrary_total_wall_cutoff_seconds':None,'execution_attempted':False,'cleanup_verified':False,'performance_qualified':False}
        save=lambda:(update(QA/(run_id+'.json'),report),update(STAGE/'run.json',report))
        source_ids={spec['path']:identity(spec['path']) for spec in freeze['source_pins']}
        source_ids[str(FREEZE)]=identity(FREEZE);source_ids[str(WORKER)]=identity(WORKER)
        source_ids[str(Path(__file__).resolve())]=identity(__file__)
        for spec in (PLAN,COHORT,INTEGRITY,INPUTS,MODEL,SCORER):source_ids[str(spec[0])]=identity(spec[0])
        exit_code=None;save()
        try:
            require(min(host().values())>=4*1024**3,'local_host_reserve_low')
            env=CpuWorkerExecutor(cwd/'unused',max_cpu_threads=4)._environment(cwd)
            child=_WindowsJob();child.start([str(PYTHON),'-I','-B',str(WORKER),'--request',str(cwd/'request.json')],env,cwd,8192)
            report.update(child.evidence);report['controls']=affinity(child)
            remember_members(history,observe_job_members(child));require(bool(history),'owned_leader_evidence')
            child_pins={spec['path']:spec['sha256'] for spec in freeze['source_pins'] if Path(spec['path']).suffix=='.py' and Path(spec['path']).resolve().is_relative_to(ROOT/'mnc_harness')}
            child_pins[str(WORKER)]=freeze['worker']['sha256'];child_pins[str(MODEL[0])]=MODEL[1]
            request={'schema_version':1,'run_id':run_id,'output_dir':str(cwd),'owner':child.evidence,'model':reference(MODEL[0]),
                'worker_sha256':freeze['worker']['sha256'],'plan_sha256':PLAN[1],'source_pins':child_pins,
                'maximum_photos':32,'maximum_forwards':288,'samples':[neutral[row['sample_id']] for row in rows]}
            # The neutral cache request already has exactly these five fields.
            require(all(set(row)=={'sample_id','image_path','image_sha256','image_width','image_height'} for row in request['samples']),'label_free_child_rows')
            write(cwd/'request.json',request);report['request']=reference(cwd/'request.json');report['execution_attempted']=True;save()
            child.resume();resumed=True;report['state']='running';save();stop_until=None;last=time.monotonic()
            while True:
                exit_code=child.poll()
                if exit_code is not None:break
                now=time.monotonic();gap=now-last;last=now;remember_members(history,observe_job_members(child));report['last_host']=host()
                reason=('external_STOP' if (STAGE/'STOP').exists() or (QA/'STOP').exists() else 'host_reserve_low' if min(report['last_host'].values())<4*1024**3
                    else 'source_or_input_metadata_changed' if any(identity(path)!=value for path,value in source_ids.items()) else 'resource_observation_fault' if gap>30 else None)
                if reason and stop_until is None:
                    report['stop_reason']=reason;write(cwd/'STOP',{'reason':reason});stop_until=now+30;report['state']='controlled_stop_requested';save()
                if stop_until is not None and now>=stop_until:raise RuntimeError('owned_STOP_cleanup_grace_ended')
                time.sleep(2)
            report['exit_code']=exit_code;report['state']='worker_ended_pending_result_qualification' if exit_code==0 else 'worker_failed_retained'
        except BaseException as error:
            report.update(state='execution_failed_retained',error_type=type(error).__name__)
            if child is not None and resumed:
                try:
                    if not (cwd/'STOP').exists():write(cwd/'STOP',{'reason':'parent_failure'})
                    until=time.monotonic()+30
                    while child.poll() is None and time.monotonic()<until:remember_members(history,observe_job_members(child));time.sleep(.25)
                    report['exit_code']=child.poll()
                except BaseException as stop_error:report['stop_error_type']=type(stop_error).__name__
        finally:
            try:
                if child is not None:
                    try:remember_members(history,observe_job_members(child))
                    except BaseException as error:report['member_observation_error_type']=type(error).__name__
                    report.update(child.cleanup())
                else:report.update(cleanup_verified=True,remaining_processes=0)
            except BaseException as error:report.update(cleanup_verified=False,cleanup_error_type=type(error).__name__)
            report['observed_owned_members']=[member.value() for _,member in sorted(history.items())]
            try:verify_sources(freeze);report['source_pins_after_unchanged']=all(identity(path)==value for path,value in source_ids.items())
            except BaseException as error:report.update(source_pins_after_unchanged=False,source_error_type=type(error).__name__)
            for name in ('result.json','progress.json'):
                if (cwd/name).exists():report[name]=reference(cwd/name)
            report['elapsed_wall_seconds']=time.monotonic()-began;save()
        if not (report.get('exit_code')==0 and report.get('cleanup_verified') is True and report.get('remaining_processes')==0 and report.get('source_pins_after_unchanged') is True):
            return {key:report.get(key) for key in ('state','exit_code','cleanup_verified','remaining_processes','elapsed_wall_seconds')}
        raw=read(report['result.json']['path'],report['result.json']['sha256'])
        require(raw['state']=='complete' and raw['complete'] and raw['source_pre_post_verified'] and raw['CUDA_initialized'] is False
            and raw['model_load_count']==1 and raw['photos_completed']==32 and raw['forwards_completed']==raw['tile_attempts']==288,'complete_closed32_288')
        observed={row['sample_id']:row for row in raw['samples']};require(set(observed)==set(neutral),'same32_result_membership')
        from mnc_harness.adapters.rtdetr import project_review_regions
        from mnc_harness.evaluation import NormalizedBox
        model=read(*MODEL);predictions={};image_scores={}
        for sid,row in observed.items():
            require(row['image_sha256']==neutral[sid]['image_sha256'] and row['image_width']==row['image_height']==1024 and row['fixed_tile_count']==9 and row['error'] is None,'same_native_result_photo')
            score,positive,regions,visible=project_review_regions(row['detections'],model['policy']);image_scores[sid]=score
            predictions[sid]=SimpleNamespace(error=None,image_defective=positive,boxes=tuple(NormalizedBox(x=r['bbox'][0],y=r['bbox'][1],width=r['bbox'][2]-r['bbox'][0],height=r['bbox'][3]-r['bbox'][1]) for r in visible))
        metrics=module('existing_MPDD_semantic_scorer_only',SCORER).score_masks(cohort,predictions)
        final={'schema_version':1,'state':'product1000_MPDD32_scored_after_owned_batch_cleanup','report':reference(QA/(run_id+'.json')),
            'raw_predictions':report['result.json'],'source_freeze':report['source_freeze'],'plan':report['plan'],'cohort':report['cohort'],
            'model_checkpoint_sha256':CP_SHA,'model_load_count':1,'CPU_jobs':1,'native512_forwards':288,'new_optimizer_updates':0,
            'GPU_used':False,'policy':model['policy'],'image_counts':metrics['image_counts'],'positive_denominator':16,'normal_denominator':16,
            'metrics':metrics,'image_MAX_scores':image_scores,'elapsed_seconds':report['elapsed_wall_seconds'],
            'all_owned_cleanup_verified':True,'remaining_owned_processes':0,'source_pre_post_unchanged':True,
            'native_and_common5_identical_product_visible_cap5':True,'mask_payloads_read_only_after_Job_cleanup':True,'semantic_scorer_sha256':SCORER[1],
            'original_CPU3600_result_replaced_or_repeated':False,'bbox_GT_or_bbox_precision_claimed':False,
            'role':'official_TEST_previously_exposed_DEV_not_unused_FINAL','physical_independence_verified':False,'factory_qualified':False,
            'dataset_license':'CC-BY-NC-SA-4.0','commercial_rights_claimed':False}
        write(QA/'result.json',final)
        return {key:final[key] for key in ('state','image_counts','elapsed_seconds','CPU_jobs','native512_forwards')}


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__);group=parser.add_mutually_exclusive_group()
    group.add_argument('--execute',action='store_true');group.add_argument('--prepare-only',action='store_true');args=parser.parse_args(argv)
    if args.execute:value=execute()
    elif args.prepare_only:prepare();value={'state':'fixed_metadata_ready','ML_started':False}
    else:value={'state':'inert','ML_started':False}
    print(json.dumps(value,ensure_ascii=False))
    return 0 if value.get('state') in ('inert','fixed_metadata_ready','existing_attempt_preserved_no_duplicate','product1000_MPDD32_scored_after_owned_batch_cleanup') else 2


if __name__=='__main__':raise SystemExit(main())
