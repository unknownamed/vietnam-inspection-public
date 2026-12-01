"""Unchanged R18 weights/policy, new-product exposed DEV; CPU inference only.

Semantic-mask localization is measured with rasterized predicted boxes. It is
not instance-box GT, defect-type prediction, factory accuracy or unused FINAL.
"""
from __future__ import annotations
import argparse,hashlib,json,math,os,sys,time
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
COHORT=('qa-output/cross-product-transfer-2026-10-17/mpdd-bracket-white32-v1.cohort.json','50adde4f5235168b334eb7a332caacd83a87df525d92e0ae5d9df2ffda56d713')
INTEGRITY=('qa-output/cross-product-transfer-2026-10-17/mpdd-bracket-white32-v1.selected-integrity.json','94f2624c1cbe0dfec4a71d99a8366d697d21d6eecd4ca2c1fb292a9905869a3f')
PLAN=('configs/comparison/cross-product-transfer-v1.plan.json','c27622fea7856651bdbbd386895dfe680322765f8606442fb1d6d2845052041d')
CANDIDATE=('configs/comparison/rtdetr-r18.json','f08477e19c04555bfb33ac17ee2ca9ccce56b2eb7835e9e932cd8aed9c52d2c2')
STAGE=ROOT/'runtime/cross-product-transfer/mpdd-white32-r18-v1'
QA=ROOT/'qa-output/cross-product-transfer-2026-10-17/r18-white32-v1'
PYTHON=ROOT/'runtime/environments/rtdetr-cpu/Scripts/python.exe'

def sha(raw):return hashlib.sha256(raw).hexdigest()
def canonical(value):return json.dumps(value,sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False).encode()
def require(ok,code):
    if ok is not True:raise ValueError('MPDD_R18_transfer_'+code)
def read(path,pin=None,limit=1024**2):
    p=Path(path);s=p.stat();require(p.is_file() and not p.is_symlink() and 0<s.st_size<=limit,'plain_bounded_file')
    raw=p.read_bytes();after=p.stat();require((s.st_ino,s.st_size,s.st_mtime_ns)==(after.st_ino,after.st_size,after.st_mtime_ns) and (pin is None or sha(raw)==pin),'source_changed');return raw
def write(path,value):
    with Path(path).open('xb') as f:f.write(canonical(value))
def prepare():
    cohort=json.loads(read(ROOT/COHORT[0],COHORT[1]));json.loads(read(ROOT/INTEGRITY[0],INTEGRITY[1]));plan=json.loads(read(ROOT/PLAN[0],PLAN[1]));candidate=json.loads(read(ROOT/CANDIDATE[0],CANDIDATE[1]))
    rows=cohort['members'];require(len(rows)==32 and len({r['sample_id'] for r in rows})==32 and sum(r['image_defective'] for r in rows)==16,'same_fixed16_positive16_normal')
    require(plan['role']=='exposed_cross_product_development_transfer' and candidate['kind']=='rtdetr_r18' and PYTHON.is_file(),'fixed_transfer_role_and_model')
    for pin in candidate['provenance']['comparison_implementation'].values():read(pin['path'],pin['sha256'],512*1024)
    return cohort,candidate

def raster_box(box,width,height):
    require(all(math.isfinite(v) for v in (box.x,box.y,box.width,box.height)),'finite_box')
    return (max(0,min(width,math.floor(box.x*width))),max(0,min(height,math.floor(box.y*height))),
        max(0,min(width,math.ceil((box.x+box.width)*width))),max(0,min(height,math.ceil((box.y+box.height)*height))))

def score_masks(cohort,predictions):
    from PIL import Image,ImageDraw,ImageChops
    counts={'tp':0,'fn':0,'fp':0,'tn':0};pixel={'tp':0,'fp':0,'fn':0};rows=[]
    for row in cohort['members']:
        identity=row['sample_id'];p=predictions[identity];require(p.error is None,'complete_predictions_required')
        truth=row['image_defective']
        if truth:counts['tp' if p.image_defective else 'fn']+=1
        else:counts['fp' if p.image_defective else 'tn']+=1
        if row['semantic_mask_path']:
            raw=read(row['semantic_mask_path'],row['semantic_mask_sha256'],4*1024**2)
            import io
            with Image.open(io.BytesIO(raw)) as image:require(image.size==(1024,1024),'fixed_native_mask_size');gt=image.convert('L').point(lambda v:255 if v else 0).convert('1')
        else:gt=Image.new('1',(1024,1024),0)
        predicted=Image.new('1',gt.size,0);draw=ImageDraw.Draw(predicted)
        for box in p.boxes:
            x0,y0,x1,y1=raster_box(box,*gt.size)
            if x1>x0 and y1>y0:draw.rectangle((x0,y0,x1-1,y1-1),fill=1)
        area=lambda image:image.convert('L').histogram()[255]
        intersection=area(ImageChops.logical_and(gt,predicted));g=area(gt);a=area(predicted);union=g+a-intersection
        require((g>0)==truth,'official_image_and_semantic_mask_agree')
        pixel['tp']+=intersection;pixel['fp']+=a-intersection;pixel['fn']+=g-intersection
        rows.append({'sample_id':identity,'official_defect_type':row['defect_type'],'predicted_defect_type':None,'GT_positive':truth,
            'image_positive':p.image_defective,'visible_box_count':len(p.boxes),'GT_pixels':g,'predicted_box_union_pixels':a,
            'intersection_pixels':intersection,'semantic_mask_IoU':intersection/union if union else None,'GT_pixel_coverage':intersection/g if g else None})
    positive=[r for r in rows if r['GT_positive']]
    return {'image_counts':counts,'image_recall':counts['tp']/16,'normal_image_FPR':counts['fp']/16,
        'semantic_localization':{'representation':'union_of_unchanged_policy_boxes_rasterized_to_native_supplier_mask_grid',
            'rasterization':'normalized_xywh_to_floor_min_ceil_max_clamped_half_open_rectangle_union',
            'positive_images':16,'mean_positive_mask_IoU':sum(r['semantic_mask_IoU'] for r in positive)/16,
            'pixel_counts':pixel,'pixel_precision':pixel['tp']/(pixel['tp']+pixel['fp']) if pixel['tp']+pixel['fp'] else None,
            'GT_pixel_recall':pixel['tp']/(pixel['tp']+pixel['fn']),'instance_box_precision_or_bbox_GT_claimed':False},'per_image':rows}

