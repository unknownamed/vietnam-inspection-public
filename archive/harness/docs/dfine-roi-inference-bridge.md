# D-FINE ROI 추론 연결: 소스 준비 상태

기존 KO/VI 화면과 업로드·ROI 저장·분석 API에 `DfineROICropEngine`을 연결한다. HTTP 요청은 모델 경로, 명령, 콜백, 등록 파일을 선택하지 못한다. 기본 실행은 서버와 모델을 시작하지 않으며, 적격 번들이 없으면 기존 분석 API는 423을 반환한다.

화면의 업로드 기본 제품군 `unspecified`를 명시적으로 허용할 수 있다. 공개 SoliDAIR DEV175/clean157의 검증 근거는 별도 필드로 유지한다. 회사 사진을 공개 데이터로 바꾸거나 브래킷 등 입력 제품군의 검증을 주장하지 않는다. 결과는 `development_review`, 일반 표면 불량 의심 영역, 결측 신뢰도, 미보정 원점수의 의미를 유지한다. 정상 확정과 공장 배포 적격성을 만들지 않는다.

모델 입력은 실제 RGB ROI PNG 바이트, 크기, 픽셀 SHA와 불투명한 `.image` 파일뿐이다. 전체 원본 사진 경로, 작업자 관찰, ROI의 불량 정답 의미를 모델 입력에 넣지 않는다. A5의 모델·FP32·타일·복원·NMS 연산은 유지하고, 모델 전용 파일에 한해 체크포인트 로딩 구간만 명시적으로 바꾼다. 점수 투영은 고정 c1 코드를 그대로 사용한다.

## 실제 사용 전 남은 증거

1. 최종 TRAIN 2520 업데이트 / 39920 committed exposures / cursor `(40, 0)`의 실제 완료·CPU 감사·정리·현재 tip 증거를 받는다. 현재 중간 체크포인트는 사용할 수 없다. TRAIN 검증 소스는 return-v2 `d3e63c2e…`; DEV 검증 소스의 최종 실행 바이트 핀은 아직 미등록이다.
2. 같은 최종 LAB 페이로드로 고정 DEV175 전체와 clean157을 평가한 실제 c1 영수증을 받는다. 개발 평가의 노출·GT·분할·성과를 보존한다.
3. 인증된 최종 원본 SHA와 같은 로컬 복사본을 고정 `runtime/dfine-roi-origin-v1/source-checkpoint.pth`에 준비한다. 이 구현은 복사·다운로드나 계정 처리를 하지 않는다.
4. 원래 두 잠금 아래 현재 최종 tip/비활성 소유를 확인하고 Root가 `windows_cuda`를 명시 선택한 뒤, 고정 `configs/dfine-roi-export-v1.json`과 그 SHA로 보호된 CPU 내보내기를 실행한다. 예: `.venv/Scripts/python.exe -B tools/run-dfine-roi-operator.py --export-model --export-plan-sha256 <검토된 SHA>`.
5. 내보내기는 `weights_only=True` CPU FD 로드, safe globals 비우기, 모든 모델 상태 키의 이름·형상·dtype·바이트 지문을 검사한다. FP32 부동소수 텐서를 변환하지 않고 정수 버퍼도 보존한다. 모델 전용 payload를 저장·재로드해 세 지문이 같아야 한다. optimizer/RNG/cursor를 넣거나 TRAIN 재개 권한을 만들지 않는다. 공식 모델이 가진 상수 캐시의 새로운 유한성 주장은 하지 않는다.
6. 서로 다른 두 아티팩트를 고정한다: 점수화한 LAB 원본과 Windows 모델 전용 파일. CPU 내보내기 실제 영수증은 이 둘의 모델 텐서 동일성을 증명한다. 새 런타임에서의 DEV 점수 동등성을 증명하지는 않는다.
7. 고정 `configs/dfine-roi-smoke-v1.json`으로 신뢰된 로컬 호출 `DfineROICropEngine.for_reviewed_native_smoke(sha)`를 사용해 실제 ROI GPU 실행 + 별도 CPU 감사를 확인한다. 이 객체의 제품 admission은 계속 차단된다. 실제 native ROI 영수증을 검증한 뒤에만 별도 최종 `configs/dfine-roi-operator-v1.json`을 제공한다.
8. 최종 번들의 SHA를 신뢰된 로컬 CLI `--serve --bundle-sha256 <SHA>`로 전달한다. readiness는 불변 번들의 최초 검증 결과와 작은 중요 파일 핀만 재확인하며, 업로드마다 DEV를 다시 채점하지 않는다.

CPU 내보내기와 ROI 실행은 기존 private Windows Job, CPU4 / Job12GiB / 호스트 여유 / GPU allocator6GiB + 물리 여유4GiB / 실제 5초 native 샘플러 / df21 CONTROL 발행을 재사용한다. 기존 공유8130 기록에서 실행 전 소유를 예약하고 실제 모든 종료·CONTROL 증거가 확인될 때만 해제한다. 정리가 불명확하거나 두 번째 단계가 영수증 없이 중단되면 소유를 남겨 다른 백엔드의 실행도 차단한다. 내보내기·추론은 최종 TRAIN tip을 진행시키거나 다시 표기하지 않는다.

## 이번 검증 범위

명시적 시험용 텐서·모델·Job만 사용하는 순수 검사 117개가 통과했다. 기존 `create_app`의 실제 multipart 업로드 → ROI 저장 → RGB crop adapter → backend dispatch 경로, 원본 c1 투영, 실제 작은 파일의 CPU 내보내기 영수증 재생, 두 단계 종료 영수증, 임시 공유 소유 기록의 CAS와 정리 불명확 차단을 포함한다. 실제 Torch·GPU·서버·SSH·원본 모델 내보내기는 실행하지 않았다. 최종 TRAIN/DEV/내보내기/native ROI 증거는 아직 없다.
