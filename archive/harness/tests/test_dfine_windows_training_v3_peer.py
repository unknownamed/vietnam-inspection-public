"""Bootstrap-only fixtures: tiny owned files, no native process or ML imports."""
from hashlib import sha256
import importlib.util
import json
from pathlib import Path
import stat
import sys
from types import SimpleNamespace

import pytest

from mnc_harness import dfine_windows_checkpoint_migration_v5 as metadata


PROJECT = Path(__file__).resolve().parents[1]
SOURCE = PROJECT / 'mnc_harness/adapters/dfine_windows_training_worker_v3.py'


def worker():
    name = '_peer_windows_train_v3_bootstrap'
    spec = importlib.util.spec_from_file_location(name, SOURCE)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def package(tmp_path):
    value = worker()
    pins = {}
    for relative in sorted(value.ASSETS_CODE_FILES):
        path = tmp_path / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        raw = b'' if relative in value.EMPTY_PACKAGE_FILES else b'# tiny inert registered source\n'
        path.write_bytes(raw)
        pins[relative] = sha256(raw).hexdigest()
    relative = 'code/mnc_harness/adapters/dfine_worker.py'
    return SimpleNamespace(worker=value, root=tmp_path, pins=pins, positive=relative)


def test_only_two_exact_registered_markers_allow_empty_and_positive_source_uses_original_reader(package):
    calls = []

    def bounded_raw(path, pin, limit):
        calls.append((Path(path).relative_to(package.root).as_posix(), pin, limit))
        return metadata.bounded_raw(path, pin, limit)

    proof = package.worker.verified_assets_code(SimpleNamespace(bounded_raw=bounded_raw), package.root, package.pins)
    assert calls == [(relative, package.pins[relative], 512 * 1024)
                     for relative in sorted(package.pins) if relative not in package.worker.EMPTY_PACKAGE_FILES]
    assert proof['registered_empty_package_files'] == [
        'code/mnc_harness/__init__.py', 'code/mnc_harness/adapters/__init__.py']
    assert proof['checked_source_files'] == 7
    assert proof['model_or_payload_read'] is False


@pytest.mark.parametrize('mutation', ['missing_marker', 'extra_source', 'wrong_pin', 'nonempty_marker', 'other_empty_source'])
def test_empty_exception_does_not_extend_to_other_files_or_changed_markers(package, mutation):
    marker = sorted(package.worker.EMPTY_PACKAGE_FILES)[0]
    if mutation == 'missing_marker':
        package.pins.pop(marker)
    elif mutation == 'extra_source':
        package.pins['../unregistered.py'] = package.worker.EMPTY_SHA
    elif mutation == 'wrong_pin':
        package.pins[marker] = 'a' * 64
    elif mutation == 'nonempty_marker':
        (package.root / marker).write_bytes(b'x')
    else:
        (package.root / package.positive).write_bytes(b'')
        package.pins[package.positive] = package.worker.EMPTY_SHA
    with pytest.raises(ValueError, match='dfine_windows_(train|migration)_'):
        package.worker.verified_assets_code(metadata, package.root, package.pins)


@pytest.mark.parametrize('mutation', ['reparse', 'symlink', 'multilink', 'opened_identity', 'final_path_identity'])
def test_marker_reader_rejects_alias_and_unstable_fd_or_path(package, monkeypatch, mutation):
    marker = package.root / sorted(package.worker.EMPTY_PACKAGE_FILES)[0]
    original_lstat, original_stat = Path.lstat, Path.stat
    original_fstat = package.worker.os.fstat

    def changed(info, **updates):
        fields = ('st_dev', 'st_ino', 'st_mode', 'st_size', 'st_mtime_ns', 'st_nlink', 'st_file_attributes')
        result = {key: getattr(info, key, 0) for key in fields}
        result.update(updates)
        return SimpleNamespace(**result)

    if mutation in ('reparse', 'symlink'):
        def lstat(path, *args, **kwargs):
            info = original_lstat(path, *args, **kwargs)
            if path == marker:
                return changed(info, **({'st_file_attributes': 0x400} if mutation == 'reparse' else {'st_mode': stat.S_IFLNK}))
            return info
        monkeypatch.setattr(Path, 'lstat', lstat)
    elif mutation == 'opened_identity':
        monkeypatch.setattr(package.worker.os, 'fstat', lambda fd: changed(original_fstat(fd), st_ino=original_fstat(fd).st_ino + 1))
    else:
        calls = [0]

        def read_stat(path, *args, **kwargs):
            info = original_stat(path, *args, **kwargs)
            if path == marker:
                calls[0] += 1
                if mutation == 'multilink':
                    return changed(info, st_nlink=2)
                if calls[0] >= 2:
                    return changed(info, st_ino=info.st_ino + 1)
            return info
        monkeypatch.setattr(Path, 'stat', read_stat)
    with pytest.raises(ValueError, match='dfine_windows_train_'):
        package.worker.verified_assets_code(metadata, package.root, package.pins)


@pytest.mark.parametrize('kind', ['safe_code', 'arbitrary_value_error', 'permission_error'])
def test_early_diagnostic_keeps_stage_and_finite_errno_without_messages_paths_or_locals(monkeypatch, kind):
    value = worker()
    monkeypatch.setattr(value, '_PHASE', 'registered_assets_code')
    secret = 'private-token-and-user-directory-never-persist'
    error = (ValueError('dfine_windows_migration_bounded_file_required') if kind == 'safe_code' else
             ValueError(secret) if kind == 'arbitrary_value_error' else PermissionError(13, secret))
    namespace = {'error': error}
    exec(compile('def bootstrap_fixture():\n    hidden = "' + secret + '"\n    raise error\n', str(SOURCE), 'exec'), namespace)
    try:
        namespace['bootstrap_fixture']()
    except BaseException as caught:
        proof = value.bootstrap_diagnostic(caught)
    assert proof['phase'] == 'registered_assets_code'
    assert proof['raw_message_saved'] is False and proof['locals_or_environment_saved'] is False
    assert proof['frames'] == [{'source': SOURCE.name, 'function': 'bootstrap_fixture', 'line': 3}]
    assert proof['error_code'] == ('dfine_windows_migration_bounded_file_required' if kind == 'safe_code' else None)
    assert proof['errno'] == (13 if kind == 'permission_error' else None)
    serialized = json.dumps(proof)
    assert secret not in serialized and str(PROJECT) not in serialized
