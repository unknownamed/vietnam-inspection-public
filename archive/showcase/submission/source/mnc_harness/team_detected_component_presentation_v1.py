"""Closed presentation of already validate_component_seal-qualified private data.

No inference, model loading, fit, file access, HTTP or authority mutation. The
adapter MUST run the original retained engine verifier + validate_component_seal,
read exact bundle/map/current snapshots, then recheck current identity after source
qualification immediately before returning/rendering. This function is not a seal
verifier, permission grant, endpoint or replacement for that final response check.
Historical types are displayable; optional new cause suggestions require current.
The original contract_v4.public_components, worker8 and engine15 stay untouched.
"""
from copy import deepcopy
from datetime import datetime
import hashlib
import json
import re

EVIDENCE_SHA256 = 'f236481a97027c98f3be4ce6438262a2504cb7e33262cf5c65d7f454bf105ce0'
EVIDENCE_BYTES = 3421
TYPE_NAMES = {
    'ko': {1: '긁힘·마모 계열', 2: '찍힘·돌출 형상 계열', 3: '변색·잉크 등 색차 계열'},
    'vi': {1: 'Nhóm vết xước · mài mòn', 2: 'Nhóm dấu dập · gồ',
           3: 'Nhóm khác màu, gồm đổi màu · mực'},
}
SCOPE = {
    'ko': {1: '긁힘·마모 형태에 대한 모델 예측입니다.',
           2: '표면 형상의 모델 예측이며 깊이 측정값을 뜻하지 않습니다.',
           3: '색차 형태의 모델 예측이며 물리적 오염의 확인을 뜻하지 않습니다.'},
    'vi': {1: 'Dự đoán của mô hình về dạng vết xước hoặc mài mòn.',
           2: 'Dự đoán hình dạng bề mặt, không phải phép đo độ sâu.',
           3: 'Dự đoán dạng khác màu, không xác nhận chất bẩn vật lý.'},
}


def _require(value, code):
    if value is not True:
        raise ValueError(code)


def _sha(value):
    _require(type(value) is str and re.fullmatch(r'[0-9a-f]{64}', value) is not None,
             'component_presentation_digest')
    return value


def _digest(value, *, ascii=False):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(',', ':'),
                                    ensure_ascii=ascii, allow_nan=False).encode('utf-8')).hexdigest()


def _same(a, b, code):
    _require(type(a) is type(b) and a == b, code)


def _integer(n, low, high):
    _require(type(n) is int and low <= n <= high, 'component_presentation_integer')
    return n


def _plain(value, maximum):
    _require(type(value) is str and 0 < len(value.strip()) <= maximum,
             'component_presentation_text')
    text = value.strip()
    _require(not re.search(r'[<>\x00-\x08\x0b-\x1f\x7f]|[A-Za-z]:[\\/]|\\\\', text)
             and not re.search(r'[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}', text, re.I)
             and not re.search(r'(?<![0-9a-f])[0-9a-f]{64}(?![0-9a-f])', text, re.I)
             and not re.search(r'(?:^|\s)/(?:home|root|Users|runtime|qa-output)/', text),
             'component_presentation_internal_or_HTML_text')
    return text


def _mask(assessment, item):
    # Exactly the same Pillow L/NEAREST operation as frozen contract_v4 lines234-236.
    # No coordinate approximation or bbox-only membership shortcut is used.
    from PIL import Image
    gw, gh = assessment['grid_size']
    w, h = assessment['native_size']
    raw = bytearray(gw * gh)
    last = (-1, -1)
    rle = item['grid_mask_rle']
    _require(type(rle) is list and 1 <= len(rle) <= gw * gh, 'presentation_RLE_bound')
    for run in rle:
        _require(type(run) is list and len(run) == 3 and all(type(n) is int for n in run),
                 'presentation_RLE_integer')
        y, x0, x1 = run
        _require(0 <= y < gh and 0 <= x0 < x1 <= gw
                 and (y > last[0] or y == last[0] and x0 > last[1]),
                 'presentation_RLE_sorted_disjoint')
        raw[y * gw + x0:y * gw + x1] = bytes([1]) * (x1 - x0)
        last = (y, x1)
    _require(hashlib.sha256(raw).hexdigest() == _sha(item['grid_mask_sha256']),
             'presentation_grid_mask_digest')
    mask = Image.frombytes('L', (gw, gh), bytes(raw)).resize((w, h), Image.Resampling.NEAREST)
    pixels = mask.tobytes()
    _require(hashlib.sha256(pixels).hexdigest() == _sha(item['native_mask_sha256'])
             and pixels.count(1) == item['native_component_pixels']
             and mask.getbbox() is not None
             and list(mask.getbbox()) == item['native_mask_bbox'],
             'presentation_native_mask_digest')
    return mask


