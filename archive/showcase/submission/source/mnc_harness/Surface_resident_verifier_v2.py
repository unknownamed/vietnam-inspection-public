"""Separate warm proof verification; original cold result verifier is never weakened."""
from pathlib import Path
from copy import deepcopy
import json,math,io,os,stat,hashlib
from .Surface_resident_contract_v1 import *
from .Surface_resident_parent_v1 import ROOT,QA,checked,pin,path
from .dino7b_surface_location_engine_v1 import signed_components

def verify_live_proof(proof,prepared,session):
    spec=prepared['spec'];profile=prepared['profile']
    validate_session(session)
    require(prepared['manifest']==session and prepared['freeze']==session['Root_static_authorization']
        and proof['purpose']==SCOPE and proof['session_id']==session['session_id'] and proof['job_id']==spec['job_id']
        and proof['profile_sha256']==spec['command']['quiescence_profile_pin'][1] and proof['backbone_load_count']==1,'same_frozen_loaded_session')
    require(proof['policy_sha256']==profile['policy_sha256'] and proof['guardian_sha256']==spec['guardian_sha256']
        and proof['runtime_identity_reverified']is True and proof['readonly_sources_reverified']is True
        and proof['resource_cleanup_verified']is False and proof['runtime_postexit_verified']is None
        and proof['no_more_GPU_launches']is False and proof['resident_idle_release']['stage']=='resident_idle'
        and proof['live_sample']['host_and_kernel_protection_verified']is True,'strict_resident_guardian_proof')
    binding=proof['resident_idle_release']['binding']
    require(binding['job_id']==spec['job_id'] and binding['gpu_uuid']==spec['gpu_uuid']
        and binding['policy_sha256']==profile['policy_sha256']
        and binding['worker']=={k:proof['worker'][k]for k in ('pid','uid','start_ticks','pgid')}
        and binding['guardian_key']==[proof['guardian'][k]for k in ('pid','uid','start_ticks')]
        and proof['worker']['pgid']==proof['worker']['pid'],'exact_release_runtime_owner_binding')
    for key in ('worker','guardian'):
        identity=proof[key];require(identity['uid']==1015 and identity['cwd']==spec['cwd'] and identity['pid']>0 and identity['pgid']>0 and identity['start_ticks']>0,'exact_live_owner_key')
    require(proof['worker']['cgroup']==proof['guardian']['cgroup'] and proof['worker']['cgroup'].endswith('/mnc-harness-'+spec['job_id']+'.service'),'same_exact_unit_cgroup')
    return proof

def verify_session_ready(ready,worker,prepared,session):
    require(ready['state']=='session_loaded_qualified_resident_idle','loaded_ready_kind')
    verify_live_proof(ready,prepared,session)
    value=checked(worker['local'])
    require(worker['remote']==ready['worker_ready'] and worker['transfer']['FD_before']==worker['transfer']['FD_after']
        and worker['local']['sha256']==worker['remote']['sha256'] and worker['local']['bytes']==worker['remote']['bytes']
        and value['binding']==ready['resident_idle_release']['binding'] and value['backbone_load_count']==1
        and value['session_id']==session['session_id'] and value['job_id']==prepared['spec']['job_id']
        and type(value['cuda_memory_allocated_bytes'])is int and value['cuda_memory_allocated_bytes']>0,'actual_once_load_not_metadata_assumption')
    return ready


def _stable_original_image_bytes(value, expected):
    """Exact local source only; stable same-API identities and path/FD file join."""
    p=Path(value)
    require(p.is_absolute() and '..' not in p.parts and p.resolve().is_relative_to(ROOT),
            'image_join_workspace_path')
    for parent in (p,*p.parents):
        if parent==ROOT.parent:break
        require(not parent.is_symlink() and not parent.is_junction(),'image_join_no_alias')
    def stable(s):
        return (s.st_dev,s.st_ino,s.st_mode,s.st_nlink,s.st_size,s.st_mtime_ns,s.st_ctime_ns,
                getattr(s,'st_file_attributes',0))
    def joined(s):return (s.st_dev,s.st_ino,stat.S_IFMT(s.st_mode),s.st_nlink,s.st_size,s.st_mtime_ns)
    before=p.lstat()
    require(stat.S_ISREG(before.st_mode) and before.st_nlink==1
            and not getattr(before,'st_file_attributes',0)&0x400
            and 0<before.st_size<=16*1024**2,'image_join_regular_bounded')
    with p.open('rb') as stream:
        first=os.fstat(stream.fileno())
        require(joined(before)==joined(first),'image_join_open_FD')
        raw=stream.read(16*1024**2+1)
        last=os.fstat(stream.fileno())
    after=p.lstat()
    require(stable(first)==stable(last) and stable(before)==stable(after)
            and joined(last)==joined(after) and len(raw)==expected['bytes']
            and hashlib.sha256(raw).hexdigest()==expected['sha256'],'image_join_FD_SHA')
    return raw


