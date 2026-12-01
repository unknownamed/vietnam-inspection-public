"""Metadata-only protections for one local NF4 probe; no backend imports."""
from pathlib import Path
import ctypes
import datetime
import hashlib
import json
import os
import subprocess
import time

ROOT = Path(__file__).resolve().parents[1]
QA = ROOT/'qa-output/local-7b-NF4-CAL128-adaptation-v1'
OUT = ROOT/'runtime/local-7b-NF4-CAL128-adaptation-v1'
FREEZE = QA/'Root-probe-source-freeze-v1.json'
PLAN = ROOT/'configs/product/local-7b-NF4-CAL128-adaptation-v1.plan.json'
REGISTRATION = ROOT/'qa-output/local-7b-int8-preparation-v1/private-runtime-registration-v1.json'
INPUT_IDENTITIES = QA/'critical-input-identities-v1.json'
GPU = 'GPU-00000000-0000-4000-8000-755f55d0b2f8'


def require(value, code):
    if value is not True:
        raise ValueError('owned_local_NF4_' + code)


def utc():
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def pin(path):
    path = Path(path).resolve()
    require(path.is_file() and not path.is_symlink() and path.stat().st_nlink == 1
            and 0 < path.stat().st_size <= 16*1024**2, 'bounded_plain_pin')
    raw = path.read_bytes()
    return {'path': str(path), 'sha256': hashlib.sha256(raw).hexdigest(), 'bytes': len(raw)}


def read(ref):
    require(pin(ref['path']) == ref, 'exact_pin')
    return json.loads(Path(ref['path']).read_text(encoding='utf-8'))


def save(path, value, *, replace=False):
    path = Path(path)
    temp = path.with_suffix(path.suffix+'.part') if replace else path
    with temp.open('x', encoding='utf-8') as handle:
        json.dump(value, handle, ensure_ascii=False, indent=2, allow_nan=False)
        handle.write('\n'); handle.flush(); os.fsync(handle.fileno())
    if replace:
        os.replace(temp, path)


def identity(path):
    path = Path(path)
    s = path.lstat()
    require(path.is_file() and not path.is_symlink() and s.st_nlink == 1, 'regular_identity')
    return [s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_nlink]


def load_contract(freeze_sha):
    ref = pin(FREEZE)
    require(ref['sha256'] == freeze_sha, 'Root_freeze_SHA')
    freeze = read(ref)
    require(freeze['review_state'] == 'Root_reviewed_frozen', 'Root_review')
    refs = {str(Path(x['path']).resolve()): x for x in freeze['source_pins']}
    required = [__file__, ROOT/'tools/run-owned-local-7b-NF4-CAL128-adaptation-v1.py',
        ROOT/'mnc_harness/local_7b_nf4_CAL128_v1.py', PLAN, REGISTRATION, INPUT_IDENTITIES,
        ROOT/'mnc_harness/process_runner.py', ROOT/'mnc_harness/__init__.py',
        ROOT/'mnc_harness/surface7b_continued400_transition_v1.py']
    require(all(str(Path(p).resolve()) in refs for p in required), 'minimum_source_closure')
    plan = read(refs[str(PLAN.resolve())])
    registration = read(refs[str(REGISTRATION.resolve())])
    asset = read(plan['asset_qualified_receipt'])
    target = read(registration['target_identity_manifest'])
    inputs = read(refs[str(INPUT_IDENTITIES.resolve())])
    require(plan['purpose'] == 'local_official_DINOv3_7B_NF4_original_CAL128_MAX_adaptation_v1'
        and plan['finite_budget']['new_7B_forwards'] == 128
        and plan['finite_budget']['optimizer_updates'] == 0, 'fixed_finite_contract')
    def check():
        require(not (QA/'STOP').exists(), 'STOP')
        for source in refs.values():
            require(pin(source['path']) == source, 'immutable_source')
        require(identity(registration['python_executable']['path']) == registration['python_executable']['identity'], 'Python_identity')
        for row in registration['critical_library_identities']:
            require(identity(row['path']) == row['identity'], 'critical_existing_library_identity')
        for row in target['files']:
            require(identity(Path(target['target'])/row['relative']) == row['identity'], 'installed_target_identity')
        require(sorted(str(p.relative_to(target['target'])).replace('\\', '/')
                       for p in Path(target['target']).rglob('*') if p.is_file()) ==
                sorted(x['relative'] for x in target['files']), 'no_added_target_library')
        for row in asset['completed_7B_files']:
            require(identity(row['path']) == row['identity'], 'original_asset_identity_no_weight_rehash')
        for row in inputs['inputs']:
            require(identity(row['pin']['path']) == row['identity'], 'closed_head_baseline_input_identity')
        require(Path(plan['original_assets']).resolve() == Path(asset['completed_7B_files'][0]['path']).parent.resolve(), 'same_official_asset_root')
        for inp in (plan['Casting_head']['qualification'],plan['reused_DEV160']['result'],plan['reused_DEV160']['completion']):
            read(inp)
    failed = read(plan["trigger_closed_INT8_failure"])
    require(failed["exit_code"] == 3221225477 and failed["cleanup_verified"] is True
        and failed["owned_GPU_cleanup_verified"] is True and failed["source_post_verified"] is True, "preserved_closed_INT8_trigger")
    cohort = read(plan['cohort'])
    require(cohort['CAL_normal_count']==128 and len(cohort['rows'])==128
        and all(x['role']=='CAL' and x['GT_image_defective'] is False for x in cohort['rows']), 'exact_original_CAL128')
    require(plan['threshold_rule']['cutoff']=='MAX of128 newlymeasuredsameNF4frozenheadlogits'
        and plan['threshold_rule']['DEV_used_for_threshold_selection'] is False,'predeclared_normal_only_MAX')
    prior = read(plan['same_backend_precedent']['completion'])
    require(prior['state'] == 'complete_owned_NF4_QUERY1_probe_not_deployment' and prior['exit_code'] == 0
        and prior['cleanup_verified'] is prior['owned_GPU_cleanup_verified'] is prior['source_post_verified'] is True,
        'closed_successful_NF4_before_wider_qualification')
    reused = read(plan['reused_DEV160']['completion'])
    require(reused['exit_code']==0 and reused['cleanup_verified'] is reused['owned_GPU_cleanup_verified'] is reused['source_post_verified'] is True,
        'closed_saved160_before_CAL_model')
    check()
    return ref, plan, registration, check



# Fixed, reviewed protection implementations are reused byte-for-byte.
from .local_7b_nf4_owned_v1 import (available_RAM,GPU_snapshot,own_GPU_absent,affinity_four,own_process_memory,
    configure_memory_notification,job_memory_info,BoundedStderrCapture,attach_parent_stderr)
