"""SOURCE-ONLY proposal: pure operator R01 record/projection, no installer or IO.

No model, journal, report, endpoint or policy is changed by importing this module.
The future adapter must verify the registered evidence pin and original retained
mapping, enforce report CAS and perform an atomic append. These helpers provide
no authorization. Values below are operator declarations, never model types or
confirmed causes. This file has not been imported, executed or accepted in UI.
"""
from datetime import datetime, timezone
from html import escape
from uuid import UUID


EVIDENCE_BUNDLE = {
    'path': 'qa-output/AMF-ANMF-primary-applicability-research-v1/evidence-bundle-proposal-v1.json',
    'sha256': '31b82282e4d104cf2f67dc932ef2c7583f76d907a9aacd545820ffd94c2e04ec',
    'bytes': 18950,
}
SOURCE_URL = 'https://arxiv.org/html/2502.05761v1'
SOURCE_LABEL = '3CAD, arXiv2502.05761v1, Appendix B (2025-02-09)'
SOURCE_SECTION = '3CAD Visualisation / Visualization of each defect type, final paragraph'
CASE = 'R01_PROVIDER_DIRT_DISCOLORATION_CHECK'
CHECKS = ('not_performed', 'removed', 'remained', 'inconclusive')
INPUT_KEYS = {'observation', 'physical_check', 'approved_procedure_reference', 'actor'}
BINDING_KEYS = {
    'photo_id', 'mapping_id', 'source_analysis_id', 'region_id',
    'report_revision', 'bundle_revision', 'context_sha256',
    'mapping_sha256', 'source_record_sha256',
}


def require(value, code):
    if value is not True:
        raise ValueError(code)


def bounded_text(value, limit):
    require(type(value) is str and 0 < len(value.strip()) <= limit,
            'r01_bounded_operator_text')
    # Keep ordinary Unicode KO/VI. Do not allow control characters in a report.
    require(all(ord(c) >= 32 or c in '\n\t' for c in value), 'r01_text_controls')
    return value.strip()


def validate_binding(value):
    require(type(value) is dict and set(value) == BINDING_KEYS, 'r01_binding_fields')
    for name in ('photo_id', 'mapping_id', 'source_analysis_id', 'region_id'):
        require(type(value[name]) is str and str(UUID(value[name])) == value[name],
                'r01_canonical_identity')
    for name in ('report_revision', 'bundle_revision'):
        require(type(value[name]) is int and value[name] >= 1, 'r01_positive_revision')
    for name in ('context_sha256', 'mapping_sha256', 'source_record_sha256'):
        text = value[name]
        require(type(text) is str and len(text) == 64
                and all(c in '0123456789abcdef' for c in text), 'r01_exact_binding_digest')
    return dict(value)


def utc_text(value):
    # The future server supplies this at the accepted append. Not an HTTP field.
    require(type(value) is str and len(value) <= 40, 'r01_server_recorded_time')
    instant = datetime.fromisoformat(value.replace('Z', '+00:00'))
    require(instant.tzinfo is not None and instant.utcoffset() == timezone.utc.utcoffset(instant),
            'r01_recorded_time_UTC')
    return instant.isoformat()


def make_operator_record(payload, *, binding, recorded_UTC):
    """Return inert data; all identifiers/time come from the verified server.

    A physical cleaning outcome is an explicit operator claim. It is not proof
    of chemical composition, a specific contaminant, or the production cause.
    Procedure approval is declared by the actor, not certified by this helper.
    """
    require(type(payload) is dict and set(payload) == INPUT_KEYS, 'r01_input_fields')
    require(payload['observation'] == 'color_difference_mark', 'r01_explicit_observation')
    require(type(payload['physical_check']) is str and payload['physical_check'] in CHECKS,
            'r01_explicit_physical_check')
    return {
        'schema_version': 1, 'case_id': CASE,
        'binding': validate_binding(binding),
        'operator_authored_not_model': True, 'machine_analysis_modified': False,
        'observation': 'color_difference_mark', 'physical_check': payload['physical_check'],
        'approved_procedure_reference': bounded_text(payload['approved_procedure_reference'], 240),
        'procedure_approval_basis': 'operator_declared_not_independently_certified',
        'actor': bounded_text(payload['actor'], 80), 'recorded_UTC': utc_text(recorded_UTC),
        'evidence_bundle': dict(EVIDENCE_BUNDLE), 'source_id': 'S02',
        'model_defect_type': None, 'cause_candidates': None,
        'confirmed_cause': None, 'probability': None,
    }


def validate_record(row):
    require(type(row) is dict, 'r01_record_object')
    rebuilt = make_operator_record(
        {k: row[k] for k in INPUT_KEYS}, binding=row['binding'], recorded_UTC=row['recorded_UTC'])
    require(row == rebuilt, 'r01_record_exact_version_and_provenance')


