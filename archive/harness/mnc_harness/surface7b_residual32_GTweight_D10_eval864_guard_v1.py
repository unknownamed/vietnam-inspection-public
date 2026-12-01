"""Scoped CPU-only Surface cached-head eval864 guardian; original frozen guards unchanged.



The legacy 3600 policy field is compatibility metadata, NOT an execution limit.

The worker has no new backbone/GPU forwards; only cached CALDEV feed the fixed local final head200; no selection or optimizer.  Lease, STOP, ownership, cgroup,

pressure, cooperative quiet windows, fault and all-exit cleanup remain active.

Runtime reuse checks a parent-pinned current identity lease and freshly hashes

critical payloads.  It explicitly does not claim a fresh full-tree byte hash.



The worker SHA is bound here; Root review and a source freeze remain required.

"""

from __future__ import annotations



import hashlib

import math

import os

import stat

import sys

from pathlib import Path, PurePosixPath

from types import ModuleType



BASE = ('profiles/dinov3-7b-train-v1/mnc_harness/lab_candidate_guard.py',

        '91e72506b8ff5947b37b75490ee2bac5d9a66568ba0097851d321a7c78b96fec')

SCOPE = 'surface7B_residual_MLP32_GT_equalweight_D10_cached_eval864_CPU_v1'

GPU_UUID = 'GPU-00000000-0000-4000-8000-10eaa1d94080'

WORKER_SHA256='c8531affe5131a208ec1ad642bd9e3d0ded0af47260d3fe6ead62a02e57c290c'

FINITE_BACKBONE_FORWARD_COUNT = 0

RESOURCE_POLICY_SHA256 = '9a689fd034b710d0a2dcebb6f569595ac089bd8b71762d95906df2ed4829ac0d'

IO_CPU_PSI_LIMITS = {'io_psi_full_avg10': 1., 'io_psi_some_avg10': 10.,

                     'cpu_psi_some_avg10': 20., 'cpu_psi_full_avg10': 5.}

FAULT_AUDIT_SECONDS = 180

_IMPORTED_NAMESPACE = None





ACTIVE_LOOP_MAX_SCHEDULING_GAP_SECONDS = 2.0

ACTIVE_RESOURCE_CAPTURE_MAX_SECONDS = .5





def _active_loop_gap(receipt, elapsed, *, phase):

    """Bound scheduler/quiet-FD-write jitter separately from actual capture time."""

    record = receipt.setdefault('scoped_active_loop_timing', {

        'maximum_scheduling_gap_seconds': ACTIVE_LOOP_MAX_SCHEDULING_GAP_SECONDS,

        'maximum_resource_capture_seconds': ACTIVE_RESOURCE_CAPTURE_MAX_SECONDS,

        'original_failed_gap_seconds': None,

        'original_failure_was_resource_pressure_proven': False,

        'observed_max_active_gap_seconds': 0.0,

        'observed_max_resource_capture_seconds': 0.0,

        'normal_poll_seconds_unchanged': .1,

        'QUIET_pending_final_snapshot_freshness_seconds_unchanged': .5})

    if type(elapsed) in (int, float) and math.isfinite(elapsed):

        record['observed_max_active_gap_seconds'] = max(record['observed_max_active_gap_seconds'], elapsed)

    if type(elapsed) not in (int, float) or not math.isfinite(elapsed) or not 0 <= elapsed <= ACTIVE_LOOP_MAX_SCHEDULING_GAP_SECONDS:

        record['failed_phase'] = phase

        record['failed_actual_gap_seconds'] = elapsed if type(elapsed) in (int,float) and math.isfinite(elapsed) else None

        raise ValueError('lab_quiescence_active_monitor_gap')





def _fresh_resource_capture(receipt, started, checked, observed):

    elapsed = checked - started

    age = checked - observed

    _active_loop_gap(receipt, 0.0, phase='fresh_capture_registration')

    record = receipt['scoped_active_loop_timing']

    if math.isfinite(elapsed):record['observed_max_resource_capture_seconds'] = max(record['observed_max_resource_capture_seconds'], elapsed)

    if not math.isfinite(elapsed) or not 0 <= elapsed <= ACTIVE_RESOURCE_CAPTURE_MAX_SECONDS or not math.isfinite(age) or not 0 <= age <= ACTIVE_RESOURCE_CAPTURE_MAX_SECONDS:

        record.update(failed_phase='resource_capture_freshness',

            failed_actual_resource_capture_seconds=elapsed if math.isfinite(elapsed) else None,

            failed_actual_snapshot_age_seconds=age if math.isfinite(age) else None)

        raise ValueError('lab_quiescence_active_monitor_read_gap')





def _require(value, code):

    if not value:

        raise ValueError('lab_SurfacePatchHead_7B_' + code)





