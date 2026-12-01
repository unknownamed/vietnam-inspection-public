"""Cancel trusted CPU/Codex workers through their exact private Windows Job.

Frozen process_runner.py remains unchanged. Only the execution thread waits for
cleanup and closes handles; a cancellation caller never waits for worker exit.
"""

from __future__ import annotations

from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
from threading import Lock
import time
from uuid import uuid4

from .process_runner import CpuWorkerExecutor, WorkerExecutionError, _WindowsJob


class _OwnedJobCancel:
    def __init__(self, child):
        self.child, self.lock = child, Lock()

    def request(self):
        if not self.lock.acquire(blocking=False):
            return  # Execution thread already owns cleanup; never wait on it.
        try:
            if self.child.job is not None:
                self.child.api.checked(self.child.api.kernel.TerminateJobObject(self.child.job, 1))
        finally:
            self.lock.release()

    def cleanup(self):
        with self.lock:
            return self.child.cleanup()


class CancellableCpuWorkerExecutor(CpuWorkerExecutor):
    cancellation_mechanism = 'private_windows_job'

    def __init__(self, runtime_root, *args, cancellation_scope, cancellation_role, **kwargs):
        if cancellation_role not in {'planner', 'codegen'}:
            raise ValueError('research_cancel_windows_role_invalid')
        super().__init__(runtime_root, *args, **kwargs)
        self.cancellation_scope, self.cancellation_role = cancellation_scope, cancellation_role
        cancellation_scope.register_adapter(cancellation_role, self)

    def cancellation_configuration(self):
        return {'runtime_root': str(self.runtime_root), 'python_executable': str(self.python_executable),
            'execution_enabled': self.execution_enabled, 'timeout_seconds': self.timeout_seconds,
            'memory_limit_mb': self.memory_limit_mb, 'max_output_bytes': self.max_output_bytes,
            'worker_module': self.worker_module, 'module_search_paths': list(map(str, self.module_search_paths)),
            'max_cpu_threads': self.max_cpu_threads}

    def _verified_receipt(self, lease):
        try:
            path = Path(self.last_receipt_path)
            bound = lease.binding or {}
            if (path.is_symlink() or path.name != 'receipt.json' or path.stat().st_size > 32768
                    or path.parent.parent.resolve() != self.runtime_root or str(path) != bound.get('receipt_path')):
                return None, None
            raw = path.read_bytes();receipt = json.loads(raw)
            if (receipt.get('request_sha256') != lease.request_sha256 or receipt.get('manifest_sha256') != lease.manifest_sha256
                    or receipt.get('cwd') != bound.get('cwd') or receipt.get('run_id') != bound.get('run_id')
                    or receipt.get('worker_module') != self.worker_module
                    or receipt.get('cleanup_verified') is not True or receipt.get('payload_cleanup_verified') is not True
                    or type(receipt.get('remaining_processes')) is not int or receipt['remaining_processes'] != 0):
                return None, hashlib.sha256(raw).hexdigest()
            if receipt.get('os_start_attempted') is True:
                if (receipt.get('process_group') != 'private_windows_job' or receipt.get('job_assigned_before_resume') is not True
                        or receipt.get('breakaway_allowed') is not False
                        or type(receipt.get('pid')) is not int or receipt['pid'] <= 0
                        or type(receipt.get('process_created_filetime')) is not int or receipt['process_created_filetime'] <= 0
                        or type(receipt.get('owner_sid')) is not str or not re.fullmatch(r'S-\d+(?:-\d+)+', receipt['owner_sid'])):
                    return None, hashlib.sha256(raw).hexdigest()
            elif receipt.get('os_start_attempted') is not False:
                return None, hashlib.sha256(raw).hexdigest()
            return True, hashlib.sha256(raw).hexdigest()
        except (OSError, TypeError, ValueError):
            return None, None

    def _run(self, request_bytes, manifest_bytes):
        lease = self.cancellation_scope.reserve(self.cancellation_role,
            request_sha256=hashlib.sha256(request_bytes).hexdigest(), manifest_sha256=hashlib.sha256(manifest_bytes).hexdigest())
        self.last_receipt_path = None
        returned = False
        try:
            result = self._run_owned(request_bytes, manifest_bytes, lease)
            returned = True
            return result
        finally:
            verified, sha = self._verified_receipt(lease)
            lease.finish(cleanup_verified=verified, receipt_sha256=sha,
                evidence_ref=str(self.last_receipt_path) if self.last_receipt_path else 'windows-job:no-final-receipt')
            if returned and verified is not True:
                raise WorkerExecutionError('worker_cleanup_unverified', self.last_receipt_path)

    def _run_owned(self, request_bytes, manifest_bytes, lease):
        run_id = str(uuid4())
        run_dir = self.runtime_root / run_id
        run_dir.mkdir(parents=True, exist_ok=False)
        request_path, manifest_path, output_path = (run_dir / name for name in ('request.json', 'manifest.json', 'output.json'))
        receipt_path = run_dir / 'receipt.json'
        self.last_receipt_path = receipt_path
        lease.bind_receipt(run_id, run_dir, receipt_path, runtime_root=self.runtime_root)
        receipt = {'schema_version': 1, 'run_id': run_id, 'state': 'starting', 'device': 'cpu',
            'started_at': datetime.now(timezone.utc).isoformat(), 'cwd': str(run_dir),
            'python_executable': str(self.python_executable), 'worker_module': self.worker_module,
            'request_sha256': lease.request_sha256, 'manifest_sha256': lease.manifest_sha256,
            'memory_limit_mb': self.memory_limit_mb, 'max_cpu_threads': self.max_cpu_threads,
            'timeout_seconds': self.timeout_seconds, 'cleanup_verified': False, 'os_start_attempted': False,
            'service_run_id': lease.service_run_id, 'resource_id': lease.resource_id,
            'cancellation_mechanism': self.cancellation_mechanism}
        def save():
            path = run_dir / 'receipt.tmp'
            path.write_text(json.dumps(receipt, ensure_ascii=False, indent=2), encoding='utf-8')
            path.replace(receipt_path)
        child = control = None
        failure = interruption = result = None
        try:
            request_path.write_bytes(request_bytes);manifest_path.write_bytes(manifest_bytes);save()
            lease.raise_if_cancelled()
            args = [str(self.python_executable), '-B', '-m', self.worker_module,
                    '--request', str(request_path), '--manifest', str(manifest_path), '--output', str(output_path)]
            child = _WindowsJob();control = _OwnedJobCancel(child)
            lease.set_canceller(control.request)
            lease.raise_if_cancelled()
            receipt['os_start_attempted'] = True
            child.start(args, self._environment(run_dir), run_dir, self.memory_limit_mb)
            receipt.update(child.evidence);receipt['state'] = 'running';save()
            # A cancellation during suspended creation never resumes model/CLI code.
            lease.raise_if_cancelled()
            child.resume()
            deadline = time.monotonic() + self.timeout_seconds
            while True:
                if lease.cancelled:
                    raise WorkerExecutionError('worker_cancelled')
                if output_path.exists() and output_path.stat().st_size > self.max_output_bytes:
                    raise WorkerExecutionError('worker_output_too_large')
                exit_code = child.poll()
                if exit_code is not None:
                    receipt['exit_code'] = exit_code
                    if exit_code != 0:raise WorkerExecutionError('worker_failed')
                    break
                if time.monotonic() >= deadline:raise WorkerExecutionError('worker_timeout')
                time.sleep(.025)
            if not output_path.is_file() or output_path.is_symlink():raise WorkerExecutionError('worker_output_missing')
            with output_path.open('rb') as stream:raw = stream.read(self.max_output_bytes + 1)
            if len(raw) > self.max_output_bytes:raise WorkerExecutionError('worker_output_too_large')
            try:
                result = json.loads(raw, parse_constant=lambda _: (_ for _ in ()).throw(ValueError()))
            except (ValueError, UnicodeError, RecursionError):raise WorkerExecutionError('invalid_worker_output') from None
            if type(result) is not dict:raise WorkerExecutionError('invalid_worker_output')
            receipt.update(output_sha256=hashlib.sha256(raw).hexdigest(), state='succeeded')
        except WorkerExecutionError as error:
            failure = error.code
        except Exception:
            failure = 'worker_start_or_io_failed'
        except BaseException as error:
            failure, interruption = 'worker_interrupted', error
        finally:
            try:
                if control is not None:receipt.update(control.cleanup())
                else:receipt.update(cleanup_verified=True, remaining_processes=0)
            except (OSError, WorkerExecutionError):
                receipt['cleanup_verified'], failure = False, 'worker_cleanup_unverified'
            self._capture_usage(run_dir, receipt)
            if receipt['cleanup_verified']:
                try:
                    self._cleanup_payload(run_dir, run_id);receipt['payload_cleanup_verified'] = True
                except OSError:
                    receipt['payload_cleanup_verified'] = False;failure = failure or 'worker_io_cleanup_failed'
            else:failure = 'worker_cleanup_unverified'
            if failure is not None:receipt.update(state='failed', error_code=failure)
            receipt.update(finished_at=datetime.now(timezone.utc).isoformat(), cancellation_requested=lease.cancelled)
            save()
        if interruption is not None:raise interruption
        if failure is not None:raise WorkerExecutionError(failure, receipt_path) from None
        return result
