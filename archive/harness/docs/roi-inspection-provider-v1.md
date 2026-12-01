# 모델 교체 가능한 ROI 검사 연결

사진 등록, 품번·방향 프리셋, 복수 수동 ROI, 원본 좌표 편집은 기존 수동 검사 화면을 그대로 사용한다. 새 API는 제공자의 등록 상태에 따라 영역 검사, 의심 위치 표시, 작업자 선택 검토, 한국어·베트남어 보고서를 연결한다. 최종 모델 선정은 이 인터페이스의 선행 조건이 아니다.

`mnc_harness.roi_inspection_api.create_app(data_dir, backend=...)`에 애플리케이션이 검토한 `OwnedROIBackend`를 전달한다. HTTP 요청이나 모델 메타데이터만으로 제공자를 등록할 수 없다. 기본값 `backend=None`은 분석 423을 반환한다. 테스트용 제공자는 명시적 `allow_test_fixtures=True`가 있어야 사용할 수 있으며 실제 모델 실행 근거로 취급하지 않는다.

구체적인 `RegisteredROICropAdapter`는 소유 실행기 `OwnedROICropEngine`과 Store의 이미지 경로 resolver를 연결한다. 원본 PNG byte SHA와 decoded RGB pixel SHA를 검증한 후 저장된 ROI마다 패딩 없는 원본 RGB crop을 만든다. 실행기에는 원본 전체 사진 경로 대신 불변 crop PNG 바이트·해시·원본 영역을 전달한다. 합계 crop은 2천만 픽셀·encoded 64 MiB로 제한한다. 모델별 resize는 실행기가 선언한 패딩 없는 affine 정책으로만 허용하며, 결과는 원본 사진 좌표로 환산해 ROI 경계 안에 제한한다.

실제 실행기는 다음을 책임지는 검토된 코드여야 한다.

- `admission()`은 해당 ROI 역할·제품군·방향·모델·catalog·policy에 대한 실제 등록 검증을 실행하고 `VerifiedROIAdmission`을 반환한다. 개발 검토와 검증된 pilot 범위를 구분한다. pilot의 공개 성능·ROI 검증 조건은 해당 모델의 등록 검증기가 강제해야 한다.
- `execute()`는 crop 입력만 자신의 격리된 runtime에 전달하고, 공통 자원 잠금·취소·종료·잔여 점유 확인을 수행하며 원시 영수증을 보존한다.
- `verify()`는 보존된 입력·예측·소스·실행 영수증과 실제 정리를 독립 검증해 `VerifiedROIExecution`을 반환한다. 전체 사진 결과를 ROI 결과로 바꾸어 붙이면 안 된다. 검증 경로에서 추론을 다시 실행하지 않는다.
- 실패 후 정리는 `verify_failure()`의 검증된 영수증으로만 확인한다. 확인할 수 없으면 Store의 실행 owner를 남겨 후속 실행을 보류한다.

기존 `LocalModelProvider`는 2448×2048 전체 사진 역할만 검증되어 있어 이 인터페이스에 직접 연결하지 않았다. D-FINE이나 PatchCore의 현재 성능 또는 ROI 성능을 새로 주장하지 않는다. 실제 호환 모델 등록은 후속 작업이며, 생성 코드의 임의 GPU 실행을 허용하는 연결도 없다.

요청은 Store identity, inspection revision, 원본 encoded/pixel SHA, 품번·제품군·방향, ROI version·SHA·원본 영역, 모델/catalog/policy와 제공자 등록 SHA를 고정한다. 제공자 입장 검증을 자원 사용 전후에 실행한다. 영수증 검증 후에도 사진·ROI·품번·모델이 같을 때만 단일 SQLite transaction으로 findings·revision·이력을 저장한다. ROI나 사진이 바뀐 오래된 결과는 저장·검토·보고할 수 없다.

화면에서는 파란 점선 ROI와 빨간 의심 위치를 구분한다. 작업자는 모델 의심 위치를 선택·제외하고 NG/OK/보류를 저장할 수 있다. 검토는 모델 근거를 조작하거나 새 신뢰도를 만들지 않는다. 새 ROI 편집이나 수동 관찰 저장은 이전 모델 결과를 현재 결과에서 제외하고 이력을 보존한다. 보고서는 실제 영수증을 다시 검증하고 해당 revision·ROI를 표시한다. 미보정 confidence는 계속 `None`이며 공장 전체 검증·최종 선정으로 표시하지 않는다.

선택적 Root 미리보기:

```powershell
.venv/Scripts/python.exe -B tools/run-roi-inspection-operator.py --serve --port 8767 --data-dir runtime/operator-roi-ui-review-v1
```

기본 실행은 서버와 모델을 시작하지 않는다. 원래 수동 ROI HTML/CSS/JS를 수정하지 않고 새 API가 짧은 JS overlay를 같은 module 범위에 합성한다. 기존 동결 실행기, 평가 계약, 원본 프로젝트는 변경하지 않았다.

검사: 신규 26건과 기존 품번·프리셋 제품 흐름 6건, 합계 32건 통과. 모든 제공자·영수증은 명시적 시험용이다. 실제 crop 바이트 생성과 원본 좌표 환산, stale ROI/image/model, 영수증 오류, unknown cleanup 보류, 원자 저장, 한국어·베트남어 보고서를 검증했다. 결합 JS는 Node 구문 검사만 수행했고 서버·모델·GPU·SSH는 시작하지 않았다.

## 위치와 실행 출처 상세

각 모델 의심 위치의 `위치·실행 출처`를 열면 원본 좌표, 해당 ROI 확대, 모델과 적용 범위, 검증된 실행 기록을 볼 수 있다. 확대 이미지는 같은 revision의 실제 원본 바이트와 ROI를 다시 확인하는 읽기 전용 경로를 사용한다. ROI·이미지·모델 또는 영수증이 달라지면 상세·확대·보고서가 거부된다. 실행 기록에는 내부 경로나 원시 영수증 전체를 노출하지 않는다.

이 정보는 결과가 어디서 실행됐는지 보여 주는 출처다. 결함 원인 설명이나 판정 근거로 승격하지 않는다. 현재 제공자 계약에 검증된 외부 참조가 없으므로 자료 링크·원인 후보·조치·신뢰도를 만들어 표시하지 않는다. 보고서도 이 구역을 `실행 출처`로 구분한다.

작업자가 제외한 위치는 저장·새로고침 뒤에도 미선택 상태를 유지한다. 실행 결과 정체성과 저장된 검토 ID로 선택을 복원하며, inspection revision만 바뀌었다고 모두 재선택하지 않는다. 현재의 동일한 검증 결과라면 작업자가 선택을 수정할 수 있고 이때 새 추론은 실행하지 않는다. 이전 분석·검토 이력은 남긴다.

후속 집중 검사 8건과 기존 제공자 경계 26건, 합계 34건을 확인했다. API의 실제 저장 응답과 원본 좌표·stale 경계, 실제 JS 선택 상태 함수의 저장/재로딩을 명시적 시험용 제공자로 검증했다. 실제 모델·서비스 실행이나 시각적 화면 검수는 수행하지 않았다. 이전 32건 소스는 SHA별 `qa-output/roi-inspection-provider-v1/source-retention`에 보존했고 이전 readiness JSON은 변경하지 않았다.