def _observations(rows, photo, analysis, mapping_id, revision, count):
    _require(type(rows) in (tuple, list) and len(rows) <= count, 'bounded_authored_observations')
    out = {}
    fields = {'photo_id', 'analysis_id', 'mapping_id', 'bundle_revision', 'component_number',
              'observation_kind', 'actor', 'recorded_at', 'observation',
              'actual_contact_object_identified', 'contact_object'}
    for row in rows:
        _require(type(row) is dict and set(row) == fields, 'closed_authored_observation')
        _same(row['photo_id'], photo, 'observation_photo')
        _same(row['analysis_id'], analysis, 'observation_analysis')
        _same(row['mapping_id'], mapping_id, 'observation_mapping')
        _same(row['bundle_revision'], revision, 'observation_bundle_revision')
        number = _integer(row['component_number'], 1, count)
        _require(number not in out and row['observation_kind'] == 'scratch_or_abrasion_surface_mark',
                 'matching_authored_observation_kind')
        actor = _plain(row['actor'], 80)
        text = _plain(row['observation'], 2000)
        stamp = row['recorded_at']
        _require(type(stamp) is str and len(stamp) <= 40, 'observation_recorded_time')
        parsed = datetime.fromisoformat(stamp.replace('Z', '+00:00'))
        _require(parsed.tzinfo is not None, 'observation_time_zone')
        known = row['actual_contact_object_identified']
        _require(type(known) is bool, 'explicit_contact_object_state')
        contact = _plain(row['contact_object'], 160) if known else None
        _require(known or row['contact_object'] is None, 'no_invented_contact_object')
        out[number] = {'actor': actor, 'recorded_at': stamp, 'observation': text,
                       'contact_object': contact, 'actual_contact_object_identified': known}
    return out


def _evidence(raw):
    _require(type(raw) is bytes and len(raw) == EVIDENCE_BYTES
             and hashlib.sha256(raw).hexdigest() == EVIDENCE_SHA256,
             'fixed_contact_wear_v2_source')
    value = json.loads(raw.decode('utf-8'))
    _require(value['state'] == 'reviewed_primary_source_conditional_application_not_a_photo_cause_diagnosis'
             and value['conditional_application']['confirmed_cause'] is None
             and value['conditional_application']['probability'] is None,
             'conditional_source_not_photo_diagnosis')
    return value


