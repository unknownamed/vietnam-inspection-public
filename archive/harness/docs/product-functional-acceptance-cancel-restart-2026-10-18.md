# 실제 검사 취소·연속 검사·재시작 검증

2026-10-18. 기존 원 정밀도 모델로 제출용 제품의 동작을 검증했다. 새 학습·REF/CAL 계산·정책 선택·GT 성능 재채점은 하지 않았다. 아래 결과는 기능 검증이며 전체 제출 제품 완료나 현장 성능 자격이 아니다.

| 경로 | 실제 확인 | 실행 범위 |
|---|---|---|
| Thread 조건부 유형 | 명시 취소·소유/GPU 정리 후 결과 미저장, ROI 수정·재확정·재검사, 사진별 결과 분리, KO/VI 보고서, 변경 무효화·과거 이력, 종료/재실행·수동 연결 복구 | 원 정밀도7B/context25·기존 T7·작업자 확정 의심 ROI |
| Casting 이미지 판정 | 명시 취소·소유/GPU 정리 후 결과 미저장, 다른 사진의 수동 ROI 그리기·원본 픽셀 숫자 저장·명시 확정·실제 검사, 사진별 결과 분리, KO/VI 보고서, 종료/재실행·수동 연결 복구 | 원 정밀도7B+A512·원본512×512 전체화면 ROI1개 |

Thread의 정상 완료 두 query는 각각1forward였다. Casting의 새 정상 query는1forward·80.375초였으며 원 head·CAL128 MAX cut `-2.891763687133789`·strict `>`를 유지했다. Casting 위치·유형·확률은 null이다. 기존 Casting API12/14의 ROI 변경 무효화·원 차수 보고서 검증을 재사용했다.

Casting 기능 실행은 연구실 지정 GPU3·CPU8–11·private RAM40GiB에서 보호 실행기를 사용했다. 직전 관측은 가용 RAM 약88.2GB·GPU 여유33,688MiB·memory PSI full0이었다. 이는 당시 입장 관측이며 현재 자원이나 독점 사용을 뜻하지 않는다. 로컬 서버는 독립 Windows Job의 CPU2·8GiB·loopback으로 실행했다. 자연 종료 뒤 두 소유/runtime 감사·source-post·SSH 종료, 로컬 active HTTP0·controller idle·Job 잔여0·listener 종료를 확인했다. GET 전용 재시작에서는 새 모델 호출 없이 사진·결과·KO/VI 보고서 원문 바이트를 복원했다.

취소는 정상 추론 완료와 구분한다. 원 부모의 `owned_STOP_requested` 실패 상태, runtime false/null과 호출 수 미확인은 보존했다. 별도의 정확한 자원 폐쇄 증거로 재검사 가능 여부만 판단하며 취소 결과를 저장·재사용하거나 성능0으로 채점하지 않는다. HTTP Abort를 원격 취소로 취급하지 않는다.

실행 전 독립 검토에서 Casting이 사용하지 않는 Thread의 execute-once 표식 부재를 종료 증거로 쓰는 오류를 발견했다. 미실행 v2를 보존하고 v3에서 그 분기만 제거했다. 최종 보고서가 없으면 pending을 유지하며 원 부모/spec·두 자원 감사·source-post·SSH와 최종 HTTP/controller 유휴 조건을 확인한다.

현재 코드 진입점은 Thread의 `profiles/reviewed-product-session-v7/`과 Casting의 `profiles/reviewed-casting-product-session-v1/run-owned-casting-session-v3.py`다. 두 경로는 정확한 비공개 등록·외부 모델 자산이 필요한 검증 환경용 진입점이다. 소스 복제만으로 설치·다운로드용 제출 패키지가 완성된 것은 아니다. 실제 원 영수증과 소유 인덱스는 로컬 continuation-state에서 관리하고 사진·예측 원문·가중치·환경은 Git에 게시하지 않는다.

다음은 검토된 선택형 ROI/보고서 편집 계층의 실제 화면 검증, Surface 제출 실행 경로, KO/VI 배치·간격·터치/숫자 조작과 보고서 수정·저장·재열람·출력, 새 폴더 다운로드 실행 검증이다. 안정 제출 버전을 보존한 뒤 별도 개발 버전에서 성능 개선을 재개한다. [현재 사용자 계약](current-user-operating-contract-2026-10-18.md)과 [기능·제출 완료 계획](../configs/product/product-functional-completion-first-v2.plan.json)을 따른다.
