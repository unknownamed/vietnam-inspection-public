"""Pure parent-contract fixtures; never connect, read secrets or import Torch."""

from copy import deepcopy
from dataclasses import asdict
import importlib.util
import json
from pathlib import Path
from types import SimpleNamespace
from uuid import uuid4

import pytest


SOURCE = Path(__file__).parents[1] / 'tools/run-lab-cuda-smoke.py'
SPEC = importlib.util.spec_from_file_location('fixed_cuda_client', SOURCE)
client = importlib.util.module_from_spec(SPEC);SPEC.loader.exec_module(client)


def lock():
    return client.read_json(client.PROJECT / 'requirements/model-runtime-lab.lock.json')


def installer_report(job=None):
    job = job or client.INSTALLER_JOB
    cwd = client.ROOT + '/' + job
    return {'job_id': job, 'cleanup_verified': True, 'exit_code': 0,
        'spec': {'job_id': job, 'own_uid': 1015, 'approved_root': client.ROOT, 'cwd': cwd,
            'policy': {'mode': 'cpu'},
            'command': {'python_executable': client.PYTHON, 'python_sha256': client.PYTHON_SHA,
                'entrypoint': cwd + '/lab-runtime-prepare.py', 'entrypoint_sha256': client.INSTALLER_SHA,
                'readonly_file_pins': [[cwd + '/runtime.lock.json', client.LOCK_SHA], [cwd + '/runtime.in', client.INPUT_SHA]],
                'arguments': ['--execute', '--lock', cwd + '/runtime.lock.json', '--lock-sha256', client.LOCK_SHA,
                    '--requirements-input', cwd + '/runtime.in', '--source-sha256', client.INSTALLER_SHA,
                    '--python-sha256', client.PYTHON_SHA, '--target', client.RUNTIME]}},
        'post_exit_audit': {'unit_inactive': True, 'guardian_identity_absent': True, 'source_pins_unchanged': True,
            'cgroup_members': [], 'owned_cwd_processes': [],
            'receipt': {'state': 'worker_succeeded', 'worker_cleanup_verified': True, 'gpu_uuid': None},
            'runtime_result': {'state': 'metadata_tree_prepared_or_reverified', 'lock_sha256': client.LOCK_SHA,
                'source_sha256': client.INSTALLER_SHA, 'packages': 56, 'file_count': client.EXPECTED_FILE_COUNT,
                'site_bytes': client.EXPECTED_SITE_BYTES, 'site_path': client.RUNTIME + '/site',
                'model_loaded': False, 'gpu_used': False, 'package_code_imported': False, 'gpu_ready': None,
                'tree_sha256': 'a' * 64, 'requirements_audit_sha256': 'b' * 64}}}


def completion_report(job=None, *, historical=False):
    value = installer_report(job or str(uuid4()))
    cwd = value['spec']['cwd']
    completion = next(iter(client.FAILED_COMPLETION_RECIPES)) if historical else client.COMPLETION_SHA
    primitive = client.FAILED_COMPLETION_RECIPES[completion] if historical else client.PERMISSIONS_SHA
    value['spec']['command'].update(entrypoint=cwd + '/complete-lab-runtime-recovery.py', entrypoint_sha256=completion,
        arguments=['--execute', '--plan', cwd + '/recovery-plan.json', '--plan-sha256', client.RECOVERY_PLAN_SHA,
            '--lock', cwd + '/runtime.lock.json', '--lock-sha256', client.LOCK_SHA, '--source-sha256', completion,
            '--python-sha256', client.PYTHON_SHA], readonly_file_pins=[
                [cwd + '/runtime.lock.json', client.LOCK_SHA], [cwd + '/recovery-plan.json', client.RECOVERY_PLAN_SHA],
                [cwd + '/lab-runtime-prepare.py', client.INSTALLER_SHA], [cwd + '/finalize-lab-runtime-permissions.py', primitive]])
    value['post_exit_audit']['runtime_result'].update(completion_source_sha256=completion,
        plan_sha256=client.RECOVERY_PLAN_SHA, permission_helper_sha256=primitive, input_sha256=client.INPUT_SHA,
        python_sha256=client.PYTHON_SHA, original_installer_source_sha256=client.INSTALLER_SHA)
    return value


