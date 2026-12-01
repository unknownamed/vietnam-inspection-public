# Team12 저장 R1 인쇄와 촬영 안내 · 2026-10-19

기존 Team12 분석·map·저장 R1을 재사용한 인쇄 수정과 촬영 안내의 고정 기능 검사를 구분한다. 이번 인쇄 확인의 새 모델 적재·query·TRAIN·CAL은0이다. 원7B Surface087과 Team12 모델은 Root 관측에서 ready를 유지했다. 아래 부분 통과는 전체 제품·산업 수용·P03/S06 완료를 뜻하지 않는다.

## 저장 R1 인쇄: 실제 PDF 확인

v20의 의미 변경은 인쇄 전용 마지막 저장 의견 구역과 그 마지막 문단의 `margin-bottom:0`뿐이다. 글꼴·줄높이·본문·사진/SVG·페이지 크기·원 R1·언어/현재/이력 검증은 유지했다. 새 CLI/owner는 해당 버전의 포인터만 연결한다. [독립 HIGH 소스 검토](../qa-output/Team12-named-ROI-entry-v20/independent-print-tail-delta-review-v1.json)는 PASS·blocker0이며 SHA는 `80aee9750aa9ac919c61e4a890c2ebd051da69cc4f6e861d271e7850d1506831`이다. 소스 검토 자체와 이후 실제 인쇄를 별개로 기록한다.

| 기존 R1 PDF | 실제 파일 크기 | 페이지·추출 문자 수 | SHA-256 |
|---|---:|---|---|
| [KO](../qa-output/Team12-named-ROI-entry-v20/current-R1-KO-print-tail-v20.pdf) | 1,840,101B | 1쪽·596자 | `be5e376de8a320cae7d85c7a21b2efa460d77997951b21d96cc8c99d7df56208` |
| [VI](../qa-output/Team12-named-ROI-entry-v20/current-R1-VI-print-tail-v20.pdf) | 1,851,487B | 2쪽·873자/237자 | `b776477df43a720b58abe1ac83aeffe9f2ed2d13bb48bb4347a9800769cb1612` |

파일 크기·SHA는 문서 작성 시 실제 파일과 대조했다. 페이지·문자 수와 잘림/빈 페이지0 판정은 Root의 실제 PDF 확인 기록을 따른다. Root는 [KO 1쪽](../qa-output/Team12-named-ROI-entry-v20/KO-page-1.png), [VI 1쪽](../qa-output/Team12-named-ROI-entry-v20/VI-page-1.png), [VI 2쪽](../qa-output/Team12-named-ROI-entry-v20/VI-page-2.png)을 직접 시각 확인했다. VI의 내용 있는 두 번째 페이지를 제거하거나 한 페이지로 강제하지 않았다. 원문·원 R1·이전 실패 PDF와 비교 자료는 보존한다. 이 문서 작성자는 PDF/브라우저 검사를 다시 실행하지 않았다.

전환에서는 typed19 API만 정확한 END로 종료했다. [원 종료 영수증](../runtime/Team8-named-ROI-local-owner-v1/00000000-0000-4000-8000-4dcc60b5f198/completion.json)은 Job0·port closed·source-post true·borrowed model 신호0이다. typed20은 같은8905에서 새 owner `6a03a728…`/listener31476, private CPU2·8GiB 상한, parent47177로 시작했다. [새 API ready](../runtime/Team8-named-ROI-local-owner-v1/00000000-0000-4000-8000-0aa687420b30/ready.json)는 이 API의 준비 증거이며 모델 새 적재 증거가 아니다.

브라우저 reload의30초 CUA 재연결 실패는 보존했고, 같은 Chrome의 기존 R1 GET으로 다시 연결했다. 이를 원 모델 계산 실패로 바꾸지 않는다. **Native OS 인쇄 미리보기는 미검증이며 P03 전체 통과가 아니다.**

## 촬영 안내: 실패 보존과 최소 수정

[첫 릴리즈 조건 S06](../configs/product/release-operator-completion-criteria-v2.json)은 사진 등록 단계에서 사전고정 입력·기준으로 심한 흐림/과다노출 안내를 확인하도록 요구한다. 모델 합불·CAL·정책은 바꾸지 않고 반사나 결함 원인을 추정하지 않는다.

v1의 [실제 격리 CPU2 검사](../qa-output/product-capture-advisory-v1/owned-tests-v1/00000000-0000-4000-8000-1d02097ec0f4/completion.json)는 5검사·실패1·오류0·skip0으로 종료했다. `highlight` 고정 입력의 기대값 `[]`에 `check_contours`가 나와 실패했다. 이 최초 실행은 전체 PASS로 소급하지 않는다. JS의 Node 가짜 DOM 검사는 같은 실행에서 통과했고 원 소스·입력·기대값·실패·비용을 보존했다.

v2는 `weak_contours`에 기존 밝기 범위 조건 `high-low<=12`만 추가했다. 새 임계값 탐색 없이 고대비 highlight를 약한 윤곽으로 안내하는 분기를 줄였고, fixture/기대값은 바꾸지 않았다. [독립 단일 조건 검토](../qa-output/product-capture-advisory-v2/independent-delta-review-v1.json)는 PASS다. [v2 실제 영수증](../qa-output/product-capture-advisory-v2/owned-tests-v1/00000000-0000-4000-8000-05f112371948/completion.json)의 SHA는 `32535335877a8e32c5d49fa50621d8b361723b9d93949838facdc70796ff603c`이다.

v2 helper4검사는 실패0·오류0·skip0, fixture0.0124092초로 완료했다. 실제 private Job은 CPU2·8GiB, 종료 잔여0·source-post true다. 변경 없는 v1 JS의 Node PASS는 재사용했으며 새 Node 검사를 반복하지 않았다. 모델·HTTP·GPU·앱 실행은0이다.

현재 helper는 호출자가 이미 검증한 등록 PNG의 원 decoded RGB를 읽는 희소 표본 휴리스틱이다. 실제 흐림/과다노출 검출률·산업 촬영 적합성이나 정상 판정을 보장하지 않는다. 내부 수치·확률·모델 결함 판정으로 표시하지 않으며, 신뢰할 원 decoder/사진 신원과 화면 전환 시 이전 안내 제거가 여전히 필요하다. **서버·기존 사진 등록 화면 통합, 실제 KO/VI 촬영 사례 및 S06은 미완료다.**

## 남은 릴리즈 범위

필수 산업 유형·원출처 적용성·원인/조치 근거, 현재 네 제품의 통합 안정 릴리즈와 외부 실제 추론은 미완료다. [현재 운영 계약](current-user-operating-contract-2026-10-18.md)과 [실제 완료 조건](release-operator-completion-criteria-2026-10-19.md)을 유지한다. 인쇄의 빈 꼬리 페이지 수정 및 폐쇄된 기능 fixture 통과를 전체 제품 완료나 새 성능·양자화 재개 자격으로 확대하지 않는다.
