"""Frozen-monitor causal replay only; no Linux/ML/process/network execution."""
from dataclasses import asdict
import importlib.util
from pathlib import Path
import sys

import pytest

PROJECT=Path(__file__).resolve().parents[1]


def frozen():
    path=PROJECT/'mnc_harness/lab_training_guard_v5.py'
    name='_fixed_postexit_diagnostic_guard'
    spec=importlib.util.spec_from_file_location(name,path)
    value=importlib.util.module_from_spec(spec);sys.modules[name]=value;spec.loader.exec_module(value)
    return value


def monitor_fixture(g,monkeypatch):
    from types import SimpleNamespace
    clock=[100.]
    spec=SimpleNamespace(policy=SimpleNamespace(poll_seconds=.1,lease_ttl_seconds=15),unit='own-unit',gpu_uuid='fixture')
    control=SimpleNamespace(members=(42,))
    monkeypatch.setattr(g,'_control_reasons',lambda *a,**k:[])
    monkeypatch.setattr(g,'pressure_reasons',lambda *a,**k:[])
    monitor=g.TrainingAuditMonitor(spec,baseline=object(),control_reader=lambda _:control,
        snapshot_reader=lambda:object(),deadline=280.,clock=lambda:clock[0],
        guardian_pid=42,lease_reader=lambda:b'lease\n')
    return monitor,clock


def test_actual_one_check_gap_fails_stale_branch_before_second_read(monkeypatch):
    g=frozen();monitor,clock=monitor_fixture(g,monkeypatch)
    monitor();assert monitor.check_count==1
    clock[0]+=.6937389047816396
    with pytest.raises(ValueError,match='^lab_training_audit_monitor_stale$'):
        monitor()
    assert monitor.check_count==1 and monitor.max_gap>.5
    assert clock[0]<monitor.deadline and clock[0]-monitor.last_lease<15


def test_deadline_and_kernel_failures_have_distinct_evidence(monkeypatch):
    g=frozen();monitor,clock=monitor_fixture(g,monkeypatch)
    clock[0]=281
    with pytest.raises(ValueError,match='^lab_training_audit_deadline$'):monitor()
    assert monitor.check_count==0 and monitor.max_gap==0
    monitor,clock=monitor_fixture(g,monkeypatch)
    monkeypatch.setattr(g,'_control_reasons',lambda *a,**k:['fixture_kernel_failure'])
    with pytest.raises(ValueError,match='^lab_training_audit_resource_or_kernel_pressure$'):monitor()
    assert monitor.check_count==1 and monitor.max_gap==0


def test_actual_retained_failure_has_the_replayed_branch_signature():
    import hashlib,json
    path=PROJECT/'qa-output/dfine-lab-training-v3/00000000-0000-4000-8000-e808b732001c.json'
    raw=path.read_bytes()
    assert hashlib.sha256(raw).hexdigest()=='17bd6fb60af7ca1054d99431022da1cd54c27bbf78885bc6f1400b77b9049c59'
    report=json.loads(raw);audit=report['post_exit_audit'];post=audit['guardian_runtime_postexit']
    assert report['cleanup_verified'] is True and report['expanded_post_exit_audit_verified'] is True
    assert report['stop_reason']=='runtime_postexit_unverified'
    assert audit['receipt']['state']=='worker_timeout'
    assert post['monitor_checks']==1 and post['observed_max_monitor_gap_seconds']==.6937389047816396
    assert audit['receipt']['guardian_finished_monotonic']<post['deadline_monotonic']
    assert report['durable_checkpoint'] is None  # The failed runtime proof stays failed.
