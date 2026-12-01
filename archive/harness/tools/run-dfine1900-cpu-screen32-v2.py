"""Inert by default: independent CPU16 screen of the retained1900 snapshot.

Frozen A5 model, tiles, FP32 preprocessing, coordinate restoration and NMS are
reused. Two device literals change to CPU; CUDA cache cleanup is omitted. This
is a CPU development screen, not CUDA equivalence or completed TRAIN/DEV175.
"""
from __future__ import annotations
import argparse,ast,ctypes,hashlib,json,os,sys,time
from ctypes import wintypes
from pathlib import Path
from types import ModuleType,SimpleNamespace
from uuid import uuid4
ROOT=Path(__file__).resolve().parents[1]
PAYLOAD='973ae3f96f81e0bbd839ec040265c811aed050643eb35eeca5dae9b508a29510'
SNAPSHOT=('qa-output/dfine1900-screen32-v1/snapshot-proof.json','2a18758e3ac9e237cd146c9a2bf4cbf43993512932d12f8320995f3ad013031f')
COHORT=('configs/comparison/dinov3-screen32-v1.json','e9446e985626e17d003b1920ce0179c1fb5fefd43aef44fd2472729c162d4a6e')
POLICY=('runtime/dfine-development/dev175-v1/inference-policy.json','0c7146f6d1a57df498e6d0037deb179f884efcceccb29cac847879f997251f66')
RUNTIME=('runtime/environments/dfine-cuda-cp312-v1/installed-runtime-manifest.json','4054c1e7a00ad657b4cad27fb3e4a7afcac9f9e0a383fcedf2272a9ba24f18a2')
A5=('runtime/dfine-windows-assets-v1/code/mnc_harness/adapters/dfine_worker.py','a5f6371291b8fd2758e13ffa64b8a3aa06252fc531915bd6c344c5578bf7ba9e')
IO=('mnc_harness/dfine_windows_training_io.py','25e40196950a87a2328da7f6b7c35a5ce0a31e6984ee2791a53d9e834fc368de')
HELPER=('tools/migrate-dfine-windows-checkpoint-v5.py','be2b8555b42f7b684dc7598281a18b2c0bc515b6d9d06571c3363453e60fc3c6')
DATASET=('configs/data/solidair-surface-v1.manifest.json','79b8f52b6d774cf23a0320b8b526ce67e0b4a9bee23f55b0fa8bb9c7b04f5ac6')
NATIVE=('mnc_harness/process_runner.py','320e9d40174fde5062920100ad7a49206dc35ad654323da05d08a379f8d55fe6')
ASSETS=('runtime/dfine-windows-assets-v1/assets.json','76ea8324a483476c14867cf0ebabff30414c34892695aa1f1f16430a17865596')
INVENTORY=('runtime/dfine-development/train-seed42-v1/source/source-files.json','156c6a57d1e109a4fdd80d1f8540fd1a80d1061f1ef6d18a9b19c88fe6924c84')
GEOMETRY=('runtime/dfine-windows-assets-v1/code/mnc_harness/dfine_training.py','410f24573e136361edd9d264e4addbd09df9cd3a4198918f5454d3a15952eef2')
SCORING=(('mnc_harness/development_data.py','24fcf286fe59d92dfce812dc9dd8edefdb938eaf0706228e7661e2ee38eefc5f'),
    ('mnc_harness/dfine_evaluation.py','c1b60547184fffd560e5adba2d0c5466f832b0bcf99aa442b982a6425a8180f2'),
    ('mnc_harness/comparison.py','5fb7bae153c52ac46eca4993603ebbd2ceb9e5bc91d00846d782a1c5ad5d74d1'),
    ('mnc_harness/local_gpu_job.py','7bcd7c991368d0e36b2b7621164f46fe9b9ffafb8c6f13ca9943d28336058fde'),
    ('mnc_harness/dfine_windows_evaluation_v5.py','2ec14090c02441acce4674c4279b2e1d6adad6c04c06d82c3b0517a481ada900'))
