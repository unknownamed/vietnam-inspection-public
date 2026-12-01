"""Regression for actual Windows wheel RECORD aliases; no package imports."""
import importlib.util
from pathlib import Path
import pytest

path = Path(__file__).resolve().parents[1] / 'tools/verify-patchcore-installed-runtime.py'
spec = importlib.util.spec_from_file_location('_local_record_alias', path)
verifier = importlib.util.module_from_spec(spec)
spec.loader.exec_module(verifier)


def test_blank_windows_alias_retains_the_supplied_payload_hash():
    text = 'pkg/file.py,,\npkg\\file.py,sha256=abc,10\n'
    rows = verifier.record_members(text)
    assert len(rows) == 1
    assert rows['pkg/file.py']['hash'] == 'sha256=abc'
    assert rows['pkg/file.py']['bytes'] == 10
    assert verifier.record_members('\n'.join(reversed(text.strip().splitlines())))['pkg/file.py']['hash'] == 'sha256=abc'


def test_conflicting_alias_hashes_are_rejected():
    with pytest.raises(ValueError, match='alias_conflict'):
        verifier.record_members('pkg/file.py,sha256=abc,10\npkg\\file.py,sha256=def,10\n')
