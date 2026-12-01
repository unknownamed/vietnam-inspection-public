"""Reuse prior full-SHA-qualified 7B assets by retained Linux FD identity.

This module never imports ML, hashes the 27 GB weights, or authorizes a job.
The protected parent pins the completed CPU full-SHA receipt and separate
failed-capability exit evidence. No successful GPU capability is asserted. Each new
TRAIN chunk retains all nine no-follow FDs and checks their full stat identity
before and after use. Identity reuse is explicitly distinct from a new SHA pass.
"""
from __future__ import annotations
from contextlib import contextmanager
import hashlib
import os
from pathlib import Path,PurePosixPath
import re
import stat
from uuid import UUID

LOADER_SHA='2f5ce23511552718505b9e44c423a9fdd1d507914ff0b4cf3724966e4a1756d2'
BUNDLE_SHA='4508c20eb6aa1bafe317f25aed47569d9f1ae30f0b03434931644d9219d33c45'
PURPOSE='previous_CPU_full_SHA_official_7B_assets_identity_reuse_v2'
LAB_ROOT=PurePosixPath('/tmp/mnc-harness-1015')
UID=1015


def require(ok,code):
    if ok is not True:raise ValueError('DINO_7B_assets_'+code)


def sha(value):return type(value) is str and re.fullmatch('[0-9a-f]{64}',value) is not None


def stat_key(value):
    return [value.st_dev,value.st_ino,value.st_uid,value.st_mode,value.st_nlink,
            value.st_size,value.st_mtime_ns,value.st_ctime_ns]


def validate_previous(loader,proof):
    require(hashlib.sha256(Path(loader.__file__).read_bytes()).hexdigest()==LOADER_SHA
        and loader.WEIGHT_BUNDLE_SHA256==BUNDLE_SHA,'fixed_reviewed_loader_required')
    require(type(proof) is dict and set(proof)=={'schema_version','purpose','asset_dir','source_CPU_upload_report_sha256',
        'source_failed_capability_report_sha256','source_separate_cleanup_report_sha256','source_direct_TRAIN_readiness_sha256',
        'official_bundle_sha256','files','source_CPU_full_SHA_verified','prior_GPU_capability_qualified','new_full_weight_SHA_performed'}
        and type(proof['schema_version']) is int and proof['schema_version']==2 and proof['purpose']==PURPOSE
        and proof['official_bundle_sha256']==BUNDLE_SHA and proof['source_CPU_full_SHA_verified'] is True
        and proof['prior_GPU_capability_qualified'] is False and proof['new_full_weight_SHA_performed'] is False
        and all(sha(proof[k]) for k in ('source_CPU_upload_report_sha256','source_failed_capability_report_sha256',
            'source_separate_cleanup_report_sha256','source_direct_TRAIN_readiness_sha256')),'actual_CPU_full_SHA_and_separate_exit_receipts_required')
    root=PurePosixPath(proof['asset_dir'])
    require(root.is_absolute() and root.parent==LAB_ROOT and str(UUID(root.name))==root.name,'owned_original_receiver_root_required')
    require(type(proof['files']) is dict and set(proof['files'])==set(loader.FILES),'exact_official_nine_files_required')
    for name,(size,pin) in loader.FILES.items():
        row=proof['files'][name];identity=row.get('stat_key')
        require(set(row)=={'path','bytes','sha256','stat_key'} and row['path']==str(root/name)
            and type(row['bytes']) is int and (row['bytes'],row['sha256'])==(size,pin)
            and type(identity) is list and len(identity)==8 and all(type(v) is int for v in identity)
            and identity[2]==UID and stat.S_ISREG(identity[3]) and stat.S_IMODE(identity[3])==0o600
            and identity[4]==1 and identity[5]==size,'qualified_owned_file_receipt_required')
    return root


def current_identity(path,stream,expected):
    before=path.lstat();opened=os.fstat(stream.fileno())
    require(stat.S_ISREG(before.st_mode) and not stat.S_ISLNK(before.st_mode)
        and before.st_uid==UID and stat.S_IMODE(before.st_mode)==0o600 and before.st_nlink==1
        and stat_key(before)==stat_key(opened)==expected==stat_key(path.lstat()),'retained_FD_identity_changed')
    return before


@contextmanager
def retain_previous(loader,asset_dir,proof,*,monitor=lambda:None):
    validated=validate_previous(loader,proof);root=Path(str(validated))
    require(Path(asset_dir)==root,'same_qualified_asset_root_required')
    streams={};stats={}
    try:
        for path in (root,*root.parents):
            monitor();require(not stat.S_ISLNK(path.lstat().st_mode),'asset_parent_alias_forbidden')
        directory=root.lstat();require(stat.S_ISDIR(directory.st_mode) and directory.st_uid==UID
            and stat.S_IMODE(directory.st_mode)==0o700,'private_original_asset_root_required')
        for name in loader.FILES:
            monitor();path=root/name;expected=proof['files'][name]['stat_key'];before=path.lstat()
            require(stat_key(before)==expected,'qualified_named_asset_identity_changed')
            descriptor=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
            stream=os.fdopen(descriptor,'rb');streams[name]=stream
            stats[name]=current_identity(path,stream,expected)
        yield {'root':root,'streams':streams,'stats':stats,'before':proof['files'],
            'prior_full_SHA_proof':proof,'identity_reuse_not_new_full_SHA':True}
    finally:
        for stream in streams.values():stream.close()


def verify_after(loader,lease,*,monitor=lambda:None):
    proof=lease['prior_full_SHA_proof'];root=Path(str(validate_previous(loader,proof)))
    require(root==lease['root'] and set(lease['streams'])==set(loader.FILES),'same_open_nine_FDs_required')
    rows={}
    for name in loader.FILES:
        monitor();row=proof['files'][name]
        current_identity(root/name,lease['streams'][name],row['stat_key'])
        rows[name]=row
    return {'purpose':'retained_7B_TRAIN_asset_FD_identity_reuse_before_after_v1',
        'before':proof['files'],'after':rows,'same_open_FDs_retained':True,
        'source_full_SHA_proof':proof,'new_full_weight_SHA_performed':False,
        'identity_reuse_not_new_full_SHA':True,'model_asset_modified':False,
        'fresh_FD_fields':['device','inode','uid','mode','links','size','mtime_ns','ctime_ns']}
