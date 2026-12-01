"""Fixed original7B warm guardian; existing cold guard stays unchanged.

Sequential explicitly confirmed Surface9 requests; protected resident_idle until END/STOP.
The original ownership/control/lease/pressure/.5 freshness and stop monitor are retained.

The legacy 3600 policy field is compatibility metadata, NOT an execution limit.
Each admitted request has exactly 9 planned forwards.  Lease, STOP, ownership, cgroup,
pressure, cooperative quiet windows, fault and all-exit cleanup remain active.
Runtime reuse checks a parent-pinned current identity lease and freshly hashes
critical payloads.  It explicitly does not claim a fresh full-tree byte hash.

The worker SHA is bound here; Root review and a source freeze remain required.
"""
from __future__ import annotations

import hashlib
import os
import stat
import sys
from pathlib import Path, PurePosixPath
from types import ModuleType

BASE = ('profiles/dinov3-7b-train-v1/mnc_harness/lab_candidate_guard.py',
        '91e72506b8ff5947b37b75490ee2bac5d9a66568ba0097851d321a7c78b96fec')
SCOPE = 'Surface_original7B_native9_explicit_resident_product_v1'
GPU_UUID = None
WORKER_SHA256 = '6796285381e48c52e69771cfecbb785e00af804fb74e584149fa1590d6921a97'
FAULT_AUDIT_SECONDS = 180
_IMPORTED_NAMESPACE = None


def _require(value, code):
    if not value:
        raise ValueError('lab_SurfacePatchHead_7B_' + code)


def _once(source, old, new):
    _require(source.count(old) == 1, 'exact_frozen_transform_site_changed')
    return source.replace(old, new, 1)


