"""Owned CUDA arithmetic and cooperative drain probe; no model or TRAIN data.

The reviewed guardian owns admission, hard CPU/RAM limits, allocator admission,
continuous resource observations, runtime hashes, and process cleanup. This
worker neither signals other processes nor changes shared device settings.
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
import math
import os
from pathlib import Path
import re
import stat
import sys
import time

UID = 1015
ROOT = Path('/tmp/mnc-harness-1015')
GPU = 'GPU-00000000-0000-4000-8000-10eaa1d94080'
SCOPE = 'private_cuda_runtime_prepost_hash_and_512_matmul'


def require(ok, code):
    if ok is not True:
        raise ValueError('lab_quiescent_smoke_' + code)


def canonical(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True,
                      separators=(',', ':'), allow_nan=False).encode()


def pairs(items):
    value = {}
    for key, item in items:
        require(key not in value, 'duplicate_json_key')
        value[key] = item
    return value


def decode(raw):
    return json.loads(raw, object_pairs_hook=pairs,
        parse_constant=lambda value: require(False, 'nonfinite_json'))


def private_bytes(path, *, expected_sha256=None, limit=65536):
    """Private single-link no-follow FD; bounded read and stable identity."""
    path = Path(path)
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    with os.fdopen(fd, 'rb') as stream:
        before = os.fstat(stream.fileno())
        require(stat.S_ISREG(before.st_mode) and before.st_uid == UID
                and stat.S_IMODE(before.st_mode) == 0o600
                and before.st_nlink == 1 and 0 < before.st_size <= limit,
                'private_file_identity_required')
        raw = stream.read(limit + 1)
        after = os.fstat(stream.fileno())
        named = path.lstat()
        key = lambda s: (s.st_dev, s.st_ino, s.st_uid, s.st_mode, s.st_nlink,
                         s.st_size, s.st_mtime_ns, s.st_ctime_ns)
        require(key(before) == key(after) == key(named) and len(raw) == before.st_size,
                'private_file_changed')
    if expected_sha256 is not None:
        require(type(expected_sha256) is str
                and re.fullmatch(r'[0-9a-f]{64}', expected_sha256) is not None
                and hashlib.sha256(raw).hexdigest() == expected_sha256,
                'source_pin_changed')
    return raw


def own_identity(pid):
    proc = Path('/proc') / str(pid)
    fields = (proc / 'stat').read_text().rsplit(')', 1)[1].split()
    return {'pid': pid, 'uid': proc.stat().st_uid,
            'start_ticks': int(fields[19]), 'pgid': int(fields[2]),
            'cwd': os.readlink(proc / 'cwd'),
            'cgroup': (proc / 'cgroup').read_text()}


def write_once(cwd, name, value):
    require(name in ('cuda-smoke-result.json', 'quiescence-compute-finished.json')
            or re.fullmatch(r'quiescence-ack-[0-9]{6}\.json', name) is not None,
            'output_path_changed')
    target = cwd / name
    require(not target.exists() and not target.is_symlink(), 'immutable_output_already_exists')
    # Only this single worker writes ACK/result/finished names; the guardian
    # writes release names. A reader must never observe a half-written JSON.
    temporary = cwd / ('.' + name + '.' + str(os.getpid()) + '.pending')
    fd = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, 'wb') as stream:
        stream.write(canonical(value))
        stream.flush()
        os.fsync(stream.fileno())
    require(not target.exists() and not target.is_symlink(), 'immutable_output_already_exists')
    os.rename(temporary, target)


def run_arithmetic(torch, pacer, *, binding, allocator, write, clock=time.monotonic):
    """Injectable operations for source tests; main supplies the real runtime."""
    require(torch.__version__ == '2.9.1+cu128' and torch.version.cuda == '12.8'
            and torch.cuda.is_available(), 'runtime_not_matching')
    pacer.boundary('initializing', force=True)
    device_name = torch.cuda.get_device_name(0)
    pacer.boundary('training', force=True)
    started = clock()
    left = torch.ones((512, 512), device='cuda', dtype=torch.float32)
    right = torch.ones((512, 512), device='cuda', dtype=torch.float32)
    actual = left @ right
    torch.cuda.synchronize()
    require(bool((actual == 512).all().item()), 'arithmetic_failed')
    peak_allocated = torch.cuda.max_memory_allocated(0)
    peak_reserved = torch.cuda.max_memory_reserved(0)
    del actual, left, right
    torch.cuda.empty_cache()
    compute_seconds = clock() - started
    require(type(compute_seconds) in (int, float) and math.isfinite(compute_seconds)
            and compute_seconds >= 0, 'compute_clock_invalid')
    # This is the final CUDA operation. The matching release proves that its
    # actual synchronized drain was observed before CPU-only post-verification.
    pacer.boundary('training', force=True)
    pacing = pacer.evidence()
    require(pacing['completed_quiet_windows'] >= 3
            and pacing['training_gate_opened'] is True, 'quiet_windows_missing')
    finished = {'schema_version': 1, 'purpose': 'quiescent_gpu_compute_finished_v1',
                'binding': binding, 'last_release': pacing['last_release'],
                'no_more_gpu_launches': True}
    write('quiescence-compute-finished.json', finished)
    # No Torch or CUDA calls are permitted after publishing the finished marker.
    result = {'schema_version': 1, 'state': 'cuda_arithmetic_verified',
        'model_loaded': False, 'training_performed': False, 'cuda_math_passed': True,
        'torch': '2.9.1+cu128', 'cuda_build': '12.8', 'device_name': device_name,
        'gpu_uuid': binding['gpu_uuid'], **binding['worker'],
        'input_shape': [512, 512], 'dtype': 'float32',
        'peak_allocated_bytes': peak_allocated, 'peak_reserved_bytes': peak_reserved,
        'allocator_fraction': allocator['fraction'], 'compute_seconds': compute_seconds,
        'pacing': pacing, 'no_more_gpu_launches_after_finished_marker': True,
        'training_resume_authorized_by_this_probe': False,
        'hard_compute_partition': False, 'zero_impact_claimed': False}
    write('cuda-smoke-result.json', result)
    return result


def main():
    require(os.getuid() == UID and sys.flags.isolated and sys.flags.no_site
            and sys.dont_write_bytecode, 'owned_isolated_worker_required')
    cwd = Path.cwd()
    folder = cwd.lstat()
    require(cwd.parent == ROOT and stat.S_ISDIR(folder.st_mode)
            and folder.st_uid == UID and stat.S_IMODE(folder.st_mode) == 0o700,
            'private_job_directory_required')
    spec = decode(private_bytes(cwd / 'spec.json', limit=4*1024**2))
    command = spec['command']
    require(spec['cwd'] == str(cwd) and spec['own_uid'] == UID
            and spec['gpu_uuid'] == GPU == os.environ.get('CUDA_VISIBLE_DEVICES')
            and spec['policy']['mode'] == 'shared_runtime_probe'
            and command['runtime_probe_scope'] == SCOPE
            and command['arguments'] == [], 'fixed_probe_scope_required')
    require(command['entrypoint'] == str(Path(__file__).absolute()), 'entrypoint_changed')
    private_bytes(command['entrypoint'], expected_sha256=command['entrypoint_sha256'], limit=256*1024)
    pins = dict(command['readonly_file_pins'])
    require(len(pins) == len(command['readonly_file_pins']), 'duplicate_readonly_pin')
    profile_pin = command['quiescence_profile_pin']
    require(type(profile_pin) is list and len(profile_pin) == 2
            and profile_pin[0] == str(cwd / 'quiescence-profile.json')
            and pins.get(profile_pin[0]) == profile_pin[1], 'profile_pin_required')
    decode(private_bytes(profile_pin[0], expected_sha256=profile_pin[1]))
    protocol_path = cwd / 'quiescence-protocol.py'
    require(str(protocol_path) in pins, 'protocol_pin_required')
    protocol_raw = private_bytes(protocol_path, expected_sha256=pins[str(protocol_path)], limit=128*1024)
    module = importlib.util.module_from_spec(importlib.util.spec_from_loader('_fixed_quiescent_protocol', loader=None))
    sys.modules[module.__name__] = module
    exec(compile(protocol_raw, str(protocol_path), 'exec'), module.__dict__)
    binding = decode(private_bytes(cwd / 'quiescence-binding.json'))
    module.binding(binding)
    identity = own_identity(os.getpid())
    guardian = own_identity(binding['guardian_key'][0])
    require(binding['job_id'] == spec['job_id'] and binding['cwd'] == str(cwd)
            and binding['gpu_uuid'] == GPU
            and binding['profile_sha256'] == profile_pin[1]
            and binding['policy_sha256'] == hashlib.sha256(canonical(spec['policy'])).hexdigest()
            and binding['boot_id'] == Path('/proc/sys/kernel/random/boot_id').read_text().strip()
            and binding['worker'] == {k: identity[k] for k in ('pid', 'uid', 'start_ticks', 'pgid')}
            and identity['pid'] == identity['pgid'] and identity['cwd'] == str(cwd)
            and identity['uid'] == UID and guardian['uid'] == UID
            and guardian['cwd'] == str(cwd) and guardian['cgroup'] == identity['cgroup']
            and binding['guardian_key'] == [guardian['pid'], guardian['uid'], guardian['start_ticks']],
            'worker_guardian_binding_changed')
    allocator = decode(private_bytes(cwd / 'allocator-receipt.json'))
    require(allocator['gpu_uuid'] == GPU and allocator['runtime_probe_scope'] == SCOPE,
            'allocator_binding_changed')
    def read_optional(name):
        require(re.fullmatch(r'quiescence-release-[0-9]{6}\.json', name) is not None,
                'release_path_changed')
        try:
            return decode(private_bytes(cwd / name))
        except FileNotFoundError:
            return None
    import torch
    pacer = module.WorkerPacer(binding, write_once=lambda n, v: write_once(cwd, n, v),
        read_optional=read_optional, synchronize=torch.cuda.synchronize)
    run_arithmetic(torch, pacer, binding=binding, allocator=allocator,
                   write=lambda n, v: write_once(cwd, n, v))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