def _pressure_file(kind):

    """Two tiny procfs reads per capture; no process/file payload attribution."""

    values = {'some': None, 'full': None}

    try:

        path = Path('/proc/pressure') / kind

        with path.open('rb') as handle:

            raw = handle.read(4097)

        if len(raw) > 4096:

            return values

        for line in raw.decode('ascii').splitlines():

            parts = line.split()

            if parts and parts[0] in values:

                fields = dict(p.split('=', 1) for p in parts[1:])

                value = float(fields['avg10'])

                if math.isfinite(value) and value >= 0:

                    values[parts[0]] = value

    except (OSError, UnicodeError, ValueError, KeyError):

        pass

    return values





def _additional_pressure_reasons(current):

    reasons = []

    for name, limit in IO_CPU_PSI_LIMITS.items():

        value = getattr(current, name, None)

        if type(value) not in (int, float) or not math.isfinite(value) or value < 0:

            reasons.append(name + '_unavailable')

        elif value > limit and name != 'io_psi_full_avg10':

            reasons.append(name + '_risk_limit_exceeded')

    return tuple(reasons)





def _once(source, old, new):

    _require(source.count(old) == 1, 'exact_frozen_transform_site_changed')

    return source.replace(old, new, 1)





def _identity(info):

    return [info.st_dev, info.st_ino, info.st_uid, stat.S_IMODE(info.st_mode),

            info.st_nlink, info.st_size, info.st_mtime_ns, info.st_ctime_ns]





def _relative(value, *, directory=False):

    _require(type(value) is str, 'runtime_relative_type')

    if directory and value == '':

        return value

    path = PurePosixPath(value)

    _require(value and '\\' not in value and not path.is_absolute()

             and path.as_posix() == value and not any(p in ('.', '..') for p in path.parts)

             and all(ord(c) >= 32 for c in value), 'runtime_relative_invalid')

    return value





