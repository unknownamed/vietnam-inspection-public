"""Casting512 이미지 head의 고정 메타데이터. import는 모델을 읽거나 실행하지 않는다."""
from __future__ import annotations
import hashlib,json,stat
from pathlib import Path
from .manual_roi import ModelBinding,digest

ROOT=Path(__file__).resolve().parents[1]
RECIPE=('configs/product/casting-head200-cal128-image-v1.recipe.json','ca4573b97d4306d85a12b352605e9f4eda1ffc24ae0d427b4e3d86aa2ddbee20')
MODEL='dinov3-7b-casting-image-head200-cal128-v1'
SCOPE='dinov3_7B_Casting_native512_head200_CAL128_image_query_v1'
FEATURE_RECIPE='FP32_L2_each_final1024_patch_then_mean_then_L2_4096'
BACKBONE='facebook/dinov3-vit7b16-pretrain-lvd1689m'
REVISION='b80367753773648a6793235ab9c65cdbb029506f'
WEIGHTS='4508c20eb6aa1bafe317f25aed47569d9f1ae30f0b03434931644d9219d33c45'
CHECKPOINT=('qa-output/dino7b-casting-train256-head200-v1/actual-head200-v1/head-step200.pt','52be815a684dd9631da92d82cec7eaa2858df312550b0fc4b2270c1fa85f30fb')
RESULT=('qa-output/dino-7B-casting-additional-cal64-feature-v2/actual-oncechain-v1/CPU-score/result-v1.json','7e2e350455beeeb0c9919c712cb3558c54d5bb5acc0fe2a5c37bd5a57234892a')
QUAL=('qa-output/dino7b-casting-cal128-head200-v1/Root-closed-actual-CAL128-qualification-v1.json','64677a8b58c3e06a363f1823666329e5c0fa6f2f501a36949338933dbe5c4631')
HEAD_STATE='e858b6771f8744852391f5f89e0770f246f97186ea276c3c5b6e74e6b8db6099'
TRAIN_STATS='24f113c22ed0914a95ed90e1e01b7e42023883b2e60b285bf1034cab996ad854'
TRAIN_MEMBERSHIP='3e44789c19c1e39ecb6799f3bb34001a301265f377f9c59e5773cfca44c74395'
CUT=-1.9374415874481201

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
        require(result['state']=='complete_scored' and result['cutoff']==CUT and result['normal_CAL_update'] is True
            and result['CAL_normal_count']==128 and result['new_CAL_images']==64 and result['new_optimizer_updates']==0
            and result['head_state_SHA_before']==result['head_state_SHA_after']==HEAD_STATE
            and result['TRAIN256_statistics_SHA']==TRAIN_STATS and result['TRAIN_only_standardizer_count']==256,'fixed_head_CAL_qualification')
        require(proof['CPU_pin_count']==11 and proof['head_checkpoint']['sha256']==CHECKPOINT[1]
            and proof['actual_CPU_result']['sha256']==RESULT[1] and proof['CAL128_max']==CUT
            and proof['normal_CAL_update'] is True and proof['CPU_private_job_cleanup']=={'cleanup_verified':True,'remaining_processes':0},'closed_qualification_proof')
        require(policy['head']['checkpoint_sha256']==CHECKPOINT[1] and policy['calibration']['cutoff']==CUT
            and policy['output']['localization'] is policy['output']['defect_type'] is policy['output']['confidence'] is None,'image_only_policy')
        return {'recipe_sha256':RECIPE[1],'result_sha256':RESULT[1],'qualification_sha256':QUAL[1],'checkpoint_sha256':CHECKPOINT[1],'head_state_sha256':HEAD_STATE,'TRAIN_statistics_sha256':TRAIN_STATS}
