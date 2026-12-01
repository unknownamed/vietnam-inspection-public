from copy import deepcopy
import json
import struct
import pytest

from mnc_harness import comparison_cache_packaging as p


def data():
    descriptors={'a'*64:{'sample_id':'a'*64,'image_sha256':'b'*64,'width':17,'height':9}}
    row={'image_sha256':'b'*64,'image_score':4.,'tile_scores':[4.]*63,'score_grid':[[0.,1.,2.],[3.,4.,0.]]}
    return descriptors,{'samples':{'a'*64:row}}


def test_pack_preserves_original_float32_bytes_without_new_inference(tmp_path):
    descriptors,source=data();raw=struct.pack('<6f',0,1,2,3,4,0)
    spool=tmp_path/'normal.f32';spool.write_bytes(raw)
    normal=list(p.from_normal_spool(spool,descriptors.values(),expected_sha256=p.digest(raw)))
    assert normal==list(p.from_raw_result(source,descriptors))==[('a'*64,raw)]
    packed=p.package_phase(tmp_path/'pack',role='TRAIN',descriptors=descriptors,grids=normal,
        bank_scopes={'a'*64:'own_support_excluded'},lineage_sha256='c'*64)
    assert packed.data.path.read_bytes()==raw
    value=json.loads(packed.index.path.read_bytes());assert value['data_sha256']==p.digest(raw)
    assert value['samples']['a'*64]['sha256']==p.digest(raw) and 'labels' not in value
    with pytest.raises(FileExistsError):p.package_phase(tmp_path/'pack',role='TRAIN',descriptors=descriptors,grids=normal,
        bank_scopes={'a'*64:'own_support_excluded'},lineage_sha256='c'*64)


@pytest.mark.parametrize('change',['image','tile','shape','nan','bool','labels'])
def test_raw_transformation_or_ground_truth_injection_rejects(change):
    descriptors,source=data();row=source['samples']['a'*64]
    if change=='image':row['image_sha256']='c'*64
    elif change=='tile':row['tile_scores'].pop()
    elif change=='shape':row['score_grid'][0].pop()
    elif change=='nan':row['score_grid'][0][0]=float('nan')
    elif change=='bool':row['score_grid'][0][0]=True
    else:row['is_defect']=True
    with pytest.raises(ValueError):list(p.from_raw_result(source,descriptors))


def test_incomplete_or_changed_spool_never_publishes_an_index(tmp_path):
    descriptors,source=data();output=tmp_path/'incomplete'
    with pytest.raises(ValueError):p.package_phase(output,role='DEV',descriptors=descriptors,grids=[],
        bank_scopes={'a'*64:'frozen_full_bank'},lineage_sha256='c'*64)
    assert not (output/'index.json').exists()
    spool=tmp_path/'raw.f32';spool.write_bytes(b'bad')
    with pytest.raises(ValueError):list(p.from_normal_spool(spool,descriptors.values(),expected_sha256='a'*64))
