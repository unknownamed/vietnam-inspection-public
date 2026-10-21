"""Additive Codex text on original append-only Rn; no independent report database.

The caller supplies the existing CombinedReports object and a strict snapshot
reader over the original journal/seal. Import and construction load no model.
An enabled NEW composition may create this one table in the same bundle DB.
"""
from copy import deepcopy
from datetime import datetime, timezone
import json

from .product_codex_report_v4 import (
    binding, canonical, digest, prepare, render_fragment, require, text,
    validate_response,
)


class GeneratedReports:
    def __init__(self, combined, *, read_snapshot, verify, request_commit=None):
        self.combined = combined
        self.repo = combined.repo
        self.snapshot, self.verify = read_snapshot, verify
        self.request_commit=request_commit
        with self.repo.lock, self.repo.connect() as c:
            c.execute('''CREATE TABLE IF NOT EXISTS bundle_report_codex(
                mapping TEXT NOT NULL,report_revision INTEGER NOT NULL,
                body TEXT NOT NULL,sha TEXT NOT NULL,
                PRIMARY KEY(mapping,report_revision))''')

    def _get(self, c, key, revision):
        # Later operator notes retain the previously generated text and its
        # original Rn/author/time. They do not fabricate a new generation.
        row = c.execute('SELECT body,sha FROM bundle_report_codex WHERE mapping=? '
                        'AND report_revision<=? ORDER BY report_revision DESC LIMIT 1',
                        (key, revision)).fetchone()
        return self.repo.decoded(row) if row else None

    def get(self, key, revision):
        require(type(revision) is int and revision >= 0, 'saved_Rn')
        with self.repo.lock, self.repo.connect() as c:
            return self._get(c, key, revision)

    def append(self, prepared, validated, provenance):
        """Exactly one transaction: original notes/R01/R02 plus generated text.

        Expected context, confirmation, map, analysis and latest Rn are checked
        again while the existing bundle lock and BEGIN IMMEDIATE are held.
        No source scan, network call or model execution occurs inside the lock.
        """
        self.verify()
        before = self.snapshot()
        require(prepare(before['snapshot']) == prepared, 'same_qualified_input_before_append')
        validate_response(prepared, {'binding_sha256': validated['binding_sha256'],
                                     'regions': validated['regions']})
        repo = self.repo
        photo, key = before['photo'], before['key']
        expected = prepared['binding']['report_revision']
        with repo.lock, repo.connect() as c:
            c.execute('BEGIN IMMEDIATE')
            # Context FIRST, then DB state. The snapshot reader is only called
            # outside the transaction; the original bridge context is current.
            context = before['context_reader']()
            raw = c.execute('SELECT body,sha FROM bundle_mappings WHERE id=? AND photo=?',
                            (key, photo)).fetchone()
            require(raw is not None, 'original_mapping_exists')
            mapping = repo.decoded(raw)
            bundle = repo._get(c, photo)
            require(repo.current(bundle, mapping, context)
                    and digest(mapping) == prepared['binding']['mapping_sha256']
                    and digest(context) == before['context_sha256']
                    and digest(bundle['confirmation']) == prepared['binding']['confirmation_sha256']
                    and bundle['revision'] == prepared['binding']['ROI_revision'], 'atomic_current_mapping_CAS')
            old_row = c.execute('SELECT body,sha FROM bundle_reports WHERE mapping=? '
                                'ORDER BY revision DESC LIMIT 1', (key,)).fetchone()
            old = repo.decoded(old_row) if old_row else None
            repo.cas(old, expected)
            require(digest(old) == before['report_sha256'], 'atomic_original_notes_CAS')
            prior = self.combined._read(c, mapping, expected)
            prior2 = self.combined._read_r02(c, mapping, expected)
            require(digest(prior) == before['r01_sha256'] and digest(prior2) == before['r02_sha256'],
                    'atomic_authored_evidence_CAS')
            revision = expected + 1
            require(revision <= 1_000_000, 'Rn_bound')
            # Preserve original user notes verbatim; generated prose is never
            # relabelled as operator-authored notes or an original model result.
            report = {'revision': revision, 'mapping_id': key,
                      'mapping_sha256': digest(mapping),
                      'regions': deepcopy(old['regions']) if old else {},
                      'operator_authored_not_model': True}
            c.execute('INSERT INTO bundle_reports VALUES(?,?,?,?)',
                      (key, revision, canonical(report).decode(), digest(report)))
            for table, value in (('bundle_report_r01', prior), ('bundle_report_r02', prior2)):
                if value is not None:
                    value = deepcopy(value)
                    value['report_revision'] = revision
                    for entry in value['entries'].values():
                        entry['included_in_report_revision'] = revision
                    c.execute('INSERT INTO '+table+' VALUES(?,?,?,?)',
                              (key, revision, canonical(value).decode(), digest(value)))
            record = {'schema_version': 1, 'mapping_id': key,
                'origin_report_revision': revision, 'mapping_sha256': digest(mapping),
                'recorded_UTC': datetime.now(timezone.utc).isoformat(),
                'prepared': deepcopy(prepared), 'validated': deepcopy(validated),
                'provenance': deepcopy(provenance)}
            require(len(canonical(record)) <= 384*1024, 'bounded_saved_generated_text')
            c.execute('INSERT INTO bundle_report_codex VALUES(?,?,?,?)',
                      (key, revision, canonical(record).decode(), digest(record)))
            result={'state':'SAVED_GENERATED_REPORT','report_revision':revision,
                'generated_sha256':digest(record),'actual_calls':
                0 if provenance.get('kind')=='operator_edited_generated_text'else 1}
            if self.request_commit is not None and provenance.get('kind')=='product_Codex_generated_not_operator_authored':
                self.request_commit(c,result)  # Same txn as Rn/R01/R02/generation, never a second DB.

        # A later response conflict cannot undo this committed Rn or cause a
        # second generation. GET the same saved row to recover its disposition.
        return result

    def saved(self, value, language):
        """Append code-escaped text only to the exact original saved-Rn DTO."""
        mapping = value['mapping']
        revision = value['operator_report']['revision']
        record = self.get(mapping['mapping_id'], revision)
        if record is None:
            return {**value, 'codex_generated_sha256': None}
        require(record['schema_version'] == 1 and record['mapping_id'] == mapping['mapping_id']
                and 1 <= record['origin_report_revision'] <= revision
                and record['mapping_sha256'] == digest(mapping), 'saved_generation_exact_mapping')
        prepared = record['prepared']
        bound = binding(prepared['binding'])
        require(bound['mapping_sha256'] == digest(mapping)
                and bound['photo_sha256'] == mapping['image']['image_sha256']
                and bound['ROI_revision'] == mapping['bundle_revision']
                and bound['confirmation_sha256'] == mapping['confirmation_sha256'], 'saved_generation_historical_scope')
        # This trusted reader invokes the original retained native seal, even
        # for history. It never requires the old worker to become ready again.
        assessment = value['codex_assessment_sha256']
        require(bound['assessment_sha256'] == assessment, 'saved_generation_original_assessment')
        fragment = render_fragment(prepared, record['validated'], language)
        if not value['current']:
            fragment = ('<p>이전 부위·보고서 차수</p>' if language == 'ko' else
                        '<p>Phiên bản vùng và báo cáo trước</p>') + fragment
        return {**value, 'html': value['html']+fragment,
                'codex_generated_sha256': digest(record),
                'codex_origin_report_revision': record['origin_report_revision']}

    def edit(self, expected_binding, proposal, actor):
        """An explicit user text revision; no transport or new model call."""
        current = self.snapshot()
        prepared = prepare(current['snapshot'])
        require(prepared['binding'] == binding(expected_binding), 'edit_current_Rn_CAS')
        with self.repo.lock, self.repo.connect() as c:
            prior = self._get(c, current['key'], expected_binding['report_revision'])
        require(prior is not None, 'edit_existing_generation_only')
        validated = validate_response(prepared, proposal)
        return self.append(prepared, validated, {
            'kind': 'operator_edited_generated_text', 'actor_declaration': text(actor, 80),
            'origin_generation_sha256': digest(prior),
            'origin_generation_provenance': deepcopy(prior['provenance']),
            'original_analysis_modified': False})
