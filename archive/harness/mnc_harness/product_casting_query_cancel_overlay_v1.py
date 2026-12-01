"""Three fixed product query routes: explicit cancel, exact local STOP, closed reentry.

No HTTP abort, process signal, model selection, remote command or automatic retry.
Old engines and journals remain the authority for scores, CAS and retained history.
"""
from pathlib import Path
from uuid import UUID, uuid4
from threading import RLock, local
from typing import get_type_hints
import hashlib
import inspect
import json
import os
import time
import base64

# Read precisely one pinned metadata file after original owned process/GPU cleanup.
# This is neither a runtime probe nor model execution; no other remote files open.
READ_CANCEL_POSTEXIT = r'''
import os,stat,pathlib,json,hashlib,base64
c=json.loads(c)
root=pathlib.Path('/tmp/mnc-harness-1015')
folder=root/c['job_id'];p=folder/'guardian-runtime-postexit.json'
if c['cwd']!=str(folder) or c['path']!=str(p):raise ValueError('cancel_postexit_exact_path')
for item in (root,folder,p):
 s=item.lstat()
 if stat.S_ISLNK(s.st_mode) or s.st_uid!=1015:raise ValueError('cancel_postexit_owned_plain')
if not stat.S_ISDIR(folder.stat().st_mode) or stat.S_IMODE(folder.stat().st_mode)!=0o700:raise ValueError('cancel_postexit_private_folder')
def identity(s):return [s.st_dev,s.st_ino,s.st_uid,stat.S_IMODE(s.st_mode),s.st_nlink,s.st_size,s.st_mtime_ns,s.st_ctime_ns]
before=p.lstat()
if not stat.S_ISREG(before.st_mode) or before.st_nlink!=1 or not 0<before.st_size<=65536:raise ValueError('cancel_postexit_bounded_file')
fd=os.open(p,os.O_RDONLY|os.O_NOFOLLOW)
try:
 opened=os.fstat(fd);raw=os.read(fd,65537);afterFD=os.fstat(fd)
finally:os.close(fd)
after=p.lstat()
if not identity(before)==identity(opened)==identity(afterFD)==identity(after):raise ValueError('cancel_postexit_identity_changed')
if hashlib.sha256(raw).hexdigest()!=c['sha256'] or len(raw)!=before.st_size:raise ValueError('cancel_postexit_SHA_changed')
print(json.dumps({'path':str(p),'sha256':hashlib.sha256(raw).hexdigest(),'bytes':len(raw),'FD_before':identity(before),'FD_after':identity(after),'raw_base64':base64.b64encode(raw).decode()}))
'''

from fastapi import Body, HTTPException, Request
from fastapi.responses import Response

ROOT = Path(__file__).resolve().parents[1]
SELF = 'mnc_harness/product_casting_query_cancel_overlay_v1.py'
SCRIPT = 'mnc_harness/roi_inspection_static/product-query-cancel-overlay-v2.js'
SCOPES = {
    'casting': ('casting_image', 'casting-head512-image-ui-v14.js',
                '/api/inspections/{inspection_id}/casting-image-analyze',
                'dino-7B-casting-A512-mean-query1-v1', 'assess',
                'mnc_harness.casting_head512_image_engine_v4'),
    'surface': ('surface_location', 'surface-location-ui-v1.js',
                '/api/inspections/{inspection_id}/surface-location-analyze',
                'surface7b-location-query9-v1', 'assess',
                'mnc_harness.dino7b_surface_location_engine_v1'),
    'thread': ('thread_type', 'thread-type-v3.js',
               '/api/thread/inspections/{identity}/inspect',
               'thread-context25-type-query1-v1', 'inspect',
               'mnc_harness.thread_context25_type_engine_v4'),
}


def require(value, code):
    if value is not True:
        raise ValueError('product_cancel_' + code)


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=False).encode()


def digest(value):
    return hashlib.sha256(canonical(value)).hexdigest()


def uuid(value):
    require(type(value) is str and str(UUID(value)) == value, 'canonical_UUID')
    return value


