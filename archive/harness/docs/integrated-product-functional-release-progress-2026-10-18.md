# 통합 제품 기능과 제출 릴리즈 진행

2026-10-18 현재, 기존 원정밀도 모델로 제품 동작을 검증하고 있다. **통합 v12 새 폴더 실행과 Surface 새 복수 ROI 연결·Team 상주 기능 검증은 통과했으며, 이 기능들을 합친 최종 릴리즈·상시 외부 공개 완료는 아니다.** 현재 새 성능 실험·양자화는 0회이며 모델·정책·평가 분모·실패와 비용을 보존한다.

## 실제 확인한 기능

| 범위 | 실제 확인 | 구분과 한계 |
|---|---|---|
| Surface·Thread 개별 다운로드 | 각 ZIP 새 폴더 해제·Setup·Start, 고정 사진 검사 각1회, KO/VI 결과·보고서 편집/저장/재열기, Stop·Restart 후 같은 저장 결과/보고서 재열람 | Surface9forward·87.531초, Thread1forward·76.235초. 재실행 재열람은 추가추론0. 기존 환경에서의 기능 확인이며 새 정확도 평가가 아님 |
| ROI·보고서 | 마우스·터치·원픽셀 수치 편집, 저장·명시 확정, Thread 영속 ROI 삭제·현재 결과 무효화·과거 보고서 보존, KO/VI 작업자 수정 차수 재열람 | UI 전용 검증은 새모델0. 원 자동 측정과 작업자 의견을 구분. 최종 KO/VI PDF 각각 A4 1페이지 렌더·시각 확인 |
| Team v1 | AMF/ANMF 자연종료 각1회. 추가 취소 시도는 실제 취소 요청에 이르지 못하고 자연종료1회 | 총3회 기능 실행. 취소 성공으로 기록하지 않으며 사설 fixture와 원 실패를 보존 |
| Team v2 | 실제 소유 PID 확인 취소·자원 폐쇄, 새 확정 후 자연종료1forward·7.109초와 KO/VI 보고서 | 취소2.094초는 자원 폐쇄이며 결과는 폐기. 취소 forward 수 미확인을0이나 정상 결과로 바꾸지 않음. AMF/ANMF 정확도 평가는 아님 |

[개별 query·보고서 원장](../qa-output/product-release-actual-v1/Root-actual-fresh-candidate-two-queries-and-reports-v1.json), [새 폴더 Stop/Restart 원장](../qa-output/product-release-actual-v1/Root-actual-two-candidate-StartStopRestart-retained-reports-v1.json), [최종 ROI·보고서 수용](../qa-output/product-release-actual-v1/Root-final-operator-UI-report-functional-acceptance-v1.json), [Team 자연종료2회](../qa-output/product-release-actual-v1/Root-Team-two-natural-functional-query-qualification-v1.json), [취소로 오인하지 않은 세 번째 자연종료](../qa-output/product-release-actual-v1/Root-Team-third-functional-attempt-natural-not-cancel-v1.json), [Team v2 취소·정상 보고서](../qa-output/product-release-actual-v1/Root-Team-manual-v2-functional-two-completion-v1.json)를 근거로 한다. 상대 QA 링크는 로컬 증거 위치이며 비공개 JSON이나 사진을 배포한다는 뜻이 아니다.

## 현재 운영과 남은 수용

기존 Surface8893·Thread8891·Team8896은 보존한다. 새 Team8897은 원 모델 상주·두 실제 요청/재적재0·활성 취소의 폐기/정리·같은 주소 재시작/보고서 복원까지 확인했다. Surface8899는 두 부위 확정과 실제 원9forward 뒤 자동 연결·R1·같은 주소 재시작 복원을 확인했다. KO/VI 인쇄 수정본은 각각 A4 한 페이지다. [새 기능의 실제 측정·한계·원 영수증](multi-roi-warm-functional-acceptance-2026-10-18.md)을 따른다. Team 저장 semantic 복수 부위·KO/VI·의견R1은 새모델0으로 별도 확인했다. 우리7B 제품용 상주 연결·Team 새 사진 query 통합·이 기능을 합친 최종 패키지와 외부 운영 자격은 남아 있다.