STAGE=ROOT/'runtime/dfine1900-cpu-screen32-v2';QA=ROOT/'qa-output/dfine1900-cpu-screen32-v2'
MEMORY=8*1024**3;RESERVE=4*1024**3;WALL=7200

def canonical(v):return json.dumps(v,sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False).encode()
def sha(raw):return hashlib.sha256(raw).hexdigest()
def require(ok,code):
    if ok is not True:raise ValueError('dfine1900_CPU32_'+code)
def raw(path,pin=None,limit=8*1024**2):
    p=Path(path);s=p.stat();require(p.is_file() and not p.is_symlink() and s.st_nlink==1 and 0<s.st_size<=limit,'plain_bounded_metadata')
    value=p.read_bytes();require((s.st_ino,s.st_size,s.st_mtime_ns)==(p.stat().st_ino,p.stat().st_size,p.stat().st_mtime_ns)
        and (pin is None or sha(value)==pin),'metadata_pin_changed');return value
def load(pin,name):
    p=ROOT/pin[0];m=ModuleType(name);m.__file__=str(p);sys.modules[name]=m
    exec(compile(raw(p,pin[1],512*1024),str(p),'exec'),m.__dict__);return m
def write(path,value):
    p=Path(path);data=canonical(value);temporary=p.with_name(p.name+'.tmp')
    with temporary.open('wb') as stream:stream.write(data);stream.flush();os.fsync(stream.fileno())
    os.replace(temporary,p)
def host():
    class M(ctypes.Structure):_fields_=[('length',wintypes.DWORD),('load',wintypes.DWORD),('total',ctypes.c_ulonglong),('avail',ctypes.c_ulonglong),('page',ctypes.c_ulonglong),('availpage',ctypes.c_ulonglong),('virtual',ctypes.c_ulonglong),('availvirtual',ctypes.c_ulonglong),('extended',ctypes.c_ulonglong)]
    m=M();m.length=ctypes.sizeof(m);require(bool(ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m))),'host_memory_unknown')
    return {'available_bytes':m.avail,'physical_bytes':m.total,'memory_load_percent':m.load}

def cpu_predict_ast(source):
    """Only2device literals,1CUDA cache call and1post-image persistence hook."""
    tree=ast.parse(source);fn=next(v for v in tree.body if isinstance(v,ast.FunctionDef) and v.name=='predict')
    counts={'device':0,'cache':0,'image':0}
    class Cpu(ast.NodeTransformer):
        def visit_Constant(self,node):
            if node.value=='cuda':counts['device']+=1;return ast.copy_location(ast.Constant('cpu'),node)
            return node
        def visit_Expr(self,node):
            if ast.unparse(node)=='torch.cuda.empty_cache()':counts['cache']+=1;return ast.copy_location(ast.Pass(),node)
            return self.generic_visit(node)
        def visit_Assign(self,node):
            if any(isinstance(t,ast.Subscript) and isinstance(t.value,ast.Name) and t.value.id=='predictions' for t in node.targets):
                counts['image']+=1
                return [self.generic_visit(node),*ast.parse("save_image(sample,predictions[sample['sample_id']])").body]
            return self.generic_visit(node)
    fn=Cpu().visit(fn);require(counts=={'device':2,'cache':1,'image':1},'exact_frozen_predict_adapter_sites')
    return ast.fix_missing_locations(ast.Module(body=[fn],type_ignores=[]))