def execute():
    cohort,candidate=prepare();STAGE.mkdir(parents=True,exist_ok=True);QA.mkdir(parents=True,exist_ok=True)
    import msvcrt
    with (STAGE/'execution.lock').open('a+b') as lock:
        if lock.tell()==0:lock.write(b'0');lock.flush()
        lock.seek(0);msvcrt.locking(lock.fileno(),msvcrt.LK_NBLCK,1)
        require(not (STAGE/'attempt.json').exists(),'existing_attempt_preserved_no_duplicate')
        sys.path.insert(0,str(ROOT));from mnc_harness.process_runner import CpuWorkerExecutor
        from mnc_harness.comparison import predictions_from_result
        from PIL import Image
        import io
        folder=STAGE/'neutral-images';folder.mkdir();samples=[]
        for row in cohort['members']:
            raw=read(row['image_path'],row['image_sha256'],8*1024**2)
            with Image.open(io.BytesIO(raw)) as original:
                require(original.size==(1024,1024) and original.getexif().get(274,1)==1 and getattr(original,'n_frames',1)==1,'static_oriented_native_image')
                photo=original.convert('RGB');path=folder/(row['sample_id']+'.png');photo.save(path,format='PNG')
            samples.append({'sample_id':row['sample_id'],'image_path':str(path),'image_sha256':sha(path.read_bytes()),'image_width':1024,'image_height':1024})
        request={'schema_version':1,'device':'cpu','samples':samples};write(STAGE/'request.json',request)
        status={'state':'execution_requested','additional_TRAIN_updates':0,'source_sha256':sha(Path(__file__).read_bytes()),'cohort_sha256':COHORT[1],
            'candidate_config_sha256':CANDIDATE[1],'policy':candidate['policy'],'normal_bank_or_threshold_adaptation':False,
            'role':'exposed_cross_product_development_transfer','source_labels_supplied_to_model':False,'model_family_added':False}
        write(STAGE/'attempt.json',status);started=time.monotonic()
        executor=CpuWorkerExecutor(STAGE/'workers',python_executable=PYTHON,execution_enabled=True,timeout_seconds=900,memory_limit_mb=8192,
            max_output_bytes=8*1024**2,worker_module='mnc_harness.adapters.comparison_worker',module_search_paths=(ROOT,),max_cpu_threads=4)
        try:
            result=executor(request,candidate);write(QA/'raw-predictions.json',result)
            receipt=Path(executor.last_receipt_path);rv=json.loads(receipt.read_text(encoding='utf-8'))
            require(rv['cleanup_verified'] is True and rv['remaining_processes']==0,'owned_cleanup_before_GT_scoring')
            predictions=predictions_from_result(result,candidate,request);score=score_masks(cohort,predictions)
            final={**status,'state':'unchanged_R18_new_product_transfer_scored_after_cleanup','elapsed_seconds':time.monotonic()-started,
                'receipt':{'path':str(receipt),'sha256':sha(receipt.read_bytes())},'raw_predictions_sha256':sha(canonical(result)),
                'sample_membership_and_label_sha256':cohort['membership_and_label_sha256'],'metrics':score,
                'source_pixel_role':'official_TEST_exposed_development_transfer_not_unused_FINAL','factory_qualified':False,'all_product_support':False,
                'probability_calibration':None,'dataset_license':'CC-BY-NC-SA-4.0','commercial_rights_claimed':False}
            write(QA/'result.json',final);return {k:final[k] for k in ['state','elapsed_seconds','factory_qualified']}|{'image_counts':score['image_counts']}
        except BaseException as failure:
            write(QA/'failure.json',{'state':'failed_not_model_performance','error_type':type(failure).__name__,'elapsed_seconds':time.monotonic()-started,
                'receipt_path':str(executor.last_receipt_path) if executor.last_receipt_path else None,'new_TRAIN_updates':0})
            raise

def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__);g=p.add_mutually_exclusive_group();g.add_argument('--prepare-only',action='store_true');g.add_argument('--execute',action='store_true');a=p.parse_args(argv)
    if a.execute:value=execute()
    elif a.prepare_only:
        c,b=prepare();value={'state':'fixed_cohort_and_unchanged_candidate_metadata_ready','images':len(c['members']),'GPU_or_TRAIN_started':False}
    else:value={'state':'inert','GPU_or_TRAIN_started':False}
    print(json.dumps(value,ensure_ascii=False));return 0
if __name__=='__main__':raise SystemExit(main())
