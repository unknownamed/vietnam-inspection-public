# Team12 등록 사진 촬영 안내 · 2026-10-19

기존 원정밀도 모델·판정·사진·ROI·저장 결과를 보존한 **등록 사진 표시 구성요소**의 기능 확인 기록이다. 새 모델 적재·query·TRAIN·CAL·GT 평가·양자화는0이다. 시작 전 원 Team12 모델의 ready·1load와 Surface의 resident idle을 확인했다. 촬영 안내를 모델 합불·품질 합격·결함 원인 판정으로 사용하지 않는다.

## 원 실패와 helper 수정

사전고정한 원사진·Gaussian blur96·밝기 clipping 사진 세 분기를 같은 입력과 기대값으로 확인했다. [helper2 실제 검사](../qa-output/product-capture-advisory-photo-branches-v1/owned-photo3-helper-v2/00000000-0000-4000-8000-9bcfb2f92439/completion.json)는 blur96에 필요한 윤곽 확인 안내 대신 빈 목록을 반환해 실패했다. 원 실패·입력·기대값·비용을 보존한다(SHA `0d923baec7bb2888736854cbfdf9429f1da4595bca87655e567b329e2425894c`).

helper3는 윤곽 조건의 전역 밝기 범위 대신 기존 이웃 표본의 **최대 인접 차이**를 사용한다. 밝기 안내 조건과 원 모델/CAL은 바꾸지 않았다. [같은 사진3 실제 검사](../qa-output/product-capture-advisory-photo-branches-v1/owned-photo3-helper-v3/00000000-0000-4000-8000-66f6f47db516/completion.json)는 원사진 안내 없음·blur 윤곽 확인·clipped 밝은 부분 확인이 모두 사전 기대와 일치했다(SHA `73fe20ec2bfc5af2473a3d705b0aee62ccfb272c5a2e7e5ebecd260b2c37ee0d`). [변경 두 검사 메서드](../qa-output/product-capture-advisory-v3/owned-tests-v1/00000000-0000-4000-8000-3e921c923cba/completion.json)도 실패0·오류0·skip0, Job0·source-post true로 완료했다(SHA `adcd75bce931e64f45c513bb7b45d31dffeb27b6a7a0141ec15861a47766978d`). 이는 한정 기능 입력 확인이며 실제 촬영 품질의 검출률·일반화 자격이 아니다.

## 파일 신원과 GET 종료 경계

API1은 Windows의 path/FD `ctime` 의미 차이를 직접 비교하여 유효한 같은 파일도 거절할 수 있어 [BLOCKED](../qa-output/product-capture-advisory-api-v1/independent-boundary-review-v1.json)였다. API3는 같은 API 내 전후 신원을 엄격히 유지하고 교차 join을 분리한다. encoded SHA·원 PNG/RGB·사진/ROI 문맥·최종 재확인은 보존했다. [최종 경계 검토](../qa-output/product-capture-advisory-v3/independent-final-boundary-review-v1.json)의 SHA는 `12c9fcc1cb3f5cd0d337bf2110d36b11c4df18b630c893ad56ea1fe8fe61cbb8`이다.

composition21의 새 촬영 안내 GET은 원 admission/drain에 계산되지 않아 [BLOCKED](../qa-output/Team12-capture-advisory-entry-v21/independent-composition-boundary-review-v1.json)였다(SHA `33b8d1ccb3f36c838fd5a6bd56af2db74011222ab6bde2a2544ade578eec49c9`). composition22는 정확한 안내 GET만 기존 동일 gate·strong task shield로 보낸다. 원 drain·다른 경로·모델 권한은 유지한다. [독립 HIGH 검토](../qa-output/Team12-capture-advisory-entry-v22/independent-composition-boundary-review-v1.json)는 PASS(SHA `d7f2461ad5c3811ef0146a4f1572cdff70d23509ecf5f46b390742fcb198398e`)다. [종료 경계 fixture1](../qa-output/Team12-capture-advisory-entry-v22/owned-tests-v1/00000000-0000-4000-8000-1d704e792304/completion.json)은 PASS·Job0·source-post true(SHA `1ebdb9254fd0f070fd8a318410128b3957e69fd5170466ef21489cf1520dff6b`), [등록 메타데이터 확인](../qa-output/Team12-capture-advisory-entry-v22/owned-metadata-v1/00000000-0000-4000-8000-e46ba2d6b3ce/completion.json)도 완료했다.

## 실제 KO/VI 화면과 응답 대기

Root는 이전 typed20 표시 API만 자연 drain하여 Job0·port closed·source-post를 확인했고, 빌린 원 모델은 종료하지 않았다. 새 typed22는 별도 소유의 같은 로컬 표시 경로에서 시작했다. Root가 실제 Chrome으로 [blur KO](../qa-output/Team12-capture-advisory-entry-v22/actual-blur-KO-v1.png)·[blur VI](../qa-output/Team12-capture-advisory-entry-v22/actual-blur-VI-v1.png)·[bright KO](../qa-output/Team12-capture-advisory-entry-v22/actual-bright-KO-v1.png)·[bright VI](../qa-output/Team12-capture-advisory-entry-v22/actual-bright-VI-v1.png)를 확인했다. 사진 전환 후 이전 blur 안내가 밝기 사진에 남지 않았으며, 언어 변경은 추가 안내 GET을 만들지 않았다. 미확정 상태의 원 검사 비활성도 유지했다. 정상 대조 사진도 이후 로딩을 마쳐 native1024 원사진과 비어 있고 숨겨진 안내를 실제 확인했다. [등록 사진3·KO/VI·기록 보존 실제 영수증](../qa-output/Team12-capture-advisory-entry-v22/Root-actual-capture-photo3-KOVI-and-preservation-v1.json)은 원 분석1·map1·R1이 그대로이고 새 분석/map/보고서 차수0임을 확인했다(SHA `e4543286328e47e4852cc330d790cd0b59746ea84cd4996b06bddd0adfddb565`).

