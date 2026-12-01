"""Reviewed stdlib-only Linux CPython 3.10 wheel-tree preparation.

Default invocation is inert. Run only beneath the separately verified guardian.
No package code, .pth, entry point, pip, model or CUDA context is executed.
"""

from __future__ import annotations

import argparse
import base64
from collections import Counter
import csv
import email.parser
import hashlib
import io
import json
import os
from pathlib import Path, PurePosixPath
import platform
import re
import shutil
import signal
import ssl
import stat
import sys
import time
import urllib.parse
import urllib.request
from uuid import uuid4
import zipfile


OWNED_BASE = Path('/tmp/mnc-harness-1015')
FIXED_TARGET = OWNED_BASE / 'environments/cuda-cp310-v1'
HOSTS = frozenset({'files.pythonhosted.org', 'download.pytorch.org', 'download-r2.pytorch.org', 'pypi.nvidia.com'})
GIB = 1024 ** 3
CHUNK = 1024 ** 2
MAX_EXPANDED_WHEEL = 12 * GIB
WRITE_BYTES_PER_SECOND = 16 * CHUNK
INITIAL_FREE_BYTES = 32 * GIB
FREE_RESERVE_BYTES = 16 * GIB


class PrepareError(ValueError):
    pass


class WriteLimiter:
    """One shared, no-burst ceiling for download and extraction payload writes."""
    def __init__(self, rate=WRITE_BYTES_PER_SECOND, *, sleep=time.sleep, target=None):
        self.rate, self.sleep, self.bytes, self.target = rate, sleep, 0, target

    def before_write(self, size):
        if type(size) is not int or not 0 <= size <= CHUNK:
            raise PrepareError('write_chunk_outside_bound')
        if self.target is not None and shutil.disk_usage(self.target).free < FREE_RESERVE_BYTES + 2 * CHUNK + size:
            raise PrepareError('shared_disk_reserve_pressure_our_write_stopped')
        self.sleep(size / self.rate)
        self.bytes += size


def idle_ioprio():
    """Only the current Linux x86_64 PID; never inspect or alter other jobs."""
    if sys.platform != 'linux' or platform.machine() != 'x86_64':
        return {'state': 'unsupported_platform', 'changed_other_processes': False}
    import ctypes
    libc = ctypes.CDLL(None, use_errno=True)
    desired = 3 << 13  # IOPRIO_CLASS_IDLE, priority zero; WHO_PROCESS, who=0.
    result = libc.syscall(ctypes.c_long(251), ctypes.c_int(1), ctypes.c_int(0), ctypes.c_int(desired))
    if result != 0:
        return {'state': 'unsupported_or_denied', 'errno': ctypes.get_errno(), 'changed_other_processes': False}
    actual = libc.syscall(ctypes.c_long(252), ctypes.c_int(1), ctypes.c_int(0))
    return {'state': 'idle_verified' if actual == desired else 'readback_unverified',
            'value': actual, 'pid': os.getpid(), 'changed_other_processes': False}


def digest(path):
    result = hashlib.sha256()
    with Path(path).open('rb') as stream:
        for block in iter(lambda: stream.read(CHUNK), b''):
            result.update(block)
    return result.hexdigest()


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=False, allow_nan=False).encode()