TEXT = {
    'ko': {
        'title': '작업자 관찰과 확인',
        'notice': '작업자가 기록한 내용입니다. 원 모델 판정과 구분합니다.',
        'observation': '색이 다른 자국을 관찰했습니다.',
        'status': {
            'not_performed': '닦기 전후 비교를 아직 수행하지 않았습니다.',
            'removed': '기록한 세정 절차로 닦은 뒤 자국이 제거됐다고 작업자가 확인했습니다.',
            'remained': '기록한 세정 절차로 닦은 뒤에도 자국이 남았다고 작업자가 확인했습니다.',
            'inconclusive': '닦기 전후 비교만으로 자국의 상태를 구별하지 못했다고 작업자가 기록했습니다.',
        },
        'action': {
            'not_performed': '기록한 승인 절차에 따라 닦기 전후의 동일 부위를 비교해 이물 여부를 확인하십시오.',
            'removed': '전후 관찰을 보존하고 같은 부위에 남은 자국이 있는지 확인하십시오.',
            'remained': '자국이 남은 상태를 보존하고 변색 등 다른 상태를 추가 검토하십시오.',
            'inconclusive': '전후 관찰을 보존하고 표면 상태를 추가 확인하십시오.',
        },
        'limit': '제거되지 않았다는 사실만으로 변색이나 원인을 확정하지 않습니다.',
        'procedure': '작업자가 제시한 승인 세정 절차', 'action_title': '확인 행동',
        'actor': '기록 작업자', 'at': '기록 시각', 'source': '검토 근거',
        'source_position': '원문 위치',
        'source_paraphrase': '3CAD 설명은 비슷하게 보이는 오염과 변색을 닦아 제거되는지로 구별합니다.',
    },
    'vi': {
        'title': 'Quan sát và kiểm tra của người vận hành',
        'notice': 'Nội dung do người vận hành ghi, tách biệt với đánh giá của mô hình gốc.',
        'observation': 'Đã quan sát thấy một vết khác màu.',
        'status': {
            'not_performed': 'Chưa thực hiện so sánh trước và sau khi lau.',
            'removed': 'Người vận hành xác nhận vết đã hết sau khi lau theo quy trình đã ghi.',
            'remained': 'Người vận hành xác nhận vết vẫn còn sau khi lau theo quy trình đã ghi.',
            'inconclusive': 'Người vận hành ghi nhận rằng so sánh trước và sau khi lau chưa đủ để phân biệt tình trạng của vết.',
        },
        'action': {
            'not_performed': 'So sánh cùng vị trí trước và sau khi lau theo quy trình được phê duyệt đã ghi để kiểm tra chất bám.',
            'removed': 'Lưu lại quan sát trước và sau; kiểm tra xem còn vết ở cùng vị trí hay không.',
            'remained': 'Lưu lại tình trạng vết còn lại và xem xét thêm khả năng đổi màu hoặc tình trạng khác.',
            'inconclusive': 'Lưu lại quan sát trước và sau; kiểm tra thêm tình trạng bề mặt.',
        },
        'limit': 'Vết không hết sau khi lau không đủ để xác nhận đổi màu hoặc nguyên nhân.',
        'procedure': 'Quy trình làm sạch được phê duyệt do người vận hành nêu',
        'action_title': 'Hành động kiểm tra', 'actor': 'Người ghi', 'at': 'Thời điểm ghi',
        'source': 'Tài liệu tham khảo', 'source_position': 'Vị trí trong tài liệu gốc',
        'source_paraphrase': 'Mô tả của 3CAD phân biệt chất bám bẩn và đổi màu có thể trông giống nhau bằng việc vết có được lau sạch hay không.',
    },
}


def project_operator_record(row, *, language):
    validate_record(row)
    require(language in TEXT, 'r01_language')
    t = TEXT[language]
    return {
        'title': t['title'], 'notice': t['notice'], 'observation': t['observation'],
        'physical_check': t['status'][row['physical_check']],
        'action': t['action'][row['physical_check']], 'interpretation_limit': t['limit'],
        'procedure_label': t['procedure'], 'procedure': row['approved_procedure_reference'],
        'actor_label': t['actor'], 'actor': row['actor'], 'time_label': t['at'],
        'recorded_UTC': row['recorded_UTC'], 'action_title': t['action_title'],
        'source_label': t['source'], 'source_title': SOURCE_LABEL, 'source_url': SOURCE_URL,
        'source_position_label': t['source_position'], 'source_section': SOURCE_SECTION,
        'source_paraphrase': t['source_paraphrase'],
        'machine_defect_type': None, 'cause_candidates': None, 'confirmed_cause': None,
        'probability': None,
    }


def render_operator_record(row, *, language, region_name):
    """Escaped localized fragment; never emits internal binding hashes or IDs."""
    p = project_operator_record(row, language=language)
    name = bounded_text(region_name, 80)
    e = lambda value: escape(str(value), quote=True)
    return (
        '<section class="operator-r01-observation"><h3>' + e(name) + ' · ' + e(p['title']) + '</h3>'
        '<p>' + e(p['notice']) + '</p><p>' + e(p['observation']) + '</p>'
        '<p>' + e(p['physical_check']) + '</p><h4>' + e(p['action_title']) + '</h4>'
        '<p>' + e(p['action']) + '</p><p>' + e(p['interpretation_limit']) + '</p>'
        '<p>' + e(p['procedure_label']) + ': ' + e(p['procedure']) + '</p>'
        '<p>' + e(p['source_label']) + ': <a target="_blank" rel="noopener" href="' +
        e(p['source_url']) + '">' + e(p['source_title']) + '</a></p>' +
        '<p>' + e(p['source_position_label']) + ': ' + e(p['source_section']) + '</p>' +
        '<p>' + e(p['source_paraphrase']) + '</p><footer>' +
        e(p['actor_label']) + ': ' + e(p['actor']) + ' · ' + e(p['time_label']) + ': ' +
        e(p['recorded_UTC']) + '</footer></section>'
    )
