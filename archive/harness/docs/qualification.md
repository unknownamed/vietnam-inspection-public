# 개발 목표와 배포 준비 판정

`mnc_harness/qualification.py`는 신뢰된 컨트롤러에서만 사용하는 내부 판정 모듈이다. 모델·API 요청·작업자 출력이 자신의 성능·신뢰도·배포 자격을 등록하는 경로가 아니다. 모델·GPU·서버·자식 프로세스·네트워크를 실행하지 않고 기존 비교 코드와 원본 프로젝트도 변경하지 않는다.

## 개발 목표 판정

사용자의 개발 목표인 **불량 검출률≥95%, 정상 오탐률≤2%**만 판정한다. 위치 재현율은 함께 보고하며 새로운 위치50% 기준이나 종합 점수를 추가하지 않는다. 판정은 반올림한 퍼센트 대신 정수 TP/FP와 고정 분모의 교차 곱으로 수행한다.

`check_development_targets(evaluation, expected)`는 순수 계약·산술 검사다. 이 함수만 호출했다고 입력 자료가 신뢰된 근거가 되지는 않는다. 다음을 검사한다.

- strict boolean 완료 상태, bool을 허용하지 않는 음수 없는 정수 count
- 등록한 전체 사진·불량·정상·GT 분모, 성공·누락·실패 회원 수의 합
- TP+FN, FP+TN, 최대1:1 위치 일치 수와 원 클래스별 GT·일치 합계
- 유한한0~1 숫자 지표와 count에서 재계산한 값의 일치
- 실패·누락이 있으면 `metrics=None`; 판정·검출률·오탐률도 `None`

분모0의 지표는 `None`이며 정상이나0%로 바꾸지 않는다. 불량과 정상 중 한 클래스가 없으면 개발 목표 통과를 선언하지 않는다. 미산출·미검증 confidence는 항상 `None`이다.

## 실제 비교 결과의 신뢰 경계

`assess_comparison_development(result_pin, candidate_pin, dataset, view=...)`는 현재 배치 비교의 신뢰된 부모용 연결이다. 파일 핀은 컨트롤러가 고정한 절대 경로·SHA이며 외부 요청에서 받아 등록하지 않는다.

이 함수는 결과·후보·dataset manifest SHA, 실제 모델 자산, runtime·정책·provenance와 작업자 코드 핀을 확인한다. 각 배치 artifact와 현재 정리 영수증이 소유 실행 디렉터리 안에 있는지 **열기 전에** 검사한다. 다른 원본·보호 파일로 향하는 경로는 허용하지 않는다.

성공 상태, 비공개 Windows Job, CPU4스레드, 요청/후보 SHA, payload 정리와 잔여 프로세스 정수0을 확인한다. 보존한 원시 출력의 직렬화 SHA도 실제 실행 영수증의 `output_sha256`와 일치해야 한다. 불투명 ID·사진 SHA·크기·작업자 버전·패키지·정확한 회원을 확인하고 중복·미완주를 거절한다.

그 뒤 **원시 예측을 등록 GT로 다시 점수 계산**한다. 요약의 count·지표·메타데이터가 타입을 포함한 정규 JSON 기준으로 다시 계산한 결과와 같아야만 목표 판정에 사용한다. 요약 숫자만 바꾼 파일, 다른 모델/정책, 바뀐 원시 출력, 가짜 정리 영수증은 통과할 수 없다.

지원 view는 전체 DEV의 `native_policy`, `common_top5`와 사전에 회원을 고정한 공통 집합의 `clean_native_policy`, `clean_common_top5`다. 공통 집합을 판정할 때도 먼저 전체 DEV175 원시 실행이 완주했는지 확인한다. 노출된 개발 결과의 통과 여부는 배포 자격과 분리한다.

반환값에는 모델/체크포인트·runtime·추론 정책·provenance의 SHA, dataset·후보·원 보고서 SHA, 전체 분모, 위치 지표, 검증 제품군과 학습 중복이 포함된다. `release_qualified=False`, `factory_qualified=False`, `confidence=None`을 유지한다.

