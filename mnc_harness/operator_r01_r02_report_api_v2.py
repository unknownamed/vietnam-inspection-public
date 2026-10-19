"""Optional default-denied combined R01/R02 records on the same original Team report Rn.

Install only in a NEW Root-reviewed composition before startup. No model calls,
original analysis writes, private worker signals, global claims or HTTP proxy.
The same bundle database transaction appends Rn and its localized evidence data.
"""
from copy import deepcopy
from datetime import datetime, timezone
import inspect
import json
from uuid import UUID

from fastapi import HTTPException, Request
from fastapi.responses import JSONResponse, Response
from starlette.concurrency import run_in_threadpool

from .manual_roi import canonical, digest
from .operator_r01_observation_v2 import (
    CASE, EVIDENCE_BUNDLE, make_operator_record, render_operator_record, validate_record,
)
from .product_multi_roi_v1 import BundleConflict, identity, map_original, require
from .product_multi_roi_api_team_v1 import Notes
from .team_amf_anmf_contract_v3 import ROOT, path, read

SELF = 'mnc_harness/operator_r01_r02_report_api_v2.py'
HELPER = 'mnc_harness/operator_r01_observation_v2.py'
JS = 'mnc_harness/roi_inspection_static/operator-r01-r02-report-v2.js'
R02_HELPER = 'mnc_harness/operator_r02_observation_v1.py'
PROJECTION = 'mnc_harness/team_detected_component_presentation_v1.py'
from types import SimpleNamespace
from .operator_r02_observation_v1 import (CASE as R02_CASE, WEAR as R02_WEAR, C01 as R02_C01,
    validate_record as validate_r02_record, make_record as make_r02_record,
    render_record as render_r02_record, qualify as qualify_r02, integer as integer_r02)
r02=SimpleNamespace(CASE=R02_CASE,WEAR=R02_WEAR,C01=R02_C01,validate_record=validate_r02_record,
    make_record=make_r02_record,render_record=render_r02_record,qualify=qualify_r02,integer=integer_r02)
FILES = (SELF, HELPER, JS, EVIDENCE_BUNDLE['path'], R02_HELPER, PROJECTION, r02.WEAR['path'], r02.C01['path'])
PREFIX = '/api/operator-multi-roi'
SCRIPT = '/operator-multi-roi/team-multi-roi-v1.js'
MAX_BODY = 2 * 1024**2  # Same bound as original sidecar; no generic body forwarding.
FIELDS = {'observations', 'cause_review', 'actions', 'responsible', 'remarks'}
SAVE_KEYS = {'expected_report_revision', 'expected_bundle_revision',
             'expected_context_sha256', 'expected_evidence_digest',
             'regions', 'r01_updates', 'r01_remove', 'r02_updates', 'r02_remove', 'expected_r02_digest'}


def integer(value, minimum=0):
    require(type(value) is int and minimum <= value <= 1_000_000, 'r01_revision_bound')
    return value


def hex_digest(value):
    require(type(value) is str and len(value) == 64
            and all(c in '0123456789abcdef' for c in value), 'r01_digest')
    return value


def unique_object(pairs):
    value = {}
    for key, item in pairs:
        require(key not in value, 'r01_duplicate_JSON_key')
        value[key] = item
    return value