관측한 안내 GET 응답은 blur28.0453초·bright20.0617초·정상 대조19.6796초였다. [bright VI DOM·성능 기록](../qa-output/Team12-capture-advisory-entry-v22/actual-bright-VI-DOM-performance-v1.json)에 같은 진입의 안내 fetch1회를 보존했다. 추가 읽기 전용 진단 GET은12초 대기 후 timeout으로 끝났으며 원 기록을 보존한다. 이것은 안내/진단 응답 대기이고 모델 query·추론 실패가 아니다. 지연 원인을 일반화하거나 안전 조건을 완화하지 않는다.

## 미완료와 다음 범위

추가 소스 조사에서 기존 JS6의 idle 상태1초 간격 status polling을 확인했고, 우리 에이전트의 이전 탭 세 개가 살아 있었다. Root는 우리 중복 탭만 닫았다. 이 조건을 기록하되 각 조건의 전체 지연 기여를 수치로 확정하지 않는다. 중복 검증 최소화 v23은 HIGH 소스 통과 뒤에도 기동하지 않았고, v24/JS7 역시 idle eligibility 공백이 있는 미기동 draft로 보존했다.

새 v25/JS8은 event-ready·singleflight와 실제 active/다른 사진 active 상태에 한정한 관측, begin 직전 fresh 확인, cancel/finally/pagehide 처리를 준비했다. 원149 source에 새4개만 추가한153핀으로 고유 guard를 유지한다. [독립 HIGH 소스 검토](../qa-output/Team12-capture-advisory-entry-v25/independent-composition-boundary-review-v1.json)는 PASS(SHA `fd0643adb12fadeb01e71207b8475fdee149bc79a0893d1c45a1b9ac74e49a63`)다. [Node 집중 fixture1 실제 영수증](../qa-output/Team12-capture-advisory-entry-v25/owned-tests-v1/00000000-0000-4000-8000-7dc780d87c61/completion.json)은 PASS·실패0·오류0·skip0, fixture0.177746초·Job0·source-post true(SHA `9a0a059c8b52a333d788adddef412649ca0fd25b5a6257722192e2e2b7e246b4`)이고, [등록 메타데이터 검사](../qa-output/Team12-capture-advisory-entry-v25/owned-metadata-v1/00000000-0000-4000-8000-b590edb4ad07/completion.json)도 완료했다.

Root는 원22 표시 API만 정확히 자연 drain하여 Job0·source-post·port closed·빌린 모델 신호0을 확인한 뒤 v25를 별도 소유로 기동했다. [v25 실제 UI·지연·보존 영수증](../qa-output/Team12-capture-advisory-entry-v25/Root-actual-UI25-advice-idle-latency-and-preservation-v1.json)의 SHA는 `33aefd0a6306562785e853141f10ae46c5760ce28b74d67249ef18f251f66a37`이다. 새 표시 API는 ready·CPU2·private Job8GiB 상한·153 source 현재 일치를 확인했다. [현재 보존 증거](../qa-output/Team12-capture-advisory-entry-v25/Root-current-preservation-v1.json)는 같은 분석1·map1·원 R1, Team12의 load1·기존 query1과 Surface idle을 확인한다. 추가 모델 신호·적재·query는0이다.

같은 등록 native1024 blur 사진에서 [v25 KO](../qa-output/Team12-capture-advisory-entry-v25/actual-blur-KO-v1.png)·[v25 VI](../qa-output/Team12-capture-advisory-entry-v25/actual-blur-VI-v1.png)를 실제 Chrome으로 확인했고 JS8 로드를 검증했다. 안내 GET1회·최초 state GET1회 이후 **42.998초의 idle 관측과 언어 변경에서 각각 추가 GET0회**였다. 기존 안내와 미확정 검사 비활성은 그대로였다. 원22의 세 사진/KO·VI 확인을 재사용하며 같은 전체 검사를 반복하지 않았다.

해당 blur 안내 응답은 이전28.0453초에서 이번10.7707초로 관측됐지만, 최초 안내 요청은 navigation 후27.0122초에 시작했다. 두 소스/UI 변경, 우리 이전 탭 정리, 통제하지 않은 호스트·asset 부하가 함께 달라졌으므로 모델 속도 개선이나 단독 원인별 성능 향상으로 해석하지 않는다. **초기 화면·촬영 안내 응답 지연은 여전히 열린 제품 사용성 한계다.** active·다른 사진·cancel 경계의 소스 fixture 통과는 새 실제 모델 검사나 변경 ROI eligibility 상호작용 완료를 뜻하지 않는다. 문서 작성자는 소스·서비스를 바꾸거나 검사를 다시 실행하지 않았다.

현재 확인은 named registered-photo 구성요소에 한정된다. **원 사진 등록 화면 통합과 변경 ROI eligibility의 실제 상호작용, S06 전체, 기능33사례, 필수 산업 유형/원인/조치의 원출처 적용성, 현재 네 제품의 안정 통합 릴리즈, 고정 HTTPS 외부 실제 추론은 미완료**다. [첫 릴리즈 완료 조건](release-operator-completion-criteria-2026-10-19.md)과 [앞선 인쇄·촬영 안내 기록](team12-print-and-capture-advisory-2026-10-19.md)을 함께 따른다. 이 부분 확인을 전체 제품 완료나 성능 개선·양자화 재개 자격으로 확대하지 않는다.