def prepare():
    proof=json.loads(raw(ROOT/SNAPSHOT[0],SNAPSHOT[1]));cohort=json.loads(raw(ROOT/COHORT[0],COHORT[1]));runtime=json.loads(raw(ROOT/RUNTIME[0],RUNTIME[1]))
    require(proof['checkpoint_payload_sha256']==PAYLOAD and proof['updates']==1900 and proof['committed_exposures']==30100
        and cohort['membership_sha256']=='341d464d9b8c6b4bcf59410dc986be522ec44b872bded8cee051854bd57f7bb2','fixed1900_and32_required')
    require(len(cohort['sample_ids'])==32 and sha(canonical(sorted(cohort['sample_ids'])))==cohort['membership_sha256'],'cohort_changed')
    for pin in (A5,IO,HELPER,POLICY,NATIVE,ASSETS,INVENTORY,GEOMETRY,*SCORING):raw(ROOT/pin[0],pin[1],512*1024)
    cpu_predict_ast(raw(ROOT/A5[0],A5[1],512*1024))
    python=Path(runtime['base_python_root'])/'python.exe';p=next(v for v in runtime['base_python_files'] if v['path']=='python.exe')
    raw(python,p['sha256'],512*1024)
    folder=Path(proof['independent_training_folder']);metadata={}
    for v in proof['files']:
        path=folder/v['relative'];s=path.stat();require(list((s.st_dev,s.st_ino,s.st_nlink,s.st_size,s.st_mtime_ns))==v['independent_copy_identity'],'snapshot_identity_changed')
        if path.suffix!='.pth':metadata[v['relative']]=json.loads(raw(path,v['sha256'],16384))
    assets=json.loads(raw(ROOT/ASSETS[0],ASSETS[1]));receipt=next(v for k,v in metadata.items() if k.endswith('.receipt.json'))
    require(receipt['publication_source_sha256']==IO[1] and receipt['sha256']==PAYLOAD,'qualified1900_publisher_required')
    return {'snapshot':proof,'cohort':cohort,'runtime':runtime,'python':python,'folder':folder,'metadata':metadata,'assets':assets,'policy':json.loads(raw(ROOT/POLICY[0],POLICY[1]))}

def own_controls(child,mask):
    k=child.api.kernel
    for name,args,ret in [('SetProcessAffinityMask',[wintypes.HANDLE,ctypes.c_size_t],wintypes.BOOL),('GetProcessAffinityMask',[wintypes.HANDLE,ctypes.POINTER(ctypes.c_size_t),ctypes.POINTER(ctypes.c_size_t)],wintypes.BOOL),('SetPriorityClass',[wintypes.HANDLE,wintypes.DWORD],wintypes.BOOL),('GetPriorityClass',[wintypes.HANDLE],wintypes.DWORD)]:
        getattr(k,name).argtypes=args;getattr(k,name).restype=ret
    child.api.checked(k.SetProcessAffinityMask(child.process,mask));child.api.checked(k.SetPriorityClass(child.process,0x4000))
    current=ctypes.c_size_t();system=ctypes.c_size_t();child.api.checked(k.GetProcessAffinityMask(child.process,ctypes.byref(current),ctypes.byref(system)))
    require(current.value==mask and mask.bit_count()==16 and k.GetPriorityClass(child.process)==0x4000,'actual_sixteen_CPU_controls_required')
    return {'cpu_affinity_mask':mask,'cpu_count':16,'priority_class':'BELOW_NORMAL','priority_class_value':0x4000}

def cpu_native(owner):
    require(bool(os.name=='nt' and os.environ.get('CUDA_VISIBLE_DEVICES')=='-1' and sys.flags.isolated and sys.flags.no_site),'isolated_CPU_only_environment_required')
    native=sys.modules.get('_CPU32_pinned_native') or load(NATIVE,'_CPU32_pinned_native')
    api=native._WindowsApi();k=api.kernel;current=k.GetCurrentProcess()
    require(os.getpid()==owner['pid'] and api.owner_sid(current)==owner['owner_sid'],'actual_owned_worker_required')
    start,end,kernel,user=(wintypes.FILETIME() for _ in range(4));api.checked(k.GetProcessTimes(current,ctypes.byref(start),ctypes.byref(end),ctypes.byref(kernel),ctypes.byref(user)))
    require(((start.dwHighDateTime<<32)|start.dwLowDateTime)==owner['process_created_filetime'],'worker_start_changed')
    proxy=SimpleNamespace(api=api,process=current);own_controls(proxy,owner['cpu_affinity_mask'])
    inside=wintypes.BOOL();api.checked(k.IsProcessInJob(current,None,ctypes.byref(inside)));require(bool(inside.value),'owned_Windows_Job_required')
    require(host()['available_bytes']>=RESERVE,'host_reserve_low')