class CombinedReports:
    """One table alongside existing append-only report rows; no second DB."""
    def __init__(self, bundle_store):
        self.repo = bundle_store
        with self.repo.lock, self.repo.connect() as c:
            c.execute('''CREATE TABLE IF NOT EXISTS bundle_report_r01(
                mapping TEXT NOT NULL,report_revision INTEGER NOT NULL,
                body TEXT NOT NULL,sha TEXT NOT NULL,
                PRIMARY KEY(mapping,report_revision))''')

            c.execute('''CREATE TABLE IF NOT EXISTS bundle_report_r02(
                mapping TEXT NOT NULL,report_revision INTEGER NOT NULL,
                body TEXT NOT NULL,sha TEXT NOT NULL,
                PRIMARY KEY(mapping,report_revision))''')

    def _read_r02(self, c, mapping, revision):
        row = c.execute('SELECT body,sha FROM bundle_report_r02 WHERE mapping=? AND report_revision=?',
                        (mapping['mapping_id'], revision)).fetchone()
        if row is None: return None
        value = self.repo.decoded(row)
        require(set(value) == {'schema_version','case_id','mapping_id','report_revision','entries'}
            and value['schema_version'] == 1 and value['case_id'] == r02.CASE
            and value['mapping_id'] == mapping['mapping_id'] and value['report_revision'] == revision,
            'r02_envelope_identity')
        require(type(value['entries']) is dict and len(value['entries']) <= 160, 'r02_entry_bound')
        regions = {r['region_id'] for r in mapping['regions']}
        historical = self.repo._get(c,mapping['photo_id'],mapping['bundle_revision'])
        for entry_key,entry in value['entries'].items():
            require(type(entry) is dict and set(entry) == {'origin_report_revision','included_in_report_revision',
                'context_role','region_id','record'}, 'r02_entry_schema')
            integer(entry['origin_report_revision'],1);integer(entry['included_in_report_revision'],1)
            record = entry['record'];r02.validate_record(record);b=record['binding']
            require(entry['region_id'] in regions and entry_key == entry['region_id']+':'+str(record['qualified_component']['component_number'])
                and entry['context_role'] in ('operator_observation','declared_functional_test')
                and entry['origin_report_revision'] <= revision == entry['included_in_report_revision']
                and b['photo_id'] == mapping['photo_id'] and b['mapping_id'] == mapping['mapping_id']
                and b['source_analysis_id'] == mapping['source_analysis_id'] and b['region_id'] == entry['region_id']
                and b['report_revision'] == entry['origin_report_revision']
                and b['bundle_revision'] == mapping['bundle_revision'] and b['mapping_sha256'] == digest(mapping)
                and b['source_record_sha256'] == mapping['source_record_sha256']
                and b['context_sha256'] == digest(historical['context']), 'r02_saved_mapping_binding')
            if entry['context_role'] == 'declared_functional_test':
                require(record['actual_contact_object_identified'] is False, 'r02_test_no_physical_contact_claim')
        return value

    def get_r02(self,mapping,revision):
        integer(revision)
        with self.repo.lock,self.repo.connect() as c:return self._read_r02(c,mapping,revision)

    def _read(self, c, mapping, revision):
        row = c.execute('SELECT body,sha FROM bundle_report_r01 WHERE mapping=? AND report_revision=?',
                        (mapping['mapping_id'], revision)).fetchone()
        if row is None:
            return None
        value = self.repo.decoded(row)
        require(set(value) == {'schema_version', 'case_id', 'mapping_id', 'report_revision', 'entries'}
                and value['schema_version'] == 1 and value['case_id'] == CASE
                and value['mapping_id'] == mapping['mapping_id'] and value['report_revision'] == revision,
                'r01_envelope_identity')
        regions = {r['region_id'] for r in mapping['regions']}
        require(type(value['entries']) is dict and set(value['entries']) <= regions,
                'r01_saved_region_identity')
        for region, entry in value['entries'].items():
            require(type(entry) is dict and set(entry) == {'origin_report_revision',
                    'included_in_report_revision', 'context_role', 'record'}, 'r01_entry_schema')
            integer(entry['origin_report_revision'], 1)
            require(entry['origin_report_revision'] <= revision == entry['included_in_report_revision'],
                    'r01_origin_included_revision')
            record = entry['record']; validate_record(record); bound = record['binding']
            require(entry['context_role'] in ('operator_observation', 'declared_functional_test')
                    and (entry['context_role'] != 'declared_functional_test'
                         or record['physical_check'] == 'not_performed'), 'r01_test_not_physical_cleaning')
            historical = self.repo._get(c, mapping['photo_id'], mapping['bundle_revision'])
            require(bound['photo_id'] == mapping['photo_id']
                    and bound['mapping_id'] == mapping['mapping_id']
                    and bound['source_analysis_id'] == mapping['source_analysis_id']
                    and bound['region_id'] == region
                    and bound['report_revision'] == entry['origin_report_revision']
                    and bound['bundle_revision'] == mapping['bundle_revision']
                    and bound['mapping_sha256'] == digest(mapping)
                    and bound['source_record_sha256'] == mapping['source_record_sha256']
                    and bound['context_sha256'] == digest(historical['context']),
                    'r01_saved_original_mapping_binding')
        return value

    def get(self, mapping, revision):
        integer(revision)
        with self.repo.lock, self.repo.connect() as c:
            return self._read(c, mapping, revision)

    @staticmethod
    def _insert_evidence(c, key, revision, value):
        c.execute('INSERT INTO bundle_report_r01 VALUES(?,?,?,?)',
                  (key, revision, canonical(value), digest(value)))

    def append(self, photo, key, payload, context, qualified_components):
        """Caller already verified strict original source. Recheck DB CAS here.

        Later original-ROI edits cannot rewrite this snapshot. The response must
        independently check final current state after source qualification.
        """
        identity(photo); identity(key)
        require(type(payload) is dict and set(payload) == SAVE_KEYS, 'r01_save_fields')
        expected = integer(payload['expected_report_revision'])
        require(expected < 1_000_000, 'r01_next_revision_bound')
        integer(payload['expected_bundle_revision'], 1)
        hex_digest(payload['expected_context_sha256'])
        require(payload['expected_evidence_digest'] is None or
                hex_digest(payload['expected_evidence_digest']) == payload['expected_evidence_digest'],
                'r01_expected_evidence_digest')
        notes = payload['regions']; updates = payload['r01_updates']; removes = payload['r01_remove']
        updates2=payload['r02_updates'];removes2=payload['r02_remove']
        require(type(updates2) is dict and len(updates2)<=32 and type(removes2) is list
            and len(removes2)<=160 and all(type(k)is str for k in removes2)
            and len(set(removes2))==len(removes2), 'r02_update_bound')
        require(payload['expected_r02_digest'] is None or hex_digest(payload['expected_r02_digest']) == payload['expected_r02_digest'], 'r02_digest_CAS')
        require(type(notes) is dict and type(updates) is dict and type(removes) is list
                and len(notes) <= 32 and len(updates) <= 32 and len(removes) <= 32
                and all(type(r) is str for r in removes) and len(set(removes)) == len(removes)
                and not set(updates).intersection(removes), 'r01_region_payload_bound')
        with self.repo.lock, self.repo.connect() as c:
            c.execute('BEGIN IMMEDIATE')
            raw = c.execute('SELECT body,sha FROM bundle_mappings WHERE id=? AND photo=?',
                            (key, photo)).fetchone()
            require(raw is not None, 'r01_mapping_missing')
            mapping = self.repo.decoded(raw); ids = {r['region_id'] for r in mapping['regions']}
            require(set(updates2) <= ids and set(notes) <= ids and set(updates) <= ids and set(removes) <= ids,
                    'r01_mapping_regions_only')
            require(all(type(v) is dict and set(v) <= FIELDS and all(type(t) is str and len(t) <= 4000
                    for t in v.values()) for v in notes.values()), 'r01_original_note_fields')
            current = self.repo._get(c, photo)
            require(self.repo.current(current, mapping, context)
                    and current['revision'] == payload['expected_bundle_revision']
                    and digest(context) == payload['expected_context_sha256'], 'r01_current_context')
            old_row = c.execute('SELECT body,sha FROM bundle_reports WHERE mapping=? ORDER BY revision DESC LIMIT 1',
                                (key,)).fetchone()
            old = self.repo.decoded(old_row) if old_row else None
            self.repo.cas(old, expected)
            previous = self._read(c, mapping, expected)
            require((digest(previous) if previous is not None else None) == payload['expected_evidence_digest'],
                    'r01_evidence_CAS')
            prior2=self._read_r02(c,mapping,expected)
            require((digest(prior2)if prior2 is not None else None)==payload['expected_r02_digest'], 'r02_evidence_CAS')
            entries2=deepcopy(prior2['entries'])if prior2 else {}
            for entry_key in removes2:
                require(entry_key in entries2, 'r02_remove_existing');del entries2[entry_key]
            revision = expected + 1
            entries = deepcopy(previous['entries']) if previous else {}
            for region in removes:
                require(region in entries, 'r01_explicit_remove_existing')
                del entries[region]
            recorded = datetime.now(timezone.utc).isoformat()
            for region, declared in updates.items():
                require(type(declared) is dict and set(declared) == {'context_role', 'declaration'}
                        and type(declared['declaration']) is dict
                        and declared['context_role'] in ('operator_observation', 'declared_functional_test'),
                        'r01_explicit_observation_role')
                if declared['context_role'] == 'declared_functional_test':
                    require(declared['declaration'].get('physical_check') == 'not_performed',
                            'r01_test_no_physical_cleaning_claim')
                bound = {'photo_id': photo, 'mapping_id': key,
                    'source_analysis_id': mapping['source_analysis_id'], 'region_id': region,
                    'report_revision': revision, 'bundle_revision': mapping['bundle_revision'],
                    'context_sha256': digest(context), 'mapping_sha256': digest(mapping),
                    'source_record_sha256': mapping['source_record_sha256']}
                entries[region] = {'origin_report_revision': revision,
                    'included_in_report_revision': revision,
                    'context_role': declared['context_role'],
                    'record': make_operator_record(declared['declaration'], binding=bound, recorded_UTC=recorded)}
            for entry in entries.values():
                entry['included_in_report_revision'] = revision  # Preserve original record/actor/time.
            for region,declared_rows in updates2.items():
                require(type(declared_rows)is list and 1<=len(declared_rows)<=5,'r02_component_updates')
                seen=set()
                for declared in declared_rows:
                    require(type(declared)is dict and set(declared)=={'context_role','declaration'}
                        and declared['context_role']in('operator_observation','declared_functional_test')
                        and type(declared['declaration'])is dict,'r02_declared_context')
                    declaration=declared['declaration'];number=declaration.get('component_number')
                    r02.integer(number,1,5);entry_key=region+':'+str(number)
                    require(entry_key not in seen and entry_key not in removes2,'r02_no_duplicate_update_remove')
                    seen.add(entry_key)
                    component=qualified_components.get(region,{}).get(str(number))
                    require(component is not None,'r02_actual_sealed_type1_positive_native_ROI_membership')
                    if declared['context_role']=='declared_functional_test':
                        require(declaration.get('actual_contact_object_identified')is False,'r02_test_no_physical_contact_claim')
                    bound={'photo_id':photo,'mapping_id':key,'source_analysis_id':mapping['source_analysis_id'],
                        'region_id':region,'report_revision':revision,'bundle_revision':mapping['bundle_revision'],
                        'context_sha256':digest(context),'mapping_sha256':digest(mapping),
                        'source_record_sha256':mapping['source_record_sha256']}
                    entries2[entry_key]={'origin_report_revision':revision,'included_in_report_revision':revision,
                        'context_role':declared['context_role'],'region_id':region,
                        'record':r02.make_record(declaration,binding=bound,qualified_component=component,recorded_UTC=recorded)}
            for entry in entries2.values():entry['included_in_report_revision']=revision
            evidence2={'schema_version':1,'case_id':r02.CASE,'mapping_id':key,'report_revision':revision,'entries':entries2}
            require(len(canonical(evidence2).encode('utf-8'))<=512*1024,'r02_evidence_bound')
            report = {'revision': revision, 'mapping_id': key, 'mapping_sha256': digest(mapping),
                      'regions': deepcopy(notes), 'operator_authored_not_model': True}
            evidence = {'schema_version': 1, 'case_id': CASE, 'mapping_id': key,
                        'report_revision': revision, 'entries': entries}
            require(len(canonical(evidence).encode('utf-8')) <= 128*1024, 'r01_saved_evidence_bound')
            c.execute('INSERT INTO bundle_reports VALUES(?,?,?,?)',
                      (key, revision, canonical(report), digest(report)))
            self._insert_evidence(c, key, revision, evidence)
            c.execute('INSERT INTO bundle_report_r02 VALUES(?,?,?,?)',(key,revision,canonical(evidence2),digest(evidence2)))
        return report