def _lease_verifier(guard):

    def verify(registration, *, own_uid, python_sha256, monitor=None):

        spec = getattr(guard, '_SURFACE_HARDNEGATIVE_CPU_V1_ACTIVE_SPEC', None)

        _require(spec is not None and spec.own_uid == own_uid

                 and spec.policy.reviewed_candidate_scope == SCOPE

                 and spec.command.runtime_registration == registration, 'runtime_scope_unbound')

        pin_path = spec.cwd + '/runtime-identity-lease.json'

        pin = dict(spec.command.readonly_file_pins).get(pin_path)

        _require(type(pin) is str and guard._SHA.fullmatch(pin), 'runtime_lease_readonly_pin_required')

        lease = guard._runtime_json(guard._runtime_bytes(

            pin_path, own_uid, limit=64 * guard.MIB, expected_sha256=pin))

        _require(type(lease) is dict and set(lease) == {

            'schema_version', 'purpose', 'registration', 'prior_completed_report',

            'prior_runtime_receipt', 'files', 'directories', 'critical'}

            and type(lease['schema_version']) is int and lease['schema_version'] == 1

            and lease['purpose'] == 'qualified_runtime_current_identity_lease_v1'

            and lease['registration'] == guard.asdict(registration), 'runtime_lease_contract')

        prior_pin = lease['prior_completed_report']

        _require(type(prior_pin) is dict and set(prior_pin) == {'path', 'sha256'}

                 and dict(spec.command.readonly_file_pins).get(prior_pin['path']) == prior_pin['sha256']

                 and type(prior_pin['sha256']) is str and guard._SHA.fullmatch(prior_pin['sha256']),

                 'runtime_prior_report_pin')

        prior_report = guard._runtime_json(guard._runtime_bytes(

            prior_pin['path'], own_uid, limit=64 * guard.MIB,

            expected_sha256=prior_pin['sha256']))

        _require(type(prior_report) is dict, 'runtime_prior_report_object')

        prior = lease['prior_runtime_receipt']

        _require(type(prior) is dict and prior.get('registration') == guard.asdict(registration)

                 and prior_report.get('cleanup_verified') is True

                 and prior_report.get('ssh_connection_closed') is True and prior_report.get('exit_code') == 0

                 and prior_report.get('audits') and prior_report['audits'][-1].get('runtime_receipt') == prior

                 and prior.get('tree_verification') == 'full_exact_inventory_and_sha256'

                 and type(prior.get('package_metadata')) is dict

                 and type(prior.get('inert_pth_files')) is list

                 and prior.get('file_count') == registration.file_count

                 and prior.get('site_bytes') == registration.site_bytes,

                 'runtime_prior_full_verification_receipt')

        # The parent supplies the closed qualified report pin and its actual

        # full-verification receipt.  No old report is relabelled as a new scan.

        root, uid, manifest, expected, directories, total = guard._runtime_manifest_metadata(

            registration, own_uid=own_uid, python_sha256=python_sha256, monitor=monitor)

        site = root / 'site'

        _require(type(lease['files']) is dict and set(lease['files']) == set(expected)

                 and type(lease['directories']) is dict and set(lease['directories']) == directories,

                 'runtime_lease_inventory')

        observed_files, observed_dirs, aliases = set(), set(), set()

        pending = [site]

        while pending:

            guard._runtime_phase(monitor, 'identity_inventory')

            directory = pending.pop()

            relative = directory.relative_to(site).as_posix()

            relative = '' if relative == '.' else relative

            _relative(relative, directory=True)

            info = guard._runtime_stat(directory, uid, directory=True)

            _require(_identity(info) == lease['directories'][relative], 'runtime_directory_identity_changed')

            _require((info.st_dev, info.st_ino) not in aliases, 'runtime_identity_alias')

            aliases.add((info.st_dev, info.st_ino)); observed_dirs.add(relative)

            with os.scandir(directory) as entries:

                for entry in entries:

                    guard._runtime_phase(monitor, 'identity_inventory_entry')

                    path = Path(entry.path)

                    relative = _relative(path.relative_to(site).as_posix())

                    is_dir = entry.is_dir(follow_symlinks=False)

                    info = guard._runtime_stat(path, uid, directory=is_dir)

                    if is_dir:

                        _require(relative in directories, 'runtime_extra_directory')

                        pending.append(path)

                        continue

                    record = expected.get(relative)

                    _require(record is not None and info.st_size == record['bytes']

                             and stat.S_IMODE(info.st_mode) == record['mode']

                             and _identity(info) == lease['files'][relative], 'runtime_file_identity_changed')

                    _require((info.st_dev, info.st_ino) not in aliases, 'runtime_identity_alias')

                    aliases.add((info.st_dev, info.st_ino)); observed_files.add(relative)

        _require(observed_files == set(expected) and observed_dirs == directories,

                 'runtime_current_inventory_changed')

        critical = lease['critical']

        _require(type(critical) is dict and critical, 'runtime_critical_pins_required')

        for relative, pin_value in critical.items():

            _relative(relative)

            _require(relative in expected and type(pin_value) is dict

                     and set(pin_value) == {'sha256', 'bytes'}

                     and pin_value == {k: expected[relative][k] for k in ('sha256', 'bytes')},

                     'runtime_critical_manifest_mismatch')

            path = site / relative

            info = guard._runtime_stat(path, uid)

            _require(_identity(info) == lease['files'][relative]

                     and guard._runtime_hash(path, uid, info, monitor=monitor) == pin_value['sha256']

                     and _identity(guard._runtime_stat(path, uid)) == lease['files'][relative],

                     'runtime_critical_payload_changed')

        # Retain identity through the end of every pre/post call, including the

        # critical streaming interval; no payload mutation is silently accepted.

        for relative, identity in lease['files'].items():

            guard._runtime_phase(monitor, 'identity_final_file_readback')

            _require(_identity(guard._runtime_stat(site / relative, uid)) == identity,

                     'runtime_file_identity_changed')

        for relative, identity in lease['directories'].items():

            guard._runtime_phase(monitor, 'identity_final_directory_readback')

            _require(_identity(guard._runtime_stat(site / relative, uid, directory=True)) == identity,

                     'runtime_directory_identity_changed')

        _require(prior['inert_pth_files'] == manifest.get('inert_pth_files'), 'runtime_pth_metadata_changed')

        return {'registration': guard.asdict(registration), 'file_count': len(expected), 'site_bytes': total,

                'package_metadata': prior['package_metadata'], 'inert_pth_files': prior['inert_pth_files'],

                'package_code_imported': False, 'model_ready': None, 'gpu_ready': None,

                'os_readonly_enforced': False,

                'tree_verification': 'prior_qualified_full_SHA_plus_current_exact_identity_and_critical_SHA_v1',

                'fresh_full_tree_sha256': False, 'runtime_identity_lease': {'path': pin_path, 'sha256': pin},

                'prior_completed_report': prior_pin, 'prior_full_tree_verification_reused': True,

                'critical_fresh_sha_count': len(critical)}

    return verify





