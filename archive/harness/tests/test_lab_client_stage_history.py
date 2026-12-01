"""Runtime-stage deduplication must happen before even importing SSH."""

import hashlib
import importlib.util
import json
from pathlib import Path
import sys
from types import SimpleNamespace

import pytest


@pytest.mark.parametrize("successful,expected", [(False, 2), (True, 0)])
def test_unchanged_runtime_stage_does_not_connect(tmp_path, monkeypatch, capsys, successful, expected):
    source = Path(__file__).resolve().parents[1] / "tools/check-lab-guardian.py"
    loader = importlib.util.spec_from_file_location("stage_history_client", source)
    client = importlib.util.module_from_spec(loader)
    loader.loader.exec_module(client)
    (tmp_path / "tools").mkdir()
    (tmp_path / "qa-output/lab-guard").mkdir(parents=True)
    entrypoint = tmp_path / "tools/complete-lab-runtime-recovery.py"
    entrypoint.write_bytes(b"reviewed version one")
    record = {"scenario": "recover_runtime", "job_id": "00000000-0000-4000-8000-fa8afede7684",
              "cleanup_verified": True, "exit_code": 0 if successful else 1,
              "spec": {"command": {"entrypoint_sha256": hashlib.sha256(entrypoint.read_bytes()).hexdigest()}}}
    (tmp_path / "qa-output/lab-guard" / (record["job_id"] + ".json")).write_text(json.dumps(record), encoding="utf-8")
    monkeypatch.setattr(client, "PROJECT", tmp_path)
    monkeypatch.setattr(sys, "argv", [str(source), "--scenario", "recover_runtime"])
    monkeypatch.setitem(sys.modules, "paramiko", SimpleNamespace(
        SSHClient=lambda: pytest.fail("Duplicate stage attempted an SSH connection")))
    assert client.main() == expected
    result = json.loads(capsys.readouterr().out)
    assert result["executed"] is False
    assert result["job_id"] == record["job_id"]
    assert result["successful"] is successful
    entrypoint.write_bytes(b"reviewed version two")
    assert client.recorded_stage("recover_runtime") is None
