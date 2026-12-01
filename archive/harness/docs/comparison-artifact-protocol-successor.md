# 같은 원장을 유지하는 산출물 계약 후속 버전

세 번째 실제 후보는 학습 단계에서 `candidate_interface_invalid`로 종료됐다. 생성 소스는 `prerequisite.json`, `postprocess.pt`, `postprocess.json`을 만들지만 두 파일만 반환했다. 동결 작업자의 `_artifact_files`는 출력 폴더의 전체 파일 집합과 반환 집합이 같아야 한다. 작은 파일을 사용한 순수 검사가 이 위반을 재현한다. 실제 학습 메타데이터·체크포인트·DEV 결과는 남지 않았으므로 업데이트 수나 성능을 추정하지 않는다. 세 번째 비용 44,455토큰과 누적 142,806토큰을 보존한다.

기존 `coding.py:190`의 생성 지침은 평가·데이터·보안 경계를 설명하지만 이 파일 반환 계약은 설명하지 않는다. 다음 계획에는 `planning.py:223`을 통해 일반 실패 코드가 들어간다. `comparison_cache_autonomy.py:188`은 마지막 성공한 두 번째 후보의 성능과 이후 실패 수만 추가한다. 누락 파일의 구체적 설명은 기존 경로에 없다.

새 `candidate_artifact_protocol.py`는 코드 생성 요청에 전체 산출물 반환 규칙과 누락 사례를 추가한다. 기존 지침·JSON 값·스키마는 삭제하지 않는다. 고정 seed/source를 가변 method 앞에 배치한다. 원래 두 요청의 공통 접두부는 817바이트, 같은 값의 재배치 접두부는 11,169바이트였다. 실제 토큰 절감이나 캐시 적중은 검증되지 않았다. 추론 설정과 모델 선택은 바꾸지 않는다.

`comparison_artifact_successor.py`는 핀으로 검증한 원래 세 모듈을 별도 이름 공간에서 컴파일한다. 코드 생성은 prompt 할당 하나만 바뀐다. 애플리케이션에는 파생 builder의 정확한 클래스와 새 소스 핀을 연결한다. 실행기는 원래 등록 파일을 비교하는 한 구역만 후속 등록 추가로 바꾼다. 기동·종료·취소·격리·평가·자원 제한 코드는 그대로다. 순수 AST 검사가 이 범위를 확인한다.

동일한 root, seed, 계획 scope와 데이터·cache·runtime·평가 계약을 유지한다. 첫 세 job/planning/build/controller experiment와 여섯 usage 행의 SHA 접두부를 별도 history manifest로 고정한다. 과거 세 계획을 실제 보존 원장에서 다시 resolve하는 검사도 통과한다. 원래 `launch-registration.json`은 덮어쓰지 않고, 실행 시 후속 등록만 같은 root의 `launch-successors/<SHA>.json`에 추가한다. 실패·비용·중복 방지 장부를 초기화하지 않는다.

새 seed는 선택하지 않는다. seed나 계획 scope를 바꾸면 원래 `ComparisonRunner._verified`의 baseline 검사와 `CodexPlanningProvider.resolve`의 과거 scope 검사가 실패한다. 이 후속 버전은 그 검사를 완화하지 않는다.

새 CLI의 기본값은 미실행이다. 준비·등록 검사는 완료했지만 실제 AI·학습·WSL 호출은 수행하지 않았다. 실제 한 사이클은 새 등록의 SHA를 지정해 Root가 실행한다. 생성 후보의 성능은 그 이후 같은 고정 DEV175/clean157 평가로만 판단한다.
