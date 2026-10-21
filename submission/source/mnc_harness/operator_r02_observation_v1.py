"""Pure R02 author declarations on an already qualified detected component.

No file/model/HTTP activity. The adapter supplies original seal-qualified native
membership and identity; this helper cannot qualify a model or a photograph.
The matching observation is authored, the type remains a model prediction, and
the optional friction text is a literature candidate, never a confirmed cause.
"""
from copy import deepcopy
from html import escape
import hashlib
import json

from .operator_r01_observation_v2 import bounded_text, utc_text, validate_binding, require
from .team_detected_component_presentation_v1 import _plain, project_detected_components

CASE = 'R02_AUTHORED_SCRATCH_ABRASION_REVIEW'
WEAR = {'path':'qa-output/AMF-ANMF-summary-source-applicability-v1/general-contact-wear-source-v2.json',
    'sha256':'f236481a97027c98f3be4ce6438262a2504cb7e33262cf5c65d7f454bf105ce0','bytes':3421}
C01 = {'path':'qa-output/AMF-ANMF-summary-source-applicability-v1/conditional-ko-vi-linkage-v1.json',
    'sha256':'ee4fac92d41126d349d906b8ccd7a94786a58e623c12511c2f4b3c3774098e8b','bytes':19501}
INPUT = {'component_number','observation_kind','observation','actor',
         'actual_contact_object_identified','contact_object','include_literature_candidate'}
COMPONENT = {'component_number','component_assessment_sha256','component_sha256',
             'positive_native_pixels_in_region','model_type_code'}


def digest(value):
    return hashlib.sha256(json.dumps(value,sort_keys=True,separators=(',',':'),
        ensure_ascii=False,allow_nan=False).encode()).hexdigest()


def hex_digest(value):
    require(type(value)is str and len(value)==64 and all(c in '0123456789abcdef' for c in value),
            'r02_exact_digest');return value


def integer(value,low=1,high=1000000):
    require(type(value)is int and low<=value<=high,'r02_integer');return value


def plain(value,limit):
    # Reuse frozen projector text rules: no technical IDs/paths or HTML in display.
    return _plain(bounded_text(value,limit),limit)


def make_record(payload, *, binding, qualified_component, recorded_UTC):
    require(type(payload)is dict and set(payload)==INPUT,'r02_closed_declaration')
    require(payload['observation_kind']=='scratch_or_abrasion_surface_mark','r02_matching_observation')
    c=deepcopy(qualified_component)
    require(type(c)is dict and set(c)==COMPONENT,'r02_qualified_component_fields')
    integer(c['component_number'],1,5);integer(c['positive_native_pixels_in_region'],1,1024**2)
    hex_digest(c['component_assessment_sha256']);hex_digest(c['component_sha256'])
    require(type(c['model_type_code'])is int and c['model_type_code']==1
            and type(payload['component_number'])is int
            and payload['component_number']==c['component_number'],'r02_actual_type1_positive_membership')
    known=payload['actual_contact_object_identified'];include=payload['include_literature_candidate']
    require(type(known)is bool and type(include)is bool,'r02_explicit_boolean')
    contact=plain(payload['contact_object'],160)if known else None
    require(known or payload['contact_object']is None,'r02_unknown_contact_stays_null')
    return {'schema_version':1,'case_id':CASE,'binding':validate_binding(binding),
        'qualified_component':c,'operator_authored_not_model':True,'machine_analysis_modified':False,
        'observation_kind':payload['observation_kind'],'observation':plain(payload['observation'],2000),
        'actor':plain(payload['actor'],80),'recorded_UTC':utc_text(recorded_UTC),
        'actual_contact_object_identified':known,'contact_object':contact,
        'include_literature_candidate':include,'model_type_provenance':'model_prediction_not_physical_verification',
        'cause_provenance':'literature_review_candidate_only'if include else None,
        'inspection_proposal_provenance':'reviewer_designed_non_destructive_check',
        'wear_evidence':dict(WEAR),'optical_evidence':dict(C01),
        'confirmed_cause':None,'probability':None,'actual_process':None,'alloy':None}


def validate_record(row):
    require(type(row)is dict,'r02_record')
    payload={k:row[k]for k in INPUT if k!='component_number'}
    payload['component_number']=row['qualified_component']['component_number']
    rebuilt=make_record(payload,binding=row['binding'],qualified_component=row['qualified_component'],
                        recorded_UTC=row['recorded_UTC'])
    require(row==rebuilt,'r02_record_exact_version')


