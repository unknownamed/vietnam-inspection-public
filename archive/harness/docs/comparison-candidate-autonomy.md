# 격리 CPU 후보의 고정 비교 개발 경로

`comparison_candidate.py`와 `comparison_autonomy.py`는 기존 계획 제공자, 후보 코드 생성기, 후보 저장소, ExperimentPipeline, ResearchLoop, ResearchService를 연결한다. 원 실행기·worker·학습·자식 정리 함수는 변경하지 않았다. 새 프레임워크나 고정 D-FINE GPU 코드 수정 권한을 만들지 않는다.

모든 후보는 등록한 seed에서 작성하고, 기존 OS 격리 경계로 TRAIN만 학습한 뒤 라벨 없는 DEV 입력을 처리한다. 부모가 실제 자식 정리를 확인한 후 고정된 전체175의 정답으로 계산한다. 같은 예측에서 전체175 native/common5, 사전 고정 clean157 native/common5를 계산한다. 175장 중 하나라도 누락·오류이면 clean157 결과도 산출하지 않는다. 원본 라벨·분할·IoU0.5 최대 일대일 매칭·목표 검출률95%/정상 오탐률2%는 바꾸지 않는다.

이 worker 규약에는 영역 원점수가 없다. native는 후보가 선언한 순서와 사진 불량 boolean을 사용하고 최대100영역을 허용한다. common5는 그 순서의 첫5영역이다. 이를 `candidate_declared_order_v1`로 기록하며 D-FINE의 점수 정렬 또는 확률로 부르지 않는다. 공통 분모·정답·매칭·cap을 묶는 새 부모 평가 계약과 후보 원래 정책을 각각 지문에 넣는다. D-FINE c1 구현 SHA와 같다고 표시하지 않는다.

기존 pipeline 장부는 전체175 결과를 저장한다. 컨트롤러에는 별도 표시한 clean157/common5 투영만 전달한다. API 상태의 `comparison_scope`와 투영 파일은 두 범위를 구분한다. 다음 계획은 검증된 최근 후보의 전체175 native·clean157 native·clean157 common5 집계와 미달 영역만 8KiB 이내로 받는다. 정답별 ID·영역·원시 보고서는 계획 문맥에 넣지 않는다. 영역 순서 정책, 노출 DEV, CAL/미사용 FINAL 아님도 명시한다.

실패·완료의 중복 방지, 실제 계획/코드 생성 토큰, 미확인 사용량의 hold는 기존 장부를 그대로 사용한다. 이 CPU worker 자체에는 모델 API 토큰 계측이 적용되지 않음을 별도 근거로 기록한다. 모델 API 사용량이 불명확할 때 0으로 바꾸지 않는다. 유효하지 않은 후보 출력은 기존 후보 실패 경로로 재계획하고, 소스·격리·정리 무결성 미확인은 중단한다.

`create_comparison_development()`는 서버가 선택한 seed·binding·runtime·두 Codex transport·단일 소유 취소 scope·구현 핀을 받는 전용 조립 함수다. 기본 실행은 꺼져 있고, 실제 CancellableWslBubblewrapExecutor와 planner/codegen의 개별 CancellableCpuWorkerExecutor만 운영 graph로 받는다. 시험용 경계는 운영 factory에서 거부한다. source 또는 callback/transport/scope/binding이 바뀌면 실행을 막는다. 생성하는 ResearchService를 기존 `api.create_app(research_service=..., execution_policy=...)`에 주입할 수 있다. 기본 API·운영 화면·배포 등록은 변경하지 않았다.

검증은 새30건과 기존 취소·서비스·자율 조립 회귀를 포함한 74건, 실패·skip 0건이다. 명시적 가짜 AI와 stdlib 후보를 실제 private Windows Job 자식으로 연결한 두 회차 fixture를 포함한다. 시험용 TRAIN은2개 합성 입력이며, 고정175/157도 합성 정답 fixture다. 이 결과는 실제 모델 성능, 실제 OS 격리 ML 학습 성공, D-FINE GPU 생성 코드 실행, 운영 배포 또는 회사 제품군 검증을 뜻하지 않는다. 실제 사용은 별도 등록한 소유·OS 경계·ML bundle 및 실제 모델/계측 근거가 필요하다.
