"""Reviewed metadata-reader profile for the frozen TRAIN V5 controller.

Only three declared reader/boundary repairs are permitted. This module grants no
model, SSH, cleanup, ledger-adoption or checkpoint qualification authority.
"""
from __future__ import annotations

import ast
import hashlib
import json
from pathlib import Path
import re

CORE_PATH = 'tools/run-lab-dfine-train-v5.py'
CORE_SHA256 = '1462272b3f213ef49d8da08b855b55b7f66cdc05d66167c274e95395a99f75c5'
AUDITOR_PATH = 'mnc_harness/dfine_audit_reader.py'
WRAPPER_PATH = 'tools/run-lab-dfine-train-audited.py'
POST_AUDIT_SHA256 = '05d4e15af3d6b7ed711b784a12d2fb4c1a6ee2b7b4c3163bb797bb2058ddad85'
PATCHED_POST_AUDIT_SHA256 = '6816fd34f1ee802506152f0acd13a8bdfc50313795e6aa3b1f1a62c9a3f367ff'
CHANGES = ('progress_file_identity_name_v1', 'generation_payload_identity_name_v1', 'yield_report_json_equivalence_v1')
_SHA = re.compile(r'[0-9a-f]{64}\Z')


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=False, allow_nan=False).encode()


def _plain(path):
    path = Path(path).absolute()
    for node in (path, *path.parents):
        if node.is_symlink() or node.exists() and getattr(node.lstat(), 'st_file_attributes', 0) & 0x400:
            raise ValueError('dfine_audit_reader_source_alias')
    return path


def read_pin(path, sha256, limit=512*1024):
    if type(sha256) is not str or not _SHA.fullmatch(sha256):
        raise ValueError('dfine_audit_reader_source_pin_required')
    path = _plain(path)
    before = path.stat()
    if not path.is_file() or before.st_nlink != 1 or not 0 < before.st_size <= limit:
        raise ValueError('dfine_audit_reader_source_size_invalid')
    raw = path.read_bytes()
    after = path.stat()
    key = lambda s: (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns)
    if key(before) != key(after) or digest(raw) != sha256:
        raise ValueError('dfine_audit_reader_source_changed')
    return raw


def patch_post_audit(source):
    if type(source) is not str or digest(source.encode()) != POST_AUDIT_SHA256:
        raise ValueError('dfine_audit_reader_original_script_changed')
    begin = source.index("\naudit['progress_journal']=None\n")
    end = source.index('\nhost_pressure()\n', begin)
    progress = source[begin:end]
    pairs = (
        ('identity=lambda s:', 'progress_file_identity=lambda s:', 1),
        ('identity(st)', 'progress_file_identity(st)', 3),
        ('identity(os.fstat(stream.fileno()))', 'progress_file_identity(os.fstat(stream.fileno()))', 2),
        ('identity(journal.lstat())', 'progress_file_identity(journal.lstat())', 1),
    )
    patched = progress
    for old, new, count in pairs:
        if patched.count(old) != count:
            raise ValueError('dfine_audit_reader_progress_patch_shape_changed')
        patched = patched.replace(old, new)
    patched = source[:begin]+patched+source[end:]
    for old, new in (
        ('info=payload_path.lstat();identity=private_identity(info)', 'info=payload_path.lstat();payload_file_identity=private_identity(info)'),
        ("payloads[str(payload_path)]={'path':str(payload_path),'bytes':info.st_size,'identity':identity}",
         "payloads[str(payload_path)]={'path':str(payload_path),'bytes':info.st_size,'identity':payload_file_identity}"),
    ):
        if patched.count(old) != 1:
            raise ValueError('dfine_audit_reader_payload_patch_shape_changed')
        patched = patched.replace(old, new)
    if digest(patched.encode()) != PATCHED_POST_AUDIT_SHA256:
        raise ValueError('dfine_audit_reader_patched_script_changed')
    # Renaming back must recover all original syntax, including constants.
    reverted = patched.replace('progress_file_identity', 'identity').replace('payload_file_identity', 'identity')
    if ast.dump(ast.parse(reverted)) != ast.dump(ast.parse(source)):
        raise ValueError('dfine_audit_reader_progress_ast_changed')
    return patched


def patched_successor_function(core_raw):
    if digest(core_raw) != CORE_SHA256:
        raise ValueError('dfine_audit_reader_core_changed')
    tree = ast.parse(core_raw)
    matches = [node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name == 'verified_yield_successor']
    if len(matches) != 1:
        raise ValueError('dfine_audit_reader_successor_function_missing')
    source = ast.get_source_segment(core_raw.decode(), matches[0])
    old = 'json.loads(original)!=report'
    new = 'canonical_bytes(json.loads(original))!=canonical_bytes(report)'
    if source.count(old) != 1:
        raise ValueError('dfine_audit_reader_successor_patch_shape_changed')
    patched = source.replace(old, new)
    if ast.dump(ast.parse(patched.replace(new, old))) != ast.dump(ast.parse(source)):
        raise ValueError('dfine_audit_reader_successor_ast_changed')
    return patched


def profile_value(root):
    root = _plain(root)
    return {'schema_version': 1, 'purpose': 'reviewed_dfine_train_v5_metadata_reader_profile_v1',
        'core': {'path': CORE_PATH, 'sha256': CORE_SHA256},
        'auditor': {'path': AUDITOR_PATH, 'sha256': digest((root/AUDITOR_PATH).read_bytes())},
        'wrapper': {'path': WRAPPER_PATH, 'sha256': digest((root/WRAPPER_PATH).read_bytes())},
        'changes': list(CHANGES), 'original_post_audit_sha256': POST_AUDIT_SHA256,
        'patched_post_audit_sha256': PATCHED_POST_AUDIT_SHA256,
        'normal_reader_failure_recovery_connected': False,
        'model_guard_binding_budget_unchanged': True}


def validate_profile(root, path, sha256):
    root = _plain(root)
    raw = read_pin(path, sha256, 16384)
    value = json.loads(raw)
    expected = profile_value(root)
    if type(value) is not dict or canonical(value) != raw or canonical(expected) != raw:
        raise ValueError('dfine_audit_reader_profile_changed')
    for name in ('core', 'auditor', 'wrapper'):
        row = value[name]
        read_pin(root/row['path'], row['sha256'])
    return value


def report_profile(value, path, sha256):
    return {'profile': {'path': str(Path(path).absolute()), 'sha256': sha256},
        'core_sha256': value['core']['sha256'], 'auditor_sha256': value['auditor']['sha256'],
        'wrapper_sha256': value['wrapper']['sha256'], 'changes': list(CHANGES),
        'patched_post_audit_sha256': PATCHED_POST_AUDIT_SHA256,
        'normal_reader_failure_recovery_connected': False}


def validate_report_profile(report, expected):
    if type(report) is not dict or canonical(report.get('audit_reader_profile')) != canonical(expected):
        raise ValueError('dfine_audit_reader_report_profile_missing_or_changed')
    return True
