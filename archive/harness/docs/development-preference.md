# 개발 비교 선호

`mnc_harness/development_preference.py`는 이미 별도로 검증된 평가 입력에 대한
순수 산술·정렬 함수다. 원시 보고서 바이트의 SHA, 모델 SHA, 추론 정책 SHA와
별도 scoring proof SHA를 보존한다. 이 값의 존재가 출처·실행 자격을 증명하지는
않는다. 신뢰된 부모가 실제 실행·scorer·모델/정책 연결을 먼저 검증해야 한다.

고정 native policy의 전체 DEV 175장(양성 53·정상 122·GT 93)과 공통 clean157
(양성 35·정상 122·GT 59), manifest 79b8… 및 cohort 401de…만 비교한다.
사용한 validation의 DEV 역할과 0.5 IoU·기존 one-to-one matching을 유지한다.
기존 `qualification.check_development_targets`를 그대로 재사용하며, 두 cohort
**모두** image recall ≥95%, normal-image FPR ≤2%를 통과해야 후보가 된다.
유효한 미완료·목표 미달은 `improvement_required`, 선호 ID `None`으로 남긴다.
변조·모순·코호트 불일치·NaN·boolean count는 오류이며 조용히 제외하지 않는다.

목표 통과 후보 사이의 우선순위는 결과를 보기 전에 고정한 다음 순서다.

1. clean157 image recall이 높은 후보
2. clean157 location recall이 높은 후보
3. clean157 normal-image FPR이 낮은 후보
4. clean157 box precision이 높은 후보
5. full175 image recall, 그 다음 location recall이 높은 후보
6. 완전 동률이면 candidate ID 오름차순

정렬은 `Fraction`으로 계산한다. 비용과 속도는 순위에 들어가지 않는다.
미산출 box precision은 결측으로 보존하며 산출된 값보다 뒤에 둔다. 동일 normal
122장을 유지하므로 full/clean FP·TN은 같아야 하며, 제외된 positive 18장·GT 34개의
부분집합 산술도 맞아야 한다. 임계값이나 원래 라벨은 수정하지 않는다.

`DevelopmentPreferenceInput`은 원시 report bytes와 명시적인 pin을 받는다.
`read_preference_input`은 절대 경로의 작은 regular metadata를 읽기만 한다.
`choose_development_preference`는 후보/epoch의 **개발 비교 선호**만 반환한다.
후보 출처를 인증하거나 모델을 실행·등록·자동 승격하지 않는다. 출력은 항상
`release_qualified=False`, `factory_qualified=False`, `confidence=None`이다.

검사에는 실제 원래 두 baseline 결과를 변경 없이 읽는 경우가 포함된다.
RT-DETR R18과 Faster R-CNN R50-FPN-V2 모두 현재 목표를 통과하지 못해
`preferred_candidate_id=None`이다. 보고서 SHA와 재계산된 target check는
`qa-output/development-preference-current-models.json`에 남긴다. 새로운 모델,
추론, GPU, SSH 또는 API 호출은 실행하지 않았다.