def unaliased(path):
    path = Path(path).absolute()
    for item in (path, *path.parents):
        require(not item.is_symlink() and not (item.exists() and
                getattr(item.lstat(), 'st_file_attributes', 0) & 0x400), 'path_alias')
    return path


def read_json(ref, parent=None):
    require(type(ref) is dict and set(ref) in ({'path', 'sha256'}, {'path', 'sha256', 'bytes'}), 'receipt_pin')
    original = Path(ref['path'])
    p = unaliased(original if original.is_absolute() else ROOT/original)
    require(p.is_relative_to(unaliased(ROOT)), 'receipt_outside_project')
    if parent is not None:
        require(p.parent == unaliased(parent), 'receipt_namespace')
    before = p.stat()
    require(p.is_file() and before.st_nlink == 1 and 0 < before.st_size <= 8*1024**2, 'bounded_receipt')
    raw = p.read_bytes()
    after = p.stat()
    require((before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns) ==
            (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns), 'receipt_identity_changed')
    require(hashlib.sha256(raw).hexdigest() == ref['sha256'] and
            ('bytes' not in ref or len(raw) == ref['bytes']), 'receipt_changed')
    return json.loads(raw)


def save_new(path, value):
    path = unaliased(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    raw = canonical(value)
    with path.open('xb') as f:
        f.write(raw)
        f.flush()
        os.fsync(f.fileno())
    return {'path': str(path), 'sha256': hashlib.sha256(raw).hexdigest(), 'bytes': len(raw)}


class CancelledBeforePromotion(Exception):
    pass


def empty_resource_audits(report):
    require(report.get('cleanup_verified') is report.get('source_post_verified') is
            report.get('ssh_connection_closed') is True and len(report['audits']) == 2, 'closed_parent_required')
    for audit in report['audits']:
        require(all(audit.get(k) is True for k in ('unit_inactive', 'guardian_identity_absent',
                'source_pins_unchanged', 'proc_scan_complete')) and
                audit.get('cgroup_members') == audit.get('owned_cwd_processes') == [] and
                audit['receipt'].get('worker_cleanup_verified') is True and
                audit['receipt'].get('remaining_owned_gpu_processes') == 0, 'two_empty_resource_audits')


def cancel_postexit_pin(row, report):
    """Eligibility for discard-only cancellation; grants no runtime/result authority."""
    require(row.get('cancel_requested') is True and row.get('result_promoted') is False and
            report.get('state') == 'failed' and report.get('error') == 'owned_STOP_requested', 'discard_cancel_only')
    empty_resource_audits(report)
    spec = report['spec'];job = uuid(report['job_id'])
    require(spec['job_id'] == job and spec['own_uid'] == 1015 and
            spec['cwd'] == '/tmp/mnc-harness-1015/'+job, 'cancel_exact_remote_owner')
    pins = []
    for audit in report['audits']:
        receipt, runtime = audit['receipt'], audit.get('runtime_receipt', {})
        require(audit.get('worker_ready_exists') is True and
                receipt.get('training_runtime_postexit_verified') is False and
                receipt.get('job_id') == job and receipt.get('gpu_uuid') == spec['gpu_uuid'] and
                runtime.get('state') == 'cuda_allocator_bootstrap_verified_before_model_entry' and
                runtime.get('cuda_allocator_bootstrap_verified') is True and
                runtime.get('tree_verification') == 'prior_qualified_full_SHA_plus_current_exact_identity_and_critical_SHA_v1' and
                runtime.get('critical_fresh_sha_count') == 8 and
                runtime.get('registration') == spec['command']['runtime_registration'], 'original_preentry_runtime_evidence')
        pin = receipt['training_runtime_postexit']
        require(set(pin) == {'path', 'sha256'} and pin['path'] == spec['cwd']+'/guardian-runtime-postexit.json', 'one_postexit_metadata_pin')
        lease = runtime['runtime_identity_lease']
        require(lease['path'] == spec['cwd']+'/runtime-identity-lease.json' and
                dict(spec['command']['readonly_file_pins']).get(lease['path']) == lease['sha256'], 'preentry_runtime_readonly_lease')
        pins.append(pin)
    require(pins[0] == pins[1], 'same_two_audit_postexit_pin')
    return pins[0]


def qualify_cancel_postexit(row, report, document):
    cancel_postexit_pin(row, report)
    require(document.get('job_id') == report['job_id'] and
            document.get('registration') == report['spec']['command']['runtime_registration'] and
            document.get('worker') == report['audits'][0]['receipt'].get('worker') ==
            report['audits'][1]['receipt'].get('worker') and
            document.get('state') == 'training_runtime_postexit_unverified' and
            document.get('failure_code') == 'lab_training_audit_lease_eof' and
            document.get('gpu_work_continued') is False and document.get('monitor_checks') == 1 and
            document.get('runtime_audit_phase') == 'monitor_created' and
            document.get('diagnostic_failure', {}).get('phase') == 'monitor_created' and
            document.get('diagnostic_failure', {}).get('error_code') == 'lab_training_audit_lease_eof',
            'only_expected_poststop_lease_EOF_not_general_runtime_PASS')
    return {'resource_cleanup_verified': True, 'runtime_qualified': False,
            'cancelled_result_eligible_for_reuse': False, 'original_runtime_postexit_verified': False,
            'qualification_scope': 'discarded_cancelled_query_resources_only'}


class QueryController:
    """One server owner, one reservation; RLock spans engine return to DB commit."""
    def __init__(self, app, kind, owner, verify):
        self.kind, self.owner, self.verify = kind, uuid(owner), verify
        prefix, _, _, folder, method, _ = SCOPES[kind]
        self.engine = getattr(app.state, prefix + '_engine')
        self.journal = getattr(app.state, prefix + '_journal')
        self.runtime, self.qa = ROOT/'runtime'/folder, ROOT/'qa-output'/folder
        self.ledger = ROOT/'runtime/product-query-cancel-v1'
        self.audit = ROOT/'qa-output/product-query-cancel-v1'/self.owner
        self.lock, self.thread = RLock(), local()
        self.current = None
        self.completed = {}
        self.original_engine = getattr(self.engine, method)
        self.original_parent = self.engine._parent
        setattr(self.engine, method, self.engine_call)
        self.engine._parent = self.parent

    def resolve(self, identity, payload):
        if self.kind == 'thread':
            snapshot, cached = self.journal.confirmed(identity, payload.expected_revision)
        else:
            snapshot = self.journal.binding(identity, payload)['request']
            cached = self.journal.current(identity).get('current', False)
        return snapshot, bool(cached)

    def public(self, row):
        return {key: row.get(key) for key in ('token', 'inspection_id', 'revision', 'session_id',
                'state', 'cancel_requested', 'closure_kind', 'closure_verified', 'result_promoted',
                'runtime_qualified', 'cancelled_result_eligible_for_reuse')}

    def persist(self, row, phase):
        return save_new(self.audit/row['token']/(str(time.time_ns())+'-'+phase+'.json'),
                        dict(self.public(row), owner_session_id=self.owner, server_PID=os.getpid(),
                             request_sha256=row['request_sha256'], evidence=row.get('evidence')))

    def begin(self, identity, payload):
        self.verify()
        with self.lock:
            require(self.current is None, 'server_single_active_query')
            snapshot, cached = self.resolve(identity, payload)
            if cached:
                return {'state': 'reused_current_binding_no_new_query', 'token': None}
            fingerprint = digest({'kind': self.kind, 'inspection_id': identity, 'snapshot': snapshot})
            require(not (self.ledger/'retired'/ (fingerprint+'.json')).exists(), 'explicit_new_confirmation_required')
            row = {'token': str(uuid4()), 'inspection_id': identity,
                   'revision': payload.expected_revision, 'CAS': payload.model_dump(), 'snapshot': snapshot,
                   'request_sha256': digest(snapshot), 'fingerprint': fingerprint, 'session_id': None,
                   'state': 'reserved', 'cancel_requested': False, 'started': False,
                   'parent_prepare_invoked': False, 'parent_execute_invoked': False,
                   'closure_verified': False, 'result_promoted': False}
            claim = save_new(self.ledger/'active-query.json', {'owner_session_id': self.owner,
                'server_PID': os.getpid(), 'token': row['token'], 'fingerprint': fingerprint})
            row['claim'] = claim
            self.current = row
            self.persist(row, 'reserved')
            return self.public(row)

    def exact(self, value):
        row = self.current
        require(row is not None and type(value) is dict and
                set(value) == {'token', 'inspection_id', 'revision', 'session_id'} and
                all(value[k] == row[k] for k in value), 'stale_or_wrong_cancel_binding')
        return row

    def write_stop(self, row):
        if row['session_id'] is None:
            return
        folder = unaliased(self.runtime / uuid(row['session_id']))
        require(folder.is_dir(), 'existing_server_session_required')
        stop = folder/'STOP'
        if not stop.exists():
            temporary = folder/('cancel-stop-'+row['token']+'.tmp')
            save_new(temporary, {'purpose': 'explicit_exact_server_query_cancel',
                    'owner_session_id': self.owner, 'server_PID': os.getpid(),
                    'token': row['token'], 'session_id': row['session_id'],
                    'request_sha256': row['request_sha256']})
            # Windows rename is atomic and refuses replacement. A concurrent STOP is retained.
            require(os.name == 'nt' or getattr(self.engine, 'test_fixture', False), 'Windows_no_replace_publish')
            try:
                if os.name == 'nt':
                    os.rename(temporary, stop)
                else:  # CPU fixture portability; link also has atomic no-replace semantics.
                    os.link(temporary, stop)
                    temporary.unlink()
            except FileExistsError:
                pass  # Preserve both the existing STOP and our request evidence temporary.
        row['STOP_path'] = str(stop)

    def cancel(self, value):
        self.verify()
        with self.lock:
            row = self.exact(value)
            require(row['state'] in ('reserved', 'running', 'cancelling'), 'already_terminal')
            row.update(cancel_requested=True, state='cancelling')
            self.write_stop(row)
            self.persist(row, 'cancel_requested')
            if not row['started']:
                row.update(closure_verified=True, closure_kind='cancelled_before_engine_entry', state='cancelled')
                self.release(row)
            return self.public(row)

    def release(self, row):
        require(row['closure_verified'] is True, 'unverified_closure_stays_blocked')
        active = self.ledger/'active-query.json'
        require(read_json(row['claim'])['token'] == row['token'], 'exact_active_claim')
        save_new(self.ledger/'retired'/(row['fingerprint']+'.json'), self.public(row))
        self.persist(row, 'closed')
        os.rename(active, self.audit/row['token']/'active-claim-closed.json')
        self.completed[row['token']] = self.public(row)
        self.current = None

    def status(self, value):
        with self.lock:
            if self.current is not None:
                row = self.current
                require(type(value) is dict and set(value) == {'token', 'inspection_id', 'revision', 'session_id'} and
                        all(value[k] == row[k] for k in ('token', 'inspection_id', 'revision')) and
                        value['session_id'] in (None, row['session_id']), 'stale_status_binding')
                return self.public(row)
            # Closed status requires the same opaque token and all four binding fields.
            closed = self.completed.get(uuid(value['token']))
            require(closed is not None, 'unknown_status_token')
            require(set(value) == {'token', 'inspection_id', 'revision', 'session_id'} and
                    all(closed.get(k) == value[k] for k in ('token', 'inspection_id', 'revision')) and
                    value['session_id'] in (None, closed.get('session_id')), 'stale_status_binding')
            return {k: closed.get(k) for k in self.public(closed)}

    def parent(self):
        row = getattr(self.thread, 'row', None)
        require(row is self.current and row is not None, 'parent_only_inside_authorized_query')
        return ParentProxy(self, row, self.original_parent())

    def engine_call(self, *args, **kwargs):
        row = getattr(self.thread, 'row', None)
        require(row is self.current and row is not None and args[0] == row['snapshot'], 'exact_engine_snapshot')
        result = self.original_engine(*args, **kwargs)
        # Acquired in the same sync request thread, released after original journal commit.
        self.lock.acquire()
        self.thread.promotion_lock = True
        if row['cancel_requested']:
            raise CancelledBeforePromotion()
        require(self.closed(row) is True, 'no_promotion_before_verified_closure')
        return result

    def closed(self, row):
        self.engine.verify_sources()
        self.verify()
        if row['parent_execute_invoked']:
            result = row.get('execution')
            if not result:
                return False
            report = read_json(result['receipt'], self.qa/row['session_id'])
            prepared = read_json(row['prepared']['receipt'], self.runtime/row['session_id'])
            require(report['job_id'] == prepared['job_id'] and report['spec'] == prepared['spec'], 'exact_executed_job')
            empty_resource_audits(report)
            if all(a['receipt'].get('training_runtime_postexit_verified') is True for a in report['audits']):
                row.update(closure_kind='executed_parent_two_runtime_audits', evidence=result['receipt'], runtime_qualified=True)
            else:
                supplement = row.get('cancel_runtime_supplement')
                require(supplement is not None, 'cancel_discard_supplement_required')
                proof = read_json(supplement, self.audit/row['token'])
                document = read_json(proof['postexit_raw'], self.audit/row['token'])
                qualification = qualify_cancel_postexit(row, report, document)
                require(proof['execution_receipt'] == result['receipt'] and
                        proof['remote_postexit'] == cancel_postexit_pin(row, report) and
                        proof['qualification'] == qualification and proof['SSH_closed'] is True,
                        'exact_discard_resource_supplement')
                row.update(closure_kind='cancelled_resources_closed_runtime_unqualified', evidence=supplement,
                           runtime_qualified=False, cancelled_result_eligible_for_reuse=False)
        elif row['parent_prepare_invoked']:
            if not row.get('prepared'):
                return False
            prep = read_json(row['prepared']['receipt'], self.runtime/row['session_id'])
            require(prep.get('compute_started') is False and prep.get('ssh_connection_closed') is True and
                    prep.get('state') in ('prepared_no_compute', 'preparation_failed'), 'closed_prepare_no_compute')
            row.update(closure_kind='prepare_closed_execute_not_invoked', evidence=row['prepared']['receipt'])
        else:
            row.update(closure_kind='engine_remote_entry_not_invoked', evidence=None)
        if self.kind == 'thread':
            require(not (self.runtime/'active-query-claim.json').exists(), 'original_loader_claim_unresolved')
        return True

    def invoke(self, identity, payload, token, old, id_parameter, payload_parameter):
        self.verify()
        with self.lock:
            if token is None:
                _, cached = self.resolve(identity, payload)
                require(cached, 'server_token_required_for_new_query')
                return old(**{id_parameter: identity, payload_parameter: payload})
            row = self.current
            require(row is not None and token == row['token'] and identity == row['inspection_id'] and
                    payload.model_dump() == row['CAS'] and row['state'] == 'reserved', 'exact_reserved_query')
            snapshot, cached = self.resolve(identity, payload)
            require(snapshot == row['snapshot'] and not cached, 'reservation_snapshot_changed')
            row.update(started=True, state='running')
            self.thread.row = row
            self.thread.promotion_lock = False
        try:
            result = old(**{id_parameter: identity, payload_parameter: payload})
            with self.lock:
                require(not row['cancel_requested'], 'late_cancelled_result')
                row['result_promoted'] = True
            return result
        finally:
            with self.lock:
                try:
                    verified = self.closed(row)
                except Exception:
                    verified = False
                row['closure_verified'] = verified
                row['state'] = ('cancelled' if row['cancel_requested'] else
                                'complete' if row['result_promoted'] else 'failed_closed') if verified else 'blocked_unverified_closure'
                self.persist(row, 'request_returned')
                if verified:
                    self.release(row)
                self.thread.row = None
            if getattr(self.thread, 'promotion_lock', False):
                self.thread.promotion_lock = False
                self.lock.release()


class ParentProxy:
    def __init__(self, controller, row, original):
        self.c, self.row, self.original = controller, row, original

    def __getattr__(self, name):
        return getattr(self.original, name)

    def configure(self, path):
        c, row = self.c, self.row
        p = unaliased(path)
        session = uuid(p.parent.name)
        require(p == unaliased(c.runtime/session/'binding.json') and
                c.engine.last['session_id'] == session, 'configure_exact_server_session')
        with c.lock:
            row['session_id'] = session
            if row['cancel_requested']:
                c.write_stop(row)
        return self.original.configure(path)

    def prepare(self, path):
        with self.c.lock:
            if self.row['cancel_requested']:
                raise CancelledBeforePromotion()
            self.row['parent_prepare_invoked'] = True
        result = self.original.prepare(path)
        with self.c.lock:
            self.row['prepared'] = result
            if self.row['cancel_requested']:
                raise CancelledBeforePromotion()
        return result

    def execute(self, path):
        with self.c.lock:
            if self.row['cancel_requested']:
                raise CancelledBeforePromotion()
            self.row['parent_execute_invoked'] = True
        result = self.original.execute(path)
        with self.c.lock:
            self.row['execution'] = result
            cancelled = self.row['cancel_requested']
        if cancelled:
            # Unknown failure remains blocked; record a safe code without hiding original receipt.
            try:
                self.fetch_discard_postexit(result)
            except Exception as error:
                with self.c.lock:
                    self.row['cancel_postexit_error_type'] = type(error).__name__
        return result

    def fetch_discard_postexit(self, result):
        c, row = self.c, self.row
        report = read_json(result['receipt'], c.qa/row['session_id'])
        if all(a['receipt'].get('training_runtime_postexit_verified') is True for a in report.get('audits', [])):
            return  # Original strict successful cleanup needs no extra remote read.
        ref = cancel_postexit_pin(row, report)
        prepared = read_json(row['prepared']['receipt'], c.runtime/row['session_id'])
        require(report['spec'] == prepared['spec'] and report['job_id'] == prepared['job_id'], 'same_cancelled_executed_spec')
        connector_path, connector_sha = self.original.CONNECTOR
        require(connector_path == 'tools/run-lab-cuda-smoke.py' and
                connector_sha == 'b3baaadd7221ea7eb995df3f9b9dcaa4b86c8af055cde8ff7c80b3ce836da3e1', 'fixed_original_connector')
        connector = self.original.load(connector_path, connector_sha, '_cancel_metadata_'+uuid4().hex)
        client = None
        try:
            client = connector.connect()
            metadata = connector.remote_json(client, READ_CANCEL_POSTEXIT,
                {'job_id': report['job_id'], 'cwd': report['spec']['cwd'], **ref}, timeout=15, limit=128*1024)
        finally:
            if client is not None:
                client.close()
        raw = base64.b64decode(metadata['raw_base64'], validate=True)
        require(0 < len(raw) <= 65536 and metadata['path'] == ref['path'] and
                metadata['bytes'] == len(raw) and metadata['sha256'] == hashlib.sha256(raw).hexdigest() == ref['sha256'] and
                metadata['FD_before'] == metadata['FD_after'] and len(metadata['FD_before']) == 8 and
                metadata['FD_before'][2] == 1015 and metadata['FD_before'][4] == 1 and
                metadata['FD_before'][5] == len(raw), 'fresh_bounded_postexit_FD_SHA')
        document = json.loads(raw)
        qualification = qualify_cancel_postexit(row, report, document)
        local = unaliased(c.audit/row['token']/'cancel-postexit-raw-v2.json')
        with local.open('xb') as f:
            f.write(raw);f.flush();os.fsync(f.fileno())
        localpin = {'path': str(local), 'sha256': ref['sha256'], 'bytes': len(raw)}
        supplement = save_new(c.audit/row['token']/'cancel-resource-closure-supplement-v2.json',
            {'state': 'qualified_discarded_cancel_resource_closure_not_runtime_or_result',
             'execution_receipt': result['receipt'], 'remote_postexit': ref, 'postexit_raw': localpin,
             'remote_FD_before': metadata['FD_before'], 'remote_FD_after': metadata['FD_after'],
             'qualification': qualification, 'SSH_closed': True, 'new_model_forwards': 0,
             'new_runtime_probes': 0, 'original_failed_state_preserved': True})
        with c.lock:
            row['cancel_runtime_supplement'] = supplement


def install_query_cancel_overlay(app, *, kind, owner_session_id, source_pins, allow_test_fixtures=False):
    """Install last in one fixed, Root-owned standalone product app. Starts no query."""
    require(kind in SCOPES and not getattr(app.state, 'product_query_cancel_v1', False), 'fixed_scope_once')
    pins = {r['path']: r for r in source_pins}
    require(len(source_pins) == 2 and set(pins) == {SELF, SCRIPT}, 'two_reviewed_sources')
    def verify():
        for name, ref in pins.items():
            raw = unaliased(ROOT/name).read_bytes()
            require(len(raw) == ref['bytes'] and hashlib.sha256(raw).hexdigest() == ref['sha256'], 'source_changed')
    verify()
    prefix, script, route_path, _, _, module = SCOPES[kind]
    engine = getattr(app.state, prefix+'_engine')
    require(engine.__class__.__module__ == module or
            (allow_test_fixtures is True and getattr(engine, 'test_fixture', False) is True), 'fixed_engine_only')
    routes = [r for r in app.routes if getattr(r, 'path', None) == route_path and 'POST' in getattr(r, 'methods', set())]
    scripts = [r for r in app.routes if getattr(r, 'path', None) == '/'+script and r.methods == {'GET'}]
    require(len(routes) == len(scripts) == 1, 'original_routes_required')
    route, script_route = routes[0], scripts[0]
    old, old_script = route.endpoint, script_route.endpoint
    params = list(inspect.signature(old).parameters)
    require(not inspect.iscoroutinefunction(old) and len(params) == 2, 'original_sync_route')
    payload_model = get_type_hints(old)[params[1]]
    controller = QueryController(app, kind, owner_session_id, verify)
    app.state.product_query_cancel_v1 = controller

    @app.post('/api/product-query/begin')
    def begin(value: dict = Body(...)):
        try:
            require(set(value) == {'kind', 'inspection_id', 'CAS'} and value['kind'] == kind, 'begin_scope')
            return controller.begin(value['inspection_id'], payload_model.model_validate(value['CAS']))
        except ValueError as error:
            raise HTTPException(409, str(error)) from None

    @app.post('/api/product-query/status')
    def status(value: dict = Body(...)):
        try:
            verify()
            return controller.status(value)
        except (ValueError, FileNotFoundError):
            raise HTTPException(409, 'product_cancel_stale_status_binding') from None

    @app.post('/api/product-query/cancel')
    def cancel(value: dict = Body(...)):
        try:
            return controller.cancel(value)
        except ValueError as error:
            raise HTTPException(409, str(error)) from None

    def query(request: Request, value: dict = Body(...)):
        try:
            return controller.invoke(request.path_params[params[0]], payload_model.model_validate(value),
                request.headers.get('x-product-query-token'), old, params[0], params[1])
        except CancelledBeforePromotion:
            raise HTTPException(409, {'code': 'product_query_cancel_requested_wait_for_closed_status'}) from None
        except ValueError as error:
            raise HTTPException(409, str(error)) from None
    app.add_api_route(route_path, query, methods=['POST'])
    app.router.routes.remove(route)

    @app.get('/'+script)
    def cancellation_script():
        verify()
        result = old_script()
        require(result.status_code == 200 and isinstance(result.body, bytes), 'original_script_response')
        headers = {k:v for k,v in result.headers.items() if k not in ('content-length', 'etag', 'content-md5')}
        headers['cache-control'] = 'no-store'
        return Response(result.body+b'\n'+(ROOT/SCRIPT).read_bytes(), media_type='text/javascript', headers=headers)
    app.router.routes.remove(script_route)
    return app
