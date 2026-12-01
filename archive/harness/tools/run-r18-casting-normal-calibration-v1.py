"""Saved1000 CAL64-normal-only image-cut adaptation; reuse retained TEST32 scores.

Inert unless --execute. No weight training, new TEST forwards or region/mask change.
"""
from __future__ import annotations
import argparse,hashlib,importlib.util,json,math,os,sys,time
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
QA=ROOT/'qa-output/r18-casting-normal-calibration-v1'
STAGE=ROOT/'runtime/r18-casting-normal-calibration-v1'
FREEZE=QA/'source-freeze.json'
COHORT=ROOT/'qa-output/r18-casting-normal-adaptation-v1/cohort.json'
FACTORY=(ROOT/'tools/run-r18-focus1000-development-operator-v1.py','680c053d576ed586b24d63ae96fb55c812392b6eb5d84a29b79c19232d7737e5')
SETUP=(ROOT/'qa-output/r18-focus1000-ROI-binding-v1/public-pilot-v1/setup.json','d3f88b880990aed44d30f7ffba9101fff35ab53e5ac7607700bcd6a3be85e947')
PILOT=(ROOT/'qa-output/r18-focus1000-ROI-binding-v1/public-pilot-v1/pilot-pin.json','769c15e9a9fa11e998464ddad02cd07d132a283c868aa3682dc134bba5640765')

def require(ok,code):
    if not ok:raise ValueError('Casting_CAL64_frozen1000_'+code)
def digest(path):
    h=hashlib.sha256()
    with Path(path).open('rb') as stream:
        for block in iter(lambda:stream.read(4*1024**2),b''):h.update(block)
    return h.hexdigest()
def canonical(value):return json.dumps(value,sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False).encode('utf-8')
def read(path,expected=None):
    path=Path(path);require(path.is_file() and not path.is_symlink() and path.stat().st_size<=2*1024**2,'plain_small_metadata')
    raw=path.read_bytes();require(expected is None or hashlib.sha256(raw).hexdigest()==expected,'metadata_pin_changed');return json.loads(raw)
def write(path,value):
    with Path(path).open('xb') as stream:stream.write(canonical(value))
def verify_sources(freeze):
    parent=freeze['parent'];require(Path(parent['path']).resolve()==Path(__file__).resolve()
        and digest(__file__)==parent['sha256'] and Path(__file__).stat().st_size==parent['bytes'],'parent_source_changed')
    require(Path(freeze['cohort']['path']).resolve()==COHORT and digest(COHORT)==freeze['cohort']['sha256'],'cohort_changed')
    for spec in freeze['source_pins']+freeze['retained_TEST_results']:
        path=Path(spec['path']);require(path.stat().st_size==spec['bytes'] and digest(path)==spec['sha256'],'selected_source_changed')

def prepare(freeze=None):
    freeze=read(FREEZE) if freeze is None else freeze
    require(freeze['schema_version']==1,'freeze_schema');verify_sources(freeze)
    cohort=read(COHORT,freeze['cohort']['sha256']);rows=cohort['members_by_role']['CAL']
    require(len(rows)==len({r['sample_id'] for r in rows})==64 and all(r['image_defective'] is False
        and r['image_width']==r['image_height']==r['width']==r['height']==512
        and r['official_folder_class']=='ok_front' for r in rows),'fixed64CAL_normal_original512')
    retained=[read(spec['path'],spec['sha256']) for spec in freeze['retained_TEST_results']]
    require(len(retained)==len({r['sample_id'] for r in retained})==32 and sum(r['GT_image_defective'] for r in retained)==16
        and {r['sample_id'] for r in rows}.isdisjoint(r['sample_id'] for r in retained),'CAL_TEST_disjoint16positive16normal')
    require({r['source_archive_member'] for r in rows}.isdisjoint(r['original_cohort_member']['source_archive_member'] for r in retained)
        and {r['sample_id'] for r in retained}=={r['sample_id'] for r in cohort['members_by_role']['DEV']}
        and len({r['decoded_RGB_pixel_sha256'] for r in rows})==64,'fixed_distinct_CAL_sources_exclude_exact_retained_DEV')
    for record in retained:
        raw=record['raw'];score=raw['detections'][0]['score'] if raw['detections'] else 0.
        require(record['cleanup_verified'] is True and record['remaining_owned_processes']==0
            and raw['device']=='cpu' and raw['fixed_tile_count']==1
            and raw['model_id']=='rtdetrv2-r18-focused1000-development'
            and raw['model_version']=='savedGPU1000-35bdcda122e0-fixed-a850df269151'
            and record['prediction']['image_score']==score,'same_retained1000_CPU_score_and_cleanup')
    require(digest(FACTORY[0])==FACTORY[1],'frozen_factory_source_changed')
    for path,pin in (SETUP,PILOT):read(path,pin)
    return freeze,cohort,rows,retained

