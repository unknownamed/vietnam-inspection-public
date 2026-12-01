# MPDD native1024 검사 API v8

2026-10-17에 선정 DINOv3-7B의 별도 개발 API에서 MPDD `bracket_white` 원본1024×1024 사진 한 장을 실제 검사했다. 기준 선택·사진별 확정→서버 소유 query→KO/VI 보고서의 HTTP 흐름을 확인했다. 기존 Casting512·R18 제품과 모든 원 기록은 보존한다. 임의 제품·부분 ROI 지원이나 정확도 목표 통과를 뜻하지 않는다.

## 고정한 입력과 정책

제품 키는 `MPDD-WHITE1024-DEV`, 촬영면은 `front`, ROI는 원본1024×1024 전체 화면 한 개다. RGB identity만 사용하며 크기 변경·회전·임의 crop을 하지 않는다. 다른 사진의 정합을 자동 승인하지 않는다.

기존 MPDD의 정상 REF32 bank와 CAL64를 그대로 재사용한다. bank는131,072×4096 FP32의2GiB이고 GPU에는8192행씩 전달한다. CAL64 MAX cutoff `0.3078162670135498`을 strict `>`하는 점수만 불량이다. 새 기준 사진·버전은 작업자의 검사 영역 제안·확정에만 사용하며 정상 bank나 CAL에 편입하지 않는다. 점수는 불량 확률이 아니다.

위치 원자료는 native16픽셀 patch의64×64 의미 지도다. 화면의 양성 patch 외곽 상자는 표시용이고 원 instance GT가 아니다. 임의 mask component를 정답 bbox로 만들지 않는다. 유형·확률은 미산출 상태를 유지하고 근거 없는 문장을 추가하지 않는다. 표시 후보가200개를 넘으면 조용히 잘라내지 않고 결과 반영을 차단한다.

## 실제 HTTP 파일럿

사전 고정 규칙은 기존 MPDD 결과 순서의 첫 DEV 사진 한 장이다. 새 출력이나 오분류를 보고 선택하지 않았다. 동일 RGB의 기준 사진과 대상 사진을 등록하고 기준v1 선택→identity 제안→작업자 확정 뒤 한 번 검사했다. 확정 전 분석은 모델 attempt0회·owner 없음으로 차단됐다.

실제 연구실 job은 `00000000-0000-4000-8000-d984f4f58a9b`다. 지정 GPU2·CPU4·private MemoryHigh/Max40/40GiB에서 새1forward를 수행했고 REF/CAL 재계산·optimizer 갱신은0회다. parent wall98.250초와 HTTP 전체105.203초는 적재·보호·정리·보고서 등을 포함하며 순수 추론 속도가 아니다. 두 번의 소유/GPU 정리·source-post·SSH 종료를 확인했고 API owner도 해제됐다. 타인 작업이나 진행 중 Surface를 제어하지 않았다.

원 선택 사진과 decoded RGB SHA·정규화 특징 SHA가 같고64×64의 모든4096 raw 거리값·사진 점수·strict 판정이 기존 저장물과 일치했다. 최대 지도 오차와 점수 오차는0이다. 이는 한 사진의 제품 연결·재현 확인이며 새 독립 정확도 평가가 아니다. 기존 MPDD32의 TP10/FN6/FP0/TN16과 raw mask 위치 지표를 재추론하거나 새 결과로 바꾸지 않았다.

한국어·베트남어 보고서 HTTP 응답에 현재 원본 크기·지도·모델 근거·ROI 기준을 연결했다. Root는 실제 베트남어 조작 화면과 한국어/베트남어 보고서를 브라우저에서 확인했고 세 화면을 원 파일럿 폴더에 보존했다. 19:25:31 KST의 private Windows Job 정리에서 잔여 프로세스0개를 확인했으며 포트8790의 잔여 리스너 없음과79개 source의 종료 후 바이트 일치도 확인했다. 최종 영수증은 같은 폴더 `Root-API-browser-qualification-v8.json`, SHA `0ac7770619ce712b2eb7f4946bf65f9e0992c2cc348900901ef12a41576e3371`이다. 기준/이력·ROI 변경 무효화는 기존 v5의 검증 자산을 재사용했으며 v8에서 같은 전체 검증을 다시 완료했다고 주장하지 않는다.

파일럿 영수증은 로컬 `qa-output/mpdd_query_v1/pilot-api-v8/HTTP-pilot-v1.json`, SHA `2d7dcf4a198241052a3dacc1fd7bc66ee6b460ac6bbdf2f4902b551a0130a883`다. API·실행 source freeze는 같은 폴더 `source-freeze-v8.json`, SHA `da27a2c58b73499143a8015cab9d0ab99d9918019a84dacd408bccf2909dd60f`의79핀이다. 원 source review의12핀 중 정상 bank metadata·사진 선정2개는 QA에 보존하고 게시 source 후보는10개다. 완료된 focused27검사·JS 구문 검사는 재사용하며 추가 모델 query를 시작하지 않는다.

## 실행 범위

진입점은 `tools/mpdd_reference_api_v8_run.py`, 앱은 `mnc_harness/mpdd_reference_api_v8.py`다. 실제 소유 입력 broker·확정 gate·원 실행 영수증 검증을 통과해야 분석과 보고서를 반영한다. 기존 환경·가중치·정상 bank·QA 동결 자료가 있는 로컬 개발 경로이며 저장소 복제만으로 실행되는 독립 배포물이 아니다.

아래는 검토된 실행 형태다. 원 파일럿 서버가 실행 중이면 같은 port·store로 중복 시작하지 않는다.

```text
.venv/Scripts/python.exe -B tools/mpdd_reference_api_v8_run.py --serve --source-freeze qa-output/mpdd_query_v1/pilot-api-v8/source-freeze-v8.json --store runtime/mpdd_query_v1-api-v8 --port 8790
```

기존 최선 저장물·원 GT·노출과 검출률95%·정상 오탐률2%·검증된 원 bbox90%·지원 유형F1 .90 목표를 유지한다. 이 파일럿은 지원 범위가 제한된 실제 기능 확인이다. MPDD의 instance 위치·유형 정확도, 전 제품·공장 자격과 완성형 배포는 입증하지 않았다. 사진·지도·보고서 원본·모델·환경·자격증명은 Git에 올리지 않는다.