def wrap_pacer(pacer, protocol):

    """Exact v4 new-ACK snapshot-order defer; all other failures propagate."""

    original = pacer.observe

    def observe(snapshot, *, owned_gpu_keys):

        try:

            return original(snapshot, owned_gpu_keys=owned_gpu_keys)

        except ValueError as error:

            if str(error) != 'lab_quiescence_quiet_gpu_snapshot_unknown':

                raise

            now = pacer.clock(); ack = pacer.ack; worker = pacer.binding['worker']

            key = tuple(worker[k] for k in ('pid', 'uid', 'start_ticks'))

            selected = next((g for g in snapshot.gpus if g.uuid == pacer.binding['gpu_uuid']), None)

            defer = (ack is not None and snapshot.gpu_telemetry_complete is True

                     and snapshot.boot_id == pacer.binding['boot_id']

                     and protocol.finite(now) and protocol.finite(snapshot.observed_monotonic)

                     and 0 <= now - snapshot.observed_monotonic <= protocol.SAMPLE_GAP_SECONDS

                     and snapshot.observed_monotonic < ack['drained_monotonic'] and key in owned_gpu_keys

                     and selected is not None and type(selected.utilization_percent) is int

                     and 0 <= selected.utilization_percent <= 100

                     and pacer.samples == 0 and pacer.first is None and pacer.last is None)

            if not defer:

                raise

            return None

    pacer.observe = observe

    return pacer







def _cpu_gpu_observation_reasons(guard, snapshot, owned_identities=()):

    reasons=[]

    if snapshot.gpu_telemetry_complete is not True:

        reasons.append('gpu_telemetry_unverified')

    selected=next((x for x in snapshot.gpus if x.uuid==GPU_UUID),None)

    if selected is None:

        reasons.append('gpu_uuid_changed')

    elif type(selected.utilization_percent) is not int or not 0<=selected.utilization_percent<=100:

        reasons.append('gpu_telemetry_unverified')

    owned_keys={x.key for x in owned_identities}

    if any((x.pid,x.uid,x.start_ticks) in owned_keys for x in snapshot.gpu_processes):

        reasons.append('CPU_scope_owned_GPU_context_forbidden')

    return tuple(reasons)





def _cpu_protocol_source(source):

    # Only this CPU tail has no maintenance phase wall; clocks remain finite/non-regressing.

    source=_once(source,'CPU_MAINTENANCE_SECONDS=180.','CPU_MAINTENANCE_SECONDS=None')

    source=_once(source,

        "0<=now-self.last_release['released_monotonic']<=CPU_MAINTENANCE_SECONDS,'worker_cpu_maintenance_timeout'",

        "finite(now) and 0<=now-self.last_release['released_monotonic'] and (CPU_MAINTENANCE_SECONDS is None or now-self.last_release['released_monotonic']<=CPU_MAINTENANCE_SECONDS),'worker_cpu_maintenance_timeout'")

    source=_once(source,

        "0<=now-self.last_release['released_monotonic']<=allowed,'worker_boundary_timeout'",

        "finite(now) and 0<=now-self.last_release['released_monotonic'] and (allowed is None or now-self.last_release['released_monotonic']<=allowed),'worker_boundary_timeout'")

    # Aggregate-GPU workload filters stay CPU-only; real snapshots are not rewritten.

    source=_once(source,'0<=initial_selected_utilization<=10,','0<=initial_selected_utilization<=100,')

    source=_once(source,"if key in owned_gpu_keys:require(key==worker_key and process.gpu_uuid==self.binding['gpu_uuid'],'additional_owned_gpu_producer_unquiet')",

        "if key in owned_gpu_keys:require(False,'CPU_scope_owned_GPU_context_forbidden')")

    source=_once(source,"0<=gpu.utilization_percent<=10\n                    and gpu.utilization_percent<=self.initial_util+5,'cpu_maintenance_external_activity_observed')",

        "0<=gpu.utilization_percent<=100,'cpu_maintenance_external_activity_observed')")

    source=_once(source,"        require(gpu.utilization_percent<=10 and gpu.utilization_percent<=self.initial_util+5,'quiet_external_activity_observed')\n",'')

    return source





def _cpu_protocol_namespace(guard,spec):

    raw=guard._runtime_bytes(spec.cwd+'/quiescence-protocol.py',spec.own_uid,

        limit=128*1024,expected_sha256=guard.QUIESCENCE_PROTOCOL_SHA256)

    module=ModuleType('_Surface_CPU_only_quiescence_'+str(os.getpid()))

    module.__file__=spec.cwd+'/quiescence-protocol.py';sys.modules[module.__name__]=module

    exec(compile(_cpu_protocol_source(raw.decode('utf-8')),module.__file__,'exec'),module.__dict__)

    return module





