"""One source-pinned Linux CPU exit fixture; inert without --execute.

Only this owned process exits. No model, GPU, subprocess, signal or network API
is used. See proc_pid_cwd(5), pthread_exit(3), and Python ctypes.CDLL docs.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import stat
from uuid import UUID, uuid4

ROOT = Path('/tmp/mnc-harness-1015')
UID = 1015
BASENAME = 'terminal-pending-cpu-fixture.py'
MARKER = 'terminal-pending-cpu-finished.json'
DELAY_SECONDS = .6


def require(ok, code):
    if ok is not True:
        raise ValueError('lab_terminal_cpu_fixture_' + code)


def identity(pid):
    folder = Path('/proc') / str(pid)
    before = (folder / 'stat').read_text(encoding='ascii')
    tail = before[before.rfind(')') + 2:].split()
    require(len(tail) >= 20 and int(before.split(' ', 1)[0]) == pid,
            'proc_stat_required')
    uid = folder.stat().st_uid
    after = (folder / 'stat').read_text(encoding='ascii')
    later = after[after.rfind(')') + 2:].split()
    require(uid == UID and tail[19] == later[19] and tail[2] == later[2],
            'stable_own_proc_required')
    return {'pid': pid, 'uid': uid, 'start_ticks': int(tail[19]),
            'pgid': int(tail[2])}


def source_hash(cwd):
    path = Path(__file__).absolute()
    require(path == cwd / BASENAME, 'fixed_entrypoint_required')
    info = path.lstat()
    require(stat.S_ISREG(info.st_mode) and info.st_uid == UID
            and info.st_nlink == 1 and not path.is_symlink()
            and 0 < info.st_size <= 128 * 1024, 'owned_plain_source_required')
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    with os.fdopen(fd, 'rb') as stream:
        first = os.fstat(stream.fileno())
        raw = stream.read(128 * 1024 + 1)
        last = os.fstat(stream.fileno())
    final = path.lstat()
    key = lambda value: (value.st_dev, value.st_ino, value.st_uid,
                         value.st_nlink, value.st_size, value.st_mtime_ns)
    require(all(key(item) == key(info) for item in (first, last, final))
            and len(raw) == info.st_size, 'source_changed')
    return hashlib.sha256(raw).hexdigest()


def publish_marker(cwd, value):
    """Publish once inside the preverified private, otherwise idle job folder."""
    target = cwd / MARKER
    require(not target.exists() and not target.is_symlink(), 'marker_exists')
    temporary = cwd / ('.terminal-pending-' + uuid4().hex + '.tmp')
    raw = json.dumps(value, sort_keys=True, separators=(',', ':'),
                     allow_nan=False).encode('ascii')
    fd = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, 'wb') as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    require(not target.exists() and not target.is_symlink(), 'marker_exists')
    os.rename(temporary, target)


def execute():
    require(os.name == 'posix' and os.getuid() == UID and os.geteuid() == UID,
            'fixed_linux_uid_required')
    cwd = Path(os.getcwd())
    require(cwd.parent == ROOT and str(UUID(cwd.name)) == cwd.name,
            'private_job_folder_required')
    for folder in (ROOT, cwd):
        info = folder.lstat()
        require(stat.S_ISDIR(info.st_mode) and info.st_uid == UID
                and not folder.is_symlink() and not info.st_mode & 0o077,
                'private_owned_folder_required')
    worker = identity(os.getpid())
    require(worker['pgid'] == worker['pid'], 'own_session_leader_required')
    guardian = identity(os.getppid())
    value = {'schema_version': 1,
             'purpose': 'owned_cpu_terminal_pending_fixture_finished_v1',
             'job_id': cwd.name, 'worker': worker,
             'guardian_key': [guardian[k] for k in ('pid', 'uid', 'start_ticks')],
             'worker_sha256': source_hash(cwd), 'no_GPU_calls': True}
    # CDLL releases the GIL; the sole remaining thread can finish independently.
    import ctypes
    import threading
    import time
    libc = ctypes.CDLL(None)
    exit_main = libc.pthread_exit
    exit_main.argtypes = [ctypes.c_void_p]
    exit_main.restype = None
    ready = threading.Event()

    def finish_this_process():
        ready.set()
        time.sleep(DELAY_SECONDS)
        os._exit(0)

    publish_marker(cwd, value)
    thread = threading.Thread(target=finish_this_process, daemon=False)
    thread.start()
    require(ready.wait(1.), 'bounded_thread_start_required')
    exit_main(None)
    raise RuntimeError('lab_terminal_cpu_fixture_pthread_exit_returned')


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--execute', action='store_true')
    args = parser.parse_args(argv)
    if args.execute:
        execute()
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
