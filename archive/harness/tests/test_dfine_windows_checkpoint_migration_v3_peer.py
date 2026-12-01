"""Small real FD fixtures only; no Torch, native processes or runtime scan."""
import hashlib
import importlib.util
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

PROJECT = Path(__file__).resolve().parents[1]


@pytest.fixture
def io(tmp_path, monkeypatch):
    path = PROJECT/'tools/migrate-dfine-windows-checkpoint-v3.py'
    spec = importlib.util.spec_from_file_location('_peer_migration_v3_small_fd', path)
    helper = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(helper)
    env, base = tmp_path/'env', tmp_path/'base'
    env.mkdir(); base.mkdir()
    empty, positive, base_empty = env/'empty', env/'positive', base/'base-empty'
    empty.write_bytes(b''); positive.write_bytes(b'fixed fixture'); base_empty.write_bytes(b'')
    row = lambda p: {'path': p.name, 'bytes': p.stat().st_size, 'sha256': hashlib.sha256(p.read_bytes()).hexdigest()}
    manifest = {'schema_version': 1, 'purpose': 'dfine_windows_private_runtime_inventory_v1',
                'environment': str(env), 'base_python_root': str(base),
                'files': [row(empty), row(positive)], 'base_python_files': [row(base_empty)]}
    raw = json.dumps(manifest).encode(); manifest_path = env/'installed-runtime-manifest.json'
    manifest_path.write_bytes(raw)
    def bounded(path, expected, limit):
        value = Path(path).read_bytes()
        assert len(value) <= limit
        if hashlib.sha256(value).hexdigest() != expected:
            raise ValueError('explicit_fixture_manifest_pin_changed')
        return value
    contract = SimpleNamespace(LIMIT=2*1024**3, RATE=1024**6, RUNTIME_SHA=hashlib.sha256(raw).hexdigest(),
                               parse=json.loads, bounded_raw=bounded)
    checks = []
    monitor = SimpleNamespace(sample=lambda: checks.append(True))
    files = helper.Files(contract, monitor, 'S-1-peer', [tmp_path],
                         sid_reader=lambda p: 'S-1-peer', opener=lambda p: p.open('rb'))
    monkeypatch.setattr(helper, 'sys', SimpleNamespace(base_prefix=str(base)))
    return SimpleNamespace(helper=helper, files=files, empty=empty, positive=positive, base_empty=base_empty,
                           env=env, base=base, manifest=manifest, manifest_path=manifest_path,
                           contract=contract, checks=checks)


def bind(p):
    p.files.bind_runtime(p.manifest_path, p.env)


def test_only_runtime_hash_accepts_registered_empty_fd_and_samples_monitor(io):
    p = io; bind(p)
    before = len(p.checks)
    assert p.files.runtime_hash(p.empty) == hashlib.sha256(b'').hexdigest()
    assert p.files.runtime_hash(p.base_empty) == hashlib.sha256(b'').hexdigest()
    assert len(p.checks) > before
    assert p.files.runtime_hash(p.positive) == p.files.hash(p.positive) == hashlib.sha256(b'fixed fixture').hexdigest()
    for action in (p.files.reader, p.files.hash):
        with pytest.raises(ValueError, match='payload_limit'):
            action(p.empty)


@pytest.mark.parametrize('bound', [False, True])
def test_unregistered_empty_path_never_gains_runtime_permission(io, bound):
    if bound: bind(io)
    other = io.env/'unregistered'; other.write_bytes(b'')
    with pytest.raises(ValueError, match='runtime_path_not_registered'):
        io.files.runtime_hash(other if bound else io.empty)


def test_registered_empty_size_change_is_rejected(io):
    bind(io); io.empty.write_bytes(b'x')
    with pytest.raises(ValueError, match='runtime_size_changed'):
        io.files.runtime_hash(io.empty)


def test_empty_read_requires_actual_open_fd_and_detects_change_before_open(io):
    bind(io)
    def replaced(path):
        path.write_bytes(b'x')
        return path.open('rb')
    io.files.opener = replaced
    with pytest.raises(ValueError, match='open_identity_changed'):
        io.files.runtime_hash(io.empty)


def test_empty_fd_close_rechecks_path_identity(io, monkeypatch):
    bind(io)
    original = io.files.checked; calls = []
    def changed(path, **kwargs):
        result = original(path, **kwargs)
        if Path(path) == io.empty:
            calls.append(True)
            if len(calls) == 2:
                return SimpleNamespace(st_dev=result.st_dev, st_ino=result.st_ino + 1,
                                       st_size=result.st_size, st_mtime_ns=result.st_mtime_ns, st_nlink=result.st_nlink)
        return result
    monkeypatch.setattr(io.files, 'checked', changed)
    with pytest.raises(ValueError, match='reader_changed'):
        io.files.runtime_hash(io.empty)


def test_foreign_sid_empty_file_is_rejected_before_open(io):
    bind(io); io.files.sid_reader = lambda p: 'S-1-other'
    io.files.opener = lambda p: pytest.fail('foreign owner must fail before FD open')
    with pytest.raises(ValueError, match='file_owner_changed'):
        io.files.runtime_hash(io.empty)


@pytest.mark.parametrize('change', ['manifest_pin', 'base', 'negative', 'above_limit', 'parent_path', 'duplicate'])
def test_binding_rejects_wrong_pinned_inventory_namespace(io, change):
    p = io; value = p.manifest
    if change == 'manifest_pin': p.contract.RUNTIME_SHA = 'a'*64
    else:
        if change == 'base': value['base_python_root'] = str(p.base/'different')
        elif change == 'negative': value['files'][0]['bytes'] = -1
        elif change == 'above_limit': value['files'][0]['bytes'] = p.contract.LIMIT + 1
        elif change == 'parent_path': value['files'][0]['path'] = '../empty'
        else: value['files'].append(value['files'][0].copy())
        raw = json.dumps(value).encode(); p.manifest_path.write_bytes(raw)
        p.contract.RUNTIME_SHA = hashlib.sha256(raw).hexdigest()
    with pytest.raises(ValueError): bind(p)
    assert p.files.runtime_files is None