def registration():
    return client.LinuxRuntimeRegistration(root=client.RUNTIME, owner_uid=1015, manifest_sha256='c' * 64,
        tree_sha256='a' * 64, requirements_audit_sha256='b' * 64, lock_sha256=client.LOCK_SHA,
        installer_source_sha256=client.INSTALLER_SHA, input_sha256=client.INPUT_SHA, python_sha256=client.PYTHON_SHA,
        file_count=client.EXPECTED_FILE_COUNT, site_bytes=client.EXPECTED_SITE_BYTES, review_ref='fixture:parent-reviewed')


def finalizer_report():
    job = str(uuid4())
    result = {'state': 'directory_permissions_finalized', 'registration': asdict(registration()),
        'full_tree_verified_before_and_after': True, 'payload_files_modified': 0, 'directory_count': 2000,
        'after_directory_mode_counts': {'0700': 2000}, 'package_code_imported': False,
        'model_loaded': False, 'gpu_used': False, 'gpu_ready': None, 'source_sha256': client.PERMISSIONS_SHA,
        'python_sha256': client.PYTHON_SHA, 'registration_sha256': client.fingerprint(asdict(registration()))}
    root_sha = client.fingerprint(result)
    result.update(root_receipt_sha256=root_sha, prior_root_receipt_preserved=False)
    return {'job_id': job, 'scenario': 'finalize_runtime_permissions', 'cleanup_verified': True, 'exit_code': 0,
        'spec': {'job_id': job, 'cwd': client.ROOT + '/' + job, 'own_uid': 1015, 'policy': {'mode': 'cpu'},
                 'command': {'entrypoint': client.ROOT + '/' + job + '/finalize-lab-runtime-permissions.py',
                             'entrypoint_sha256': client.PERMISSIONS_SHA, 'python_sha256': client.PYTHON_SHA,
                             'arguments': ['--execute', '--registration', client.ROOT + '/' + job + '/runtime-registration.json',
                                '--registration-sha256', result['registration_sha256'], '--source-sha256', client.PERMISSIONS_SHA,
                                '--python-sha256', client.PYTHON_SHA],
                             'readonly_file_pins': [[client.ROOT + '/' + job + '/runtime-registration.json', result['registration_sha256']]]}},
        'post_exit_audit': {'unit_inactive': True, 'guardian_identity_absent': True, 'source_pins_unchanged': True,
            'cgroup_members': [], 'owned_cwd_processes': [],
            'receipt': {'state': 'worker_succeeded', 'worker_cleanup_verified': True, 'gpu_uuid': None},
            'permissions_result': result, 'permissions_result_sha256': root_sha}}


def snapshot(now=100.0):
    return {'observed_monotonic': now, 'boot_id': 'same-boot', 'logical_cpus': 64, 'load1': 1.0,
        'memory_available_bytes': 80 * 1024 ** 3, 'swap_free_bytes': 0, 'memory_psi_full_avg10': 0.0,
        'gpu_telemetry_complete': True,
        'gpus': [{'uuid': 'GPU-fixture-00000001', 'total_mib': 49140, 'free_mib': 24000, 'utilization_percent': 0},
                 {'uuid': 'GPU-fixture-00000003', 'total_mib': 49140, 'free_mib': 33000, 'utilization_percent': 0}],
        'gpu_processes': [{'gpu_uuid': 'GPU-fixture-00000003', 'pid': 111, 'uid': 2000, 'start_ticks': 1234,
                          'used_mib': 16000, 'utilization_percent': 0}]}


def policy():
    return client.GuardPolicy(shared_authorized_ref='fixture:user-sharing', mode='shared_runtime_probe',
                              max_runtime_seconds=client.CUDA_SCOPE_SECONDS, lease_ttl_seconds=15)


def preflight():
    evidence = client.installer_evidence(installer_report(), lock())
    return {'own_uid': 1015, 'python_sha256': client.PYTHON_SHA, 'isolated': True, 'no_site': True,
        'model_loaded': False, 'cuda_context_created': False, 'package_versions': evidence['package_versions'],
        'tree_sha256': 'a' * 64, 'requirements_audit_sha256': 'b' * 64, 'manifest_sha256': 'c' * 64,
        'file_count': client.EXPECTED_FILE_COUNT, 'site_bytes': client.EXPECTED_SITE_BYTES,
        'source_pins_unchanged': True, 'permissions_receipt_sha256': finalizer_report()['post_exit_audit']['permissions_result_sha256'],
        'baseline': snapshot(100.0), 'current': snapshot(100.3), 'observed_monotonic': 100.31}


