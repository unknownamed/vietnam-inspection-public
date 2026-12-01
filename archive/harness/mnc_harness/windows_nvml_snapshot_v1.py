"""Explicit Win64 read-only NVML sampler; importing does not load any DLL.

Matches runner_v12.gpu_snapshot's four output keys. One explicit sampler owns
one nvmlInit_v2/nvmlShutdown reference, no subprocess, thread, CUDA/model API,
enumeration fallback, device control, reload or cached-success fallback.

NVML native calls cannot be preempted by a Python timeout. Deadline checks before
and after each call reject late observations; they do not promise hard latency.
The host's original protection/lease/source/resource rules remain authoritative.
UUID lookup may initialize NVML device state (NVIDIA documents this); this module
does not create a CUDA compute context. No production source is changed here.

Official ABI references, read during preparation:
https://docs.nvidia.com/deploy/nvml-api/latest/api/structnvmlMemory__t.html
https://docs.nvidia.com/deploy/nvml-api/latest/api/structnvmlUtilization__t.html
https://docs.nvidia.com/deploy/nvml-api/latest/api/group__nvmlDeviceQueries.html
https://docs.nvidia.com/deploy/nvml-api/latest/api/group__nvmlInitializationAndCleanup.html
"""
import ctypes
import hashlib
import math
import os
from pathlib import Path
import platform
import re
import stat
from threading import Lock
import time


DLL_PIN = {
    'path': 'C:/Windows/System32/nvml.dll',
    'sha256': 'df44b5c207f289db4ac9ae4b9a1754c5a9901b2f7d01b160830cd29c10a28308',
    'bytes': 1408744,
}
OUTPUT_KEYS = frozenset(('uuid', 'free_MiB', 'used_MiB', 'utilization_percent'))
_UUID = re.compile(r'GPU-[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}')
_LOAD_FLAGS = 0x00000100 | 0x00000800  # DLL_LOAD_DIR | SYSTEM32, never PATH/CWD


class NVMLSnapshotError(RuntimeError):
    """Unknown/error/late observation, never a valid pressure or ready verdict."""


class _MemoryInfo(ctypes.Structure):
    _fields_ = [('total', ctypes.c_ulonglong), ('free', ctypes.c_ulonglong),
                ('used', ctypes.c_ulonglong)]


class _Utilization(ctypes.Structure):
    _fields_ = [('gpu', ctypes.c_uint), ('memory', ctypes.c_uint)]


def _require(ok, code):
    if ok is not True:
        raise NVMLSnapshotError(code)


def _signature(info, *, join=False):
    base = (info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns,
            info.st_nlink, stat.S_IFMT(info.st_mode), getattr(info, 'st_file_attributes', 0))
    # Windows Path ctime and CRT fstat ctime have different semantics. Preserve
    # each strictly within its own API; exclude ctime only at the cross-API join.
    return base if join else base + (info.st_ctime_ns,)


def _plain(path):
    path = Path(path)
    _require(path.is_absolute() and '..' not in path.parts, 'absolute_fixed_DLL_path')
    for part in (path, *path.parents):
        info = part.lstat()
        _require(not stat.S_ISLNK(info.st_mode)
                 and not getattr(info, 'st_file_attributes', 0) & 0x400, 'DLL_no_reparse_alias')
    _require(path.resolve() == path.absolute(), 'DLL_exact_canonical_path')
    return path


def _abi():
    _require(os.name == 'nt' and platform.machine().upper() in ('AMD64', 'X86_64')
             and ctypes.sizeof(ctypes.c_void_p) == 8, 'fixed_native_Windows_x64_only')
    _require(ctypes.sizeof(ctypes.c_uint) == 4 and ctypes.sizeof(ctypes.c_ulonglong) == 8
             and ctypes.sizeof(_MemoryInfo) == 24
             and [_MemoryInfo.total.offset, _MemoryInfo.free.offset, _MemoryInfo.used.offset] == [0, 8, 16]
             and ctypes.sizeof(_Utilization) == 8
             and [_Utilization.gpu.offset, _Utilization.memory.offset] == [0, 4], 'known_NVML_v1_ABI')


