"""Independent parent-only fixtures; no processes, model calls or actual writes."""
from copy import deepcopy
import json

import pytest

from mnc_harness import dfine_windows_training_contract_v3 as c
import test_dfine_windows_training_v2 as previous
from test_dfine_windows_training_v3 import capability, fake_context, parent_module


@pytest.mark.parametrize('fail_second_audit', [False, True])
def test_same_failed_prefix_then_capability_and_only_current_audited_successor(
    capability, tmp_path, monkeypatch, fail_second_audit
):
    p = capability
    parent = parent_module()
    context, qa, original = fake_context(p, parent, tmp_path, monkeypatch)
    events = []
    stages = {}
    gpu_count = 0
    latest = None

    def stage(context, manifest, *, gpu, job_id):
        nonlocal gpu_count, latest
        current = json.loads((p.root / 'run.json').read_bytes())
        assert current['attempts'][:1] == original['attempts']
        assert current['anchor'] == original['anchor']
        assert current['active_stage_job_id'] == job_id
        initial = manifest['resume']
        if gpu:
            gpu_count += 1
            expected = [450, 451, 452][gpu_count - 1]
            assert initial['updates'] == expected
            assert manifest['mode'] == ('resume_capability' if gpu_count == 1 else 'continue_training')
            target = [deepcopy(c.CAPABILITY),
                      {'cursor': {'epoch': 7, 'index': 176}, 'updates': 452, 'committed_exposures': 7162},
                      {'cursor': {'epoch': 40, 'index': 0}, 'updates': 2520, 'committed_exposures': 39920}][gpu_count - 1]
            latest = {'binding': initial['binding'], **target}
            stages['gpu_job'] = job_id
        else:
            assert events[-1] == ('gpu_cleaned', initial['updates'])
        value = deepcopy(p.report['gpu_stage' if gpu else 'audit_stage'])
        value['job_id'] = job_id
        body = value['result.json']['value']
        body['durable_checkpoint'] = deepcopy(latest)
        if gpu:
            body['restore_evidence'].update({key: deepcopy(initial[key]) for key in c.INITIAL})
            for entry, counts in zip(body['checkpoint_lifecycle'][1:], (initial, latest)):
                entry.update({key: deepcopy(counts[key]) for key in c.INITIAL})
            body['new_committed'] = {key: deepcopy(latest[key]) for key in c.INITIAL}
            if gpu_count > 1:
                body['stop_requested'] = 'registered_chunk_deadline'
            if gpu_count == 3:
                body['training_result'] = {'training_completed': True}
                value['exit_code'] = 0
        else:
            body['gpu_stage_job_id'] = stages['gpu_job']
            if fail_second_audit and gpu_count == 2:
                value['error_type'] = 'ExplicitAuditFixtureFailure'
        previous.decorate(value, p.registration, p.root)
        previous.marker(value, p.registration)
        path = qa / (job_id + '.json')
        parent.write(path, value)
        events.append(('gpu_cleaned' if gpu else 'audit_cleaned', initial['updates']))
        return value, {'path': str(path), 'sha256': c.digest(path.read_bytes())}

    monkeypatch.setattr(parent, 'own_stage', stage)
    assert parent.execute()['state'] == 'capability_verified'
    capability_ledger = json.loads((p.root / 'run.json').read_bytes())
    capability_pin = capability_ledger['capability_report']
    result = parent.execute(continuous=True)
    retained = (p.root / 'run.json').read_bytes()
    ledger = json.loads(retained)
    assert ledger['anchor'] == original['anchor']
    assert ledger['attempts'][:1] == original['attempts']
    assert ledger['capability_report'] == capability_pin
    assert len(ledger['source_recoveries']) == 1
    assert all(row['elapsed_wall_seconds'] > 0 for row in ledger['attempts'])
    assert ledger['active_job_id'] is ledger['active_stage_job_id'] is None
    if fail_second_audit:
        assert result['state'] == 'blocked' and len(ledger['attempts']) == 3
        assert ledger['attempts'][-1]['state'] == 'not_qualified'
        with pytest.raises(ValueError, match='existing_failure_hold_no_unchanged_retry'):
            parent.execute(continuous=True)
        assert gpu_count == 2
    else:
        assert result['state'] == 'completed' and len(ledger['attempts']) == 4
        assert [row['state'] for row in ledger['attempts'][1:]] == [
            'windows_resume_capability_and_cleanup_verified',
            'windows_training_chunk_paused', 'windows_same_run_training_completed']
        assert parent.ledger(context) == ledger
        assert parent.execute(continuous=True)['state'] == 'already_completed'
        assert gpu_count == 3
    assert (p.root / 'run.json').read_bytes() == retained
    assert events[:2] == [('gpu_cleaned', 450), ('audit_cleaned', 450)]