def object_pairs(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise PrepareError('duplicate_json_key')
        result[key] = value
    return result


def read_json(path, limit=32 * CHUNK):
    if Path(path).stat().st_size > limit:
        raise PrepareError('metadata_too_large')
    return json.loads(Path(path).read_text(encoding='utf-8'), object_pairs_hook=object_pairs,
                      parse_constant=lambda value: (_ for _ in ()).throw(PrepareError('nonfinite_json')))


def sha(value):
    return type(value) is str and re.fullmatch('[0-9a-f]{64}', value) is not None


def name(value):
    return re.sub('[-_.]+', '-', value).lower()


def safe_url(value):
    if type(value) is not str:
        raise PrepareError('download_url_invalid')
    parsed = urllib.parse.urlsplit(value)
    if (parsed.scheme != 'https' or parsed.hostname not in HOSTS or parsed.username or parsed.password
            or parsed.port not in (None, 443) or parsed.fragment or parsed.query
            or not parsed.path.startswith('/') or '\\' in parsed.path or any(c in value for c in '\r\n\t')):
        raise PrepareError('download_url_not_allowlisted')
    return value


class AllowlistedRedirect(urllib.request.HTTPRedirectHandler):
    max_redirections = 4
    max_repeats = 2

    def redirect_request(self, request, fp, code, message, headers, newurl):
        safe_url(newurl)
        return super().redirect_request(request, fp, code, message, headers, newurl)


def validate_wheel_filename(row, glibc=(2, 35)):
    filename = row.get('filename')
    if type(filename) is not str or '/' in filename or '\\' in filename or not filename.endswith('.whl') or filename.startswith('.'):
        raise PrepareError('wheel_filename_invalid')
    pieces = filename[:-4].rsplit('-', 3)
    if len(pieces) != 4:
        raise PrepareError('wheel_tags_missing')
    prefix, python_tag, abi_tag, platform_tag = pieces
    distribution = prefix.split('-')
    if len(distribution) not in (2, 3) or name(distribution[0]) != row['name'] or distribution[1] != row['version']:
        raise PrepareError('wheel_filename_identity_mismatch')
    py_ok = False
    for tag in python_tag.split('.'):
        if tag in {'py3', 'py310', 'cp310'} and (abi_tag == 'none' or abi_tag == 'cp310' and tag == 'cp310'):
            py_ok = True
        match = re.fullmatch('cp3([0-9]+)', tag)
        if match and int(match.group(1)) <= 10 and abi_tag == 'abi3':
            py_ok = True
    platform_ok = False
    for tag in platform_tag.split('.'):
        if tag == 'any' and abi_tag == 'none':
            platform_ok = True
        elif tag == 'linux_x86_64':
            platform_ok = True
        else:
            version = re.fullmatch(r'manylinux_([0-9]+)_([0-9]+)_x86_64', tag)
            if version and tuple(map(int, version.groups())) <= glibc:
                platform_ok = True
            if tag in {'manylinux1_x86_64', 'manylinux2010_x86_64', 'manylinux2014_x86_64'}:
                platform_ok = True
    if not py_ok or not platform_ok:
        raise PrepareError('wheel_not_linux_cp310_compatible')
    return python_tag, abi_tag, platform_tag


def validate_lock(lock, *, required_count=56):
    if (type(lock) is not dict or type(lock.get('schema_version')) is not int or lock['schema_version'] != 1
            or lock.get('state') != 'metadata_verified' or lock.get('missing_dependencies') != {}
            or lock.get('dependency_conflicts') != [] or not sha(lock.get('input_sha256'))
            or not sha(lock.get('target_readback_sha256'))):
        raise PrepareError('parent_dependency_audit_required')
    for flag in ('installed_on_lab', 'model_loaded', 'gpu_used'):
        if lock.get(flag) is not False:
            raise PrepareError('parent_lock_execution_claim_invalid')
    target = lock.get('target_environment')
    critical = {'implementation_name': 'cpython', 'implementation_version': '3.10.12', 'os_name': 'posix',
                'platform_machine': 'x86_64', 'platform_system': 'Linux', 'python_full_version': '3.10.12',
                'platform_python_implementation': 'CPython', 'python_version': '3.10', 'sys_platform': 'linux', 'extra': ''}
    if type(target) is not dict or any(target.get(key) != value for key, value in critical.items()) or not target.get('platform_release') or not target.get('platform_version'):
        raise PrepareError('target_marker_environment_not_audited_linux_cp310')
    rows = lock.get('packages')
    if type(rows) is not list or not rows:
        raise PrepareError('locked_packages_missing')
    names, files, selected = set(), set(), []
    for row in rows:
        if type(row) is not dict or type(row.get('name')) is not str or not re.fullmatch('[a-z0-9]+(?:-[a-z0-9]+)*', row['name']) or not row.get('version'):
            raise PrepareError('package_identity_invalid')
        if row['name'] in names or row.get('filename') in files:
            raise PrepareError('duplicate_package_or_wheel')
        names.add(row['name']); files.add(row.get('filename'))
        if (type(row.get('required_for_target')) is not bool or row.get('publisher_digest_verified') is not True
                or not sha(row.get('sha256')) or type(row.get('bytes')) is not int or row['bytes'] <= 0
                or type(row.get('requires_dist')) is not list or not all(type(value) is str for value in row['requires_dist'])
                or row.get('requires_python') is not None and type(row['requires_python']) is not str):
            raise PrepareError('package_audit_or_pin_invalid')
        safe_url(row.get('url'))
        if urllib.parse.unquote(urllib.parse.urlsplit(row['url']).path.rsplit('/', 1)[-1]) != row.get('filename'):
            raise PrepareError('locked_url_filename_mismatch')
        if row['required_for_target']:
            validate_wheel_filename(row)
            selected.append(row)
    if type(lock.get('required_packages')) is not int or lock['required_packages'] != required_count or len(selected) != required_count:
        raise PrepareError('required_target_package_count_mismatch')
    if type(lock.get('total_download_bytes')) is not int or lock['total_download_bytes'] != sum(row['bytes'] for row in rows):
        raise PrepareError('download_byte_denominator_mismatch')
    # Marker evaluation was completed by the parent with packaging against the
    # pinned target readback. Never evaluate Linux markers using this installer's
    # ambient Windows/default environment or install unused Windows extras.
    return selected


def guarded(path, root):
    path, root = Path(path), Path(root)
    if not path.is_absolute() or path != Path(os.path.abspath(path)) or not path.resolve().is_relative_to(root.resolve()):
        raise PrepareError('owned_path_escape')
    for current in (path, *path.parents):
        if current.is_symlink():
            raise PrepareError('owned_path_symlink')
        if current == root:
            break
    if root.is_symlink():
        raise PrepareError('owned_root_symlink')
    return path


def atomic_json(path, value, root):
    path = guarded(path, root)
    temporary = guarded(path.with_name(path.name + '.tmp'), root)
    if temporary.exists():
        if not temporary.is_file():
            raise PrepareError('atomic_metadata_temp_invalid')
        temporary.unlink()  # Fixed owned control name, never a computed tree.
    with temporary.open('xb') as stream:
        stream.write(canonical(value)); stream.flush(); os.fsync(stream.fileno())
    os.chmod(temporary, 0o600)
    os.replace(temporary, path)


def member_destination(filename):
    if type(filename) is not str or not filename or '\\' in filename or '\x00' in filename or ':' in filename:
        raise PrepareError('wheel_member_path_invalid')
    raw = filename[:-1] if filename.endswith('/') else filename
    parts = raw.split('/')
    if any(not value or value in {'.', '..'} for value in parts) or PurePosixPath(raw).is_absolute():
        raise PrepareError('wheel_member_dot_or_traversal')
    if any(value.startswith('.') for value in parts):
        return None  # Hidden package test/vendor data stays inert in the wheel.
    if parts[0].endswith('.data'):
        if len(parts) < 3:
            if filename.endswith('/'):
                return None
            raise PrepareError('wheel_data_path_invalid')
        if parts[1] not in {'purelib', 'platlib'}:
            return None  # Scripts/headers/data stay inert in the verified wheel.
        parts = parts[2:]
    if parts[0] in {'stage-plan.json', 'merge-plan.json'}:
        raise PrepareError('wheel_member_collides_with_owned_stage_control')
    return '/'.join(parts)


def wheel_plan(path, row):
    if Path(path).stat().st_size != row['bytes'] or digest(path) != row['sha256']:
        raise PrepareError('wheel_size_or_sha_mismatch')
    entries, ignored, by_source, destinations = [], [], {}, set()
    with zipfile.ZipFile(path) as archive:
        infos = archive.infolist()
        if len(infos) > 150000 or sum(info.file_size for info in infos) > MAX_EXPANDED_WHEEL:
            raise PrepareError('wheel_expansion_limit')
        for info in infos:
            destination = member_destination(info.filename)
            mode = info.external_attr >> 16
            kind = stat.S_IFMT(mode)
            if info.flag_bits & 1 or kind not in (0, stat.S_IFREG, stat.S_IFDIR) or stat.S_ISLNK(mode):
                raise PrepareError('wheel_link_special_or_encrypted_member')
            if kind == stat.S_IFDIR and not info.is_dir():
                raise PrepareError('wheel_directory_type_mismatch')
            if info.is_dir():
                continue
            if info.filename in by_source:
                raise PrepareError('duplicate_wheel_member')
            by_source[info.filename] = info
            if destination is None:
                ignored.append(info.filename); continue
            if destination in destinations:
                raise PrepareError('relocated_wheel_collision')
            destinations.add(destination)
            entries.append({'member': info.filename, 'path': destination, 'bytes': info.file_size,
                            'mode': 0o700 if mode & 0o111 else 0o600})
        metadata_paths = [value for value in by_source if value.count('/') == 1 and value.endswith('.dist-info/METADATA')]
        if len(metadata_paths) != 1:
            raise PrepareError('single_distribution_metadata_required')
        parent = metadata_paths[0].split('/')[0]
        identity = parent[:-10].rsplit('-', 1)
        if not parent.endswith('.dist-info') or len(identity) != 2 or name(identity[0]) != row['name'] or identity[1] != row['version']:
            raise PrepareError('distribution_metadata_identity_invalid')
        wheel_name, record_name = parent + '/WHEEL', parent + '/RECORD'
        if wheel_name not in by_source or record_name not in by_source:
            raise PrepareError('wheel_metadata_or_record_missing')
        for metadata_file in (metadata_paths[0], wheel_name, record_name):
            if by_source[metadata_file].file_size > 16 * CHUNK:
                raise PrepareError('wheel_metadata_limit')
        metadata = email.parser.BytesParser().parsebytes(archive.read(metadata_paths[0]))
        if (metadata.get_all('Name') != [metadata.get('Name')] or name(metadata.get('Name', '')) != row['name']
                or metadata.get_all('Version') != [row['version']] or metadata.get('Requires-Python') != row['requires_python']
                or Counter(metadata.get_all('Requires-Dist', [])) != Counter(row['requires_dist'])):
            raise PrepareError('wheel_requirements_differ_from_parent_audit')
        wheel = email.parser.BytesParser().parsebytes(archive.read(wheel_name))
        if not wheel.get('Wheel-Version', '').startswith('1.') or not wheel.get_all('Tag'):
            raise PrepareError('wheel_version_or_tags_invalid')
        expected_tags = validate_wheel_filename(row)
        if not any(tag in {a + '-' + b + '-' + c for a in expected_tags[0].split('.') for b in expected_tags[1].split('.') for c in expected_tags[2].split('.')} for tag in wheel.get_all('Tag')):
            raise PrepareError('wheel_internal_tags_mismatch')
        records = {}
        for record in csv.reader(io.StringIO(archive.read(record_name).decode('utf-8'))):
            if len(record) != 3 or record[0] in records or record[0] not in by_source:
                raise PrepareError('wheel_record_membership_invalid')
            source, encoded, size = record
            if source == record_name:
                if encoded or size:
                    raise PrepareError('wheel_record_self_hash_invalid')
                # RECORD cannot self-hash in CSV; its bytes are still covered
                # by the publisher-pinned whole archive and this plan digest.
                records[source] = hashlib.sha256(archive.read(record_name)).hexdigest()
                continue
            if not encoded.startswith('sha256=') or not size.isdigit() or int(size) != by_source[source].file_size:
                raise PrepareError('wheel_record_hash_or_size_missing')
            try:
                raw = base64.b64decode(encoded[7:] + '=' * (-len(encoded[7:]) % 4), altchars=b'-_', validate=True)
            except Exception:
                raise PrepareError('wheel_record_digest_invalid') from None
            if len(raw) != 32:
                raise PrepareError('wheel_record_digest_invalid')
            records[source] = raw.hex()
        if set(records) != set(by_source):
            raise PrepareError('wheel_record_does_not_cover_all_members')
        for entry in entries:
            entry['record_sha256'] = records[entry['member']]
        return {'schema_version': 1, 'wheel_sha256': row['sha256'], 'entries': entries, 'ignored': ignored,
                'metadata': {'name': row['name'], 'version': row['version'], 'requires_python': row['requires_python'],
                             'requires_dist': row['requires_dist'], 'required_for_target': True,
                             'marker_evaluation': 'parent_target_marker_audit_not_recomputed_ambient'}}


def verify_file(path, spec):
    return (path.is_file() and not path.is_symlink() and path.stat().st_size == spec['bytes']
            and (os.name != 'posix' or stat.S_IMODE(path.stat().st_mode) == spec['mode'])
            and digest(path) == spec['sha256'])


def clean_stage(stage, plan, target):
    """Remove only predeclared files from this wheel's private staging tree."""
    guarded(stage, target)
    expected = {entry['path'] for entry in plan['entries']} | {'stage-plan.json', 'merge-plan.json'}
    files = [path for path in stage.rglob('*') if not path.is_dir() or path.is_symlink()]
    if any(path.is_symlink() or path.relative_to(stage).as_posix() not in expected for path in files):
        raise PrepareError('unknown_staging_file_cleanup_refused')
    for path in files:
        guarded(path, target).unlink()
    for directory in sorted((path for path in stage.rglob('*') if path.is_dir()), key=lambda path: len(path.parts), reverse=True):
        guarded(directory, target).rmdir()
    stage.rmdir()


def extract_and_merge(wheel, row, target, owner_files, limiter=None):
    target = Path(target)
    site, stage = target / 'site', target / '.stage' / row['sha256']
    receipt_path = target / '.receipts' / (row['sha256'] + '.json')
    plan = wheel_plan(wheel, row)
    if receipt_path.exists():
        receipt = read_json(guarded(receipt_path, target))
        expected_files = {entry['path']: {'bytes': entry['bytes'], 'sha256': entry['record_sha256'], 'mode': entry['mode']} for entry in plan['entries']}
        if (receipt.get('plan_sha256') != hashlib.sha256(canonical(plan)).hexdigest()
                or receipt.get('wheel_sha256') != row['sha256'] or receipt.get('filename') != row['filename']
                or receipt.get('files') != expected_files or receipt.get('metadata') != plan['metadata']
                or receipt.get('ignored_wheel_members') != plan['ignored']):
            raise PrepareError('completed_wheel_plan_changed')
        for relative, spec in receipt['files'].items():
            if not verify_file(guarded(site / relative, target), spec):
                raise PrepareError('completed_wheel_tree_changed')
            owner_files.setdefault(relative, spec)
        if stage.exists():
            if read_json(guarded(stage / 'stage-plan.json', target)) != plan:
                raise PrepareError('staging_owner_plan_changed')
            clean_stage(stage, plan, target)
        return receipt
    if stage.exists():
        if read_json(guarded(stage / 'stage-plan.json', target)) != plan:
            raise PrepareError('staging_owner_plan_changed')
    else:
        guarded(stage, target).mkdir(parents=True, mode=0o700)
        atomic_json(stage / 'stage-plan.json', plan, target)
    files = {}
    with zipfile.ZipFile(wheel) as archive:
        for entry in plan['entries']:
            destination = guarded(stage / entry['path'], target)
            destination.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
            # A partial file is removable only because stage-plan predeclared it.
            if destination.exists():
                if destination.is_symlink() or not destination.is_file():
                    raise PrepareError('staged_member_type_changed')
                destination.unlink()
            measured = hashlib.sha256(); count = 0
            with archive.open(entry['member']) as source, destination.open('xb') as output:
                for block in iter(lambda: source.read(CHUNK), b''):
                    count += len(block)
                    if count > entry['bytes']:
                        raise PrepareError('expanded_member_size_exceeded')
                    measured.update(block)
                    if limiter is not None:
                        limiter.before_write(len(block))
                    output.write(block)
            if count != entry['bytes'] or entry['record_sha256'] is not None and measured.hexdigest() != entry['record_sha256']:
                raise PrepareError('expanded_member_record_mismatch')
            os.chmod(destination, entry['mode'])
            files[entry['path']] = {'bytes': count, 'sha256': measured.hexdigest(), 'mode': entry['mode']}
    merge_path = stage / 'merge-plan.json'
    if merge_path.exists():
        merge = read_json(guarded(merge_path, target))
        if (merge.get('wheel_sha256') != row['sha256'] or merge.get('files') != files
                or type(merge.get('actions')) is not dict or set(merge['actions']) != set(files)
                or any(value not in {'create_owned_file', 'identical_nvidia_namespace'} for value in merge['actions'].values())
                or any(value == 'identical_nvidia_namespace' and not relative.startswith('nvidia/') for relative, value in merge['actions'].items())):
            raise PrepareError('pending_merge_plan_changed')
    else:
        actions = {}
        for relative, spec in files.items():
            destination = guarded(site / relative, target)
            if destination.exists():
                if relative not in owner_files or not relative.startswith('nvidia/') or owner_files[relative] != spec or not verify_file(destination, spec):
                    raise PrepareError('wheel_cross_package_collision')
                actions[relative] = 'identical_nvidia_namespace'
            else:
                actions[relative] = 'create_owned_file'
        merge = {'wheel_sha256': row['sha256'], 'files': files, 'actions': actions}
        atomic_json(merge_path, merge, target)  # Publish all intent BEFORE mutations.
    for relative, spec in files.items():
        destination = guarded(site / relative, target)
        destination.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        if destination.exists():
            if not verify_file(destination, spec):
                raise PrepareError('pending_owned_merge_file_changed')
        elif merge['actions'][relative] == 'identical_nvidia_namespace':
            raise PrepareError('shared_namespace_file_disappeared')
        else:
            os.link(guarded(stage / relative, target), destination, follow_symlinks=False)
        owner_files[relative] = spec
    receipt = {'schema_version': 1, 'wheel_sha256': row['sha256'], 'filename': row['filename'],
               'plan_sha256': hashlib.sha256(canonical(plan)).hexdigest(), 'files': files,
               'metadata': plan['metadata'], 'ignored_wheel_members': plan['ignored']}
    atomic_json(receipt_path, receipt, target)
    clean_stage(stage, plan, target)
    return receipt


def download(row, target, opener, limiter=None):
    cache = target / '.wheels'
    completed = guarded(cache / row['filename'], target)
    partial = guarded(cache / (row['sha256'] + '.part'), target)
    intent = guarded(cache / (row['sha256'] + '.intent.json'), target)
    if completed.exists():
        if completed.stat().st_size != row['bytes'] or digest(completed) != row['sha256']:
            raise PrepareError('completed_download_changed_no_automatic_reset')
        if partial.exists():
            if not intent.is_file() or read_json(intent) != {'filename': row['filename'], 'sha256': row['sha256'], 'bytes': row['bytes']}:
                raise PrepareError('unowned_partial_cleanup_refused')
            partial.unlink()
        return completed
    if partial.exists():
        if not intent.is_file() or read_json(intent) != {'filename': row['filename'], 'sha256': row['sha256'], 'bytes': row['bytes']}:
            raise PrepareError('unowned_partial_cleanup_refused')
        partial.unlink()
    atomic_json(intent, {'filename': row['filename'], 'sha256': row['sha256'], 'bytes': row['bytes']}, target)
    measured = hashlib.sha256(); count = 0
    try:
        with opener.open(urllib.request.Request(safe_url(row['url']), headers={'User-Agent': 'mnc-reviewed-runtime-prepare/1'}), timeout=45) as response:
            safe_url(response.geturl())
            declared = response.headers.get('Content-Length')
            if declared is not None and (not declared.isdigit() or int(declared) != row['bytes']):
                raise PrepareError('download_content_length_mismatch')
            if getattr(response, 'status', 200) != 200:
                raise PrepareError('download_status_invalid')
            with partial.open('xb') as output:
                os.chmod(partial, 0o600)
                for block in iter(lambda: response.read(CHUNK), b''):
                    count += len(block)
                    if count > row['bytes']:
                        raise PrepareError('download_size_exceeded')
                    measured.update(block)
                    if limiter is not None:
                        limiter.before_write(len(block))
                    output.write(block)
                output.flush(); os.fsync(output.fileno())
        if count != row['bytes'] or measured.hexdigest() != row['sha256']:
            raise PrepareError('download_size_or_sha_mismatch')
        os.link(partial, completed, follow_symlinks=False)
        partial.unlink()
        return completed
    except BaseException:
        if partial.exists() and read_json(intent) == {'filename': row['filename'], 'sha256': row['sha256'], 'bytes': row['bytes']}:
            guarded(partial, target).unlink()
        raise


def tree_files(site, target):
    files = {}
    for path in sorted(site.rglob('*')):
        guarded(path, target)
        if path.is_symlink() or not path.is_dir() and not path.is_file():
            raise PrepareError('installed_tree_link_or_special_file')
        if path.is_file():
            info = path.stat()
            if info.st_nlink != 1:
                raise PrepareError('installed_tree_external_hardlink')
            files[path.relative_to(site).as_posix()] = {'bytes': info.st_size, 'sha256': digest(path), 'mode': stat.S_IMODE(info.st_mode)}
    return files


def system_readback():
    import _ssl
    return {'implementation_name': sys.implementation.name, 'implementation_version': platform.python_version(),
            'os_name': os.name, 'platform_machine': platform.machine(), 'platform_system': platform.system(),
            'python_full_version': platform.python_version(), 'platform_python_implementation': platform.python_implementation(),
            'python_version': '.'.join(map(str, sys.version_info[:2])), 'sys_platform': sys.platform, 'extra': '',
            'platform_release': platform.release(), 'platform_version': platform.version(),
            'ssl': {'openssl': ssl.OPENSSL_VERSION, 'extension': str(Path(_ssl.__file__).resolve()), 'extension_sha256': digest(_ssl.__file__)},
            'glibc': list(platform.libc_ver()), 'isolated': bool(sys.flags.isolated), 'no_site': bool(sys.flags.no_site)}


def assert_sources(pins):
    for path, expected in pins.items():
        if not sha(expected) or digest(path) != expected:
            raise PrepareError('reviewed_source_or_interpreter_changed')


def verify_finished(manifest, target, owner, rows, lock):
    if (manifest.get('owner') != owner or manifest.get('files') != tree_files(target / 'site', target)
            or manifest.get('packages') != [row['name'] for row in rows]
            or manifest.get('package_code_imported') is not False or manifest.get('model_loaded') is not False
            or manifest.get('gpu_used') is not False or manifest.get('gpu_ready') is not None):
        raise PrepareError('finished_environment_tree_changed')
    if manifest.get('tree_sha256') != hashlib.sha256(canonical(manifest['files'])).hexdigest():
        raise PrepareError('finished_environment_tree_digest_changed')
    audit_path = guarded(target / 'requirements-audit.json', target)
    if digest(audit_path) != manifest.get('requirements_audit_sha256'):
        raise PrepareError('finished_environment_requirements_audit_changed')
    audit = read_json(audit_path)
    expected = [{'name': row['name'], 'version': row['version'], 'requires_python': row['requires_python'],
                 'requires_dist': row['requires_dist'], 'required_for_target': True,
                 'marker_evaluation': 'parent_target_marker_audit_not_recomputed_ambient'} for row in rows]
    if (audit.get('required_packages') != len(rows) or audit.get('packages') != expected
            or audit.get('target_environment') != lock['target_environment']
            or audit.get('target_readback_sha256') != lock['target_readback_sha256']
            or audit.get('excluded_target_packages') != [row['name'] for row in lock['packages'] if not row['required_for_target']]
            or audit.get('selected_download_bytes') != sum(row['bytes'] for row in rows)
            or audit.get('all_locked_download_bytes') != lock['total_download_bytes']):
        raise PrepareError('finished_environment_requirements_audit_inconsistent')


def prepare(args):
    if (os.name != 'posix' or sys.platform != 'linux' or sys.version_info[:2] != (3, 10)
            or not sys.dont_write_bytecode or not sys.flags.isolated or not sys.flags.no_site):
        raise PrepareError('isolated_no_site_bytecode_disabled_linux_cp310_required')
    target = Path(args.target)
    if target != FIXED_TARGET:
        raise PrepareError('fixed_independent_environment_target_required')
    guarded(target, OWNED_BASE)
    cwd = guarded(Path.cwd(), OWNED_BASE)
    if cwd == OWNED_BASE or cwd.is_relative_to(target) or target.is_relative_to(cwd):
        raise PrepareError('independent_owned_job_cwd_required')
    for directory in (OWNED_BASE, cwd):
        if directory.stat().st_uid != os.getuid() or stat.S_IMODE(directory.stat().st_mode) & 0o022:
            raise PrepareError('private_owned_base_and_job_required')
    pins = {str(guarded(Path(__file__).absolute(), OWNED_BASE)): args.source_sha256,
            str(guarded(Path(args.lock).absolute(), OWNED_BASE)): args.lock_sha256,
            str(guarded(Path(args.requirements_input).absolute(), OWNED_BASE)): None,
            str(Path(sys.executable).resolve()): args.python_sha256}
    assert_sources({key: value for key, value in pins.items() if value is not None})
    lock = read_json(args.lock)
    rows = validate_lock(lock)
    pins[str(Path(args.requirements_input).absolute())] = lock['input_sha256']
    assert_sources(pins)
    before = system_readback()
    if any(before.get(key) != value for key, value in lock['target_environment'].items()):
        raise PrepareError('actual_marker_environment_changed_since_parent_audit')
    if before['glibc'][0] != 'glibc' or tuple(map(int, before['glibc'][1].split('.')[:2])) < (2, 28):
        raise PrepareError('wheel_host_glibc_incompatible')
    pins[before['ssl']['extension']] = before['ssl']['extension_sha256']
    if any(module in sys.modules for module in ('torch', 'torchvision', 'triton', 'transformers', 'numpy', 'safetensors')):
        raise PrepareError('metadata_preparation_must_not_import_ml_packages')
    parent = target.parent
    if not parent.exists():
        parent.mkdir(mode=0o700)
    if parent.stat().st_uid != os.getuid() or stat.S_IMODE(parent.stat().st_mode) & 0o022:
        raise PrepareError('environment_parent_owner_or_permissions_invalid')
    disk_before = shutil.disk_usage(parent)
    root_disk_before = shutil.disk_usage('/')
    if root_disk_before.free < 15 * GIB:
        raise PrepareError('root_filesystem_less_than_15GiB_actual_free_disk')
    if disk_before.free < INITIAL_FREE_BYTES:
        raise PrepareError('environment_filesystem_less_than_32GiB_actual_free_disk')
    owner = {'schema_version': 1, 'uid': os.getuid(), 'target': str(target), 'lock_sha256': args.lock_sha256,
             'source_sha256': args.source_sha256, 'python_sha256': args.python_sha256, 'input_sha256': lock['input_sha256']}
    if target.exists():
        if not (target / 'owner.json').is_file() or read_json(guarded(target / 'owner.json', target)) != owner:
            raise PrepareError('existing_environment_has_different_ownership_or_pins')
    else:
        target.mkdir(mode=0o700)
        atomic_json(target / 'owner.json', owner, target)
    if target.stat().st_uid != os.getuid() or stat.S_IMODE(target.stat().st_mode) & 0o077:
        raise PrepareError('environment_not_private_owned_directory')
    import fcntl
    lock_path = guarded(target / '.prepare.lock', target)
    with lock_path.open('a+b') as lock_file:
        fcntl.flock(lock_file.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        for folder in ('.attempts', '.wheels', '.stage', '.receipts', 'site'):
            guarded(target / folder, target).mkdir(exist_ok=True, mode=0o700)
        attempt = str(uuid4())
        attempt_path = target / '.attempts' / (attempt + '.json')
        prior = []
        for previous in sorted((target / '.attempts').glob('*.json')):
            guarded(previous, target)
            record = read_json(previous)
            if record.get('lock_sha256') != args.lock_sha256 or record.get('source_sha256') != args.source_sha256:
                raise PrepareError('prior_attempt_pins_changed_no_history_reset')
            prior.append({'attempt_id': record['attempt_id'], 'state': record['state'], 'sha256': digest(previous)})
        state = {'schema_version': 1, 'attempt_id': attempt, 'pid': os.getpid(), 'started_at': time.time(),
                 'lock_sha256': args.lock_sha256, 'source_sha256': args.source_sha256,
                 'state': 'starting', 'completed_packages': [], 'failure_code': None, 'history_reset': False,
                 'io_priority': idle_ioprio(), 'payload_write_limit_bytes_per_second': WRITE_BYTES_PER_SECOND,
                 'initial_free_bytes_required': INITIAL_FREE_BYTES, 'ongoing_free_reserve_bytes': FREE_RESERVE_BYTES}
        state['prior_attempts'] = prior
        def save():
            atomic_json(attempt_path, state, target)
            atomic_json(target / 'progress.json', state, target)
        save()
        try:
            manifest_path = target / 'tree-manifest.json'
            if manifest_path.exists():
                manifest = read_json(guarded(manifest_path, target))
                verify_finished(manifest, target, owner, rows, lock)
                assert_sources(pins)
                state.update(state='finished_tree_reverified', completed_packages=manifest['packages'], ended_at=time.time())
                save(); return manifest
            context = ssl.create_default_context()
            opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), AllowlistedRedirect(), urllib.request.HTTPSHandler(context=context))
            ownership, receipts = {}, []
            limiter = WriteLimiter(target=target)
            for row in rows:
                state.update(state='downloading_or_verifying', current_package=row['name']); save()
                assert_sources(pins)
                if shutil.disk_usage(target).free < row['bytes'] + FREE_RESERVE_BYTES:
                    raise PrepareError('owned_download_disk_pressure')
                wheel = download(row, target, opener, limiter)
                state.update(state='extracting_or_verifying'); save()
                with zipfile.ZipFile(wheel) as archive:
                    expanded = sum(info.file_size for info in archive.infolist())
                if shutil.disk_usage(target).free < expanded + FREE_RESERVE_BYTES:
                    raise PrepareError('owned_extract_disk_pressure')
                receipt = extract_and_merge(wheel, row, target, ownership, limiter)
                receipts.append(receipt)
                state['completed_packages'].append(row['name']); save()
            files = tree_files(target / 'site', target)
            if files != ownership:
                raise PrepareError('unknown_or_missing_installed_tree_file')
            assert_sources(pins)
            after = system_readback()
            if after != before:
                raise PrepareError('system_stdlib_environment_changed_during_prepare')
            audit = {'schema_version': 1, 'required_packages': len(rows), 'excluded_target_packages': [row['name'] for row in lock['packages'] if not row['required_for_target']],
                     'target_environment': lock['target_environment'], 'target_readback_sha256': lock['target_readback_sha256'],
                     'selected_download_bytes': sum(row['bytes'] for row in rows), 'all_locked_download_bytes': lock['total_download_bytes'],
                     'packages': [receipt['metadata'] for receipt in receipts], 'marker_source': 'parent_completed_pinned_linux_marker_audit',
                     'actual_readback_before': before, 'actual_readback_after': after,
                     'disk_free_before': disk_before.free, 'disk_free_after': shutil.disk_usage(target).free,
                     'root_disk_free_before': root_disk_before.free,
                     'io_priority': state['io_priority'], 'payload_write_limit_bytes_per_second': WRITE_BYTES_PER_SECOND,
                     'payload_bytes_written': limiter.bytes, 'ongoing_free_reserve_bytes': FREE_RESERVE_BYTES,
                     'source_pins_before': pins, 'source_pins_after': pins}
            atomic_json(target / 'requirements-audit.json', audit, target)
            manifest = {'schema_version': 1, 'kind': 'private_linux_cp310_cuda_wheel_tree_metadata_only', 'owner': owner,
                        'files': files, 'tree_sha256': hashlib.sha256(canonical(files)).hexdigest(), 'packages': [row['name'] for row in rows],
                        'requirements_audit_sha256': digest(target / 'requirements-audit.json'),
                        'pth_processing': 'not_processed; future_entry_must_use_isolated_no_site_and_explicit_sys_path',
                        'inert_pth_files': [path for path in files if path.endswith('.pth')],
                        'wheel_entry_scripts_executed': False, 'package_code_imported': False,
                        'model_loaded': False, 'gpu_used': False, 'gpu_ready': None}
            atomic_json(manifest_path, manifest, target)
            state.update(state='site_assembled_metadata_verified', ended_at=time.time()); save()
            return manifest
        except BaseException as error:
            state.update(state='failed_or_interrupted', ended_at=time.time(), failure_code=str(error) if isinstance(error, PrepareError) else type(error).__name__)
            # Stage/merge journals remain for exact-pin recovery. Downloader
            # removes only its predeclared .part, and no unknown files are deleted.
            save()
            raise