def _snapshot_store_join(value, authority, broker, request, image_path):
    """Broker snapshot and journal original are distinct files with exact same pixels."""
    registration=checked(authority);frozen=checked(value['query_freeze']);b=checked(broker)
    require(frozen['static_registration']==authority and frozen['query_broker']==broker
            and value['request']['broker']==broker,'image_join_source_authority')
    rows={str(path(r['path'])):r for r in frozen['source_pins']}
    require(len(rows)==len(frozen['source_pins']),'image_join_unique_source_pins')
    for key in ('request','inputs','cohort'):
        require(rows.get(str(path(b[key]['path'])))==b[key],'image_join_broker_data_pins')
    require(rows.get(str(path(broker['path'])))==broker and checked(b['request'])==request,
            'image_join_original_request')
    inputs=checked(b['inputs']);cohort=checked(b['cohort'])
    require(len(inputs['samples'])==1 and inputs['cohort_sha256']==b['cohort']['sha256']
            and cohort['request']==b['request'] and cohort['request_sha256']==b['request_sha256']
            and cohort['image']==request['image'],'image_join_input_cohort_request')
    row=inputs['samples'][0]
    require(value['request']['input']==row and row['role']=='QUERY'
            and row['sample_id']==b['request_sha256']
            and {k:row[k] for k in request['image']}==request['image'],'image_join_original_image_metadata')
    snapshot=path(row['image_path']);original=path(image_path)
    require(snapshot==path(broker['path']).parent/'original.png'
            and original==path(registration['data_dir'])/'images'/(request['inspection_id']+'.png'),
            'image_join_two_exact_registered_paths')
    expected=rows.get(str(snapshot))
    require(type(expected)is dict and set(expected)=={'path','sha256','bytes'}
            and expected['sha256']==row['image_sha256']==request['image']['image_sha256'],
            'image_join_snapshot_source_pin')
    from PIL import Image
    for file in (snapshot,original):
        raw=_stable_original_image_bytes(file,expected)
        with Image.open(io.BytesIO(raw)) as image:
            require(image.format=='PNG' and image.mode=='RGB'
                    and image.size==(request['image']['width'],request['image']['height'])
                    and image.getexif().get(274,1)==1,'image_join_native_RGB')
            image.load()
            require(hashlib.sha256(('RGB:%dx%d:'%image.size).encode('ascii')+image.tobytes()).hexdigest()
                    ==request['image']['decoded_pixel_sha256'],'image_join_decoded_RGB')
    return True


def verify_query(receipt,*,authority,broker,request,image_path):
    value=checked(receipt);seq=value['request']['sequence'];owner=value['owner_session_id'];uuid(owner)
    require(value['state']=='complete_Surface_resident_query_quiescent_not_terminal' and value['authority']==authority
        and value['request']['broker']==broker and value['request']['request_sha256']==sha(canonical(request))
        and value['resource_cleanup_verified']is False and value['runtime_postexit_verified']is None
        and value['SSH_session_retained']is True and value['source_post_verified']is True,'live_request_not_cold_terminal')
    prepared=checked(value['prepared']);spec=prepared['spec'];profile=prepared['profile'];session=value['session_descriptor']
    require(prepared['freeze']==authority and session['Root_static_authorization']==authority
        and prepared['manifest']==session and session['session_id']==owner and value['job_id']==spec['job_id']
        and path(receipt['path'])==QA/owner/spec['job_id']/('qualified-query-%06d.json'%seq),'owned_request_receipt_namespace')
    require(_snapshot_store_join(value,authority,broker,request,image_path) is True
        and value['request']['input']['image_sha256']==request['image']['image_sha256']
        and value['request']['input']['decoded_pixel_sha256']==request['image']['decoded_pixel_sha256'],'exact_native_image')
    remote=value['remote_request'];validate_request(remote,session,cwd=spec['cwd'])
    require({k:v for k,v in remote.items()if k!='input'}=={k:v for k,v in value['request'].items()if k!='input'}
        and {k:v for k,v in remote['input'].items()if k!='image_path'}=={k:v for k,v in value['request']['input'].items()if k!='image_path'},'staged_path_only_transform')
    result=checked(value['result']['local']);proof=checked(value['live_proof']['local']);validate_result(result,session,remote)
    require(result['job_id']==spec['job_id'],'result_same_exact_job')
    for transfer in [value['result'],value['live_proof'],*value['maps']]:
        require(transfer['transfer']['FD_before']==transfer['transfer']['FD_after'] and transfer['local']['sha256']==transfer['remote']['sha256']
            and transfer['local']['bytes']==transfer['remote']['bytes'],'qualified_transfer_FD_SHA');checked(transfer['local'])
    require(proof['state']=='request_qualified_session_resident_idle' and proof['result']==value['result']['remote']
        and proof['job_id']==spec['job_id'] and proof['session_id']==owner and proof['ordinal']==seq-1
        and proof['request_id']==remote['request_id'] and proof['profile_sha256']==spec['command']['quiescence_profile_pin'][1],
        'exact_guardian_request_proof')
    verify_live_proof(proof,prepared,session)
    tiles=[]
    for i,t in enumerate(value['maps']):
        m=checked(t['local']);row=result['images'][i]
        require(t['remote']==row['patch_map'] and m['job_id']==spec['job_id'] and m['tile_index']==i and m['sample_id']==remote['request_sha256']
            and m['crop_xyxy']==GRID[i] and m['head_checkpoint_sha256']==HEAD_SHA and m['image_score']==row['image_score']
            and m['tile_decoded_pixel_sha256']==row['tile_decoded_pixel_sha256'] and m['patch_normalized_features_sha256']==row['patch_normalized_features_sha256'],'exact_map_origin_geometry')
        grid=m['patch_map'];require(len(grid)==64 and all(len(r)==64 and all(type(v)in(int,float) and math.isfinite(v)for v in r)for r in grid),'finite_original64grid');tiles.append(grid)
    score=max(x for tile in tiles for row in tile for x in row);require(score==result['image_score'],'raw_photo_MAX')
    return {'receipt':receipt,'result':result,'tiles':tiles,'locations':signed_components(tiles),'image_score':score,'owner_session_id':owner,'sequence':seq}
