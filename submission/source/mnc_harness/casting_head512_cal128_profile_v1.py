"""Casting512 이미지 head의 고정 메타데이터. import는 모델을 읽거나 실행하지 않는다."""
from __future__ import annotations
import hashlib,json,stat
from pathlib import Path
from .manual_roi import ModelBinding,digest

ROOT=Path(__file__).resolve().parents[1]
RECIPE=('configs/product/casting-head512-cal128-image-v1.recipe.json','b9d8f1386193487c0c9746cd6dff1da958f95791fc9e1a6414428b7a57111b8e')
MODEL='dinov3-7b-casting-TRAIN512-image-head200-cal128-v1'
SCOPE='dinov3_7B_Casting_native512_A512_head200_CAL128_image_query_v1'
FEATURE_RECIPE='FP32_L2_each_final1024_patch_then_mean_then_L2_4096'
BACKBONE='facebook/dinov3-vit7b16-pretrain-lvd1689m'
REVISION='b80367753773648a6793235ab9c65cdbb029506f'
WEIGHTS='4508c20eb6aa1bafe317f25aed47569d9f1ae30f0b03434931644d9219d33c45'
CHECKPOINT=('qa-output/casting-data-expansion-A512-v1/actual-CPU-head200-v1/head200/head-step200.pt','1010f24ae2d957a6eb2736d48a5bdb04c4ac1051d6d736a08fc975d7080f20e1')
RESULT=('qa-output/casting-data-expansion-A512-v1/actual-CPU-head200-v1/head200/result-v1.json','002e9b1c206f94f45f49fa42d8c30966b6610acca806ec5211b605c0458f0228')
QUAL=('qa-output/casting-A512-product-preparation-v1/closed-A512-head-qualification-v1.json','7a0ec7ff3b62d4aad0d4075cf83afd315311bf35c25b9cf8b88ed845c8595064')
HEAD_STATE='379192fd9ba2274edfc019f6166c987e1cf90b579957d69e92e07490de5822e1'
TRAIN_STATS='53534422ea14cb1c459e5ce7d8ab4fef42939ed3f95d1337ae5c288f8dfcb2b6'
TRAIN_MEMBERSHIP='18eb405615b37b967cb2a4240e516068926efd6cdd49ca11a5c7816eca82af59'
CUT=-2.891763687133789

def require(value,code):
    if value is not True:raise ValueError('casting_head200_CAL128_'+code)
def sha(raw):return hashlib.sha256(raw).hexdigest()
def is_sha(value):return type(value) is str and len(value)==64 and all(c in '0123456789abcdef' for c in value)
def read(path,expected=None,*,root=ROOT):
    p=Path(path);p=p if p.is_absolute() else root/p
    for item in (p,*p.parents):
        require(not item.is_symlink() and not (item.exists() and getattr(item.lstat(),'st_file_attributes',0)&0x400),'artifact_alias')
    before=p.lstat();require(stat.S_ISREG(before.st_mode) and before.st_nlink==1 and 0<before.st_size<=8*1024**2,'bounded_plain_artifact')
    raw=p.read_bytes();after=p.lstat()
    require((before.st_dev,before.st_ino,before.st_size,before.st_mtime_ns)==(after.st_dev,after.st_ino,after.st_size,after.st_mtime_ns)
        and (expected is None or sha(raw)==expected),'artifact_pin_changed')
    return raw
def doc(path,expected=None,*,root=ROOT):return json.loads(read(path,expected,root=root),parse_constant=lambda _:(_ for _ in ()).throw(ValueError('nonfinite_JSON')))

class CastingHeadCAL128Recipe:
    """선정 정책의 데이터 바인딩이며 실제 QUERY 실행 자격을 발급하지 않는다."""
    def __init__(self,*,catalog_sha256):
        require(is_sha(catalog_sha256),'catalog_pin_required');self.catalog_sha256=catalog_sha256
    def policy(self):return doc(*RECIPE)
    @property
    def binding(self):return ModelBinding(model_id=MODEL,model_sha256=CHECKPOINT[1],policy_sha256=digest(self.policy()),catalog_sha256=self.catalog_sha256)
    def verify_qualification(self):
        policy=self.policy();result=doc(*RESULT);proof=doc(*QUAL)
        read(*CHECKPOINT)
        require(result['state']=='complete_scored' and result['cutoff']==CUT and result['CAL_normal_count']==128
            and result['new_optimizer_updates']==result['optimizer_updates_completed']==200
            and result['model_state_SHA_after_training']==HEAD_STATE and result['TRAIN_only_standardizer_count']==512
            and result['cohort_sha256']==TRAIN_MEMBERSHIP,'fixed_A512_head_CAL_qualification')
        require(proof['head_checkpoint']['sha256']==CHECKPOINT[1] and proof['actual_CPU_result']['sha256']==RESULT[1]
            and proof['cutoff']==CUT and proof['TRAIN_count']==512 and proof['TRAIN_statistics_sha256']==TRAIN_STATS
            and proof['CPU_source_post_verified'] is True
            and proof['CPU_private_job_cleanup']=={'cleanup_verified':True,'remaining_processes':0},'closed_A512_qualification_proof')
        require(policy['head']['checkpoint_sha256']==CHECKPOINT[1] and policy['calibration']['cutoff']==CUT
            and policy['output']['localization'] is policy['output']['defect_type'] is policy['output']['confidence'] is None,'image_only_policy')
        return {'recipe_sha256':RECIPE[1],'result_sha256':RESULT[1],'qualification_sha256':QUAL[1],'checkpoint_sha256':CHECKPOINT[1],'head_state_sha256':HEAD_STATE,'TRAIN_statistics_sha256':TRAIN_STATS}
