from copy import deepcopy
import pytest

from mnc_harness.surface7b_expansion446_preworker_v1 import qualify_no_worker


def records():
    audit = dict(unit_inactive=True,source_pins_unchanged=True,proc_scan_complete=True,
                 owned_cwd_processes=[],cgroup_members=[],worker_ready_exists=False,
                 guardian_identity_absent=True)
    return (dict(state="failed",source_post_verified=True,ssh_connection_closed=True,cleanup_verified=False),
        dict(claim_exists=False,worker_ready_exists=False,worker_result_exists=False,generated_teachers=0,update_files=0),
        dict(SSH_closed=True,audits=[audit,deepcopy(audit)]))


def test_preserves_original_failure_while_separately_proving_no_worker():
    a,b,c=records()
    result=qualify_no_worker(a,b,c)
    assert result["original_actual_backbone_forwards"] == result["original_optimizer_updates"] == 0
    assert result["original_parent_cleanup_false_preserved"]
    assert a["cleanup_verified"] is False


@pytest.mark.parametrize("key", ["claim_exists","worker_ready_exists","worker_result_exists","update_files"])
def test_never_retries_an_actual_or_uncertain_training_start(key):
    a,b,c=records();b[key]=True
    with pytest.raises(ValueError):qualify_no_worker(a,b,c)


def test_one_empty_observation_or_foreign_source_not_sufficient():
    a,b,c=records();c["audits"]=c["audits"][:1]
    with pytest.raises(ValueError):qualify_no_worker(a,b,c)
    a,b,c=records();c["audits"][1]["source_pins_unchanged"]=False
    with pytest.raises(ValueError):qualify_no_worker(a,b,c)