def owned_worker(path):
    require(Path(path)==Path.cwd()/'manifest.json','owned_manifest_only');m=json.loads(raw(path));require(m['source_sha256']==sha(Path(__file__).read_bytes()),'actual_source_changed')
    sys.path.insert(0,str(ROOT));cpu_native(m['owner']);context=prepare();cwd=Path.cwd();started=time.monotonic()
    env=Path(context['runtime']['environment']);sys.path.insert(0,str(env/'Lib/site-packages'));sys.path.insert(0,str(ROOT/'runtime/dfine-windows-assets-v1/code'))
    helper=load(HELPER,'_CPU32_fixed_FD_helper');io=load(IO,'_CPU32_fixed_checkpoint_IO')
    # Reuse frozen stable-FD reader and publication resolver. No whole runtime
    # scan is repeated; the completed1900 environment qualification is retained.
    last_check=[0.]
    def monitor_sample():
        now=time.monotonic()
        if now-last_check[0]>=1:cpu_native(m['owner']);last_check[0]=now
    monitor=SimpleNamespace(sample=monitor_sample)
    c=SimpleNamespace(LIMIT=2*1024**3,RATE=256*1024**2,parse=json.loads,
        bounded_raw=lambda path,pin=None,limit=16384:raw(path,pin,limit),record=lambda path,data:{'path':str(path),'sha256':sha(data),'bytes':len(data)})
    files=helper.Files(c,monitor,m['owner']['owner_sid'],[cwd,context['folder'],env,ROOT/'runtime/dfine-windows-assets-v1'])
    receipt=next(v for k,v in context['metadata'].items() if k.endswith('.receipt.json'))
    pub=io.Publication(files,output=cwd/'never-training-output',readable_folders=[context['folder']],binding=receipt['binding'],
        publisher_sha256=IO[1],registered_publishers={IO[1]},monitor=monitor)
    pub.resolve(context['folder']/'latest.checkpoint.json',expected_binding=receipt['binding'],expected_settings_sha256=receipt['settings_sha256'],verify_payload=True)
    a5=load(A5,'_CPU32_frozen_A5');original_import=a5._import_runtime;photo=a5._photo;timing={'start':None,'completed':0};bootstrap={}
    def imports(assets):
        torch,vision,classes=original_import(assets);torch.set_num_threads(16);torch.set_num_interop_threads(1)
        require(torch.__version__=='2.9.1+cu128' and vision.__version__=='0.24.1+cu128' and not torch.cuda.is_initialized()
            and not torch.is_autocast_enabled('cpu') and Path(torch.__file__).is_relative_to(env/'Lib/site-packages')
            and Path(vision.__file__).is_relative_to(env/'Lib/site-packages'),'registered_CPU_FP32_runtime_required')
        def no_cuda(*args,**kwargs):raise ValueError('dfine1900_CPU32_CUDA_initialization_forbidden')
        torch.cuda.init=torch.cuda._lazy_init=no_cuda;bootstrap['torch']=torch
        capture=SimpleNamespace(append=lambda value:require(value['updates']==1900 and value['committed_exposures']==30100
            and value['cursor']=={'epoch':30,'index':160} and value['binding']==receipt['binding'],'actual1900_payload_metadata_required'))
        return io.TorchLoadProxy(torch,files,capture),vision,classes
    def photograph(sample):timing['start']=time.monotonic();return photo(sample)
    def save_image(sample,prediction):
        cpu_native(m['owner']);now=time.monotonic();timing['completed']+=1
        key={'checkpoint_sha256':PAYLOAD,'inference_policy_sha256':POLICY[1],'image_sha256':sample['image_sha256'],
            'candidate_source_sha256':m['source_sha256'],'device':'cpu','backend':'pytorch_CPU16_affinity4to19','precision':'FP32',
            'runtime_manifest_sha256':RUNTIME[1],'actual_torch_version':bootstrap['torch'].__version__,
            'actual_torch_source_path':str(bootstrap['torch'].__file__),'frozen_A5_sha256':A5[1],
            'frozen_geometry_sha256':GEOMETRY[1],'CPU_threads':16,'preprocessing':'A5_native1024_stride512'}
        value={'schema_version':1,'cache_key':key,'cache_key_sha256':sha(canonical(key)),'sample_id':sample['sample_id'],
            'prediction':prediction,'image_seconds':now-timing['start'],'worker_elapsed_seconds':now-started,
            'initialization_seconds':timing['start']-started if timing['completed']==1 else None,'completed_images':timing['completed'],
            'CPU_only':True,'CUDA_initialized':bootstrap['torch'].cuda.is_initialized(),'partial_training_updates':1900,
            'not_reusable_for_GPU_or2520_without_separate_equivalence':True}
        target=cwd/'predictions-cache'/(sample['sample_id']+'.json');require(not target.exists(),'existing_cache_preserved');write(target,value)
        write(cwd/'progress.json',{'completed_images':timing['completed'],'last_cache':str(target),'last_image_seconds':value['image_seconds'],
            'elapsed_seconds':now-started,'first_image_included_in_fixed32':True,'total32_ETA_guaranteed':False,
            'observed_seconds_per_image_mean':(now-started-value['initialization_seconds']) if timing['completed']==1 else None,
            'first_image_based_remaining_seconds_estimate':31*value['image_seconds'] if timing['completed']==1 else None})
    def qualified_assets(path):
        require(Path(path)==ROOT/ASSETS[0],'fixed_assets_required')
        for pin in (ASSETS,INVENTORY,A5,GEOMETRY):raw(ROOT/pin[0],pin[1],512*1024)
        import mnc_harness.dfine_training as actual_geometry
        require(Path(actual_geometry.__file__).resolve()==ROOT/GEOMETRY[0],'actual_frozen_geometry_module_required')
        return context['assets']
    # Source tree/official initial weights and full environment were already
    # qualified by the retained1900 TRAIN receipt. Do not hash them all again.
    # Exact entry/geometry/asset/inventory metadata and actual loaded module
    # origins are checked here; this is explicitly a CPU screen.
    a5._verify_assets=qualified_assets
    a5._import_runtime=imports;a5._photo=photograph;a5.file_hash=files.hash;a5._published_training_payload=pub.published
    a5._runtime_environment=lambda device:cpu_native(m['owner']) if device=='cpu' else require(False,'CPU_device_only')
    a5.save_image=save_image
    exec(compile(cpu_predict_ast(raw(ROOT/A5[0],A5[1],512*1024)),str(ROOT/A5[0]),'exec'),a5.__dict__)
    args=SimpleNamespace(assets=ROOT/'runtime/dfine-windows-assets-v1/assets.json',request=cwd/'request.json',
        checkpoint=context['folder']/next(v['relative'] for v in context['snapshot']['files'] if v['relative'].endswith('.pth')),
        checkpoint_sha256=PAYLOAD,device='cpu',output=cwd/'predictions.json')
    require(a5.predict(args)==0 and timing['completed']==32 and not bootstrap['torch'].cuda.is_initialized(),'complete_CPU32_required')
    write(cwd/'worker-result.json',{'state':'CPU32_predictions_complete_pending_parent_cleanup_and_scoring','completed_images':32,
        'checkpoint_sha256':PAYLOAD,'policy_sha256':POLICY[1],'CPU_only':True,'CUDA_initialized':False,'training_updates':1900,
        'runtime_full_audit_reused_not_repeated':True,'CPU_CUDA_bit_identity_claimed':False,'elapsed_seconds':time.monotonic()-started})
    return 0