통합 v12 ZIP을 Chrome에서 내려받아 새 134파일 폴더에서 Setup exit0를 확인했다. Thread/Surface Start 각3.49/3.50초 exit0, 정확 Stop의 Job잔여0·포트닫힘·source-post 후 재Start 각3.41/3.42초 exit0와 저장 결과·ROI·보고서 링크 복원을 확인했다. Team attach Start/Stop/Start는 같은 기존 소유 서비스를 재사용하고 신호0이었다. 새모델0으로 기존 두 query 자격을 재사용했다. 이는 과거 단일 ROI의 보존 릴리즈 자격이다. 새 기능 통합 최종본·상시 외부 공개 완료는 아니다. v11의 API ready 뒤 바깥 Start가 기다리던 실패는 보존하고 v12의 자식 프로세스 대기 수정과 구분한다. 기존 설치된 Windows 원정밀도 backend와 관리자의 비공개 설치 등록·모델 자산이 필요하며, 환경·가중치·인증정보를 동봉하거나 새 PC 이동식/오프라인 실행을 완료했다고 하지 않는다. 이미 관리자 소유로 운영 중인 Team에 연결할 때는 신원을 확인하고 주소만 재사용하며 임의 종료하지 않는다.

외부 게이트웨이 시작은 자동 승인 검토에서 **blocked by policy**로 거절되었다. 정확히 소유한 터널을 정리했고 외부 공개 서비스는 시작하지 않았다. 로컬 전용 확인은 공개 배포 성공이 아니다. 거절을 우회하지 않는다. [차단과 안전 철회 원장](../qa-output/product-release-actual-v1/Root-public-exposure-auto-review-blocked-safe-withdrawal-v1.json)을 보존한다.

## 지원 범위와 평가 한계

- Surface는 원2448×2048 전체 ROI1·native1024 9타일의 이미지/위치 검사이며 유형·확률은 없다. 노출 DEV32(불량12/정상20)의 TP3/FN9/FP0/TN20·위치2/20·예측3·정밀도2/3을 바꾸지 않는다. 성공 예시1장이 현장 자격을 대신하지 않는다.
- Thread는 작업자가 확정한 ROI의 조건부 유형 검사다. 노출 정답ROI27에서26/27·macro F1 .961039는 별도 조건이며 자동 위치 검출부터의 전체 성능이나 임의 ROI 자격이 아니다.
- Casting API14·A512와 기존 R18 경로·원 모델/최고 결과도 보존한다. Team은 원 등록 촬영 조건과 AMF/ANMF별 원 모델/기준의 기능을 연결했으며 사설3CAD/MPDD fixture·원 사진·가중치·사설 이력을 공유하지 않는다. 공개 SoliDAIR 두 시연 사진은 기존 이용조건과 노출 이력을 유지한다.

불량검출95%·정상오탐2% 이하·IoU0.5/1:1 원 instance 위치재현율과 박스정밀도 각90%·지원유형 macro F1 .90 목표는 낮추지 않는다. 기능 수용과 성능 목표 달성·공장 자격은 별개다.

최신 [사용자 계약](current-user-operating-contract-2026-10-18.md)·AGENTS와 [계획v8](../configs/product/product-functional-completion-first-v8.plan.json)에 따라 안전 마무리→통합 제품 실제 수용→새 폴더 안정 릴리즈→외부 HTTPS 검사·보고서 수용→별도 개발본 성능 개선→최종 양자화·배포 순서로 진행한다. 유한 query와 자동 연결 일부의 성공은 전체 자율 개발순환 완료가 아니다.
