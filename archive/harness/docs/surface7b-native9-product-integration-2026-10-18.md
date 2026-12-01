# Surface 원 해상도 검사 API·화면 연결 · 2026-10-18

보존한 DINOv3-7B GTweighted200 최선을 별도 개발 API에서 실제 검사했다. 원본 2448×2048 전체화면 ROI 하나를 확정한 뒤 native1024 타일 9개를 새로 계산해 이미지 판정·의심 위치·한국어/베트남어 보고서까지 연결했다. 기존 Casting/R18 기본 제품과 모델·정책은 교체하지 않았다.

이 검증은 노출된 Surface DEV 사진 한 장의 기능·수치 일치 확인이다. 새 DEV32 성능 평가나 현장 자격 검증이 아니다. 같은32장·불량12/정상20의 보존 성능은 TP3/FN9/FP0/TN20, 원20bbox 위치2/20·예측3·박스정밀도2/3다. 원 검출95%·정상오탐2%·위치재현율/정밀도90% 목표에는 미달한다.

## 실제 실행과 수치 일치

- 실제 HTTP 요청 1회, 새 7B forward 9회, HTTP 101.750초·worker 83.256초·원격 parent 96.687초. REF/CAL 재계산과 optimizer 갱신은 0회다.
- GPU3·CPU0–3/Torch4·private RAM 상한40GiB에서 실행했다. 우리 GPU 점유 관측은13,754MiB였고 기존 타인 프로세스 두 개는 보존했다.
- 타일별 원 RGB와 정규화 특징 SHA는 9/9 일치했다. 전체36,864 logits 최대 절대차는1.9073486328125e-6으로 사전 허용1e-5 이내였다. 원 CPU 평가 Torch3와 새 query Torch4의 차이를 보존하며 bitwise 동일이라고 쓰지 않는다.
- MAX14.635380744934082·정상CAL64 고정 cut8.82055950164795·strict `>` 판정과 전체 threshold mask가 같았다. 독립 connected-component 재계산도 원 박스 `[528,1728,560,1764]` 하나·원 patch6개와 일치했다. 유형·확률·신뢰도는 null이며 GT를 query에 넣지 않았다.

별도 상대 순위 손실 head의864지도 CPU 평가를 CPU8–11/Torch3에서 진행하는 동안 두 작업의 정확한 UID/시작시각/cwd/PGID/cgroup을 동시에 관측했다. 당시 RAM 여유87.6GB, memory/IO/CPU PSI0, GPU3 여유33,688MiB를 확인했다. CPU cgroup 실측은 약0.54GB·관측 peak0.76GB였다. 12GiB 상한을 실제 사용량으로 오해해 독립 GPU query를 막지 않았다. 두 worker의 동시 활성은 확인했지만 CPU 지도에 출력 FD 시각이 없어 엄격한 연산 중첩 초수는 미측정이다.

## 작업자·보고서 흐름

1. 기준 사진·버전과 전체화면 ROI를 선택하고 작업자가 명시적으로 확정한다. 미확정 또는 stale CAS 요청은 실제 query 없이 거부했다.
2. 서버 소유 입력 broker가 확정 원 RGB·ROI차수·모델/정책을 묶어 지정 실행기를 호출한다. 같은 revision 재호출은 원 assessment를 재사용하며 새 추론을 하지 않는다.
3. 실제 KO/VI 화면에서 파란 전체 ROI·빨간 의심 위치·판정·원 logit/cut·보고서 링크를 확인했다. 확정 영역과 결과·보고서의 revision이 일치한다.
4. ROI를 바꾸면 현재 결과·보고서를 차단한다. 원 전체화면으로 복원하고 재확정해도 이전 결과가 현재로 부활하지 않는다. 원 ROI v2 보고서는 과거 기록으로 보존했고 현재 ROI v4에서는 재검사가 필요하다.

원 로그의 점수는 불량 확률이 아니다. 유형·원인·조치를 추정해 채우지 않았다. 첫 보고서 버전에서 공식 로고 삽입이 빠진 표시 문제를 확인해 별도 표시 버전에서 보완했다. 저장된 현재/과거 KO·VI 보고서4개의 CPU 확인과 실제 과거 보고서2언어 HTTP·브라우저 확인을 마쳤다. 추가 로고 하나를 제거하면 원 HTML 바이트가 정확히 복원됐고 원 history JSON·저장소 모든 행의 논리 digest는 불변이었다. 표시 확인은 GET-only 새 owned 세션에서 수행해 수정·분석 POST를423으로 차단했다. 추가 모델/추론/SSH0이며 종료 뒤 Job잔여0·원 PID/listener 부재·8797 포트종료·source-post를 확인했다.

## 소유·종료와 실행 범위

원격 worker 자연 종료 후 두 번의 빈 소유/GPU 정리·source-post·SSH 종료를 확인했다. 화면 검증 뒤 원자적 admission drain으로 새 검사 진입을 막고 active 요청0·해당 query 종료를 확인한 다음 로컬 Windows Job을 정리했다. 원 launcher/listener PID 부재·잔여0·8797 포트 종료·source-post도 확인했다. 종료 요청과 query 생성 사이의 경합을 발견한 미실행 v1은 보존·차단하고 새 v2 경계로만 실행했다. 타인 프로세스에는 신호를 보내지 않았다.

새 제품 소스는 `mnc_harness/dino7b_surface_location_{contract,engine,api}_v1.py`, 전용 overlay와 `tools/run-dino7b_surface_location_api_v1.py`다. 기존57개 검토 소스와 별도 세션 보호 소스를 동결해 사용했다. 로컬 자산과 검토된 source-freeze가 있는 개발 환경에서 등록만 확인하는 명령은 다음과 같다.

```powershell
.venv/Scripts/python.exe -B -X utf8 tools/run-dino7b_surface_location_api_v1.py --source-freeze qa-output/surface7b-location-product-preparation-v1/Root-source-freeze-v1.json --data-dir runtime/surface-location-registration-check --check-display-only
```

이 명령은 서버·모델 추론을 시작하지 않는다. 실제 검사는 검토된 native9 소유 실행기와 admission/STOP 경계를 사용한다. 가중치·원 자산·환경·실행 영수증은 Git에 없으므로 이 소스 스냅샷만으로 독립 배포가 준비됐다고 주장하지 않는다. 임의 부분 ROI·다른 크기/제품·회전/배율 정합·종단 유형·공장 성능은 지원 검증 범위 밖이다.

## 보존 근거

- 실제 통합: `Root-actual-Surface-product-qualification-v1.json` SHA `d63e57cfb32c9120de0f57aa1a8f2d7184b8859a5bd4ea60bdf4bf41b7a36b7f`
- 독립 수치 대조: `Root-independent-query9-parity-v1.json` SHA `2e63595d12e6d9c42d74a13e4a96dab7265de1e60f92e00469f4090d5fc8d84a`
- 실제 HTTP 이력: `Root-actual-HTTP-history-qualification-v1.json` SHA `9777f230e080180dbb21cfaa92969bf6d1d1c94c8742adc17f4338a4ed8439a3`

- 공식 로고 실제 표시: `Root-actual-report-logo-qualification-v1.json` SHA `2d0b6e121a9256ca8f2d31d4af65a209ed986b62b9691fcfabfc0beb730015b8`

위 파일과 원 실행·종료·브라우저 증거는 로컬 `qa-output/surface7b-location-product-preparation-v1/`에 보존한다. 사진/GT 구성은 바뀌지 않아 공통 평가 v3 ZIP을 재업로드하지 않는다. 양자화 추가 비교는 제품 개발 완료 뒤다.