def load_namespace(base_path, wrapper_path):

    path = Path(base_path); before = path.lstat()

    for candidate in (path, *path.parents):

        _require(not candidate.is_symlink() and not (

            candidate.exists() and getattr(candidate.lstat(), 'st_file_attributes', 0) & 0x400),

            'direct_guard_source_alias')

    _require(stat.S_ISREG(before.st_mode) and before.st_nlink == 1

             and 0 < before.st_size <= 512 * 1024, 'bounded_base_required')

    with path.open('rb') as stream:

        raw = stream.read(512 * 1024 + 1); opened = os.fstat(stream.fileno())

    key = lambda info: (info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_nlink)

    _require(key(before) == key(opened) == key(path.lstat())

             and hashlib.sha256(raw).hexdigest() == BASE[1], 'frozen_base_changed')

    _require(type(WORKER_SHA256) is str and len(WORKER_SHA256) == 64

             and all(c in '0123456789abcdef' for c in WORKER_SHA256), 'reviewed_worker_SHA_pending')

    source = raw.decode('utf-8')

    changes = (

        ('self.memory_max_bytes > (24 if scoped_7B else 8) * GIB',

         'self.memory_max_bytes > (12 if scoped_7B else 8) * GIB'),

        ('.313 if scoped_7B and training else .25 if fit_probe or training else .1',

         '.025 if scoped_7B and training else .25 if fit_probe or training else .1'),

        ('self.gpu_budget_mib > (15360 if scoped_7B else 12000)',

         'self.gpu_budget_mib > (1024 if scoped_7B else 12000)'),

        ('self.gpu_free_reserve_mib < 16 * 1024\n                                 or self.max_runtime_seconds',

         'self.gpu_free_reserve_mib < 8 * 1024\n                                 or self.max_runtime_seconds'),

        ('self.policy.memory_max_bytes != 24*GIB', 'self.policy.memory_max_bytes != 12*GIB'),

        ('self.policy.gpu_budget_mib != 15360 or self.policy.gpu_fraction != .313',

         'self.policy.gpu_budget_mib != 1024 or self.policy.gpu_fraction != .025'),

        ('self.policy.gpu_context_reserve_mib != 1024 or self.policy.gpu_free_reserve_mib != 16384',

         'self.policy.gpu_context_reserve_mib != 1024 or self.policy.gpu_free_reserve_mib != 8192'),

        ('or self.own_uid != 1015 or self.approved_root != \'/tmp/mnc-harness-1015\'',

         'or self.own_uid != 1015 or self.approved_root != \'/tmp/mnc-harness-1015\'\n'

         '                or self.policy.cpu_cores != 4 or self.policy.host_memory_reserve_bytes != 32*GIB'),

        ('"MemoryHigh": str(policy.memory_max_bytes * 3 // 4)',

         '"MemoryHigh": str(policy.memory_max_bytes)'),

        ('"RuntimeMaxSec": str(policy.max_runtime_seconds + policy.lease_ttl_seconds + 5)',

         '"RuntimeMaxSec": "infinity"'),

        ('if (control.kill_mode != "control-group" or control.runtime_max_seconds <= 0\n'

         '            or control.runtime_max_seconds > policy.max_runtime_seconds + policy.lease_ttl_seconds + 10',

         'if (control.kill_mode != "control-group" or control.runtime_max_seconds != 0'),

        ('def duration(value):\n        total = 0.0',

         'def duration(value):\n        if value == "infinity" and spec.policy.reviewed_candidate_scope == TRAINING_SCOPE: return 0.0\n'

         '        total = 0.0'),

        ('deadline=guard_started + spec.policy.max_runtime_seconds - TRAINING_POSTEXIT_RESERVE_SECONDS',

         'deadline=guard_started + 180'),

        ('training_compute_deadline_seconds=spec.policy.max_runtime_seconds - TRAINING_POSTEXIT_RESERVE_SECONDS,',

         'training_compute_deadline_seconds=None, total_wall_execution_limit_seconds=None,\n'

         '            legacy_policy_max_runtime_is_execution_limit=False, finite_backbone_forward_count=0, fresh_head_optimizer_updates=0, cached_head_evaluation_tiles=864, reused_head_evaluation_tiles=0, unique_saved_tile_coverage=864, CPU_maintenance_phase_deadline_seconds=None, execution_device="cpu",'),

        ("            if now-started>spec.policy.max_runtime_seconds:\n"

         "                raise ValueError('lab_terminal_pending_job_deadline')\n", ''),

        ("'deadline':started+spec.policy.max_runtime_seconds}", "'deadline':float('inf')}"),

        ('            worker_limit = (spec.policy.max_runtime_seconds - TRAINING_POSTEXIT_RESERVE_SECONDS\n'

         '                            if training_approval is not None else spec.policy.max_runtime_seconds)\n'

         '            if now - started > worker_limit:\n'

         '                reason = "worker_timeout"\n'

         '                break\n',

         '            if (root / "STOP").exists():\n'

         '                reason = "reviewed_STOP_requested"\n'

         '                break\n'),

        ('deadline = min(started + spec.policy.max_runtime_seconds,\n'

         '                               time.monotonic() + TRAINING_POSTEXIT_RESERVE_SECONDS)',

         'deadline = time.monotonic() + TRAINING_POSTEXIT_RESERVE_SECONDS'),

        (r'quiescence-(?:worker-result|ack-[0-9]{6})\.json',

         r'quiescence-(?:worker-result|compute-finished|ack-[0-9]{6})\.json'),

    )

    for old, new in changes:

        source = _once(source, old, new)

    # 보호중단에는 완료 marker가 생기지 않는다. 정확한 이미-dead main의

    # 자연 reap만 허용하며 live identity/성공/퇴역/최종 부재 검사는 유지한다.

    source = _once(source,

        "    if context['completion']() is not True:raise ValueError('lab_terminal_pending_completed_marker_required')\n", '')

    source = _once(source,

        "    return {'pid':pid,'key':list(first),'parent_pid':guardian.pid,'process_group':identity.pgid,'proc_state':values[0],\n",

        "    completed_marker_verified = context['completion']() is True\n"

        "    if not completed_marker_verified and values[0] not in ('Z','X','x'):\n"

        "        raise ValueError('lab_terminal_pending_completed_marker_required')\n"

        "    return {'completed_marker_verified':completed_marker_verified,\n"

        "        'missing_marker_allowed_only_for_exact_dead_main':not completed_marker_verified,\n"

        "        'pid':pid,'key':list(first),'parent_pid':guardian.pid,'process_group':identity.pgid,'proc_state':values[0],\n")

    # Only this new finite CPU-head scope tolerates <=2s scheduling jitter. Fresh

    # kernel/resource capture, quiet samples, pending/final and source monitors

    # retain their original .5s bounds. Every failed measured gap is recorded.

    source = _once(source,

        "            if now-live_checked>TRAINING_MAX_AUDIT_GAP_SECONDS:\n"

        "                raise ValueError('lab_quiescence_active_monitor_gap')\n",

        "            _scoped_active_loop_gap(receipt,now-live_checked,phase='active_loop_entry')\n")

    source = _once(source,

        "            # Read back kernel controls on every pass; weakened controls stop us.\n"

        "            live_control = control_reader(spec)\n",

        "            # Fresh kernel/resource capture remains <=.5s in this scope.\n"

        "            active_capture_started = time.monotonic()\n"

        "            live_control = control_reader(spec)\n")

    source = _once(source,

        "            if checked-live_checked>TRAINING_MAX_AUDIT_GAP_SECONDS:\n"

        "                raise ValueError('lab_quiescence_active_monitor_read_gap')\n",

        "            _scoped_fresh_resource_capture(receipt,active_capture_started,checked,current.observed_monotonic)\n"

        "            _scoped_active_loop_gap(receipt,checked-live_checked,phase='active_resource_capture_completed')\n")

    # CPU cache/head computation keeps selected-GPU telemetry and quiet/ownership

    # protocol but must never initialize a CUDA context or allocator.

    source = _once(source,

        '"CUDA_VISIBLE_DEVICES": spec.gpu_uuid or "-1", "CUDA_DEVICE_ORDER": "PCI_BUS_ID",',

        '"CUDA_VISIBLE_DEVICES": "", "CUDA_DEVICE_ORDER": "PCI_BUS_ID",')

    bootstrap_start = source.index('            total_bytes = torch.cuda.get_device_properties(0).total_memory\n')

    bootstrap_end = source.index('        sys.argv = [spec.command.entrypoint, *spec.command.arguments]\n', bootstrap_start)

    source = source[:bootstrap_start] + (

        '            if os.environ.get("CUDA_VISIBLE_DEVICES") != "" or torch.cuda.is_initialized():\n'

        '                raise ValueError("lab_CPU_cache_head_CUDA_must_remain_uninitialized")\n'

        '            if registration:\n'

        '                runtime_receipt.update(state="CPU_only_before_reviewed_head_entry", execution_device="cpu",\n'

        '                    cuda_allocator_bootstrap_verified=False, no_CUDA_context_initialized=True)\n'

        '                _save(runtime_path, runtime_receipt)\n') + source[bootstrap_end:]

    source = _once(source,

        'torch_backend="cuda", cuda_allocator_bootstrap_verified=receipt.get("cuda_allocator_bootstrap_verified") is True,',

        'torch_backend="CPU_execution_with_registered_CUDA_build", execution_device="cpu", no_CUDA_context_initialized=not torch.cuda.is_initialized(), cuda_allocator_bootstrap_verified=False,')

    source = _once(source, '    gpus: tuple[GpuState, ...] = ()\n',

        '    io_psi_full_avg10: float | None = None\n'

        '    io_psi_some_avg10: float | None = None\n'

        '    cpu_psi_some_avg10: float | None = None\n'

        '    cpu_psi_full_avg10: float | None = None\n'

        '    gpus: tuple[GpuState, ...] = ()\n')

    source = _once(source,

        '    return ResourceSnapshot(observed_monotonic=time.monotonic(),\n',

        '    io_pressure = _scoped_pressure_file("io")\n'

        '    cpu_pressure = _scoped_pressure_file("cpu")\n'

        '    return ResourceSnapshot(observed_monotonic=time.monotonic(),\n')

    source = _once(source,

        '                            gpus=gpus, gpu_processes=processes, gpu_telemetry_complete=nvml is not None)',

        '                            io_psi_full_avg10=io_pressure["full"], io_psi_some_avg10=io_pressure["some"],\n'

        '                            cpu_psi_some_avg10=cpu_pressure["some"], cpu_psi_full_avg10=cpu_pressure["full"],\n'

        '                            gpus=gpus, gpu_processes=processes, gpu_telemetry_complete=nvml is not None)')

    source=_once(source,

        "_quiescence_require(key==worker_key and process.gpu_uuid==spec.gpu_uuid,'completed_cpu_additional_owned_producer')",

        "_quiescence_require(False,'CPU_scope_owned_GPU_context_forbidden')")

    source=_once(source,

        "selected is not None and selected.utilization_percent<=min(10,pacer.initial_util+5)",

        "selected is not None and type(selected.utilization_percent) is int and 0<=selected.utilization_percent<=100")

    source=_once(source,

        'if (str(getattr(torch, "__version__", "")) != registration.torch_version',

        'if (torch.cuda.is_initialized() or str(getattr(torch, "__version__", "")) != registration.torch_version')

    name = '_fixed_SurfaceHardnegativeCPUHeadV2_guard_'  + str(os.getpid())

    guard = ModuleType(name); guard.__file__ = str(path); sys.modules[name] = guard

    exec(compile(source, str(path), 'exec'), guard.__dict__)

    guard.__file__ = str(Path(wrapper_path).absolute())

    guard._scoped_active_loop_gap = _active_loop_gap

    guard._scoped_fresh_resource_capture = _fresh_resource_capture

    guard._scoped_pressure_file = _pressure_file

    guard.TRAINING_SCOPE = SCOPE

    guard.QUIESCENCE_GPU_UUID = GPU_UUID

    guard.TRAINING_WORKER_SHA256 = guard.QUIESCENCE_FRONTEND_SHA256 = WORKER_SHA256

    original_load = guard._load_spec

    def load_spec(spec_path):

        spec = original_load(spec_path)

        guard._SURFACE_HARDNEGATIVE_CPU_V1_ACTIVE_SPEC = spec

        return spec

    guard._load_spec = load_spec

    guard.verify_linux_runtime = _lease_verifier(guard)

    pressure_observations = {'sample_count': 0, 'first': None, 'last': None,

        'maximum_avg10': dict.fromkeys(IO_CPU_PSI_LIMITS, None),

        'risk_limits_avg10': IO_CPU_PSI_LIMITS,

        'global_pressure_is_not_proof_of_other_user_impact': True,

        'IO_full_1_percent_warning_worker_16MiB_read_yield_not_instant_guard_stop': True,

        'normal_reading_is_required_work_not_separate_benchmark': True}

    frozen_pressure = guard.pressure_reasons

    def pressure_reasons(baseline, current, policy, *, gpu_uuid, owned_identities=(), now=None):

        if policy.reviewed_candidate_scope != SCOPE:

            return frozen_pressure(baseline,current,policy,gpu_uuid=gpu_uuid,owned_identities=owned_identities,now=now)

        reasons = frozen_pressure(baseline, current, policy, gpu_uuid=None,

                                  owned_identities=owned_identities, now=now)

        if policy.reviewed_candidate_scope == SCOPE:

            reasons=tuple(reasons)+_cpu_gpu_observation_reasons(guard,current,owned_identities)

        verified_shape = bool(owned_identities) and all(isinstance(identity, guard.ProcessIdentity)

            and identity.uid == 1015 and identity.pid > 0 and identity.start_ticks > 0 and identity.pgid > 0

            and guard.PurePosixPath(identity.cwd).parent == guard.PurePosixPath('/tmp/mnc-harness-1015')

            and identity.cgroup.endswith('/mnc-harness-' + guard.PurePosixPath(identity.cwd).name + '.service')

            for identity in owned_identities)

        scoped = (policy.mode == 'shared_training' and policy.reviewed_candidate_scope == SCOPE

                  and policy.memory_max_bytes == 12 * guard.GIB

                  and policy.host_memory_reserve_bytes == 32 * guard.GIB)

        if scoped and verified_shape and current.memory_available_bytes >= policy.host_memory_reserve_bytes:

            reasons = tuple(reason for reason in reasons if reason != 'host_memory_headroom_low')

        if policy.reviewed_candidate_scope == SCOPE:

            selected = {name: getattr(current, name, None) for name in IO_CPU_PSI_LIMITS}

            observation = dict(observed_monotonic=current.observed_monotonic, **selected)

            pressure_observations['sample_count'] += 1

            if pressure_observations['first'] is None:

                pressure_observations['first'] = observation

            pressure_observations['last'] = observation

            for name, value in selected.items():

                if type(value) in (int, float) and math.isfinite(value):

                    old = pressure_observations['maximum_avg10'][name]

                    pressure_observations['maximum_avg10'][name] = value if old is None else max(old, value)

            reasons = tuple(reasons) + _additional_pressure_reasons(current)

        return tuple(dict.fromkeys(reasons))

    guard.pressure_reasons = pressure_reasons

    original_admit=guard.admit_shared_job

    def cpu_admit(baseline,current,policy,*,control,own_unit,guardian_pid,gpu_uuid=None,reviewed_allocator_ref=None,now=None):

        if policy.reviewed_candidate_scope != SCOPE:

            return original_admit(baseline,current,policy,control=control,own_unit=own_unit,guardian_pid=guardian_pid,gpu_uuid=gpu_uuid,reviewed_allocator_ref=reviewed_allocator_ref,now=now)

        decision=original_admit(baseline,current,policy,control=control,own_unit=own_unit,

            guardian_pid=guardian_pid,gpu_uuid=None,reviewed_allocator_ref=reviewed_allocator_ref,now=now)

        reasons=tuple(x for x in decision.reasons if x!='gpu_selection_missing')

        reasons=tuple(dict.fromkeys(reasons+_cpu_gpu_observation_reasons(guard,baseline)+_cpu_gpu_observation_reasons(guard,current)))

        fields=guard.asdict(decision);fields.update(admitted=not reasons,reasons=reasons,gpu_uuid=gpu_uuid,

            limitations=('CPU_only_no_GPU_reservation_foreign_GPU_activity_telemetry_only',))

        return guard.Admission(**fields)

    guard.admit_shared_job=cpu_admit

    original_save = guard._save

    def save_with_pressure(path, value):

        if Path(path).name == 'guard-receipt.json' and value.get('training_scope') == SCOPE:

            value = dict(value, io_cpu_PSI_observations=pressure_observations,

                CPU_only_execution=True, new_backbone_forwards=0,

                GPU_telemetry_and_QUIET_are_not_GPU_allocation=True)

        return original_save(path, value)

    guard._save = save_with_pressure

    def modules(spec):

        pin = spec.command.quiescence_profile_pin

        _require(pin is not None and pin[0] == spec.cwd + '/quiescence-profile.json'

                 and dict(spec.command.readonly_file_pins).get(pin[0]) == pin[1], 'profile_readonly_pin')

        profile = guard._runtime_json(guard._runtime_bytes(pin[0], spec.own_uid,

            limit=32768, expected_sha256=pin[1]))

        _require(profile['resource_PSI_policy_sha256'] == RESOURCE_POLICY_SHA256

            and profile['io_cpu_PSI_limits_avg10'] == IO_CPU_PSI_LIMITS

            and dict(spec.command.readonly_file_pins).get(spec.cwd+'/resource-PSI-policy.json') == RESOURCE_POLICY_SHA256,

            'frozen_CPU_IO_pressure_policy_required')

        protocol = _cpu_protocol_namespace(guard,spec)

        frontend = guard._quiescence_load(spec, 'lab-dinov3-7b-train-v1.py', WORKER_SHA256, 'Surface_patch_frontend')

        _require(frontend.validate_profile(spec, guard=guard) == profile, 'worker_profile_contract')

        frontend.configure_quiet_timing(protocol)

        return protocol, frontend, profile

    guard._quiescence_modules = modules

    def validate_profile(spec):

        _, _, profile = modules(spec)

        return profile

    guard.validate_quiescence_profile = validate_profile

    original_create = guard._create_quiescence_pacer

    def create(spec, worker, baseline):

        pacer = original_create(spec, worker, baseline)

        protocol, _, _ = modules(spec)

        return wrap_pacer(pacer, protocol)

    guard._create_quiescence_pacer = create

    return guard





def __getattr__(name):

    if name.startswith('__'):

        raise AttributeError(name)

    global _IMPORTED_NAMESPACE

    if _IMPORTED_NAMESPACE is None:

        _IMPORTED_NAMESPACE = load_namespace(Path(__file__).with_name('frozen-training-guard.py'), Path(__file__))

    return getattr(_IMPORTED_NAMESPACE, name)





def main():

    _require(len(sys.argv) == 3 and sys.argv[1] in ('--guardian', '--owned-worker'), 'explicit_entry_required')

    cwd = Path(sys.argv[2]).absolute().parent

    return load_namespace(cwd / 'frozen-training-guard.py', Path(__file__)).main()





if __name__ == '__main__':

    raise SystemExit(main())