def _stop_monitor_transform(source):
    """Keep .5 freshness; sampled cleanup is distinct from postexit runtime PASS."""
    source = _once(source, '    worker = identity = control = None\n',
                   '    worker = identity = control = None\n    cleanup_monitor = None\n')
    source = _once(source,
        '                sender=None, clock=time.monotonic, sleeper=time.sleep):\n',
        '                sender=None, clock=time.monotonic, sleeper=time.sleep, stop_monitor=None):\n')
    source = _once(source,
        '    sender = sender or os.killpg\n    if worker.poll() is not None:\n',
        '    sender = sender or os.killpg\n'
        '    if worker.poll() is None and stop_monitor is not None: stop_monitor()\n'
        '    if worker.poll() is not None:\n')
    source = _once(source,
        '    while worker.poll() is None and clock() < deadline:\n        sleeper(.02)\n',
        '    while worker.poll() is None and clock() < deadline:\n'
        '        if stop_monitor is not None: stop_monitor()\n'
        '        sleeper(.02)\n')
    source = _once(source,
        '    if worker.poll() is None:\n        try:observed=identity_reader(identity.pid)\n',
        '    if worker.poll() is None:\n'
        '        if stop_monitor is not None: stop_monitor()\n'
        '        try:observed=identity_reader(identity.pid)\n')
    source = _once(source,
        '        live_checked=time.monotonic()\n        def pending_sample(pid,key,group,proc_root,cgroup_root):\n',
        '        live_checked=time.monotonic()\n'
        '        cleanup_sampling=False\n'
        '        def pending_sample(pid,key,group,proc_root,cgroup_root):\n')
    # Intentional/transport stop has already ended compute authority. Its resource
    # retirement may still be sampled after lease EOF; runtime qualification below
    # remains the untouched TrainingAuditMonitor and cannot pass on that EOF.
    old = ('            message=_lease_message()\n'
           '            if message is not None:\n'
           "                if not message:raise ValueError('lab_terminal_pending_lease_eof')\n"
           "                lease_buffer+=message;tokens=lease_buffer.split(b'\\n');lease_buffer=tokens.pop()\n"
           "                if len(lease_buffer)>64 or any(token!=b'lease' for token in tokens):\n"
           "                    raise ValueError('lab_terminal_pending_lease_invalid')\n"
           '                if tokens:last_lease=now\n'
           '            if now-last_lease>spec.policy.lease_ttl_seconds:\n'
           "                raise ValueError('lab_terminal_pending_lease_expired')\n")
    source = _once(source, old,
        '            if not cleanup_sampling:\n' + ''.join('    '+line+'\n' for line in old.splitlines()))
    before = "        _TERMINAL_PENDING_CONTEXT={'spec':spec,'identity':identity,'worker':worker,'guardian':ProcessIdentity(**receipt['guardian']),\n"
    sample = '''        def cleanup_sample():
            if worker.poll() is not None:return
            try:
                observed=read_identity(identity.pid)
                assert_owned_identity(identity,observed,own_uid=spec.own_uid,cwd=spec.cwd,cgroup=control.path)
                pending_key=None
            except (FileNotFoundError,ProcessLookupError):
                terminal=terminal_pending_identity(identity.pid,spec,control.path,
                    ProcessIdentity(**receipt['guardian']),expected_key=identity.key)
                if terminal is None:
                    if worker.poll() is not None:return
                    raise ValueError('lab_cleanup_current_owned_identity_unverified')
                pending_key=identity.key
            pending_sample(identity.pid,pending_key,control.path,Path('/proc'),Path('/sys/fs/cgroup'))
            receipt['cleanup_resource_monitor_checks']=receipt.get('cleanup_resource_monitor_checks',0)+1
            receipt['cleanup_lease_is_not_runtime_qualification']=True
'''
    source = _once(source, before, sample + '        cleanup_monitor=cleanup_sample\n' + before)
    source = _once(source,
        '                    _stop_owned(worker, identity, spec, control.path)\n',
        "                    cleanup_sampling=(reason in ('ssh_lease_pipe_closed','reviewed_STOP_requested'))\n"
        '                    _stop_owned(worker, identity, spec, control.path, stop_monitor=cleanup_monitor)\n')
    source = _once(source,
        '            if quiescence is not None:\n'
        '                _quiescence_completed_observation(spec,quiescence,resources,{v.key for v in owned.values()})\n',
        '            if quiescence is not None and not cleanup_sampling:\n'
        '                _quiescence_completed_observation(spec,quiescence,resources,{v.key for v in owned.values()})\n')
    return source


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
        spec = getattr(guard, '_SURFACE_PATCH_HEAD_V1_ACTIVE_SPEC', None)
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


def _snapshot_order_pacer(pacer, protocol):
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



def idle_observation(guard, spec, pacer, snapshot, keys):
    # No deadline exemption for compute, and no completed marker fabricated.
    now=pacer.clock(); worker=pacer.binding['worker']
    key=tuple(worker[k] for k in ('pid','uid','start_ticks'))
    _require(pacer.last_release is not None and pacer.last_release['stage']=='resident_idle'
        and snapshot.gpu_telemetry_complete is True and snapshot.boot_id==pacer.binding['boot_id']
        and type(now) in (int,float) and guard.math.isfinite(now) and 0<=now-snapshot.observed_monotonic<=.5 and key in keys,'idle_live_snapshot')
    for p in snapshot.gpu_processes:
        if (p.pid,p.uid,p.start_ticks) in keys:
            _require((p.pid,p.uid,p.start_ticks)==key and p.gpu_uuid==spec.gpu_uuid,'idle_other_owned_GPU')
    gpu=next((p for p in snapshot.gpus if p.uuid==spec.gpu_uuid),None)
    _require(gpu is not None and gpu.utilization_percent<=min(10,pacer.initial_util+5),'idle_external_activity')