def qualify(retained, *, mapping, bundle, current_bundle, current_context, current):
    """Original engine retained/seal must run BEFORE this function.

    Frozen projector verifies assessment/map/record digests and exact native mask
    SHA/count/NEAREST membership, including positive pixels, never bbox overlap.
    Returned keys remain private adapter data, not user text or model authority.
    """
    assessment=retained['record']['result']['component_type_assessment']
    declared=retained['record']['result']['component_type_assessment_sha256']
    projected=project_detected_components(retained,declared_assessment_digest=declared,
        bundle=bundle,mapping=mapping,declared_mapping_digest=digest(mapping),
        current_bundle=current_bundle,current_context=current_context,current=current,language='ko')
    out={}
    for original,shown in zip(mapping['regions'],projected['regions']):
        components={}
        for item in shown['components']:
            number=item['component_number'];raw=assessment['components'][number-1]
            if raw['internal_type_code']!=1:continue
            components[str(number)]={'component_number':number,
                'component_assessment_sha256':declared,'component_sha256':digest(raw),
                'positive_native_pixels_in_region':item['positive_native_pixels_in_region'],'model_type_code':1}
        out[original['region_id']]=components
    return out


def evidence(raw,ref):
    require(type(raw)is bytes and len(raw)==ref['bytes']and hashlib.sha256(raw).hexdigest()==ref['sha256'],
            'r02_source_exact');return json.loads(raw)


def render_record(row, *, language, region_name, wear_raw, optical_raw, context_role):
    validate_record(row);require(language in('ko','vi'),'r02_language')
    require(context_role in('operator_observation','declared_functional_test'),'r02_context_role')
    wear=evidence(wear_raw,WEAR);optical=evidence(optical_raw,C01)
    c01=next(v for v in optical['conditional_cases']if v['id']=='C01_LINEAR_MARK_REVIEW')
    e=lambda v:escape(str(v),quote=True);ko=language=='ko'
    number=row['qualified_component']['component_number']
    title='작업자 관찰 · 긁힘·마모 검토'if ko else'Quan sát của người vận hành · xem xét vết xước, mài mòn'
    model='유형 모델 예측: 긁힘·마모 계열'if ko else'Dự đoán loại của mô hình: nhóm vết xước, mài mòn'
    notice='작업자 관찰과 문헌상 후보를 구분합니다. 실제 원인·공정·균열·깊이는 확정하지 않습니다.'if ko else'Phân biệt quan sát của người vận hành với khả năng theo tài liệu; không xác nhận nguyên nhân, công đoạn, vết nứt hoặc độ sâu.'
    parts=['<section class="operator-r02-observation"><h3>'+e(plain(region_name,80))+' · '+e(title)+'</h3>',
        '<p>'+e(('검출 부위 'if ko else'Vùng phát hiện ')+str(number)+' · '+model)+'</p>',
        '<p>'+e(notice)+'</p>']
    if context_role=='declared_functional_test':
        parts.append('<p>'+e('기능 검증용으로 선언한 관찰이며 실제 물리 점검의 수행을 뜻하지 않습니다.'if ko else'Quan sát khai báo cho kiểm tra chức năng, không xác nhận đã thực hiện kiểm tra vật lý.')+'</p>')
    parts.append('<h4>'+e('작업자 기록'if ko else'Ghi nhận của người vận hành')+'</h4><p>'+e(row['observation'])+'</p>')
    if row['include_literature_candidate']:
        application=wear['conditional_application'];src=wear['source']
        parts+=['<h4>'+e('문헌상 검토 후보'if ko else'Khả năng cần xem xét theo tài liệu')+'</h4>',
            '<p>'+e(application['candidate_'+language])+'</p>',
            '<p><a target="_blank" rel="noopener" href="'+e(src['url'])+'">'+e(src['title'])+'</a> · '+e(src['location'])+'</p>']
        if row['actual_contact_object_identified']:
            parts+=['<p>'+e(('작업자가 확인한 실제 접촉체: 'if ko else'Vật tiếp xúc thực tế do người vận hành xác nhận: ')+row['contact_object'])+'</p>',
                '<h4>'+e('검토자가 설계한 확인 제안'if ko else'Đề xuất kiểm tra của người rà soát')+'</h4>',
                '<p>'+e(application['action_'+language])+'</p>']
    parts+=['<h4>'+e('비파괴 광학 확인 제안'if ko else'Đề xuất kiểm tra quang học không phá hủy')+'</h4>',
        '<p>'+e(c01['action_'+language])+'</p>']
    for source in optical['new_sources']:
        if source['id']in c01['source_ids']:
            parts.append('<p><a target="_blank" rel="noopener" href="'+e(source['final_url'])+'">'+e(source['title'])+'</a> · '+e(source['locators']['optics'] if source['id']=='S08' else 'Introduction paragraph 3')+'</p>')
    parts.append('<p>'+e('제조사 광학 사례를 참고해 검토자가 작성한 제안이며 의무 수리 절차가 아닙니다.'if ko else'Đề xuất do người rà soát soạn dựa trên ví dụ quang học của nhà sản xuất, không phải quy trình sửa chữa bắt buộc.')+'</p>')
    parts.append('<footer>'+e(row['actor'])+' · '+e(row['recorded_UTC'])+'</footer></section>')
    return ''.join(parts)
