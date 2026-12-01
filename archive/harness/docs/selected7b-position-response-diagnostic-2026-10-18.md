# 저장 특징의 위치 응답 진단

최신 후속은 실제 완료·미채택이다. REF 정상16,384행 보강 fresh200과 같은864/원GT 채점에서 TP2/FN10/FP0/TN20·위치1/20·예측4·정밀도1/4로 사전 gate를 실패해 GTweighted200 최선을 유지한다. [실제 보강·유한 자동 연결·영수증](surface7b-controlled-REFnormal-append-2026-10-18.md). 아래 진단과 보호중단 문장은 당시 기록으로 보존한다.

2026-10-18, 7B 내 Surface 최선 GTweighted200과 미채택 nativeAug200 head를 같은 원 TRAIN/REF33,259행·native1,838행에 적용했다. 로컬 CPU1/전용 Windows Job4GiB에서4.218초, 특징575,029,248B를 한 번 읽고70,194 row-head views/140calls를 완료했다. 새7B·optimizer·CAL/DEV 추론은0이다. 원80재사용 특징과 같은 head 응답은 bit 단위로 일치했고 기존 fitting 수량·극값의 차이는0이었다. source-post·잔여0을 확인했다.

기존 최선 head는 원양성2795행 모두 logit0을 넘고49/56GT가 기존 CALcut을 넘었다. native 양성은1544/1838행이0을 넘고38/56GT가 cut을 넘었다. nativeAug는 native1838행 모두0을 넘도록 fitting이 개선됐지만 CALcut이8.82056에서13.03022로 높아져 native GT cut 초과는38/56으로 같았고 원 GT는49→33/56으로 줄었다. 이 수치는 TRAIN fitting 진단이며 새 위치 정확도가 아니다. 같은 양성 확대를 연장할 근거가 되지 않는다.

기존 최선에서 REF 사진별 선택512행의 최대 점수 중앙값은−2.72/전체최대0.473, 보존 CAL64 사진 최대의 중앙값2.15/전체최대8.82, DEV 정상20장의 최대 중앙값2.81/전체최대6.20이었다. REF bank 자체도 원9native tile의 특징 중4096행/사진을 담고 현재512행은 그 부분집합이다. 따라서 sampling·사진 분포 차이를 관찰했으며 resize 차이나 잘못된 정규화가 원인이라고 확정하지 않는다. CAL/DEV 전체 patch 분포는 새로 읽거나 계산하지 않았다.

다음 검토 원인은 현재 residual head가 놓친 REF 정상 꼬리 하나다. 원 TRAIN/REF와 실패한 기존 선별을 보존한 상태에서, 기존 bank의 원선택 밖 행을 먼저 측정하고 과거 실패 append에도 없던 새 고응답 정상행이 확인될 때만 한정 학습을 준비한다. CAL/DEV 점수·cut을 mining 선택에 쓰지 않는다. 준비 문구나 mining을 실제 head 학습으로 세지 않는다.

원 결과는 `qa-output/surface7b-position-response-diagnostic-v1/owned-diagnostic-completion-v1.json`과 `outputs-v1`에 보존한다. Surface DEV32/원20GT의 보존7B 최선 TP3/FN9/FP0/TN20·위치2/20·박스정밀도2/3 및 원 목표는 그대로다. 원 R18product1000의 같은32장 TP12/FN0/FP4/TN16·위치13/20·예측55도 유지하며 서로 다른 학습·보정·입력·표시 정책을 하나의 순위 점수로 평균하지 않는다.


## REF 미사용 정상행 mining · 두 보호 중단

첫 v1은 guardian과 worker가 같은 CPU8을 사용했고 host CPU PSI some avg10이21.22로 기존 한도20을 넘자31.516초에 우리 작업부터 중단했습니다. 글로벌 압력만으로 다른 사용자에게 실제 영향이 있었다거나 quota가 원인이라고 확정하지 않습니다. 원 실패·비용·부분 결과와 두 정리 관측·source-post·SSH 종료를 보존했습니다.

v2는 guardian CPU9/worker CPU8·Torch1로 두 CPU 경로만 분리하고 원 보호 한도를 유지했습니다. CPU PSI 최대는0.77이었으나 IO full avg10이1.23으로 기존 한도1을 넘어33.547초에 다시 우리 작업부터 중단했습니다. 부분 기록28장에 대해 원자 봉인된 완료 하한196 head calls·100,352 rowviews·선택 특징234,881,024B를 보존했습니다. 이는 실패한 전체 시도의 총 호출수나 총 읽기량이 아닙니다. 전체 실제 호출수는 미확정이며, 부분 선택의 재사용 자격도 완전한 원 bank SHA/행·순위 검증과 구분합니다.

이 두 영수증 시점의 마지막4장은 아직 실행하지 않았습니다. 준비 중인 tail 코드나 부분 mining을 성공 완료·새 학습으로 기록하지 않습니다. 새7B·head 학습·optimizer는0이고 현재7B 최선·GT·cut·목표를 바꾸지 않았습니다. 원 v1 영수증 `00000000-0000-4000-8000-cdb79f76e545.json`(SHA `12ab82e5b93b1be705978c6500956e88fd7539fbf10674a91e832b7de79003ba`)과 v2 `00000000-0000-4000-8000-aaf637b26eca.json`(SHA `f60f6c91757b031c62c25342836fe6b3ce5b830dea7634d837a6e6f32b6bc35c`)은 각각 `qa-output/surface7b-residual-REF-unseen-mining-v1/`, `qa-output/surface7b-residual-REF-unseen-mining-v2/`에 보존합니다.


## REF 보강 후속 · 닫힌 실제 결과

마지막4장의 worker는12.339초/28calls로 완료했지만 guardian 종료 quiet window가2개로 원 최소3에 미달해 parent exit1을 보존했다. 두 empty owned audits/source-post/SSH 종료 뒤 별도 모델·SSH0 메타데이터 보충 검증으로 old28+tail4를 결합했다. 총32장/16,384선택행·사전 novel 정의7행이며 원 실패의 전체 실제호출수 unknown을 새로 확정하지 않았다. 실제 보호 전송은 선택 compact256MiB뿐이며 원2GiB bank 전송0이다.

원33,259행/GT가중·통계에 이 정상16,384행만 추가한 fresh200은43.750초/9,928,600 optimization views였다. 같은864평가431.468초→두정리→원GT CPU채점6.672초→gate에서 TP2/FN10/FP0/TN20·위치1/20·예측4·정밀도1/4·AUROC0.8, CAL64 MAX9.381342887878418 strict `>`다. TP/위치/정밀도 사전 gate 실패로 미채택·같은 설정 연장/재평가/cut sweep 중단이며 보존 최선3/9/0/20·위치2/20·정밀도2/3을 유지한다. 개선 실패가 특정 TRAIN 원인을 확정한 것은 아니다.

사전 동결 fresh200→닫힌 바인딩→평가 준비/실행→정리→채점→판단은 Root 후속 턴/heartbeat 없이488.140초·exit0·로컬Job0/source-post로 완료했다. 이 유한 연결과 새로운 오류분석/planning/coding/다음 새ML의 전체 자율 개발 순환을 구분한다. 같은 실패 실험을 반복하지 않으며 다음 한 원인 레시피는 저장 결과에 근거해 검토한다. 기존 API3·다른 제품·공유 ZIP·원GT/목표·실패/비용은 유지한다.