def execute():
    context=prepare();require(host()['available_bytes']>=MEMORY+RESERVE,'CPU_Job_plus_host_reserve_required')
    sys.path.insert(0,str(ROOT));from mnc_harness.process_runner import _WindowsJob,CpuWorkerExecutor
    from mnc_harness import local_gpu_job as members
    from mnc_harness.development_data import DevelopmentDataPolicy,load_development_dataset,_opaque_id
    STAGE.mkdir(parents=True,exist_ok=True);QA.mkdir(parents=True,exist_ok=True)
    import msvcrt
    with (STAGE/'evaluation.lock').open('a+b') as lock:
        if lock.tell()==0:lock.write(b'0');lock.flush()
        lock.seek(0);msvcrt.locking(lock.fileno(),msvcrt.LK_NBLCK,1)
        require(not (STAGE/'run.json').exists(),'existing_attempt_preserved_no_duplicate')
        job=str(uuid4());cwd=STAGE/job;cwd.mkdir();(cwd/'predictions-cache').mkdir();(cwd/'images').mkdir()
        dataset=load_development_dataset(ROOT/DATASET[0],policy=DevelopmentDataPolicy(allow_provisional_grouping=True));require(dataset.manifest_sha256==DATASET[1],'fixed_dataset_required')
        descriptors={v.sample_id:v for v in dataset.model_inputs('DEV')};records={_opaque_id(dataset.manifest.dataset_id,v.sample_id):v for v in dataset.records};rows=[]
        for identity in context['cohort']['sample_ids']:
            descriptor=descriptors[identity];data=dataset.read_model_image(identity);target=cwd/'images'/(identity+'.image');target.write_bytes(data)
            rows.append({'sample_id':identity,'image_path':str(target),'image_sha256':descriptor.image_sha256,
                'decoded_pixel_sha256':records[identity].decoded_pixel_sha256,'width':descriptor.width,'height':descriptor.height})
        request={'schema_version':1,'role':'DEV_INPUTS_ONLY','samples':rows};write(cwd/'request.json',request)
        receipt={'state':'starting','job_id':job,'cwd':str(cwd),'device':'cpu','checkpoint_sha256':PAYLOAD,'policy_sha256':POLICY[1],
            'source_sha256':sha(Path(__file__).read_bytes()),'host_before':host(),'partial_training_updates':1900,'cleanup_verified':False,
            'no_TRAIN_metadata_or_source_or_waiter_changed':True,'new_GPU_or_SSH':False};write(STAGE/'run.json',receipt)
        child=None;started=time.monotonic();history={};error=None
        try:
            require(host()['available_bytes']>=MEMORY+RESERVE,'fresh_CPU_memory_admission_required')
            child=_WindowsJob();env=CpuWorkerExecutor(cwd,max_cpu_threads=16)._environment(cwd)
            child.start([str(context['python']),'-I','-S','-B',str(Path(__file__).resolve()),'--owned-worker',str(cwd/'manifest.json')],env,cwd,8192)
            mask=0xFFFF0;require(os.cpu_count()>=24,'CPU16_profile_requires_24logical_layout');controls=own_controls(child,mask);receipt.update(child.evidence,controls=controls)
            owner={**child.evidence,**controls};write(cwd/'manifest.json',{'source_sha256':receipt['source_sha256'],'owner':owner})
            members.remember_members(history,members.observe_job_members(child));child.resume();write(STAGE/'run.json',{**receipt,'state':'running'})
            while child.poll() is None:
                require(time.monotonic()-started<=WALL,'CPU_screen_wall_budget_reached')
                require(host()['available_bytes']>=RESERVE,'CPU_host_reserve_low_stop_ours')
                members.remember_members(history,members.observe_job_members(child));time.sleep(.5)
            receipt['exit_code']=child.poll();require(receipt['exit_code']==0,'CPU_worker_failed');receipt['state']='predictions_completed_pending_cleanup'
        except BaseException as failure:error=type(failure).__name__;receipt.update(state='held_or_failed_not_model_performance',error_type=error,error_code=str(failure) if type(failure)is ValueError else None)
        finally:
            if child is not None:
                try:receipt.update(child.cleanup())
                except BaseException as failure:
                    error=type(failure).__name__;receipt.update(state='cleanup_unverified_no_scoring',cleanup_verified=False,remaining_processes=None,cleanup_error_type=error)
            else:receipt.update(cleanup_verified=True,remaining_processes=0)
            receipt.update(elapsed_seconds=time.monotonic()-started,observed_owned_members=[v.value() for _,v in sorted(history.items())],host_after=host())
            write(STAGE/'run.json',receipt);write(QA/(job+'-receipt.json'),receipt)
        if error is not None:return receipt
        require(receipt['cleanup_verified'] is True and receipt['remaining_processes']==0,'cleanup_before_GT_scoring_required')
        from mnc_harness import dfine_evaluation as scorer
        from mnc_harness.comparison import evaluate_development_predictions
        result=json.loads(raw(cwd/'predictions.json',limit=64*1024**2))
        # Frozen Windows contract exposes exactly the existing raw→scorer field projection.
        contract=load(('mnc_harness/dfine_windows_evaluation_v5.py','2ec14090c02441acce4674c4279b2e1d6adad6c04c06d82c3b0517a481ada900'),'_CPU32_frozen_scoring_projection')
        projection=contract.scoring_projection(canonical(result),PAYLOAD);selected=set(context['cohort']['sample_ids']);labels=tuple(v for v in dataset.trusted_labels('DEV') if v.sample_id in selected)
        require((len(labels),sum(v.is_defect for v in labels),sum(len(v.boxes) for v in labels))==(32,12,20),'same32_GT_denominators')
        view=SimpleNamespace(manifest=dataset.manifest,manifest_sha256=dataset.manifest_sha256,trusted_labels=lambda role:labels if role=='DEV' else ())
        metrics={}
        for name,cap in [('native_policy',False),('common_top5',True)]:
            predictions=scorer.predictions_from_dfine_result(projection,request,context['policy'],common_top5=cap)
            metrics[name]=evaluate_development_predictions(view,predictions,iou_threshold=.5)
        final={'schema_version':1,'state':'partial1900_CPU32_scored_after_owned_cleanup','job_id':job,'checkpoint_sha256':PAYLOAD,
            'policy_sha256':POLICY[1],'membership_sha256':context['cohort']['membership_sha256'],'metrics':metrics,'device':'cpu',
            'partial_TRAIN':{'updates':1900,'committed_exposures':30100,'epoch':30,'cursor_index':160,'target2520_complete':False},
            'cache_reusable_for_same1900_policy157_extension':True,'cache_must_not_mix_with2520':True,'confidence':None,
            'screen32_only_not_final_model_selection':True,'factory_qualified':False,'receipt':{'path':str(QA/(job+'-receipt.json')),'sha256':sha(canonical(receipt))}}
        write(QA/(job+'-metrics.json'),final);return final

def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__);mode=parser.add_mutually_exclusive_group();mode.add_argument('--prepare-only',action='store_true');mode.add_argument('--execute',action='store_true');mode.add_argument('--owned-worker',type=Path);args=parser.parse_args(argv)
    if args.owned_worker:
        try:return owned_worker(args.owned_worker)
        except BaseException as error:
            write(Path.cwd()/'failure.json',{'error_type':type(error).__name__,'error_code':str(error) if type(error)is ValueError else None,'CPU_only':True});return 1
    if args.execute:value=execute()
    elif args.prepare_only:
        context=prepare();value={'state':'inert_CPU32_metadata_ready','host':host(),'snapshot':str(context['folder']),'source_sha256':sha(Path(__file__).read_bytes()),'CPU_Job_memory_bytes':MEMORY,'CPU_threads':16,'model_or_GPU_started':False}
    else:value={'state':'not_executed','model_or_GPU_started':False}
    print(json.dumps(value if not args.execute else {k:value.get(k) for k in ('state','job_id','cleanup_verified','error_type','error_code')}))
    return 0 if not args.execute or value.get('state')=='partial1900_CPU32_scored_after_owned_cleanup' else 1
if __name__=='__main__':raise SystemExit(main())
