# D-FINE 검증 기록과 제품 포트 연결

`mnc_harness/adapters/dfine.py`는 **검증된 기록 조회용** 후보 어댑터다. 새 사진 추론, 운영 배포 등록, 주력 모델 선정 또는 공장 성능 자격을 부여하지 않는다. import와 조회는 모델, 프로세스, 네트워크를 시작하지 않는다. 기존 RT-DETR `OperationalRelease`, API, 기본 백엔드, 카탈로그와 고정 평가 코드는 변경하지 않았다.

## 구현된 경로

1. 신뢰하는 애플리케이션이 `ModelRegistration(role="candidate")`와 `DfineInspectionBinding`을 명시적으로 제공한다. 평가 등록 FilePin, 실제 모델 바이트, V5 세대 포인터·커밋·사이드카, 필요한 직전 커밋을 검증한다. 원본 모델 ID·버전, 학습 바인딩, 설정, FP32 정책, 진행 카운터, 세대 파일명을 유지한다. 버전 a5f637의 불변 세대 프로토콜만 허용한다.
2. `RetainedDfineExecutor`는 명시적으로 주입한 독립 `DfineExecutionVerifier`로 기존 UUID의 실제 실행·종료 근거를 검사한다. 사진 바이트 SHA, `RGB:<width>x<height>:` 헤더를 포함한 픽셀 SHA, 크기가 모두 맞는 기록 하나만 조회한다. 다른 인코딩, 미등록 이미지, 중복 기록은 실패한다. API 업로드가 사진을 재인코딩하면 같은 픽셀이어도 이 조회에 자동 매칭하지 않는다.
3. 고정 DEV 부모의 실제 `ConcreteDfineExecutionVerifier`는 `predictions-scoring-projection.json`을 검사한다. `RetainedRawDfineVerifier`는 원본 `predictions.json`과 그 평가 사본을 각각 핀으로 읽고, 사본이 선언된 FP32 필드 8개만 제거한 것임을 증명한 뒤 기존 검증기를 호출한다. 동일한 실제 UID/PID/시작 시각/PGID와 종료 관측을 원본 결과 SHA에 연결한다. 원본과 평가 사본을 덮어쓰지 않는다.
4. `project_dfine_record`는 별도의 검증용 사본에서 FP32 필드 8개만 분리한다. 기존 평가 함수로 전체 요청, 원시 쿼리, 원본 좌표, 타일 수, global NMS, 이미지·영역 임계값을 재검사한다. **native global100**을 그대로 사용하며 common_top5나 별도 표시 상한으로 바꾸지 않는다. 다른 행의 부분 실패도 정상 결과로 만들지 않는다.
5. `AnalysisOutput`은 원본 이미지 정규화 XYWH, `origin="model"`, `defect_type="other"`만 전달한다. 실제 단일 출처 클래스 `0/surface_defect`는 기록에 보존한다. 긁힘·버·균열 같은 세부 유형, 사진 밖 원인·조치, 보정되지 않은 신뢰도를 만들지 않는다. `confidence`와 `calibration`은 `None`이다.
6. `DfineProjectionJournal`은 배타적인 새 UUID 파일에 모델·정책·런타임·세대·원본/평가 결과·실행 검증·사진·출력 SHA를 저장한다. 상태는 `projected_not_committed`다. `analyze_record`가 반환하는 `DfineRecordProjection`에 출력과 실제 저널 FilePin이 함께 있다. `analyze`는 같은 경로를 통해 출력만 반환한다. 전역 `last_receipt`는 없다.

입력의 링크, 방향 변경, 다중 프레임, RGB/크기 변경, 라벨 포함 요청, 핀 변경, 비유한 값, FP32/정책/스키마 변경, 불완전하거나 형식만 맞춘 실행·정리 근거는 분석을 반환하지 않는다. 저널 저장 실패도 분석 성공으로 반환하지 않는다. 판정 실패를 결함 없음이나 OK로 바꾸지 않는다.

## 저장소·보고서 연결

명시적인 기록 조회 화면/도구에서 다음 순서로 사용할 수 있다. 아래는 연결 순서이며 기본 API 등록 코드는 아니다. 검증기와 모든 FilePin은 신뢰하는 부모 코드가 제공해야 한다.

