"""Publish only the fixed five-file immutable checkpoint transaction patch in an owned CPU job."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import signal
import stat
import sys
from types import ModuleType
from uuid import UUID

BASE = Path('/tmp/mnc-harness-1015')
ROOT = BASE / 'assets/dfine-transaction-v6'
PLAN_SHA = 'd57e6b334cefc59056c040790f848fadc125aeb6b63df7fa15e6765012e15df7'
PLAN_TOTAL_BYTES = 99728
PRIMITIVES_SHA = '26febd704ffd52fa1f332d3a52a4b0efea9172387886f762c0f114eb0362a22a'
PYTHON_SHA = 'a2f33a6e006989270f4340528eb61f8f97366e00a5d1b602ac8672ea44fc56ae'
WORKER_SHA = 'a5f6371291b8fd2758e13ffa64b8a3aa06252fc531915bd6c344c5578bf7ba9e'
ORIGINAL_RECEIPT_SHA = 'c5685ea2756167fbeb47cf10952f7841d28620f7467bb3df906ce8fdfcf307c6'
MEMBERS = ('code/mnc_harness/__init__.py', 'code/mnc_harness/adapters/__init__.py',
    'code/mnc_harness/adapters/dfine_worker.py', 'code/mnc_harness/dfine_training.py', 'assets.v6.json')


def load_primitives(cwd):
    path = cwd / 'finalize-lab-runtime-permissions.py'
    before = path.lstat()
    if not stat.S_ISREG(before.st_mode) or before.st_uid != 1015 or before.st_nlink != 1 or stat.S_IMODE(before.st_mode) != 0o600:
        raise ValueError('dfine_patch_dependency_owner_invalid')
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    with os.fdopen(fd, 'rb') as stream:
        opened = os.fstat(stream.fileno());raw = stream.read(256 * 1024);after = os.fstat(stream.fileno())
    key = lambda value: (value.st_dev, value.st_ino, value.st_uid, value.st_nlink, value.st_size, value.st_mtime_ns, value.st_ctime_ns)
    if any(key(value) != key(before) for value in (opened, after, path.lstat())) or hashlib.sha256(raw).hexdigest() != PRIMITIVES_SHA:
        raise ValueError('dfine_patch_dependency_changed')
    module = ModuleType('_dfine_transaction_patch_integrity');module.__file__ = str(path);sys.modules[module.__name__] = module
    exec(compile(raw, str(path), 'exec'), module.__dict__)
    return module


def publish(path, raw, helper):
    if path.exists() or path.is_symlink():
        if helper.read_bytes(path, limit=256*1024) != raw:
            raise ValueError('dfine_patch_unknown_existing_file_preserved')
        return
    temporary = path.with_name(path.name + '.new')
    fd = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, 'wb') as stream:
        stream.write(raw);stream.flush();os.fsync(stream.fileno())
    before = helper.checked(temporary)
    os.link(temporary, path, follow_symlinks=False)
    for candidate in (temporary, path):
        value = candidate.lstat()
        if (value.st_dev, value.st_ino, value.st_uid, value.st_nlink) != (before.st_dev, before.st_ino, 1015, 2):
            raise ValueError('dfine_patch_publication_identity_changed')
    temporary.unlink()
    if helper.read_bytes(path, limit=256*1024) != raw:
        raise ValueError('dfine_patch_publication_bytes_changed')


def system_python_hash(helper):
    path = Path(sys.executable).resolve()
    if path != Path('/usr/bin/python3.10'):
        raise ValueError('dfine_patch_fixed_system_python_required')
    before = helper.checked(path, private=False)
    if before.st_uid != 0 or before.st_mode & 0o022 or not 0 < before.st_size <= 8*1024**2:
        raise ValueError('dfine_patch_system_python_owner_invalid')
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, 'rb') as stream:
        opened = os.fstat(stream.fileno());raw = stream.read(8*1024**2 + 1);after = os.fstat(stream.fileno())
    if len(raw) > 8*1024**2 or any(helper.key(value) != helper.key(before)
            for value in (opened, after, helper.checked(path, private=False))):
        raise ValueError('dfine_patch_system_python_changed')
    return hashlib.sha256(raw).hexdigest()


def execute(args):
    if PLAN_SHA is None or WORKER_SHA is None or PLAN_TOTAL_BYTES is None:
        raise ValueError('dfine_patch_fp32_profile_not_registered')
    cwd = Path.cwd()
    if (sys.platform != 'linux' or sys.version_info[:2] != (3, 10) or os.getuid() != 1015
            or not sys.flags.isolated or not sys.flags.no_site or not sys.dont_write_bytecode
            or cwd.parent != BASE or str(UUID(cwd.name)) != cwd.name or Path(args.plan) != cwd / 'patch-plan.json'
            or args.plan_sha256 != PLAN_SHA or len(os.sched_getaffinity(0)) > 4
            or os.getpriority(os.PRIO_PROCESS, 0) != 19 or Path('/proc/self/oom_score_adj').read_text().strip() != '1000'):
        raise ValueError('dfine_patch_owned_cpu_job_required')
    helper = load_primitives(cwd)
    helper.checked(cwd, directory=True)
    if helper.hash_file(Path(__file__)) != args.source_sha256 or system_python_hash(helper) != PYTHON_SHA:
        raise ValueError('dfine_patch_source_or_python_changed')
    priority = helper.idle_io()
    plan = helper.read_json(args.plan, limit=256*1024, expected=PLAN_SHA)
    if (type(plan.get('schema_version')) is not int or plan['schema_version'] != 1
            or plan.get('purpose') != 'immutable_checkpoint_generation_transaction_v6' or plan.get('root') != str(ROOT)
            or plan.get('owner_uid') != 1015 or plan.get('worker_sha256') != WORKER_SHA
            or plan.get('preserves_original_labels_splits_images') is not True
            or plan.get('model_imported') is not False or plan.get('gpu_used') is not False
            or [row.get('relative_path') for row in plan.get('files', [])] != list(MEMBERS)
            or sum(row['bytes'] for row in plan['files']) != PLAN_TOTAL_BYTES):
        raise ValueError('dfine_patch_exact_five_file_plan_required')
    original_receipt = BASE / 'assets/dfine-train-seed42-v2/.transfer/verification-receipt.json'
    helper.read_bytes(original_receipt, limit=1024*1024, expected=ORIGINAL_RECEIPT_SHA)
    raw_files = []
    for index, row in enumerate(plan['files']):
        if (set(row) != {'relative_path', 'local_path', 'input_name', 'bytes', 'sha256', 'mode'}
                or row['input_name'] != f'patch-{index}.bin' or row['mode'] != 0o600):
            raise ValueError('dfine_patch_input_inventory_changed')
        raw = helper.read_bytes(cwd / row['input_name'], limit=256*1024, expected=row['sha256'])
        if len(raw) != row['bytes']:
            raise ValueError('dfine_patch_input_bytes_changed')
        raw_files.append(raw)
    for path in (BASE, BASE / 'assets'):
        helper.checked(path, directory=True)
    if not ROOT.exists():ROOT.mkdir(mode=0o700)
    helper.checked(ROOT, directory=True)
    owner = {'schema_version': 1, 'purpose': plan['purpose'], 'owner_uid': 1015, 'root': str(ROOT),
        'plan_sha256': PLAN_SHA, 'source_sha256': args.source_sha256,
        'original_asset_receipt_sha256': ORIGINAL_RECEIPT_SHA}
    publish(ROOT / '.transaction-owner.json', helper.canonical(owner), helper)
    for row, raw in zip(plan['files'], raw_files):
        path = ROOT / row['relative_path']
        for parent in reversed(path.relative_to(ROOT).parents):
            if parent == Path('.'):continue
            current = ROOT / parent
            if not current.exists():current.mkdir(mode=0o700)
            helper.checked(current, directory=True)
        publish(path, raw, helper)
    expected = set(MEMBERS) | {'.transaction-owner.json', '.transaction-receipt.json'}
    observed = {}
    for path in ROOT.rglob('*'):
        if path.is_dir():helper.checked(path, directory=True);continue
        name = path.relative_to(ROOT).as_posix()
        if name not in expected:
            raise ValueError('dfine_patch_unknown_file_preserved')
        helper.checked(path)
        if name in MEMBERS:
            row = next(row for row in plan['files'] if row['relative_path'] == name)
            if helper.hash_file(path) != row['sha256']:
                raise ValueError('dfine_patch_final_file_changed')
            observed[name] = {'sha256': row['sha256'], 'bytes': row['bytes']}
    if set(observed) != set(MEMBERS):raise ValueError('dfine_patch_final_inventory_incomplete')
    result = dict(owner, state='dfine_transaction_patch_sha256_verified', guard_job_id=cwd.name,
        files=observed, file_count=5, total_bytes=PLAN_TOTAL_BYTES, worker_sha256=WORKER_SHA,
        python_sha256=PYTHON_SHA, model_imported=False, gpu_used=False,
        original_images_copied=0, original_labels_or_splits_modified=False, io_priority=priority)
    publish(ROOT / '.transaction-receipt.json', helper.canonical(result), helper)
    result['published_receipt_sha256'] = helper.hash_file(ROOT / '.transaction-receipt.json')
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--execute', action='store_true')
    for name in ('plan', 'plan-sha256', 'source-sha256'):parser.add_argument('--' + name)
    args = parser.parse_args()
    if not args.execute:
        print(json.dumps({'state': 'not_executed', 'model_imported': False, 'gpu_used': False}));return 0
    if not all((args.plan, args.plan_sha256, args.source_sha256)):parser.error('Fixed parent pins required')
    def stopped(signum, frame):raise ValueError('dfine_patch_own_job_stopped')
    signal.signal(signal.SIGTERM, stopped)
    try:result, code = execute(args), 0
    except BaseException as error:
        message = str(error)
        error_code = message if isinstance(error, ValueError) and re.fullmatch(r'[a-z][a-z0-9_]{1,120}', message) else type(error).__name__
        result, code = {'state': 'dfine_transaction_patch_failed', 'error_code': error_code,
            'model_imported': False, 'gpu_used': False}, 1
    cwd = Path.cwd()
    if cwd.parent == BASE and os.getuid() == 1015:
        fd = os.open(cwd / 'transaction-patch-result.json', os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        with os.fdopen(fd, 'wb') as stream:
            stream.write(json.dumps(result, sort_keys=True, separators=(',', ':'), ensure_ascii=False, allow_nan=False).encode())
    print(json.dumps(result));return code


if __name__ == '__main__':raise SystemExit(main())