def _qualified_protected_monitor(guard, spec, context, *, clock=None):
    """One synchronous qualification only; cached samples keep their actual time."""
    import math
    clock = clock or guard.time.monotonic
    identity, guardian, sampler = context['identity'], context['guardian'], context['sample']
    last_clock = None
    cached = None
    counts = {'full_samples': 0, 'cache_hits': 0, 'maximum_cached_sample_age_seconds': 0.}

    def monitor(*, force=False):
        nonlocal last_clock, cached
        _require(guard._TERMINAL_PENDING_CONTEXT is context and context['spec'] is spec
                 and context['identity'] == identity and context['guardian'] == guardian
                 and context['sample'] is sampler, 'qualification_monitor_binding_changed')
        # This exact PID/UID/start/cwd/PGID/cgroup observation is never coalesced.
        observed = guard.read_identity(identity.pid)
        guard.assert_owned_identity(identity, observed, own_uid=spec.own_uid,
                                    cwd=spec.cwd, cgroup=identity.cgroup)
        now = clock()
        _require(type(now) in (int, float) and math.isfinite(now)
                 and (last_clock is None or now >= last_clock), 'qualification_monitor_clock')
        age = None if cached is None else now - cached['sampled_monotonic']
        _require(age is None or math.isfinite(age) and age >= 0, 'qualification_sample_clock')
        if force or cached is None or age > .05:
            value = sampler(observed.pid, None, observed.cgroup, Path('/proc'), Path('/sys/fs/cgroup'))
            finished = clock()
            _require(type(finished) in (int, float) and math.isfinite(finished) and finished >= now,
                     'qualification_monitor_clock')
            stamp = value.get('sampled_monotonic') if type(value) is dict else None
            _require(type(stamp) in (int, float) and math.isfinite(stamp)
                     and now <= stamp <= finished and finished - stamp <= .5
                     and value.get('host_and_kernel_protection_verified') is True,
                     'qualification_protected_sample')
            cached = dict(value)
            last_clock = finished
            counts['full_samples'] += 1
        else:
            last_clock = now
            counts['cache_hits'] += 1
            counts['maximum_cached_sample_age_seconds'] = max(counts['maximum_cached_sample_age_seconds'], age)
        # Never let callers modify the actual cached evidence or refresh its clock.
        return dict(cached)

    monitor.evidence = lambda: dict(counts, maximum_reuse_seconds=.05,
                                   timestamp_policy='original_full_sample_monotonic_not_cache_hit_time',
                                   scope='one_synchronous_qualification_exact_context')
    return monitor


