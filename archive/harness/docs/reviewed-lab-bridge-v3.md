# 감사 리더를 등록한 개발 브리지 V3

이 브리지는 동결된 V2를 새 파일로 복사한 고정 일정 연결이다. 같은
`00000000-0000-4000-8000-9b15371571e9` 학습의 기록과 비용을 읽으며, 실행은
`run-lab-dfine-train-audited.py`와 고정 감사 프로필을 사용한다. core `1462272b…`,
guardian `ca1b7c9a…`, 모델·바인딩·자원 한도·장부 형식은 유지한다.

기존 V2 실행자는 리더 오류가 남은 원 core를 직접 실행하므로 새 일정에는
사용하지 않는다. V3의 private shim은 감사 래퍼 `e4adce22…`와 프로필
`36d85cea…`를 고정 인수로 받는다. 요청을 HTTP·AI 출력으로 확장할 수 없다.

새로 자격을 얻은 TRAIN 보고서는 `audit_reader_profile`과 wrapper, auditor,
프로필의 원 소스 핀 및 보존된 snapshot 바이트를 모두 확인한다. 과거 실패
행의 원 소스·비용은 그대로다. 이후 기존 TRAIN 분류, 실제 kernel/proc/NVML
정리 검증과 DEV 부모의 훈련 체크포인트 검사를 계속 수행한다. 로컬 Job 종료는
원격 정리 증명으로 바꾸지 않는다. active TRAIN/CPU UUID는 채택·중단하지 않고
준비 상태를 닫는다.

기존 latest DEV와 named DEV는 원 core 소스 핀과 동일 guardian·모델 바인딩을
검증하므로 감사 메타데이터를 추가해도 충돌하지 않는다. V3 브리지는 latest
DEV 부모의 TRAIN 입장에 감사 검사를 추가한다. named 입장에는 같은
`validate_training_auditor_profile` 검사를 신뢰된 호출자가 사용할 수 있다.
named 10/20/40의 frozen 전체 승인과 latest 첫·마지막 배치의 `make_batch`→전체
guardian 승인 순수 fixture로 호환성을 확인했다. 실제 모델 평가 결과가 아니다.

고정 일정은 TRAIN 완료→latest full DEV 175→기존 clean157/common5 채점까지다.
named 후보 선택이나 목표 미달 후 새 후보 생성·수정은 이 브리지의 자동 일정에
포함하지 않는다. 임의 확률·운영 승격·공장 검증을 만들지 않는다. AI 호출 없는
고정 일정의 사용량은 해당 없음으로 기록하고, AI 토큰·비용 결측은 `None`이다.

`create_reviewed_lab_continuation`, `create_reviewed_lab_development_app`과 기존
ResearchService/API 주입 계약을 새 모듈에서 제공한다. 기본 정책은 실행을
끄며, 생성자는 프로세스·SSH·ML을 시작하지 않는다. 이전 서비스 객체와 동결
소스는 변경하지 않았다. 실제 활성 controller를 다른 서비스로 대체하지 않는다.