def install_operator_r01_r02(app, *, verify, source_pins, authorized=False, local_port=8908):
    """Call only on Root's new typed inner app. Existing outer shield is retained."""
    require(authorized is True and type(local_port)is int and local_port==8908, 'r01_r02_explicit_Root_metadata_authority')
    require(not hasattr(app.state,'operator_r01_r02_v1') and not any(hasattr(app.state, 'operator_r01_v'+str(n)) for n in (1, 2, 3)), 'r01_not_installed_twice')
    pins = {str(path(row['path'])): row for row in source_pins}
    require(len(source_pins) == 8 and set(pins) == {str(ROOT/n) for n in FILES}, 'r01_exact_four_sources')
    require({**pins[str(ROOT/EVIDENCE_BUNDLE['path'])], 'path': EVIDENCE_BUNDLE['path']} == EVIDENCE_BUNDLE,
            'r01_exact_reviewed_evidence_version')
    for fixed in (r02.WEAR,r02.C01):
        require({**pins[str(ROOT/fixed['path'])],'path':fixed['path']} == fixed,'r02_exact_reviewed_source')
    def qualified():
        try:
            verify()
            for row in pins.values(): read(row)
        except Exception:
            raise HTTPException(503, detail='operator_observation_source_unqualified') from None
    qualified()
    side = app.state.product_multi_roi_v1
    require(side['scope'] == 'team-amf-anmf' and side['bridge'].journal is app.state.team_product_journal,
            'r01_exact_Team_journal')
    repo = side['store']; bridge = side['bridge']; journal = app.state.team_product_journal
    require(path(repo.path) == path(journal.store.root)/'operator-multi-roi-v1.sqlite3', 'r01_same_bundle_store')
    layer = CombinedReports(repo)

    def original_mapping(photo, key):
        value = repo.mapping(photo, key)
        fresh = map_original(repo.get(photo, value['bundle_revision']), bridge.source(photo, value['source_analysis_id']))
        require(all(value[k] == v for k, v in fresh.items()), 'r01_strict_original_mapping')
        return value

    def components(photo,mapping,context,bundle):
        retained=journal.retained(photo,mapping['source_analysis_id'])
        require(retained['record_sha256']==mapping['source_record_sha256'],'r02_same_sealed_record')
        if 'component_type_assessment' not in retained['record']['result']:
            return {r['region_id']:{}for r in mapping['regions']}  # Retained legacy R01 only; no type invented.
        return r02.qualify(retained,mapping=mapping,bundle=repo.get(photo,mapping['bundle_revision']),
            current_bundle=bundle,current_context=context,current=repo.current(bundle,mapping,context))

    def result(photo, key, revision, lang):
        qualified(); side['verify']()
        mapping = original_mapping(photo, key); report = repo.report(key, revision) if revision else repo.report(key)
        # revision=0 denotes only the unsaved empty R0, never an alias for latest Rn.
        if revision == 0:
            require(report['revision'] == 0, 'r01_R0_not_latest_alias')
        evidence = layer.get(mapping, report['revision'])
        context = bridge.context(photo); bundle = repo.get(photo)
        evidence2=layer.get_r02(mapping,report['revision'])
        eligible=components(photo,mapping,context,bundle)
        if evidence2:
            for entry in evidence2['entries'].values():
                component=eligible.get(entry['region_id'],{}).get(str(entry['record']['qualified_component']['component_number']))
                require(component==entry['record']['qualified_component'],'r02_saved_actual_component_unchanged')
        if evidence:
            for entry in evidence['entries'].values():
                historical = repo.get(photo, mapping['bundle_revision'])
                require(entry['record']['binding']['context_sha256'] == digest(historical['context']),
                        'r01_saved_bound_context')
        fragments = []
        for region in mapping['regions']:
            entry = evidence['entries'].get(region['region_id']) if evidence else None
            if entry:
                fragment = render_operator_record(entry['record'], language=lang, region_name=region['name'])
                if entry['context_role'] == 'declared_functional_test':
                    notice = ('기능 검증용으로 선언한 관찰입니다. 실제 사진의 상태나 세정 수행·승인을 뜻하지 않습니다.'
                              if lang == 'ko' else
                              'Quan sát được khai báo cho kiểm tra chức năng; không xác nhận tình trạng ảnh, việc làm sạch hay phê duyệt thực tế.')
                    fragment = '<p class="operator-r01-test-context">'+notice+'</p>'+fragment
                fragments.append(fragment)
        for region in mapping['regions']:
            for entry in (evidence2['entries'].values()if evidence2 else []):
                if entry['region_id']==region['region_id']:
                    fragments.append(r02.render_record(entry['record'],language=lang,region_name=region['name'],
                        wear_raw=read(pins[str(ROOT/r02.WEAR['path'])]),
                        optical_raw=read(pins[str(ROOT/r02.C01['path'])]),context_role=entry['context_role']))
        history = repo.report_versions(key); latest = repo.report(key)
        expected = (digest(context), digest(bundle), digest(mapping), digest(report), digest(evidence),
                    digest(history), digest(latest),digest(evidence2))
        output = {'mapping': mapping, 'operator_report': report,
            'operator_report_history': history, 'latest_report_revision': latest['revision'], 'evidence': evidence,
            'evidence_digest': digest(evidence) if evidence is not None else None,
            'context_sha256': digest(context), 'bundle_revision': bundle['revision'] if bundle else None,
            'r02':evidence2,'r02_digest':digest(evidence2)if evidence2 is not None else None,
            'r02_eligible_components':{region:[int(k)for k in rows]for region,rows in eligible.items()},
            'current': repo.current(bundle, mapping, context), 'html': ''.join(fragments)}
        qualified()
        # Final context FIRST, then exact saved mapping/Rn/evidence. No heavy source scan after.
        final_context = bridge.context(photo); final_bundle = repo.get(photo); final_mapping = repo.mapping(photo, key)
        final_report = repo.report(key, report['revision']) if report['revision'] else repo.report(key)
        final_evidence = layer.get(final_mapping, report['revision'])
        final_history = repo.report_versions(key); final_latest = repo.report(key)
        final_evidence2=layer.get_r02(final_mapping,report['revision'])
        require((digest(final_context), digest(final_bundle), digest(final_mapping), digest(final_report),
                 digest(final_evidence), digest(final_history), digest(final_latest),digest(final_evidence2)) == expected,
                'r01_response_snapshot_changed')
        output['current'] = repo.current(final_bundle, final_mapping, final_context)
        return output

    def local(request):
        origin = request.headers.get('origin')
        if (request.headers.get('host') != '127.0.0.1:'+str(local_port)
                or not request.client or request.client.host not in ('127.0.0.1', '::1')
                or (origin is not None and origin != 'http://127.0.0.1:'+str(local_port))
                or request.headers.get('sec-fetch-site') not in (None, 'same-origin', 'none')):
            raise HTTPException(403, detail='operator_observation_local_same_origin_only')

    def reply(action):
        try:
            return JSONResponse(action(), headers={'Cache-Control': 'no-store'})
        except HTTPException:
            raise
        except BundleConflict:
            raise HTTPException(409, detail='operator_report_changed_reopen') from None
        except (ValueError, TypeError, KeyError, AttributeError):
            raise HTTPException(409, detail='operator_observation_binding_changed_reopen') from None

    @app.get(PREFIX+'/{photo}/r01-report/{key}')
    def get_report(photo: str, key: str, request: Request, report_revision: int, lang: str = 'ko'):
        def action():
            local(request); identity(photo); identity(key); integer(report_revision)
            require(lang in ('ko', 'vi') and len(request.query_params.multi_items()) == len(request.query_params)
                    and str(report_revision) == request.query_params.get('report_revision')
                    and len(request.query_params) in (1, 2)
                    and set(request.query_params) <= {'report_revision', 'lang'}, 'r01_exact_GET_query')
            return result(photo, key, report_revision, lang)
        return reply(action)

    @app.put(PREFIX+'/{photo}/r01-report/{key}')
    async def put_report(photo: str, key: str, request: Request):
        local(request)
        try: identity(photo); identity(key)
        except (ValueError, TypeError, AttributeError): raise HTTPException(422) from None
        if request.url.query: raise HTTPException(422)
        if request.headers.get('content-type', '').split(';', 1)[0].strip() != 'application/json':
            raise HTTPException(415)
        raw = bytearray()
        async for piece in request.stream():
            raw.extend(piece)
            if len(raw) > MAX_BODY: raise HTTPException(413)
        try:
            payload = json.loads(bytes(raw), object_pairs_hook=unique_object,
                parse_constant=lambda _: (_ for _ in ()).throw(ValueError('nonfinite_JSON')))
        except (ValueError, UnicodeError):
            raise HTTPException(422) from None
        def action():
            qualified(); side['verify'](); original_mapping(photo, key)
            context = bridge.context(photo)
            mapping=repo.mapping(photo,key);bundle=repo.get(photo)
            eligible=components(photo,mapping,context,bundle)
            layer.append(photo, key, payload, context,eligible)
            # A post-commit conflict is unknown-to-client, not a fabricated rollback.
            return result(photo, key, payload['expected_report_revision']+1, 'ko')
        return await run_in_threadpool(reply, action)

    # Old clients may still save notes for Rn without R01. Once an R01 envelope
    # exists, reject the old endpoint rather than silently dropping provenance.
    originals = [r for r in app.routes if getattr(r, 'path', '') == PREFIX+'/{photo}/report/{key}'
                 and getattr(r, 'methods', None) == {'PUT'}]
    require(len(originals) == 1, 'r01_exact_old_report_PUT')
    old = originals[0]; index = app.router.routes.index(old); previous_save = old.endpoint
    @app.put(PREFIX+'/{photo}/report/{key}')
    def compatible_notes(photo: str, key: str, payload: Notes):
        qualified()
        with repo.lock:
            mapping = repo.mapping(photo, key); latest = repo.report(key)
            if layer.get(mapping, latest['revision']) is not None or layer.get_r02(mapping,latest['revision'])is not None:
                raise HTTPException(409, detail='operator_observation_use_bound_report_save')
            return previous_save(photo, key, payload)
    new = app.router.routes.pop(); app.router.routes.remove(old); app.router.routes.insert(index, new)

    scripts = [r for r in app.routes if getattr(r, 'path', '') == SCRIPT and getattr(r, 'methods', None) == {'GET'}]
    require(len(scripts) == 1 and not inspect.signature(scripts[0].endpoint).parameters, 'r01_exact_original_script')
    old_script = scripts[0]; position = app.router.routes.index(old_script); previous_script = old_script.endpoint
    @app.get(SCRIPT)
    def script():
        qualified(); response = previous_script()
        require(response.status_code == 200 and type(response.body) is bytes, 'r01_script_boundary')
        return Response(response.body+b'\n'+read(pins[str(ROOT/JS)]), media_type='text/javascript',
                        headers={'Cache-Control': 'no-store'})
    new_script = app.router.routes.pop(); app.router.routes.remove(old_script); app.router.routes.insert(position, new_script)
    def read_current(photo,key,lang):
        latest=repo.report(key)
        value=result(photo,key,latest['revision'],lang)
        require(value['current']is True and value['latest_report_revision']==latest['revision'],
                'r02_same_current_latest_Rn_for_default_summary')
        return value
    app.state.operator_r01_r02_v1 = {'verify': qualified, 'store': layer, 'scope': 'team-amf-anmf',
        'read_saved':result,'read_current':read_current}

    return app