def report_result(value):
    """Small parent-readable result in the independent owned job cwd only."""
    cwd = guarded(Path.cwd(), OWNED_BASE)
    if cwd == OWNED_BASE or cwd.is_relative_to(FIXED_TARGET) or FIXED_TARGET.is_relative_to(cwd):
        raise PrepareError('result_requires_independent_owned_job_cwd')
    if cwd.stat().st_uid != os.getuid() or stat.S_IMODE(cwd.stat().st_mode) & 0o022:
        raise PrepareError('result_requires_private_owned_job_cwd')
    atomic_json(cwd / 'runtime-result.json', value, cwd)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--execute', action='store_true')
    parser.add_argument('--target')
    parser.add_argument('--lock')
    parser.add_argument('--lock-sha256')
    parser.add_argument('--source-sha256')
    parser.add_argument('--python-sha256')
    parser.add_argument('--requirements-input')
    args = parser.parse_args(argv)
    if not args.execute:
        print(json.dumps({'state': 'not_executed', 'metadata_preparation_only': True, 'gpu_ready': None}))
        return 0
    if any(not getattr(args, value) for value in ('target', 'lock', 'lock_sha256', 'source_sha256', 'python_sha256', 'requirements_input')):
        parser.error('Explicit owned target, source/input/lock/interpreter pins are required')
    def stopped(signum, frame):
        raise PrepareError('owned_preparation_signal_stop')
    signal.signal(signal.SIGTERM, stopped)
    try:
        result = prepare(args)
        summary = {'schema_version': 1, 'state': 'metadata_tree_prepared_or_reverified', 'tree_sha256': result['tree_sha256'],
                   'requirements_audit_sha256': result['requirements_audit_sha256'],
                   'site_path': str(FIXED_TARGET / 'site'), 'file_count': len(result['files']),
                   'site_bytes': sum(spec['bytes'] for spec in result['files'].values()),
                   'packages': len(result['packages']), 'lock_sha256': args.lock_sha256,
                   'source_sha256': args.source_sha256, 'gpu_ready': None, 'model_loaded': False,
                   'package_code_imported': False, 'gpu_used': False}
        report_result(summary)
        print(json.dumps(summary))
        return 0
    except BaseException as error:
        # Never echo request URLs, proxy credentials, environment or traceback.
        summary = {'schema_version': 1, 'state': 'preparation_failed',
                   'code': str(error) if isinstance(error, PrepareError) else type(error).__name__,
                   'lock_sha256': args.lock_sha256, 'source_sha256': args.source_sha256, 'gpu_ready': None}
        try:
            report_result(summary)
        except (OSError, PrepareError):
            pass
        print(json.dumps(summary), file=sys.stderr)
        return 2


if __name__ == '__main__':
    raise SystemExit(main())
