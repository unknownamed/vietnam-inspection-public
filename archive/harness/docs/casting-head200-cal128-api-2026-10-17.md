# Casting 이미지 head의 실제 API·ROI·보고서 연결

2026-10-17에 선정7B의 Casting `TRAIN256 · head200 · CAL128` 이미지 판정을 **별도 개발 프로필**로 실제 API에 연결했다. 기존 R18와7B 정상참조 검사·가중치·판정·이력은 보존하며 자동 교체하지 않았다. 입력은 `CASTING512-DEV / front`의 원본 RGB512×512와 전체화면 ROI 한 개로 한정한다. 임의 크기·부분 ROI·다른 제품 지원을 검증한 결과가 아니다.

## 실제로 확인한 흐름

보존 DEV 사진 한 장의 원PNG·RGB·원래 정상보정 정책을 출력 전에 고정했다. 기준 등록·버전 선택·동일 RGB ROI 제안·명시적 확정 전에는 실행을 거절했고 새 QUERY 세션은0개였다. 확정한 원사진·inspection/ROI 차수·기준 버전·모델/정책을 묶어 실제 검사 한 번을 수행했다. 서버 요청부터 응답까지86.562초였으며 공식7B 새 forward1회·REF/CAL 재계산0회·optimizer0회다. 부모/worker의 소유·두 번의 잔여 부재·source-post·SSH 종료를 원 영수증으로 확인했다.

새 mean4096 특징16KiB는 같은 사진의 보존 특징과 SHA가 같았다. 고정CPU head의 logit은 `5.678955078125`, 정상CAL128 기준은 `-1.9374415874481201`이며 보존 점수와 오차0으로 **이미지 불량 의심**을 냈다. 점수는 불량 확률이 아니다. 이 head는 위치·세부유형·확률을 산출하지 않아 내부 결측을 유지하고 화면과 보고서에 결함 박스·빈 유형/원인 항목을 만들지 않는다. 확정 ROI만 파란 점선으로 표시한다.

같은 analyze POST를 다시 보냈을 때 동일 저장결과를 반환했고 새 QUERY는0회였다. 모델 이미지 판정과 작업자 판정을 분리해 자동 기능 검증임을 명시한 `검토 대기` 기록을 별도로 저장했다. KO/VI 보고서는 같은 판정·점수·기준·실행 SHA와 확정 ROI를 사용했다. ROI 너비를511로 바꾼 뒤 현재 결과를 무효화하고 현재 보고서를409로 차단했으며, 이전 원ROI·원결과·실행 근거는 명시적 과거 보고서로 보존했다. 과거 결과를 바뀐 ROI의 현재 판정으로 표시하지 않는다.

이 한 장은 이미 노출된 DEV의 **기능 파일럿**이다. 추가 정확도 표본이나 현장 자격이 아니다. 기존 고정 평가의 추가DEV128 TP63/FN1/FP0/TN64·원DEV32 TP16/FN0/FP0/TN16이라는 작은 이미지 count 성과와 위치·유형·전제품·미사용 FINAL·실제 공장 성능을 구분한다. [학습·보정 조건과 전후 tradeoff](casting-train256-cal128-2026-10-17.md)를 유지한다.

## 판정과 표시의 버전 경계

실제 모델·입력 broker·고정head·저널의 실행 권한은 검증한 v10의62개 source pin과 같은 store identity에 묶인다. 원 `Finding.box`·`Inspection`·`ReviewDecision` 계약은 변경하지 않았다. 기존 manual/reference store에 이 프로필의 append-only 이미지 판정과 작업자 검토 기록만 추가했다. 공개 API/보고서는 사적 실행 경로를 제거한 공통 투영을 사용하고, 재열람은 원사진·확정 이력·기준 버전·원 실행 영수증을 읽기 전용으로 검증한다.

연결 전 engine v1의 부모 영수증3필드와 검증기2필드 계약 불일치, 이전 성공의 cleanup 근거가 다음 실패에 남을 수 있는 문제를 잡았다. 원 v1을 보존하고 새 v2에서 실제 파일의 SHA/크기를 검증한 뒤 정확2필드 pin으로 넘기며 매 assess 진입 때 이전 근거를 초기화했다. 실제 GPU 시험을 반복하여 발견한 실패로 가장하지 않고 출력 전 focused 검사와 좁은 source 변경을 기록했다.

Root의 v10 실제 브라우저 검토에서 언어를 바꿀 때 과거 보고서 링크의 글자만 바뀌고 URL의 `lang=ko`가 남는 표시 오류를 확인했다. 새 v11은 같은 v10 source freeze·제품 store·JSON·판정·이력을 유지한 채 script 뒤에547바이트 표시 계층만 추가한다. 현재 언어로 과거 보고서 링크의 `lang`만 바꾸고 assessment ID·보고서 경로·실행 근거는 그대로 둔다. 표시3핀은 원 모델62핀과 별도로 등록한다. 실제 브라우저에서 언어와 과거 보고서 URL을 vi→ko→vi로 전환해 같은 assessment ID를 확인했고 새 QUERY는0개였다. v10 모델 등록 bytes를 유지했으며 로컬 server Job 잔여0과 port8791 닫힘까지 확인했다. 새 표시 검증은 실제 추론 재실행이나 새 정확도 측정이 아니다.

## 실제 실행 경로와 남은 범위

현재 코드 진입점은 `tools/run-casting-head200-image-display-api-v11.py`다. 원 v10 실행 source freeze와 새 v11 표시 freeze, **같은** `runtime/casting-head200-image-api-v10` 아래 데이터 store를 명시해 로컬 loopback으로 실행한다.

```powershell
.\.venv\Scripts\python.exe -B tools/run-casting-head200-image-display-api-v11.py --source-freeze <원-v10-freeze> --presentation-freeze <v11-표시-freeze> --data-dir <기존-v10-store> --port 8791
```

생성과 열람은 모델을 시작하지 않는다. 명시한 개선 프로필의 확정 후 검사만 소유가 확인된 QUERY1과 고정CPU head를 호출한다. `CUDA_VISIBLE_DEVICES`를 비운 API 프로세스와 별도 연구실 QUERY 실행을 구분하며 신규 모델 실행 전 현재 자원·소유·타인 보호를 확인한다. 실제 모델·환경·head/정상보정 자산과 원 검증 자료는 Git에서 제외하므로 저장소 복제만으로 실행 준비나 운영 배포가 완료되지는 않는다. 같은 완료 파일럿이나 기존 후보 비교를 다시 실행하지 않는다.

부분 ROI·다른 해상도/제품·새 위치/유형 head, 모집단 오탐률과 공장 적용은 미검증이다. 개발 성능 개선과 배포 완성은 계속 진행하되 이 기능 연결을 목표 전체 달성으로 쓰지 않는다. 평가사진 구성은 공유v2의357장 그대로여서 이번 점수/제품 연결로 사진을 재업로드하지 않는다. 원 HTTP·closed QUERY·독립 확인·KO/VI HTML은 로컬 `qa-output/casting-head200-image-api-v10/pilot-v1/`에 보존하고 Git에 올리지 않는다.