```python
from mnc_harness.qualification import assess_comparison_development

# result_pin, candidate_pin은 컨트롤러가 고정한 FilePin이다.
# dataset은 명시 잠정 개발 정책으로 읽은 frozen DevelopmentDataset이다.
assessment = assess_comparison_development(
    result_pin, candidate_pin, dataset, view="clean_native_policy",
)
```

## 배포 계약 준비 진단

`release_diagnostics`는 배포 활성화 함수가 아니다. 다음 자료를 정확히 연결할 수 있는지를 내부 pending reason으로 반환한다.

1. `ReleaseModel` 하나: 모델 ID/version·체크포인트, JSON runtime·추론 정책·provenance와 각각의 SHA
2. 명시적인 유한 제품군 coverage: wildcard·전체 제품군·미지정 범위 금지
3. 서로 다른 `calibration_validation`과 `final_test` 역할 자료: 원 역할, 모델/runtime/정책 binding, 회원·분모·fingerprint, 완주, tuning 여부, 실물 정체 검증
4. 모든 회원의 원 이미지 SHA와 복호 픽셀 SHA를 아우르는 신뢰된 `ExposureAudit`
5. 기존 `CalibrationProof` 및 `CalibrationRegistry`가 검증하는 고정된 보정 보고서

역할 이름만 final로 바꿔도 byte 또는 decoded-pixel의 과거 학습·모델 선택·기준 선택·보정·시험 노출이 있으면 차단한다. 노출 감사를 완료했다고 표시했어도 회원별 이력이 없으면 미확인으로 남긴다. CAL/FINAL 사이 같은 바이트나 픽셀이 있거나, 이미 시험으로 개선한 자료를 새 시험으로 쓰는 경우도 차단한다. 별도 자료가 없으면 내부 사유를 반환하며 운영 화면에 '신뢰도0%'나 '근거 없음' 항목을 만들지 않는다.

보정 보고서에는 기존 Registry 필드 외에도 정확한 `model_binding`, 회원 `split_fingerprint`·`sample_count` 연결이 필요하다. 기존 Registry를 느슨하게 바꾸거나 새 확률값을 생성하지 않는다. FINAL 보고서는 전체 분모와 strict 지표 검사도 거친다.

현재 `ModelRegistration`은 `role="candidate"`만 허용한다. 따라서 자료 계약이 모두 준비돼도 반환값은 `release_contract_ready=True`, **`release_qualified=False`**이며 `production_model_registration_unavailable`이 남는다. 이는 자료 연결 준비 상태일 뿐 통계적 보정 품질·현장 승인·회사 전체 제품 검증을 대신하지 않는다. 이 모듈은 기존 애플리케이션의 생산 등록 제한을 우회하지 않는다.

## 현재 실행 근거

`qa-output/rtdetr-development-qualification-2026-10-16-v3.json`은 보존한 실제 R18 배치 원시 출력·정리 영수증·GT를 읽어 재계산한 내부 결과다. 새 모델 실행은 시작하지 않았다.

| 범위 | 불량 검출 | 정상 오탐 | 개발 목표 | 배포 자격 |
| --- | --- | --- | --- | --- |
| 전체 노출 DEV175 | 49/53,92.45% | 47/122,38.52% | 미달 | 없음 |
| 공통157 | 31/35,88.57% | 47/122,38.52% | 미달 | 없음 |

전체175에는 R18의 학습 중복18장이 있다. 공통157도 미사용 시험이나 공장 전체 성능이 아니다. 실제 주력 선정은 다른 후보의 동일 계약 결과와 함께 별도로 판단한다.

검사: `tests/test_qualification.py` 합성30개, `tests/test_comparison.py` 합성16개 통과. 부정 지표·bool/NaN/무한대·분모 변경·미완주·출력/영수증 변조·회원 중복·경로 탈출·모델 교체·원 역할 이름 변경·동일 픽셀 재노출·CAL/FINAL 혼용을 검사했다. 기존 `tests/test_model_port.py`도 별도로 확인했다. 시험은 명시 합성 자료만 사용하며 모델을 import·역직렬화·실행하지 않는다.