def project_detected_components(qualified_retained, *, declared_assessment_digest,
                                bundle, mapping, declared_mapping_digest, current_bundle, current_context,
                                current, language, operator_observations=(), evidence_raw=None):
    """Return new readable objects only; do not modify any input or saved report.

    qualified_retained MUST be the original journal.retained result after strict
    engine15.verify_result/validate_component_seal, not its type-null public copy.
    declared_assessment_digest is the exact component assessment digest from the
    sealed worker/quiescent/completion join. All private identity stays internal.
    Caller must bind original photo/result/map/Rn and perform its final recheck.
    """
    qualified_retained, bundle, mapping, current_bundle, current_context, operator_observations = deepcopy(
        (qualified_retained, bundle, mapping, current_bundle, current_context, operator_observations))
    _require(_digest(mapping) == _sha(declared_mapping_digest), 'declared_original_mapping_digest')
    _require(language in TYPE_NAMES and type(current) is bool, 'presentation_language_current')
    _require(type(qualified_retained) is dict and type(qualified_retained.get('current')) is bool,
             'qualified_original_retained_result')
    record = qualified_retained['record']
    _require(type(record) is dict and _digest(record) == _sha(qualified_retained['record_sha256']),
             'declared_original_record_digest')
    result = record['result']; assessment = result['component_type_assessment']
    declared = _sha(declared_assessment_digest)
    _require(result['component_type_assessment_sha256'] == declared
             and _digest(assessment, ascii=True) == declared,
             'declared_component_assessment_digest')
    _require(result['query_completion_verified'] is True and result['source_post_verified'] is True
             and type(result['actual_backbone_forwards']) is int and result['actual_backbone_forwards'] == 1
             and assessment['extra_backbone_forwards'] == 0 and assessment['GT_loaded'] is False,
             'qualified_same_forward_not_partial_or_failed')
    _require(assessment['state'] == 'complete_same_forward_internal_component_type_candidates'
             and all(assessment[k] is None for k in ('calibrated_probability', 'user_probability',
                 'type_qualification', 'confirmed_physical_cause')), 'qualified_component_state')
    count = _integer(assessment['selected_component_count'], 0, 5)
    total = _integer(assessment['positive_grid_component_count'], 0, 57 * 57)
    _require(count == min(total, 5) and assessment['unprocessed_component_count'] == total - count
             and type(assessment['components']) is list and len(assessment['components']) == count,
             'selected_component_coverage')
    gw, gh = assessment['grid_size']; w, h = assessment['native_size']
    for n in (gw, gh): _integer(n, 1, 57)
    for n in (w, h): _integer(n, 14, 1024)
    photo, analysis = record['inspection_id'], record['assessment_id']
    context = bundle['context']; image = context['image']
    _same(bundle['photo_id'], photo, 'bundle_photo')
    _same(context['photo_id'], photo, 'context_photo')
    _same(mapping['photo_id'], photo, 'mapping_photo')
    _same(record['request']['inspection_id'], photo, 'request_photo')
    _same(mapping['source_analysis_id'], analysis, 'mapping_analysis')
    _same(mapping['source_record_sha256'], qualified_retained['record_sha256'], 'mapping_record')
    _same(result['image'], image, 'result_native_image')
    _same(record['request']['image'], image, 'request_native_image')
    _same(mapping['image'], image, 'mapping_native_image')
    _same([image['width'], image['height']], [w, h], 'sealed_native_geometry')
    _same(assessment['binding']['image_sha256'], image['image_sha256'], 'sealed_photo_bytes')
    _same(assessment['binding']['decoded_pixel_sha256'], image['decoded_pixel_sha256'], 'sealed_native_RGB')
    _same(context['original_request_sha256'], _digest(record['request']), 'bundle_original_request')
    _same(context['original_reference_binding_sha256'], _digest(record['reference_binding']), 'bundle_reference')
    _same(context['model_policy_sha256'], _digest(result['model_binding']), 'bundle_model')
    _same(mapping['source_policy_sha256'], context['model_policy_sha256'], 'mapping_model')
    revision = _integer(bundle['revision'], 1, 10**9)
    _require(type(bundle['regions']) is list and 2 <= len(bundle['regions']) <= 32
             and type(bundle['confirmation']) is dict, 'confirmed_named_bundle')
    _same(bundle['bundle_digest'], _digest({k:bundle[k] for k in ('context', 'regions')}), 'bundle_digest')
    _same(bundle['confirmation']['bundle_digest'], bundle['bundle_digest'], 'confirmation_bundle')
    _same(bundle['confirmation']['revision'], revision, 'confirmation_revision')
    _same(bundle['confirmation']['context_sha256'], _digest(context), 'confirmation_context')
    _same(mapping['bundle_revision'], revision, 'mapping_bundle_revision')
    _same(mapping['bundle_digest'], bundle['bundle_digest'], 'mapping_bundle_digest')
    _same(mapping['confirmation_sha256'], _digest(bundle['confirmation']), 'mapping_confirmation')
    _require(type(mapping['regions']) is list and len(mapping['regions']) == len(bundle['regions']),
             'mapping_region_count')
    expected_current = bool(current_bundle and current_bundle.get('confirmation')
        and current_bundle.get('photo_id') == photo and current_bundle.get('context') == current_context
        and current_bundle.get('revision') == mapping['bundle_revision']
        and current_bundle.get('bundle_digest') == mapping['bundle_digest']
        and _digest(current_bundle['confirmation']) == mapping['confirmation_sha256']
        and qualified_retained['current'] is True)
    _same(current, expected_current, 'caller_current_binding')
    boxes = []; rows = []
    for number, (region, mapped) in enumerate(zip(bundle['regions'], mapping['regions']), 1):
        _require(type(region) is dict and set(region) == {'id', 'label', 'x', 'y', 'width', 'height'},
                 'closed_original_region')
        x = _integer(region['x'], 0, w - 1); y = _integer(region['y'], 0, h - 1)
        rw = _integer(region['width'], 1, w); rh = _integer(region['height'], 1, h)
        _require(x + rw <= w and y + rh <= h, 'native_region_bounds')
        box = [x, y, x + rw, y + rh]
        _same(mapped['region_id'], region['id'], 'mapping_region_id')
        _same(mapped['number'], number, 'mapping_region_number')
        _same(mapped['name'], region['label'], 'mapping_region_label')
        _same(mapped['native_bbox'], box, 'mapping_region_geometry')
        boxes.append(box)
        rows.append({'number': number, 'name': _plain(region['label'], 64),
                     'native_bbox': box, 'components': [], 'independent_verdict': None,
                     'probability': None, 'confirmed_cause': None})
    authored = _observations(operator_observations, photo, analysis, mapping['mapping_id'], revision, count)
    evidence = _evidence(evidence_raw) if evidence_raw is not None else None
    components = []
    for number, item in enumerate(assessment['components'], 1):
        _same(item['component_index'], number, 'component_ordinal')
        code = _integer(item['internal_type_code'], 0, 3)
        _require(all(item[k] is None for k in ('calibrated_probability', 'user_probability',
                    'type_qualification', 'confirmed_physical_cause')), 'no_probability_or_cause_inference')
        mask = _mask(assessment, item)
        display = {'component_number': number, 'native_bbox': list(item['native_mask_bbox']),
                   'bbox_role': '표시 영역' if language == 'ko' else 'Vùng hiển thị',
                   'type': TYPE_NAMES[language].get(code),
                   'type_provenance': ('유형 모델 예측' if language == 'ko' else 'Dự đoán của mô hình loại lỗi') if code else None,
                   'scope_note': SCOPE[language].get(code), 'probability': None, 'confirmed_cause': None}
        observation = authored.get(number)
        if code == 1 and current and observation is not None and evidence is not None:
            source = evidence['source']; application = evidence['conditional_application']
            display['operator_observation'] = {**deepcopy(observation),
                'provenance': '작업자가 기록한 관찰' if language == 'ko' else 'Quan sát do người vận hành ghi'}
            display['cause_candidate'] = {'text': application['candidate_' + language],
                'origin': '문헌상 검토 후보' if language == 'ko' else 'Khả năng theo tài liệu',
                'source': {'title': source['title'], 'url': source['url'], 'section': source['location']},
                'probability': None, 'confirmed': False}
            if observation['actual_contact_object_identified']:
                display['inspection_proposal'] = {'text': application['action_' + language],
                    'origin': '검토자가 설계한 비파괴 확인 제안' if language == 'ko' else 'Đề xuất kiểm tra không phá hủy của người rà soát',
                    'source_role': '일반 기전 참고' if language == 'ko' else 'Tham khảo cơ chế chung'}
        uncovered = mask.copy()
        for row, box in zip(rows, boxes):
            hits = mask.crop(tuple(box)).tobytes().count(1)
            if hits > 0:
                row['components'].append({**deepcopy(display), 'positive_native_pixels_in_region': hits})
            uncovered.paste(0, tuple(box))
        display['positive_native_pixels_outside_named_regions'] = uncovered.tobytes().count(1)
        components.append(display)
    return {'current': current, 'historical': not current,
            'scope': '검출 부위의 유형 모델 예측' if language == 'ko' else 'Dự đoán loại cho vùng đã phát hiện',
            'components': components, 'regions': rows,
            'unprocessed_detected_component_count': total - count,
            'outside_and_unprocessed_are_normal': False, 'independent_operator_ROI_prediction': False,
            'probability': None, 'confirmed_cause': None}
