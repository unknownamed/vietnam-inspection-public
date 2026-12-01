# Thread 조건부 유형 API · 실제 연결 검증

2026-10-18, 원 정밀도 DINOv3-7B의 별도 Thread 개발 API v2를 실제 HTTP 검사에 연결했다. 원본 RGB PNG 2448×2048에서 검토자가 의심 영역을 명시적으로 확정하면 사방25% 문맥을 포함해 floor/ceil/clamp하고 BICUBIC512로 처리한다. 원7B의 각 patch L2→mean→L2 4096 특징에 기존 T7 Linear2 head를 적용한다. 정상 판별·자동 위치 검출·검출부터의 종단 유형 성능을 제공하는 경로는 아니다.

고정 공개 DEV의 보존 사진·원ROI 한 개로 제품 기능을 확인했다. 이는 작업자 ROI 정확도나 새 유형 평가가 아니다. 기존 DEV27/원불량14사진의 정답ROI 조건부 26/27·macro F1 0.96104를 다시 평가하지 않았다. 기존 Casting A512 API12·R18·ROI 기준 및 과거 보고서는 유지한다.

실제 job `00000000-0000-4000-8000-8719e430e713`는 연구실 GPU3/CPU8–11에서 새7B forward1회, optimizer·REF/CAL0회를 완료했다. worker66.538초·소유 부모76.750초·HTTP83.406초였다. CUDA 최대 allocated13,519,611,392B/reserved13,597,933,568B이며, 전용 RAM 한도40GiB는 실제 peak와 구분한다. 원 특징16,384B와 crop RGB SHA·유형은 정확히 일치하고 raw logit 최대 차이는5.96e-8로 사전 허용2e-6 이내였다. logit을 확률로 표시하지 않는다.

서버가 원본 사진·확정 snapshot·crop·revision을 직접 바인딩하고 요청별 실행 기록·단일 query 소유를 사용한다. 확정 전 실행 차단, 같은 확정 입력 재호출의 결과 재사용, ROI 변경 후 현재 결과 차단, 원 revision 보고서 보존을 실제 HTTP로 확인했다. 검사7개와 실제 엔진 등록도 별도 Windows Job에서 통과했다. 두 소유/GPU 종료 관측·source-post·SSH 종료 후 로컬 서버 Job 잔여0·8795 listener 종료를 확인했다.

KO/VI 보고서를 실제 브라우저에서 열어 공식 로고·원사진의 파란 점선 ROI·실제 유형·현지화된 근거명을 확인했다. 초기 작업자 화면의 언어 전환도 확인했다. 브라우저 입력부터 query 실행까지의 전 조작과 결과 패널 시각 검증은 이번 확인에 포함하지 않았다. 정상/확률/미지원 유형 거절·임의 크기 사진·독립 배포·현장 성능은 미측정이다.

첫 요청 도구는 `requests` 부재, 두 번째는 버전 치환 중 원 계약 경로 변경으로 모델 호출 전에 종료됐다. 각 실패·소스·Job 정리를 보존하고 기존 `httpx`와 원 계약 경로를 쓰는 새 요청 도구에서만 진행했다. 원 모델·환경 설치·동결 서버 소스는 변경하지 않았다. 실행 중 STOP은 우리 query 정리를 먼저 기다린 뒤 로컬 서버를 내린다. 실행 전 STOP은 닫힌 준비 영수증과 execute claim 부재를 확인한 경우에만 소유를 해제한다.

이 작업공간의 검토 등록·가중치·승인된 연구실 접속 환경을 갖춘 개발 실행 방법은 다음과 같다. Git 사본만으로 모델·환경이 설치됐다는 뜻은 아니다.

```powershell
.\.venv\Scripts\python.exe -B tools/run-thread-type-api-v2.py --source-freeze qa-output/thread-context25-query-preparation-v1/Root-source-freeze-v1.json --data-dir runtime/thread-type-api-v2/operator --port 8795
```

원 영수증은 `qa-output/thread-context25-query-preparation-v1/Root-owned-query-API-qualification-v1.json`(SHA `13b0e47a38088f697be49dccac405a136ac332af69af0b08e7635b429540c19c`)에 보존한다. 데이터·head·영수증·환경은 Git에 포함하지 않는다.


## v3 · 최근 검사와 이전 버전 복원

v3는 서버 journal의 최근 등록 50건을 등록 역순으로 읽습니다. 사진 선택 시 저장 원사진·ROI 버전·검토자 확정 상태를 복원하며, `current_result_id`가 실제 존재하고 같은 사진·ROI·확정 snapshot에 대해 서버 검증을 통과한 경우만 현재 결과로 표시합니다. 다른 revision은 “이전 결과” 보고서 링크로 구분합니다. 선택·새로고침·재열람은 query를 자동 호출하지 않습니다.

기존 데이터 폴더를 새 등록으로 다시 열고 집중검사5개·실제 엔진 등록을 확인했습니다. KO/VI 브라우저에서 이전 원사진과 ROI2 `[1080,920,1280,990]`의 복원, 미확정 상태의 분석 버튼 비활성화, 원 revision1 보고서의 원 바이트 일치를 확인했습니다. 새 query·head forward·optimizer는0회이고 과거 DEV27 유형 정확도를 다시 측정하지 않았습니다. 검증 후 로컬 Job 잔여0·8795 listener 종료·모든 source-post를 확인했습니다. 원 v1/v2 앱·engine v1·기존 등록은 수정하지 않았습니다.

새 engine v2는 현재 소스 등록을 확인하고, 명시한 과거 등록 allowlist의 원 영수증을 읽기 전용으로 검증합니다. v3 등록에는 `allowed_historical_source_registrations`의 원 등록 SHA `6e4939a9582836182f13a25666b43276099e94b8a337f0e1dcfabdd906d44e30`와 해당 원 등록 파일의 핀이 포함됩니다. 기존 결과를 새 모델 실행이나 새 판정으로 바꾸지 않습니다.

같은 기존 데이터 폴더를 유지하는 작업공간 실행 예시는 다음과 같습니다. 기존 가중치·환경·승인된 접속·검토 등록은 별도로 필요하며, Git 사본만으로 설치가 끝나지 않습니다.

```powershell
.\.venv\Scripts\python.exe -B tools/run-thread-type-api-v3.py --source-freeze qa-output/thread-context25-history-api-v1/Root-source-freeze-v1.json --data-dir runtime/thread-type-api-v2/pilot-v1 --port 8795
```

위 로컬 UI 서버 실행 구간은 별도 연구실 고정 head REF mining v2 구간과 실제로 겹쳤습니다. 이는 UI와 CPU 계산의 병행 증거이며 병렬 모델 학습이나 두 GPU 추론을 뜻하지 않습니다. 브라우저 조작부터 새 query까지의 재검증·작업자 ROI 성능·정상 판별·종단 유형·현장 자격은 이번 범위 밖입니다.

원 영수증은 `qa-output/thread-context25-history-api-v1/Root-history-API3-qualification-v1.json`(SHA `0cdb9361fba7787a2a3c835619569fd9e003bce6b41caf9746598a455ebd78d6`)에 보존합니다.
