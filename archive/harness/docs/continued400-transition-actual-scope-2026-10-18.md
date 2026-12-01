# 400회 평가에서 다음 준비로 이어진 실제 전환

2026-10-18에 기존 400회 head의 CAL/DEV 864타일 평가가 자연 종료한 뒤, 메인 턴이나 예약의 추가 명령 없이 원 GT 채점과 저장 출력의 위치 오류 진단이 연속 실행됐다. 새 범용 스케줄러나 완전한 자율 개발 루프를 구현한 결과는 아니다.

실행 연결은 `mnc_harness/surface7b_continued400_transition_v1.py`, 소유 Windows Job 실행기, 저장 출력 분석기, Root의 새 v2 binding preparer로 구성한다. 검토·동결된 원 평가기와 채점기를 호출하며 원 실행을 재시작하거나 원본 소스를 변경하지 않는다. 실제 동결 목록은 `qa-output/surface7b-continued400-transition-v1/source-ready-inventory-v3.json`이고, 실행 binding SHA는 `37f28e924bcea006708df9444f22bcf7e3967c9eeca009d8f24b47f9110f6d41`다.

실제 영수증은 다음 범위를 증명한다.

- 평가 job `00000000-0000-4000-8000-66f16e08fc33`는 398.812초에 864개 새 head400 지도를 완료했다. 원 소스 동결, 두 소유 정리 검사, source-post와 SSH 종료를 확인한 뒤에만 소비했다.
- 기존 소유 CPU2/8GiB 채점기는 6.375초에 같은 CAL64 strict MAX cutoff와 DEV32·원 20 GT를 채점했다. 점수 SHA는 `9218d7ae1b3d2069248db2cf0bc8e414aefbe26e51e6e4c682e870e2acf70860`이다. TP2/FN10/FP0/TN20, 원 bbox 1/20, 예측 2개, precision 0.5다. 사전 400회 gate는 실패했으므로 보존된 200회 operating point를 유지하고 추가 연장을 하지 않는다.
- 이어 별도 준비 프로세스가 실제 시작·종료했다. 원 GT가 있는 12장에 대한 저장 지도 108개와 prediction-only component, 원 GT를 읽어 응답 면적·기존 component의 최선 IoU·면적비·16픽셀 격자 경계 차이를 계산했다. 원 20 GT 중 18개는 GT 내부에 cutoff 초과 patch 응답이 없고, 1개는 응답이 있으나 최선 component IoU가 0.5 미만이다. cutoff나 예측을 GT에 맞춰 바꾸지 않았다. 이는 exposed DEV 진단이며 7B 계열의 이론적 상한이나 새 미사용 시험 결과가 아니다.
- 전환 자체의 소유 completion은 8.078초, 내부 전환 result는 7.828초다. 각각 SHA `0eee27afb0c1b15bdd307d92d268339254eb7ae95176459a0077afc2071abdad`, `e64dfbedbafbb642591e48e6d5326979e88fe56de42e103d496b6e22c266486e`이다. Job 잔여 0과 source-post를 확인했다. 진단 SHA는 `cad2404f1311500106f15dd49997f720669eaeb9d124b6cc884c03641fd2ba88`이고, 다음 준비 completion은 `c20681bfeb837f77ddf8775ac7460ad3c361e0f962ceca94a3aa9785e5b79995`다.

첫 preparer v1은 엄격한 `require(value is True)`에 SHA 문자열을 넘겨 binding 생성 전에 실패했다. 모델·GT 작업은 0이었고, `Root-prepare-v1-failure-preserved.json`에 보존했다. Root가 새 preparer v2에서 `bool(...)`만 수정하고 inventory v3로 새 동결했다. 실패한 원본 바이트는 보존한다. 현재 동결된 연결 소스도 수정하지 않는다.

단일 consume 파일과 각 단계 claim이 중복 실행을 막는다. 단계별 시작·종료·비용은 `phase-cost-ledger-v1.jsonl` 및 개별 receipt에 남는다. STOP은 연결기의 소유 Windows Job 자식만 종료하고 관찰 중인 기존 ML parent를 종료하지 않는다. 부분 평가나 정리 실패, source 변경, 채점 실패가 있으면 다음 단계를 시작하지 않는다. 이 연결기는 실패한 ML을 자동 재시도하지 않으며, 유효 부분 산출물은 별도 검토된 missing-only 경로에서 재사용할 대상이다.

## 실제 구현 경계

| 단계 | 이번 실제 범위 |
|---|---|
| 원 평가 → 같은 GT 채점 | 기존 실행의 완료·정리 영수증을 단일 소비하고 기존 소유 채점기를 자동 호출함 |
| 오류 분석 → 다음 준비 | 새 400회 저장 출력에서 실제 위치 진단, adopt/retain 기록, 한 원인 조사 초안을 생성함 |
| 계획·코딩 agent 호출 | 기존 `CodexPlanningProvider`/`CodexCliTransport` 선택 연결 코드만 있음. 실제 provider 호출·토큰은 모두 0임 |
| 변경·예산 사전 고정 | 다음 진단 초안만 존재함. 새 과학적 변경이나 ML 예산이 자동 승인된 것은 아님 |
| 생성 코드 검증·OS 격리 | 이 Surface 후속 경로에 아직 연결·실행하지 않음 |
| 다음 학습·추론 → 재평가 | 새 준비 recipe의 실행 경로를 아직 동결·실행하지 않음 |
| 제품 채택 | 기존 최고 저장물을 덮어쓰지 않는 개발 adopt/retain 기록만 남김 |

## 다음 최소 연결점

먼저 원 TRAIN 56 GT의 선택 patch support/extent와 보존 200회·새 400회 TRAIN fitting summary를 비교하는 소유 CPU 메타데이터 audit이 필요하다. 현재 새로운 ML recipe는 준비되지 않았다. 400회 gate 실패를 추가 연장 허가로 바꾸지 않는다.

그 audit이 실제 완료·정리되면, 진단과 audit의 정확한 SHA를 근거로 기존 `CodexPlanningProvider`가 기존 read-only `CodexCliTransport`를 한 번 호출하는 연결이 다음 최소 단위다. 한 원인·한 변경 또는 필요한 추가 진단, TRAIN/REF 역할, 같은 평가, 계산량·중간 중지 조건을 구조화 proposal로 받는다. 새 scheduler나 임의 shell 명령을 추가할 필요가 없다. 요청은 한 번 소비하고 사용량·실패·정리를 기존 provider 장부에 보존한다.

기존 native 실행 파일과 package가 로컬에 존재하고 package version `0.162.1-win32-x64`는 기존 transport의 기대값과 일치한다. auth 디렉터리 존재만 확인했으며 인증 내용은 읽지 않았다. 이는 현재 인증·모델 사용 가능성이나 실제 provider 실행을 증명하지 않는다. 첫 호출의 실제 usage·cleanup receipt가 필요하다.

`CodexCandidateBuilder`는 구조화된 변경안을 반환하는 기존 경로지만, 다음 recipe가 아직 승인·고정되지 않았으므로 지금 호출할 필요가 없다. 이후 정확한 seed/허용 파일·보호 경로·원 평가 계약과 OS 격리가 연결돼야 생성 코드 검증·필요한 학습으로 넘어갈 수 있다. 그때까지 proposal은 실행 권한이 없는 데이터로 보존한다.