def test_default_never_connects_reads_credentials_or_creates_report(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(client, 'QA', tmp_path / 'must-not-create')
    def forbidden(*args, **kwargs):raise AssertionError('forbidden action')
    monkeypatch.setattr(client, 'connect', forbidden)
    monkeypatch.setattr(client, 'read_json', forbidden)
    assert client.main([]) == 0
    assert json.loads(capsys.readouterr().out)['state'] == 'not_executed'
    assert list(tmp_path.iterdir()) == []


def test_installer_can_be_actual_reviewed_recovery_not_failed_first_attempt():
    report = installer_report(str(uuid4()))
    value = client.installer_evidence(report, lock())
    assert value['installer_job_id'] == report['job_id']
    assert len(value['package_versions']) == 56


def test_explicit_completed_receipt_recovery_requires_current_source_and_all_dependency_pins():
    value = completion_report()
    assert client.installer_evidence(value, lock())['preparation_step'] == 'reviewed_completed56_receipt_recovery'
    value['spec']['command']['readonly_file_pins'].pop()
    with pytest.raises(ValueError, match='readonly_pins_missing'):client.installer_evidence(value, lock())


def test_old_completion_is_only_failed_history_never_current_success():
    value = completion_report(historical=True)
    client.preparation_step(value['spec']['command'], value['job_id'], failed_historical=True)
    with pytest.raises(ValueError, match='recipe_unreviewed'):client.installer_evidence(value, lock())
    value['spec']['command']['entrypoint_sha256'] = 'f' * 64
    with pytest.raises(ValueError, match='recipe_unreviewed'):
        client.preparation_step(value['spec']['command'], value['job_id'], failed_historical=True)


def test_completed_recovery_cannot_relabel_origin_or_helper_provenance():
    for key in ('original_installer_source_sha256', 'permission_helper_sha256', 'input_sha256', 'completion_source_sha256'):
        value = completion_report();value['post_exit_audit']['runtime_result'][key] = 'f' * 64
        with pytest.raises(ValueError, match='completion_provenance_changed'):client.installer_evidence(value, lock())


@pytest.mark.parametrize('key,value', [('cleanup_verified', None), ('cleanup_verified', 1), ('exit_code', 1)])
def test_incomplete_or_failed_installer_never_admitted(key, value):
    report = installer_report();report[key] = value
    with pytest.raises(ValueError, match='cuda_smoke_installer_not_successful_and_clean'):
        client.installer_evidence(report, lock())


@pytest.mark.parametrize('key,value', [('packages', 56.0), ('file_count', 21218.0), ('site_bytes', 1),
                                     ('model_loaded', 0), ('package_code_imported', True), ('gpu_ready', True)])
def test_installer_denominator_and_execution_claims_strict(key, value):
    report = installer_report();report['post_exit_audit']['runtime_result'][key] = value
    with pytest.raises(ValueError):client.installer_evidence(report, lock())


def test_installer_target_or_source_cannot_change():
    report = installer_report();report['spec']['command']['arguments'][-1] = '/some/other/root'
    with pytest.raises(ValueError):client.installer_evidence(report, lock())


def test_finalizer_requires_successful_controlled_cleanup_and_exact_registration():
    result = client.finalizer_evidence(finalizer_report())
    assert result['registration'] == asdict(registration())
    bad = finalizer_report();bad['post_exit_audit']['permissions_result']['after_directory_mode_counts'] = {'0755': 2000}
    with pytest.raises(ValueError):client.finalizer_evidence(bad)


def test_actual_finalizer_published_body_excludes_only_post_publication_fields():
    actual = client.read_json(client.PROJECT / 'qa-output/lab-guard/runtime-permissions-finalization.json')
    value = client.finalizer_evidence(actual)
    assert value['receipt_sha256'] == '3a5703420e8e6714834be40040c9ec66a1fdb59f5d73ad5bd1a33851b9cb4831'
    assert client.fingerprint(value['receipt']) == value['receipt_sha256']
    assert 'root_receipt_sha256' not in value['receipt'] and 'prior_root_receipt_preserved' not in value['receipt']
    for field in ('unexpected_extra', 'directory_count'):
        damaged = deepcopy(actual);damaged['post_exit_audit']['permissions_result'][field] = 123
        with pytest.raises(ValueError):client.finalizer_evidence(damaged)
    damaged = deepcopy(actual);damaged['post_exit_audit']['permissions_result']['prior_root_receipt_preserved'] = 0
    with pytest.raises(ValueError):client.finalizer_evidence(damaged)
    bad = finalizer_report();bad['post_exit_audit']['permissions_result'].pop('source_sha256')
    bad['spec']['command'].pop('entrypoint_sha256')
    with pytest.raises(ValueError):client.finalizer_evidence(bad)
    bad = finalizer_report();bad['post_exit_audit']['permissions_result']['payload_files_modified'] = 1
    with pytest.raises(ValueError):client.finalizer_evidence(bad)


def test_runtime_registration_bound_to_external_installer_and_finalizer():
    evidence = client.installer_evidence(installer_report(), lock())
    finalizer = client.finalizer_evidence(finalizer_report())
    value = preflight()
    assert client.registration_from_preflight(value, evidence, finalizer) == registration()
    value['manifest_sha256'] = 'f' * 64
    with pytest.raises(ValueError, match='cuda_smoke_finalizer_registration_changed'):
        client.registration_from_preflight(value, evidence, finalizer)


@pytest.mark.parametrize('key,value', [('no_site', False), ('source_pins_unchanged', None), ('model_loaded', True),
                                     ('package_versions', {}), ('tree_sha256', 'f' * 64)])
def test_unverified_runtime_refused(key, value):
    evidence = client.installer_evidence(installer_report(), lock());f = client.finalizer_evidence(finalizer_report())
    p = preflight();p[key] = value
    with pytest.raises(ValueError):client.registration_from_preflight(p, evidence, f)


def test_selects_most_headroom_stable_uuid_with_resident_other_job():
    p = preflight()
    assert client.select_gpu(p, policy()) == 'GPU-fixture-00000003'
    assert p['current']['gpu_processes'][0]['uid'] == 2000


@pytest.mark.parametrize('kind', ['memory_growth', 'new_pid', 'incomplete', 'stale', 'host_pressure', 'host_memory_low'])
def test_pressure_or_incomplete_telemetry_blocks_ours(kind):
    p = preflight()
    if kind == 'memory_growth':p['current']['gpu_processes'][0]['used_mib'] += 64
    if kind == 'new_pid':p['current']['gpu_processes'][0]['pid'] += 1
    if kind == 'incomplete':p['current']['gpu_telemetry_complete'] = False
    if kind == 'stale':p['observed_monotonic'] = 104.0
    if kind == 'host_pressure':p['current']['memory_psi_full_avg10'] = .6
    if kind == 'host_memory_low':p['current']['memory_available_bytes'] = 8 * 1024 ** 3
    with pytest.raises(ValueError):client.select_gpu(p, policy())


def spec():
    job = str(uuid4());cwd = client.ROOT + '/' + job
    return client.JobSpec(job_id=job, approved_root=client.ROOT, cwd=cwd, own_uid=1015,
        guardian_path=cwd + '/lab_guard.py', guardian_sha256=client.GUARD_SHA,
        gpu_uuid='GPU-fixture-00000003', policy=policy(),
        command=client.ReviewedCommand(python_executable=client.PYTHON, python_sha256=client.PYTHON_SHA,
            entrypoint=cwd + '/lab-cuda-smoke.py', entrypoint_sha256=client.SMOKE_SHA,
            review_ref='fixture:fixed-smoke', reviewed_allocator_ref='fixture:before-entry', runtime_registration=registration(),
            runtime_probe_scope=client.RUNTIME_SCOPE))


def audit(s):
    return {'receipt': {'job_id': s.job_id, 'gpu_uuid': s.gpu_uuid, 'worker_cleanup_verified': True,
                        'owned_identity_keys': [[222, 1015, 4567]]},
        'unit_inactive': True, 'cgroup_members': [], 'guardian_identity_absent': True,
        'source_pins_unchanged': True, 'owned_cwd_processes': [], 'proc_scan_complete': True,
        'snapshot': snapshot(100.3), 'observed_monotonic': 100.31}


def test_postexit_passes_actual_typed_gpu_processes_not_fabricated_empty(monkeypatch):
    s = spec();a = audit(s);actual = client.finalize_cleanup;seen = []
    def observed(receipt, **kwargs):
        seen.extend(kwargs['gpu_processes'])
        return actual(receipt, **kwargs)
    monkeypatch.setattr(client, 'finalize_cleanup', observed)
    assert client.evaluate_cleanup(a, s)['cleanup_verified'] is True
    assert len(seen) == 1 and isinstance(seen[0], client.GpuProcess) and seen[0].uid == 2000
    a['snapshot']['gpu_processes'].append({'gpu_uuid': s.gpu_uuid, 'pid': 222, 'uid': 1015,
        'start_ticks': 4567, 'used_mib': 300, 'utilization_percent': 0})
    assert client.evaluate_cleanup(a, s)['cleanup_verified'] is False


def test_missing_receipt_cgroup_or_nvml_never_claims_cleanup_zero():
    s = spec();a = audit(s);a['receipt'] = None;a['cgroup_members'] = None
    value = client.evaluate_cleanup(a, s)
    assert value['cleanup_verified'] is None and value['remaining_owned_gpu_processes'] is None
    a = audit(s);a['snapshot']['gpu_telemetry_complete'] = False
    assert client.evaluate_cleanup(a, s)['cleanup_verified'] is False


def test_audit_only_spec_reconstruction_cannot_expand_smoke_scope():
    s = spec();data = json.loads(json.dumps(asdict(s)))
    assert client.reconstruct_spec(data) == s
    data['command']['arguments'] = ['--arbitrary', 'model.py']
    with pytest.raises(ValueError):client.reconstruct_spec(data)


def test_new_runtime_scope_is300seconds_arithmetic_only_and_old120scope_is_auditable():
    value=asdict(spec())
    assert value['policy']['mode']=='shared_runtime_probe' and value['policy']['max_runtime_seconds']==300
    assert value['command']['runtime_probe_scope']==client.RUNTIME_SCOPE
    old=deepcopy(value);old['guardian_sha256']='9c8d9237e8fbd01d4fe02d8f1cc7929618a551edd53ae98efb1270dc67247926'
    old['policy']['mode']='shared_inference';old['policy']['max_runtime_seconds']=120
    old['command']['runtime_probe_scope']=None
    assert client.reconstruct_spec(old).policy.max_runtime_seconds==120
    old['policy']['max_runtime_seconds']=300
    with pytest.raises(ValueError):client.reconstruct_spec(old)


def test_recovery_chain_preserves_original_failure_and_success(tmp_path, monkeypatch):
    monkeypatch.setattr(client, 'PROJECT', tmp_path)
    folder = tmp_path / 'qa-output/lab-guard';folder.mkdir(parents=True)
    first = installer_report();first['exit_code'] = 1;first['post_exit_audit']['receipt']['state'] = 'memory_pressure'
    last = installer_report(str(uuid4()))
    chain = []
    for report in (first, last):
        path = folder / (report['job_id'] + '.json');path.write_text(json.dumps(report))
        chain.append({'job_id': report['job_id'], 'report_sha256': client.hash_file(path)})
    pointer = deepcopy(last);pointer['recovery_chain'] = chain
    (folder / 'runtime-preparation-success.json').write_text(json.dumps(pointer))
    assert client.load_preparation_success()['job_id'] == last['job_id']
    assert client.read_json(folder / (first['job_id'] + '.json'))['exit_code'] == 1
    (folder / (first['job_id'] + '.json')).write_text('{}')
    with pytest.raises(ValueError, match='cuda_smoke_preparation_history_changed'):client.load_preparation_success()


def test_recovery_chain_keeps_failed_old_helper_without_promoting_it(tmp_path, monkeypatch):
    monkeypatch.setattr(client, 'PROJECT', tmp_path)
    folder = tmp_path / 'qa-output/lab-guard';folder.mkdir(parents=True)
    first = installer_report();first['exit_code'] = 1
    old = completion_report(historical=True);old['exit_code'] = 1
    current = completion_report()
    chain = []
    for value in (first, old, current):
        path = folder / (value['job_id'] + '.json');path.write_text(json.dumps(value))
        chain.append({'job_id': value['job_id'], 'report_sha256': client.hash_file(path)})
    pointer = deepcopy(current);pointer['recovery_chain'] = chain
    (folder / 'runtime-preparation-success.json').write_text(json.dumps(pointer))
    assert client.load_preparation_success()['job_id'] == current['job_id']
    old['exit_code'] = 0
    path = folder / (old['job_id'] + '.json');path.write_text(json.dumps(old))
    pointer['recovery_chain'][1]['report_sha256'] = client.hash_file(path)
    (folder / 'runtime-preparation-success.json').write_text(json.dumps(pointer))
    with pytest.raises(ValueError, match='recipe_unreviewed'):client.load_preparation_success()


def test_remote_helpers_python310_syntax_and_no_ml_imports():
    import ast
    for value in (client.SETUP, 'c="{}"\n' + client.PREFLIGHT, 'c="{}"\n' + client.POST_AUDIT, 'c="{}"\n' + client.NO_LAUNCH_AUDIT):
        tree = ast.parse(value, feature_version=(3, 10))
        modules = [node.names[0].name for node in ast.walk(tree) if isinstance(node, ast.Import)]
        assert not set(modules) & {'torch', 'torchvision', 'numpy', 'transformers'}


@pytest.mark.parametrize('source,code,line', [
    ("raise ValueError('runtime_permissions_receipt_changed')", 'runtime_permissions_receipt_changed', 1),
    ("raise RuntimeError('PRIVATE_SENTINEL')", None, 1),
    ("if True print('PRIVATE_SENTINEL')", None, 1)])
def test_fixed_helper_diagnostics_expose_only_class_line_and_safe_code(source, code, line):
    import subprocess,sys
    run = subprocess.run([sys.executable, '-I', '-S', '-B', '-c', client.diagnostic_helper_source(source)],
        capture_output=True, text=True, timeout=5)
    assert run.returncode == 70 and run.stderr == '' and 'PRIVATE_SENTINEL' not in run.stdout
    value = json.loads(run.stdout)['fixed_helper_failure']
    assert value['error_code'] == code and value['source_line'] == line
    assert set(value) == {'exception_type', 'source_line', 'error_code'}


def test_no_launch_receipt_requires_actual_unit_absence_and_complete_fresh_telemetry():
    job = str(uuid4())
    value = {'job_id': job, 'cwd': client.ROOT + '/' + job, 'unit': 'mnc-harness-' + job + '.service',
        'no_launch_requested': True, 'resource_admitted': False, 'unit_not_found': True, 'unit_inactive': True,
        'owned_cwd_processes': [], 'proc_scan_complete': True, 'source_pins_unchanged': True,
        'snapshot': snapshot(100), 'observed_monotonic': 100.1}
    assert client.evaluate_no_launch(value, job, execution_attempted=False)['cleanup_verified'] is True
    assert client.evaluate_no_launch(value, job, execution_attempted=True)['cleanup_verified'] is None
    for key in ('unit_not_found', 'proc_scan_complete', 'source_pins_unchanged'):
        bad = deepcopy(value);bad[key] = False
        assert client.evaluate_no_launch(bad, job, execution_attempted=False)['remaining_owned_gpu_processes'] is None
    value['snapshot']['gpu_telemetry_complete'] = False
    assert client.evaluate_no_launch(value, job, execution_attempted=False)['cleanup_verified'] is None


@pytest.mark.parametrize('case,complete,count', [('unrelated', True, 1), ('own_unit', False, 0),
    ('owned_key', False, 0), ('changed_group', False, 0), ('unknown_group', False, 0)])
def test_inaccessible_same_uid_cwd_requires_stable_unrelated_cgroup_and_identity(case, complete, count):
    import ast,dataclasses
    unit = 'mnc-harness-' + str(uuid4()) + '.service'
    groups = ['0::/user.slice/other.service\n'] * 2
    if case == 'own_unit':groups = ['0::/user.slice/' + unit + '\n'] * 2
    if case == 'changed_group':groups[1] = '0::/user.slice/' + unit + '\n'
    if case == 'unknown_group':groups = ['1:legacy:/not-unified\n'] * 2
    class Proc:
        name = '999'
        def stat(self):return SimpleNamespace(st_uid=1015)
        def __truediv__(self, name):
            if name == 'cwd':return 'denied-fixture-cwd'
            return SimpleNamespace(read_text=lambda: groups.pop(0))
    proc = Proc()
    def denied(_):raise PermissionError()
    tree = ast.parse(client.COMMON)
    node = next(node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name == 'scan_owned_processes')
    namespace = {'pathlib': SimpleNamespace(Path=lambda _: SimpleNamespace(iterdir=lambda: [proc])),
        'os': SimpleNamespace(readlink=denied), 'dataclasses': dataclasses, 'c': {'unit': unit, 'cwd': '/own/fixture'}}
    exec(compile(ast.Module(body=[node], type_ignores=[]), '<explicit-proc-fixture>', 'exec'), namespace)
    module = SimpleNamespace(read_process_key=lambda _: (999,1015,12345))
    result = namespace['scan_owned_processes'](module, [(999,1015,12345)] if case == 'owned_key' else [])
    assert result[0] == [] and result[1] is complete and len(result[2]) == count