def wrap_pacer(pacer, protocol, *, guard, spec):
    pacer=_snapshot_order_pacer(pacer,protocol);original=pacer.observe
    def observe(snapshot, *, owned_gpu_keys):
        value=original(snapshot,owned_gpu_keys=owned_gpu_keys)
        if pacer.last_release is None or pacer.last_release['stage']!='resident_idle' or pacer.ack is not None:return value
        import json, math
        root=Path(spec.cwd)
        ready=root/'warm-worker-ready.json'
        if not ready.exists():return value
        profile=guard.validate_quiescence_profile(spec)
        manifest=guard._runtime_json(guard._runtime_bytes(root/'warm-manifest.json',spec.own_uid,
            limit=65536,expected_sha256=profile['manifest_sha256']))
        _,frontend,_=guard._quiescence_modules(spec)
        def read(path):return guard._runtime_json(frontend.read(path,limit=4*1024**2))
        def emit(path,row):
            raw=json.dumps(row,sort_keys=True,separators=(',',':'),allow_nan=False).encode()
            with path.open('xb') as f:
                os.chmod(path,0o600);f.write(raw);f.flush();os.fsync(f.fileno())
        def qualified(result=None, ordinal=None):
            context=guard._TERMINAL_PENDING_CONTEXT
            _require(context is not None and context['spec']==spec,'idle_monitor_context')
            monitor=_qualified_protected_monitor(guard,spec,context)
            monitor(force=True)
            try:
                runtime=guard.verify_linux_runtime(spec.command.runtime_registration,own_uid=spec.own_uid,
                    python_sha256=spec.command.python_sha256,monitor=monitor)
                spec.verify(monitor=monitor)
            finally:
                # A failure remains a failure; a second failure retains Python's exception context.
                sample=monitor(force=True)
            sample['current_main_cwd_verified']=True
            readyraw=frontend.read(ready,limit=4*1024**2);readyvalue=guard._runtime_json(readyraw)
            _require(readyvalue['binding']==pacer.binding and readyvalue['job_id']==spec.job_id
                and readyvalue['session_id']==manifest['session_id'] and readyvalue['backbone_load_count']==1
                and type(readyvalue['cuda_memory_allocated_bytes'])is int and readyvalue['cuda_memory_allocated_bytes']>0,'exact_loaded_once_worker')
            row={'schema_version':1,'purpose':SCOPE,'state':'request_qualified_session_resident_idle' if result else 'session_loaded_qualified_resident_idle',
                'job_id':spec.job_id,'session_id':manifest['session_id'],'worker':guard.asdict(context['identity']),
                'guardian':guard.asdict(context['guardian']),'policy_sha256':spec.policy.fingerprint,
                'profile_sha256':spec.command.quiescence_profile_pin[1],'guardian_sha256':spec.guardian_sha256,
                'runtime_identity_reverified':True,'runtime_receipt':runtime,'readonly_sources_reverified':True,
                'protected_sample_coalescing':monitor.evidence(),
                'live_sample':sample,'resident_idle_release':pacer.last_release,
                'worker_ready':{'path':str(ready),'sha256':hashlib.sha256(readyraw).hexdigest(),'bytes':len(readyraw)},'backbone_load_count':1,
                'resource_cleanup_verified':False,'runtime_postexit_verified':None,'no_more_GPU_launches':False}
            if result:
                path=root/('warm-request-result-%06d.json'%(ordinal+1));raw=frontend.read(path,limit=4*1024**2)
                row.update(request_id=result['request_id'],ordinal=ordinal,result={'path':str(path),'sha256':hashlib.sha256(raw).hexdigest(),'bytes':len(raw)})
            return row
        readyproof=root/'warm-session-ready-proof.json'
        if not readyproof.exists():
            r=read(ready)
            _require(r['job_id']==spec.job_id and r['session_id']==manifest['session_id'] and r['binding']==pacer.binding
                and r['backbone_load_count']==1 and r['resource_cleanup_verified'] is False,'ready_worker_binding')
            emit(readyproof,qualified())
        for ordinal in [getattr(pacer,'Surface_next_request_ordinal',0)]:
            resultpath=root/('warm-request-result-%06d.json'%(ordinal+1));proof=root/('warm-request-proof-%06d.json'%(ordinal+1))
            if not resultpath.exists() or proof.exists():continue
            result=read(resultpath)
            finished=result['compute_finished_monotonic']
            if not (type(finished) in (int,float) and math.isfinite(finished)
                    and pacer.last_release['stage']=='resident_idle'
                    and pacer.last_release['quiet_first_monotonic']>=finished):continue
            _,frontend,_=guard._quiescence_modules(spec)
            c=frontend.module(root/'warm-contract.py',frontend.CONTRACT_SHA,'_warm_guard_result_contract')
            request=read(root/('warm-dispatch-%06d.json'%(ordinal+1)))
            c.validate_request(request,manifest,cwd=spec.cwd)
            _require(request['sequence']==ordinal+1,'exact_request_sequence')
            c.validate_result(result,manifest,request)
            emit(proof,qualified(result,ordinal))
            pacer.Surface_next_request_ordinal=ordinal+1
        return value
    pacer.observe=observe
    return pacer