```python
# Actual retained raw batches and original scoring-copy pins, not new execution.
raw_verifier = RetainedRawDfineVerifier(
    registration_pin, scoring_projection_pins, verifier=independent_dev_verifier)
executor = RetainedDfineExecutor(raw_batches, verifier=raw_verifier)
adapter = DfineRecordLookupAdapter(binding, executor=executor,
    journal=DfineProjectionJournal(owned_projection_directory))

projection = adapter.analyze_record(inspection, store.image_path(inspection.id))
output = projection.output
record = store.replace_analysis(inspection.id, inspection.revision,
    output.findings, output.model_id, output.model_version)
html = render_verified_record_report(record, image_bytes,
    projection.projection_receipt, language="ko")  # vi also supported
```

`Store.replace_analysis`는 기존의 낙관적 revision 검사와 분석 이력을 사용하며 `status="analyzed"`, `review_decision="pending"`을 유지한다. 의심 영역이 없더라도 작업자 확정 OK가 아니다. 전용 보고서 함수는 사진·분석 SHA와 **바로 그 저장 revision**을 검사하고, 한국어/베트남어로 `검증된 기록 조회` 범위 문구를 반드시 넣는다. 빈 결과는 `의심 영역 미검출 · 검토 대기`로 설명한다. 신뢰도 결측은 숨겨진다. 이후 작업자 수정은 별도 검토·근거 연결이 필요하며 기존 저널로 다른 revision을 내보낼 수 없다.

현재 `AnalysisOutput`과 Store에는 실행 목적·증거 핀을 위한 필드가 없다. 따라서 저널은 Store 커밋이 독립 검증되었다는 증명이 아니며 보고서 함수도 그렇게 승격하지 않는다. 저널 상태는 저장 후에도 `projected_not_committed`로 남는다. 일반 운영 사진 분석 화면에 이 조회 어댑터를 등록하거나 새 추론으로 표시하면 안 된다.

## 다음 실제 연결 계약

`TrustedLiveDfineExecutor`는 구체적인 다음 주입 경계만 선언한다. 현재 이를 구현하거나 허용하는 등록은 없다. `readiness()`는 항상 `fresh_inference_enabled=False`, `operator_inference_ready=False`, `operational_release_ready=False`를 반환한다.

실제 운영 연결에는 다음 구현이 함께 필요하다.

- 선택된 **한 모델**과 세대, 정책, 런타임, 출처, 검증 범위를 묶은 새 typed release. 개발 목표 결과와 공장 자격은 별개로 보존한다.
- `DEV_INPUTS_ONLY` 및 고정 DEV175를 재사용하지 않는 **작업자 사진 전용 라벨 없는 요청·guardian 범위**. 정확한 사진 핀, 원본 좌표, native100 정책, 자원 제한, 취소, 실제 외부 정리와 런타임 사후 증명을 검사해야 한다.
- 실행 목적, 결과·사진·모델·정책·투영 FilePin, 예상 Store revision을 묶는 분석 토큰과 커밋 영수증. 충돌·실패·정리 불명 상태에서는 커밋 및 다음 자원을 막고 실제 관측을 보존해야 한다.
- 기존 exact-type RT-DETR `OperationalRelease`에 임의 서브클래스를 통과시키지 않는 명시적인 새 release/catalog 주입. 공개 SoliDAIR 표면 범위만 등록하며 일반 공장 제품군 지원을 가정하지 않는다.

현재 작업에서는 이 API/guardian/catalog 변경이나 실행 활성화를 하지 않았다. 보정 검증이 없는 동안 운영 신뢰도는 계속 `None`이다.

## 검증

`tests/test_dfine_inspection_adapter.py`는 공식 모델/데이터 자산 preflight만 **명시적 합성 fixture**로 대체한다. 실제 파일 SHA, V5 포인터·커밋·카운터, FP32·원시 결과·전체 요청·NMS, 독립 typed 실행 검증, 사진 바이트/픽셀, SQLite Store/revision, 한국어/베트남어 보고서는 실제 구현으로 검사한다. ML/SSH/GPU 호출은 없다. 이는 실제 D-FINE 성능 또는 운영 활성화 검증을 의미하지 않는다.