def _loaded_path(library):
    # Fixed OS library, one read-only loader-path query. No arbitrary DLL search.
    kernel = ctypes.WinDLL('C:/Windows/System32/kernel32.dll', winmode=0x00000800)
    query = kernel.GetModuleFileNameW
    query.argtypes = [ctypes.c_void_p, ctypes.c_wchar_p, ctypes.c_uint]
    query.restype = ctypes.c_uint
    buffer = ctypes.create_unicode_buffer(32768)
    count = query(ctypes.c_void_p(library._handle), buffer, len(buffer))
    _require(0 < count < len(buffer), 'loaded_DLL_path_known')
    return _plain(Path(buffer.value))


class WindowsNVMLSnapshot:
    """Explicit lifetime; close after use. Constructor loads only pinned NVML.

    Per sample the held DLL FD/path identity is rechecked; full SHA is checked
    before/after library initialization and at close. The observed System32 DLL
    is an official installed hard link: link count must remain identical but is
    not arbitrarily required to equal one. No filesystem content is modified.
    """
    def __init__(self, uuid, *, dll_pin):
        _abi()
        _require(type(uuid) is str and _UUID.fullmatch(uuid) is not None, 'exact_physical_GPU_UUID')
        _require(type(dll_pin) is dict and dll_pin == DLL_PIN, 'exact_reviewed_installed_DLL_pin')
        self.uuid = uuid
        self._mutex = Lock()
        self._stream = None
        self._library = None
        self._initialized = False
        self._closed = False
        self._last = None
        self.initialization = {'started_monotonic': time.monotonic(), 'started_UTC_epoch': time.time()}
        self.path = _plain(Path(DLL_PIN['path']))
        try:
            self._path_first = self.path.lstat()
            _require(stat.S_ISREG(self._path_first.st_mode) and self._path_first.st_size == DLL_PIN['bytes'],
                     'bounded_regular_installed_DLL')
            self._stream = self.path.open('rb')
            self._fd_first = os.fstat(self._stream.fileno())
            self._identity(full_hash=True)
            # Windows x64 has a unified native calling convention. Reject other
            # architectures rather than guessing cdecl/stdcall or struct layout.
            self._library = ctypes.CDLL(str(self.path), winmode=_LOAD_FLAGS)
            _require(_loaded_path(self._library) == self.path, 'same_loaded_pinned_DLL')
            self._init = self._function('nvmlInit_v2', [])
            self._shutdown = self._function('nvmlShutdown', [])
            self._by_uuid = self._function('nvmlDeviceGetHandleByUUID', [ctypes.c_char_p, ctypes.POINTER(ctypes.c_void_p)])
            self._uuid = self._function('nvmlDeviceGetUUID', [ctypes.c_void_p, ctypes.c_char_p, ctypes.c_uint])
            self._memory = self._function('nvmlDeviceGetMemoryInfo', [ctypes.c_void_p, ctypes.POINTER(_MemoryInfo)])
            self._utilization = self._function('nvmlDeviceGetUtilizationRates', [ctypes.c_void_p, ctypes.POINTER(_Utilization)])
            self._check(self._init(), 'init')
            self._initialized = True
            self._device = ctypes.c_void_p()
            self._check(self._by_uuid(uuid.encode('ascii'), ctypes.byref(self._device)), 'UUID_handle')
            _require(bool(self._device.value), 'non_null_GPU_handle')
            _require(self._device_uuid() == uuid, 'exact_handle_UUID')
            self._identity(full_hash=True)
        except BaseException:
            self.close()
            raise
        finally:
            self.initialization.update(ended_monotonic=time.monotonic(), ended_UTC_epoch=time.time())

    def _function(self, name, arguments):
        try:
            function = getattr(self._library, name)
        except AttributeError as error:
            raise NVMLSnapshotError('required_NVML_symbol_missing') from error
        function.argtypes, function.restype = arguments, ctypes.c_int
        return function

    @staticmethod
    def _check(code, stage):
        _require(type(code) is int and code == 0, 'NVML_' + stage + '_unknown_or_error_' + str(code))

    def _identity(self, *, full_hash=False):
        current = _plain(self.path).lstat()
        descriptor = os.fstat(self._stream.fileno())
        _require(_signature(current) == _signature(self._path_first)
                 and _signature(descriptor) == _signature(self._fd_first)
                 and _signature(current, join=True) == _signature(descriptor, join=True), 'DLL_FD_path_identity_changed')
        if full_hash:
            self._stream.seek(0)
            raw = self._stream.read(DLL_PIN['bytes'] + 1)
            _require(len(raw) == DLL_PIN['bytes'] and hashlib.sha256(raw).hexdigest() == DLL_PIN['sha256'], 'DLL_SHA_changed')
            _require(_signature(os.fstat(self._stream.fileno())) == _signature(descriptor)
                     and _signature(_plain(self.path).lstat()) == _signature(current), 'DLL_changed_during_hash')

    def _device_uuid(self):
        value = ctypes.create_string_buffer(96)
        self._check(self._uuid(self._device, value, len(value)), 'UUID_read')
        try:
            return value.value.decode('ascii', errors='strict')
        except UnicodeError as error:
            raise NVMLSnapshotError('unknown_UUID_text') from error

    @property
    def last_observation(self):
        return None if self._last is None else dict(self._last)

    def gpu_snapshot(self, uuid, timeout=.5):
        """Exact legacy result schema; errors raise, with no previous-value reuse.

        MiB is integer floor(bytes/1048576). Free-memory rounding is conservative;
        no headroom/PSI/lease threshold is selected or changed by this sampler.
        Timing metadata is separate so the existing four-field contract is exact.
        """
        _require(self._mutex.acquire(blocking=False), 'concurrent_sample_not_allowed')
        started, wall = time.monotonic(), time.time()
        observation = {'started_monotonic': started, 'started_UTC_epoch': wall, 'known': False}
        self._last = None
        try:
            _require(not self._closed and self._initialized, 'sampler_explicitly_initialized')
            _require(uuid == self.uuid, 'same_configured_GPU_UUID')
            _require(type(timeout) in (int, float) and math.isfinite(timeout) and 0 < timeout <= .5,
                     'same_bounded_actual_GPU_deadline')
            deadline = started + timeout
            def checkpoint():
                _require(time.monotonic() <= deadline, 'GPU_collection_actual_deadline_exceeded')
            checkpoint(); self._identity(); checkpoint()
            observed_uuid = self._device_uuid(); checkpoint()
            _require(observed_uuid == self.uuid, 'same_live_handle_UUID')
            memory, utilization = _MemoryInfo(), _Utilization()
            self._check(self._memory(self._device, ctypes.byref(memory)), 'memory'); checkpoint()
            self._check(self._utilization(self._device, ctypes.byref(utilization)), 'utilization'); checkpoint()
            _require(0 < memory.total < 2**64 - 1 and memory.free <= memory.total
                     and memory.used <= memory.total and memory.free + memory.used == memory.total
                     and 0 <= utilization.gpu <= 100 and 0 <= utilization.memory <= 100,
                     'complete_known_NVML_metrics')
            self._identity(); checkpoint()
            result = {'uuid': observed_uuid, 'free_MiB': int(memory.free // 1048576),
                      'used_MiB': int(memory.used // 1048576), 'utilization_percent': int(utilization.gpu)}
            ended = time.monotonic()
            _require(ended <= deadline, 'GPU_collection_actual_deadline_exceeded')
            observation.update(known=True, ended_monotonic=ended, ended_UTC_epoch=time.time(), elapsed_seconds=ended-started)
            self._last = observation
            return result
        except BaseException as error:
            ended = time.monotonic()
            observation.update(ended_monotonic=ended, ended_UTC_epoch=time.time(), elapsed_seconds=ended-started,
                               error_type=type(error).__name__)
            if isinstance(error, NVMLSnapshotError):
                observation['failure_code'] = str(error)[:160]
            self._last = observation
            raise
        finally:
            self._mutex.release()

    def close(self):
        if self._closed:
            return
        _require(self._mutex.acquire(blocking=False), 'cannot_close_during_active_sample')
        self._closed = True
        try:
            if self._initialized:
                # Drop only our own successful init reference. No GPU reset,
                # process signal, worker retirement or other user's reference.
                self._initialized = False
                self._check(self._shutdown(), 'shutdown')
            if self._stream is not None:
                self._identity(full_hash=True)
        finally:
            if self._stream is not None:
                self._stream.close()
                self._stream = None
            self._mutex.release()

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.close()