def selected_gpu_from_private_spec(path):
    # The remote immutable spec is later revalidated by the unchanged owned guard.
    import json
    before = path.lstat()
    _require(stat.S_ISREG(before.st_mode) and not path.is_symlink() and before.st_uid == 1015
             and before.st_nlink == 1 and stat.S_IMODE(before.st_mode) == 0o600
             and 0 < before.st_size <= 4*1024**2, 'private_GPU_spec')
    with path.open('rb') as stream:
        raw = stream.read(4*1024**2+1)
        _require(_identity(before) == _identity(os.fstat(stream.fileno())) == _identity(path.lstat()), 'GPU_spec_FD')
    return json.loads(raw)['gpu_uuid']


def load_namespace(base_path, wrapper_path, *, gpu_uuid=None):
    selected_gpu = gpu_uuid if gpu_uuid is not None else selected_gpu_from_private_spec(Path(wrapper_path).with_name('spec.json'))
    _require(type(selected_gpu) is str and selected_gpu.startswith('GPU-'), 'Root_explicit_GPU_required')
    from uuid import UUID
    _require(str(UUID(selected_gpu[4:])) == selected_gpu[4:], 'canonical_GPU_UUID')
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
         'self.memory_max_bytes > (40 if scoped_7B else 8) * GIB'),
        ('.313 if scoped_7B and training else .25 if fit_probe or training else .1',
         '.42 if scoped_7B and training else .25 if fit_probe or training else .1'),
        ('self.gpu_budget_mib > (15360 if scoped_7B else 12000)',
         'self.gpu_budget_mib > (20480 if scoped_7B else 12000)'),
        ('self.gpu_free_reserve_mib < 16 * 1024\n                                 or self.max_runtime_seconds',
         'self.gpu_free_reserve_mib < 8 * 1024\n                                 or self.max_runtime_seconds'),
        ('self.policy.memory_max_bytes != 24*GIB', 'self.policy.memory_max_bytes != 40*GIB'),
        ('self.policy.gpu_budget_mib != 15360 or self.policy.gpu_fraction != .313',
         'self.policy.gpu_budget_mib != 20480 or self.policy.gpu_fraction != .42'),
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
         '            legacy_policy_max_runtime_is_execution_limit=False, maximum_forward_count_per_explicit_request=9,'),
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
    name = '_fixed_DINO_7B_SurfaceNativeGridPositive45V1_guard_' + str(os.getpid())
    guard = ModuleType(name); guard.__file__ = str(path); sys.modules[name] = guard
    source = _stop_monitor_transform(source)
    source = _once(source,
        '            if quiescence is not None and not cleanup_sampling:\n'
        '                _quiescence_completed_observation(spec,quiescence,resources,{v.key for v in owned.values()})\n',
        '            if quiescence is not None and not cleanup_sampling:\n'
        "                if quiescence.last_release is not None and quiescence.last_release['stage']=='resident_idle':\n"
        '                    _warm_idle_observation(spec,quiescence,resources,{v.key for v in owned.values()})\n'
        '                else:_quiescence_completed_observation(spec,quiescence,resources,{v.key for v in owned.values()})\n')
    source = _once(source,
        '    memory_psi_full_avg10: float | None\n',
        '    memory_psi_full_avg10: float | None\n'
        '    cpu_psi_some_avg10: float | None = None\n'
        '    cpu_psi_full_avg10: float | None = None\n'
        '    io_psi_some_avg10: float | None = None\n'
        '    io_psi_full_avg10: float | None = None\n')
    source = _once(source,
        '    gpus, processes = nvml.read() if nvml else ((), ())\n',
        '    def scoped_psi(kind,row):\n'
        '        text=Path("/proc/pressure",kind).read_text()\n'
        '        match=re.search(r"^"+row+r" .*?avg10=([0-9.]+)",text,re.M)\n'
        '        return float(match[1]) if match else None\n'
        '    cpus=scoped_psi("cpu","some");cpuf=scoped_psi("cpu","full")\n'
        '    ios=scoped_psi("io","some");iof=scoped_psi("io","full")\n'
        '    gpus, processes = nvml.read() if nvml else ((), ())\n')
    source = _once(source,
        '                            memory_psi_full_avg10=float(matched[1]) if matched else None,\n',
        '                            memory_psi_full_avg10=float(matched[1]) if matched else None,\n'
        '                            cpu_psi_some_avg10=cpus,cpu_psi_full_avg10=cpuf,\n'
        '                            io_psi_some_avg10=ios,io_psi_full_avg10=iof,\n')
    exec(compile(source, str(path), 'exec'), guard.__dict__)
    guard.__file__ = str(Path(wrapper_path).absolute())
    guard.TRAINING_SCOPE = SCOPE
    guard.QUIESCENCE_PROTOCOL_SHA256 = '3b087cee1e7a39a01784be4b821c84e77d1e01a65a6287340f0dfa619f4a33d5'
    guard._warm_idle_observation = lambda spec,pacer,snapshot,keys: idle_observation(guard,spec,pacer,snapshot,keys)
    guard.QUIESCENCE_GPU_UUID = selected_gpu
    guard.TRAINING_WORKER_SHA256 = guard.QUIESCENCE_FRONTEND_SHA256 = WORKER_SHA256
    original_load = guard._load_spec
    def load_spec(spec_path):
        spec = original_load(spec_path)
        guard._SURFACE_PATCH_HEAD_V1_ACTIVE_SPEC = spec
        return spec
    guard._load_spec = load_spec
    guard.verify_linux_runtime = _lease_verifier(guard)
    frozen_pressure = guard.pressure_reasons
    def pressure_reasons(baseline, current, policy, *, gpu_uuid, owned_identities=(), now=None):
        reasons = frozen_pressure(baseline, current, policy, gpu_uuid=gpu_uuid,
                                  owned_identities=owned_identities, now=now)
        verified_shape = bool(owned_identities) and all(isinstance(identity, guard.ProcessIdentity)
            and identity.uid == 1015 and identity.pid > 0 and identity.start_ticks > 0 and identity.pgid > 0
            and guard.PurePosixPath(identity.cwd).parent == guard.PurePosixPath('/tmp/mnc-harness-1015')
            and identity.cgroup.endswith('/mnc-harness-' + guard.PurePosixPath(identity.cwd).name + '.service')
            for identity in owned_identities)
        scoped = (policy.mode == 'shared_training' and policy.reviewed_candidate_scope == SCOPE
                  and policy.memory_max_bytes == 40 * guard.GIB
                  and policy.host_memory_reserve_bytes == 32 * guard.GIB)
        if scoped and verified_shape and current.memory_available_bytes >= policy.host_memory_reserve_bytes:
            reasons = tuple(reason for reason in reasons if reason != 'host_memory_headroom_low')
        for name,limit in (('cpu_psi_some_avg10',20),('cpu_psi_full_avg10',5),('io_psi_some_avg10',10),('io_psi_full_avg10',1)):
            value=getattr(current,name,None)
            if type(value) not in (int,float) or not guard.math.isfinite(value) or value<0 or value>limit:
                reasons=tuple(reasons)+('scope_'+name+'_unknown_or_pressure',)
        return reasons
    guard.pressure_reasons = pressure_reasons
    def modules(spec):
        pin = spec.command.quiescence_profile_pin
        _require(pin is not None and pin[0] == spec.cwd + '/quiescence-profile.json'
                 and dict(spec.command.readonly_file_pins).get(pin[0]) == pin[1], 'profile_readonly_pin')
        profile = guard._runtime_json(guard._runtime_bytes(pin[0], spec.own_uid,
            limit=32768, expected_sha256=pin[1]))
        protocol = guard._quiescence_load(spec, 'quiescence-protocol.py',
                                         guard.QUIESCENCE_PROTOCOL_SHA256, 'Surface_patch_protocol')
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
        return wrap_pacer(pacer, protocol, guard=guard, spec=spec)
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
