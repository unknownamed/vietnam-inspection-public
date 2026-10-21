"""Pure projection of verified saved analysis; never invents type/cause/probability.

The caller must qualify the original record and current ROI binding first.
Case gaps are internal readiness data, not acceptance PASS from a renderer.
"""
from html import escape


TEXT = {
    'ko': {'title': '검사 요약', 'type': '지원 유형', 'observation': '부위 관찰',
           'actions': '검토 순서', 'whole': '전체사진 판정', 'region': '확정 부위',
           'bad': '불량 의심', 'good': '정상 기준 범위',
           'coverage': '전체사진 분석의 위치를 부위별로 표시합니다.',
           'conditional': '작업자가 확정한 의심 영역의 두 지원 유형 비교입니다.',
           'locations': '표시 위치 {n}개', 'pixels': '표시 영역 {n}픽셀',
           'compare': '선택 부위를 확대 원본과 대조하세요.',
           'review': '대조한 내용을 작업자 검토 의견으로 저장하세요.',
           'reconfirm': 'ROI를 수정했다면 다시 확정한 뒤 재검사를 요청하세요.'},
    'vi': {'title': 'Tóm tắt kiểm tra', 'type': 'Loại được hỗ trợ', 'observation': 'Quan sát từng vùng',
           'actions': 'Các bước xem xét', 'whole': 'Đánh giá toàn ảnh', 'region': 'Vùng đã xác nhận',
           'bad': 'Nghi ngờ lỗi', 'good': 'Trong ngưỡng bình thường',
           'coverage': 'Hiển thị vị trí từ phân tích toàn ảnh theo từng vùng.',
           'conditional': 'So sánh hai loại được hỗ trợ trong vùng nghi vấn do người vận hành xác nhận.',
           'locations': '{n} vị trí hiển thị', 'pixels': 'Vùng hiển thị: {n} pixel',
           'compare': 'Đối chiếu vùng đã chọn với ảnh gốc phóng to.',
           'review': 'Lưu nội dung đối chiếu vào ý kiến của người vận hành.',
           'reconfirm': 'Nếu sửa ROI, hãy xác nhận lại rồi yêu cầu kiểm tra lại.'},
}
THREAD_TYPES = ('thread_defect_extending_onto_surface', 'thread_defect_only')
THREAD_LABELS = {'ko': ('표면까지 이어진 나사산 결함', '나사산에만 있는 결함'),
                 'vi': ('Lỗi ren lan lên bề mặt', 'Lỗi chỉ ở ren')}


def project_summary(*, scope, record, mapping=None, current, language='ko',
                    review_actions_available=False):
    """Return public content separately from internal missing-capability ledger.

    A mapping is the strictly recomputed BundleStore mapping, not a request body.
    Workflow actions cite implemented review/ROI procedures, not defect causes.
    """
    if language not in TEXT or type(current) is not bool:
        raise ValueError('summary_language_or_current')
    if scope not in ('surface-native9', 'team-amf-anmf', 'thread-conditional', 'casting-api14'):
        raise ValueError('summary_fixed_scope')
    t = TEXT[language]
    public = {'title': t['title'], 'decision': None, 'supported_type': None,
              'scope': None, 'observations': [], 'workflow_actions': [], 'cause_candidates': None}
    # A stale/historical analysis cannot become a current basic-screen summary.
    if not current:
        return {'public': None, 'case_readiness': {k: 'BLOCKED' for k in ('S01','S02','S03','S04')},
                'missing': ['current_confirmed_binding'], 'acceptance_verified': False}
    result = record['result']
    if scope == 'thread-conditional':
        i = result['source_type_id']
        if type(i) is not int or i not in (0, 1) or result['type_code'] != THREAD_TYPES[i]:
            raise ValueError('summary_exact_supported_thread_type')
        public['supported_type'] = THREAD_LABELS[language][i]
        public['scope'] = t['conditional']
        # No binary good/bad or invented visual reason for a conditional classifier.
    else:
        decision = result['image_assessment']['is_defect']
        if type(decision) is not bool:
            raise ValueError('summary_original_boolean_decision')
        public['decision'] = t['whole'] + ': ' + t['bad' if decision else 'good']
        if mapping is not None:
            if mapping['coverage'] != 'whole_image_analysis_mapped' or mapping['independent_region_inference'] is not False:
                raise ValueError('summary_mapping_coverage')
            public['scope'] = t['coverage']
            for region in mapping['regions']:
                refs = region['finding_refs']
                if mapping['source_kind'] == 'native_locations':
                    observation = t['locations'].format(n=len(refs))
                elif mapping['source_kind'] == 'semantic_mask':
                    n = sum(ref['semantic_positive_pixels'] for ref in refs)
                    if type(n) is not int or n < 0: raise ValueError('summary_pixel_count')
                    observation = t['pixels'].format(n=n)
                else: raise ValueError('summary_source_kind')
                public['observations'].append({'name': str(region['number']) + '. ' + region['name'],
                                               'text': observation})
        elif scope == 'surface-native9':
            public['observations'] = [{'name': t['whole'], 'text': t['locations'].format(n=len(result['locations']))}]
        elif scope == 'team-amf-anmf':
            n = result['semantic_positive_pixels']
            if type(n) is not int or n < 0: raise ValueError('summary_pixel_count')
            public['observations'] = [{'name': t['whole'], 'text': t['pixels'].format(n=n)}]
    if review_actions_available:
        public['workflow_actions'] = [t['compare'], t['review'], t['reconfirm']]
    missing = ['applicable_reviewed_industrial_cause']
    if public['supported_type'] is None: missing.append('supported_type')
    if not public['observations']: missing.append('observation_based_reason')
    if not review_actions_available: missing.append('available_review_procedure')
    return {'public': public,
            'case_readiness': {'S01': 'NOT_RUN' if public['observations'] else 'BLOCKED',
                               'S02': 'NOT_RUN' if public['supported_type'] else 'BLOCKED',
                               'S03': 'BLOCKED', 'S04': 'NOT_RUN' if review_actions_available else 'BLOCKED'},
            'missing': missing, 'acceptance_verified': False,
            'procedure_sources': ['product_multi_roi_v1.BundleStore.save_report',
                                  'product_multi_roi_v1.BundleStore.confirm'] if mapping else
                                 ['editable_report_v3.RevisionStore', 'manual_ROI_explicit_confirmation']}


def render_summary(value, language='ko'):
    """Same escaped fragment for the first screen and a future new report revision."""
    p = value['public']
    if p is None: return ''
    t = TEXT[language]; e = lambda x: escape(str(x), quote=True)
    out = '<section aria-label="'+e(t['title'])+'"><h2>'+e(t['title'])+'</h2>'
    for key in ('decision', 'scope'):
        if p[key]: out += '<p>'+e(p[key])+'</p>'
    if p['supported_type']: out += '<h3>'+e(t['type'])+'</h3><p>'+e(p['supported_type'])+'</p>'
    if p['observations']:
        out += '<h3>'+e(t['observation'])+'</h3><ul>'
        out += ''.join('<li><strong>'+e(x['name'])+'</strong> · '+e(x['text'])+'</li>' for x in p['observations'])+'</ul>'
    if p['workflow_actions']:
        out += '<h3>'+e(t['actions'])+'</h3><ol>'+''.join('<li>'+e(x)+'</li>' for x in p['workflow_actions'])+'</ol>'
    return out+'</section>'
