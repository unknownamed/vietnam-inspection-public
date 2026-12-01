"""Pure token-audit boundaries; never invoke native CLI, DB, or a model."""
import importlib.util
import json
from pathlib import Path
import sqlite3
import subprocess

import pytest

SOURCE=Path(__file__).resolve().parents[1]/'tools/audit-comparison-completed-token-context.py'
spec=importlib.util.spec_from_file_location('completed_token_audit_test',SOURCE)
m=importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)


def test_utf8_prefix_counts_bytes_without_partial_character():
    assert m.common_prefix_bytes('한글A','한글B')==6
    assert m.common_prefix_bytes('abc','abcd')==3
    assert m.common_prefix_bytes('A','B')==0


def test_no_dispatch_or_DB_guard_restores_bindings():
    original_sql,original_popen=sqlite3.connect,subprocess.Popen
    with m.no_dispatch_or_DB():
        with pytest.raises(ValueError,match='no_process_or_DB'):
            sqlite3.connect(':memory:')
        with pytest.raises(ValueError,match='no_process_or_DB'):
            subprocess.Popen(['never-executed'])
    assert sqlite3.connect is original_sql
    assert subprocess.Popen is original_popen


def test_default_inert_does_not_audit_or_publish(monkeypatch,capsys):
    monkeypatch.setattr(m,'audit',lambda:pytest.fail('audit called without explicit flag'))
    assert m.main([])==0
    assert json.loads(capsys.readouterr().out)=={'state':'not_audited','new_AI_call':False}


def test_database_path_rejected_before_read(tmp_path):
    path=tmp_path/'state.sqlite3'
    path.write_bytes(b'not a DB')
    with pytest.raises(ValueError,match='retained_binding_changed'):
        m.read(path)


def test_future_serialization_changes_order_only():
    data={'method':{'candidate':'changed'},'seed_fingerprint':'a'*64,'sources':{'x.py':'한글\n'}}
    before=json.dumps(data,sort_keys=True,ensure_ascii=False,separators=(',',':'))
    after=json.dumps({key:data[key] for key in ('seed_fingerprint','sources','method')},ensure_ascii=False,separators=(',',':'))
    assert json.loads(before)==json.loads(after)
    assert before!=after