def execute():
    require(os.name=='nt','owned_Windows_execution_only')
    freeze,cohort,rows,retained=prepare();QA.mkdir(parents=True,exist_ok=True);STAGE.mkdir(parents=True,exist_ok=True)
    import msvcrt
    with (STAGE/'execution.lock').open('a+b') as lock:
        if lock.tell()==0:lock.write(b'0');lock.flush()
        lock.seek(0);msvcrt.locking(lock.fileno(),msvcrt.LK_NBLCK,1)
        require(not (STAGE/'attempt.json').exists(),'existing_attempt_preserved_no_automatic_retry')
        began=time.monotonic();completed=[];attempted=0;last_failure=None
        status={'schema_version':1,'role':'normal_only_calibrated_exposed_DEV_package_comparison_not_pure_architecture_win','source_freeze_sha256':digest(FREEZE),
            'parent_sha256':freeze['parent']['sha256'],'cohort':freeze['cohort'],
            'cohort_canonical_sha256':hashlib.sha256(canonical(rows)).hexdigest(),
            'model_source_checkpoint_sha256':'35bdcda122e0d332d4cf641239d3c3c43e13c48fc01a413734238f3fdc444f42',
            'completed_GPU_updates_in_model':1000,'maximum_CPU_jobs':64,'maximum_native512_forwards':64,'maximum_wall_seconds':900,
            'TRAIN_updates':0,'normal_only_image_cut_adaptation':True,'new_TEST_forwards':0,'R18_reference_model_images':0,'labels_supplied_to_model':False,'mask_payloads_read':False,'source_GT_role':'source_folder_image_class_only',
            'score_semantics':'uncalibrated_model_ranking_not_defect_probability',
            'region_cut_changed':False,'region_policy_evaluated':False,'location_metrics':None,'location_unmeasured_reason':'Source provides image folder classes; no instance bbox or semantic GT is assigned.',
            'commercial_rights_claimed':False,'factory_qualified':False,'all_product_support':False}
        write(STAGE/'attempt.json',{**status,'state':'requested_once'})
        try:
            sys.path.insert(0,str(ROOT))
            definition=importlib.util.spec_from_file_location('saved1000_existing_operator_factory',FACTORY[0])
            factory=importlib.util.module_from_spec(definition);definition.loader.exec_module(factory)
            setup=read(*SETUP);pilot=read(*PILOT)
            engine=factory.engine(setup['engine_runtime'],pilot_receipt=pilot);engine.admission()
            from mnc_harness.adapters import rtdetr_focus1000_cpu_v1 as adapter
            from mnc_harness.rtdetr_roi_focus1000_v1 import pin
            require(engine.binding.model_sha256==status['model_source_checkpoint_sha256'],'actual_saved1000_binding')
            for row in rows:
                require(time.monotonic()-began+engine.executor.timeout_seconds+10<900,'remaining_wall_budget')
                image=Path(row['image_path']);require(digest(image)==row['image_sha256'],'cohort_image_changed')
                captured={};prior_receipt=engine.executor.last_receipt_path
                def call(request,manifest):
                    nonlocal attempted
                    attempted+=1;captured['request']=request
                    try:
                        raw=engine.executor(request,manifest);captured['raw']=raw;return raw
                    finally:
                        if engine.executor.last_receipt_path is not None and engine.executor.last_receipt_path!=prior_receipt:
                            captured['job']=pin(engine.executor.last_receipt_path)
                try:
                    prediction=adapter.RtdetrAdapter(engine.manifest,executor=call).predict(image,expected_size=(512,512))
                    engine._job(captured['job'],captured['request'],captured['raw'])
                    require(captured['raw']['image_sha256']==row['image_sha256']
                        and captured['raw']['fixed_tile_count']==1,'same_image_and1native_tile')
                except BaseException:
                    last_failure={'sample_id':row['sample_id'],'captured':captured,'cleanup_verified':None}
                    if captured.get('job'):
                        engine._job(captured['job'],captured['request'],None,successful=False);last_failure['cleanup_verified']=True
                    raise
                record={'sample_id':row['sample_id'],'image_sha256':row['image_sha256'],
                    'original_cohort_member':row,'GT_image_defective':row['image_defective'],
                    'prediction':prediction,'worker_request':captured['request'],'raw':captured['raw'],'job':captured['job'],
                    'cleanup_verified':True,'remaining_owned_processes':0}
                write(QA/f"image-{len(completed)+1:02d}.json",record);completed.append(record)
            require(attempted==len(completed)==64 and time.monotonic()-began<=900,'bounded_complete64_required')
            verify_sources(freeze)
            rank=math.ceil((len(completed)+1)*.98);require(rank==64,'predeclared_normal_only_rank64')
            cutoff=sorted(r['prediction']['image_score'] for r in completed)[rank-1]
            calibration={'normal_count':64,'rule':'ascending_rank_ceil((n+1)*0.98);positive_iff_score_strictly_greater_than_cut;ties_normal',
                'rank':rank,'image_cut':cutoff,'TEST_labels_used_to_choose_cut':False,'CAL_empirical_false_positives_by_construction':0}
            write(QA/'normal-only-image-cut.json',calibration)
            counts={'tp':0,'fn':0,'fp':0,'tn':0};original=dict(counts);test=[]
            for row in retained:
                score=row['prediction']['image_score'];positive=score>cutoff;truth=row['GT_image_defective']
                counts[('tp' if positive else 'fn') if truth else ('fp' if positive else 'tn')]+=1
                old=row['prediction']['image_defective'];original[('tp' if old else 'fn') if truth else ('fp' if old else 'tn')]+=1
                test.append({'sample_id':row['sample_id'],'image_score':score,'image_defective':positive,
                    'GT_image_defective':truth,'original_image_defective':old})
            final={**status,'state':'frozen1000_CAL64_image_cut_adaptation_and_cached_TEST32_complete','elapsed_seconds':time.monotonic()-began,
                'CPU_jobs':attempted,'native512_forwards':64,'source_pre_post_unchanged':True,'all_owned_cleanup_verified':True,'remaining_owned_processes':0,
                'calibration':calibration,
                'original_policy':engine.manifest['policy'],'original_TEST32_image_counts':original,'adapted_TEST32_image_counts':counts,
                'positive_denominator':16,'normal_denominator':16,'image_recall':counts['tp']/16,'normal_image_FPR':counts['fp']/16,
                'retained_TEST_results':freeze['retained_TEST_results'],'adapted_TEST32':test,'physical_or_session_independence_verified':False,
                'CAL_not_independent_performance_validation':True,'per_CAL_result_files':[f'image-{i+1:02d}.json' for i in range(64)]}
            write(QA/'result.json',final);return {key:final[key] for key in ('state','elapsed_seconds','adapted_TEST32_image_counts','CPU_jobs','native512_forwards')}
        except BaseException as error:
            write(QA/'failure.json',{**status,'state':'execution_failed_not_model_performance','error_type':type(error).__name__,
                'elapsed_seconds':time.monotonic()-began,'CPU_jobs_attempted':attempted,'completed_images':len(completed),
                'completed_native512_forwards':len(completed),
                'failed_job_native_forwards':None if last_failure else 0,'last_failure':last_failure})
            raise

def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--execute',action='store_true');args=parser.parse_args(argv)
    print(json.dumps(execute() if args.execute else {'state':'inert','ML_started':False},ensure_ascii=False));return 0
if __name__=='__main__':raise SystemExit(main())
