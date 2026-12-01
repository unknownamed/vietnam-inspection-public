# 후보 코드와 고정 평가 연결

현재 실제 하네스, 모델, 학습, 평가, AI 제공자와 연구실 실행은 보류 상태다. 아래 연결 코드는 기본값으로 비활성화돼 있으며 생성자와 `readiness()`는 파일을 만들거나 제공자를 호출하지 않는다. 단위 검사는 명시적인 합성 제공자만 사용한다.

`ExperimentPipeline`은 `ExperimentRunner`의 `__call__(CandidatePlan) -> ExperimentResult` 계약을 구현한다. 승인된 계획의 원문을 `proposal_resolver`로 확인하고, 동적으로 코드를 작성하는 `builder`의 구조화된 결과를 새 후보에 적용한다. 미리 등록한 몇 가지 방법에서 고르는 방식이 아니다. 셸 명령을 계획이나 작성 결과에서 받지 않는다.

| 연결 지점 | 입력 | 반환 |
| --- | --- | --- |
| 원문 확인 | `CandidatePlan` | 검증된 `PlanProposal` |
| 후보 작성 | `PlanProposal, SeedSnapshot` | `BuildOutcome` |
| 별도 검증 | `CandidateSnapshot, FrozenEvaluationBinding` | `PhaseOutcome` |
| 선택적 학습 | `CandidateSnapshot, FrozenEvaluationBinding, output_dir` | `TrainingOutcome` |
| 고정 평가 | `CandidateSnapshot, FrozenEvaluationBinding, TrainingArtifact 또는 None` | `EvaluationOutcome` |

모든 필수 제공자가 연결됐는지 먼저 검사한다. `readiness()`는 `ready`, `missing`, `reason`, `execution_enabled`, `training_required`를 반환한다. 상위 제어기는 이 값을 계획 모델 호출 전에 확인해야 한다. 파이프라인 내부에서도 코드 작성 제공자 호출 전에 다시 검사한다. 학습이 필요한 경우 학습 제공자와 별도 등록된 학습 데이터 바인딩이 모두 필요하다.

`SeedSnapshot(root, allowed_files, expected_fingerprint)`는 서버가 선택한 독립 소스 스냅샷이다. `inspect_seed(root, allowed_files)`로 등록 해시를 구하고, `read_seed(seed)`는 해시를 다시 확인한 UTF-8 원문만 반환한다. 원본 세 프로젝트, 평가 프로젝트, 모델, 자료, 라벨, 정책과 장부를 작업 대상으로 등록하지 않는다. 허용된 `.py`와 `.json` 파일만 복사하며 원본을 편집하지 않는다.

`SourceChange(path, prior_sha256, source)`는 상대 경로, 정확한 이전 바이트의 SHA-256, 새 소스 원문으로 구성한다. 새 파일은 `prior_sha256=None`으로 선언한다. 절대 경로, 드라이브, UNC, 경로 이탈, 심볼릭 링크와 정션, 경로의 대소문자 충돌, 중복 파일, 보호된 이름을 거부한다. 원본과 저장소가 겹치는 배치도 거부한다. 원본 해시는 복사 전후 및 각 실행 단계 뒤에 재확인한다.

후보 저장소는 `runtime/candidates/<content fingerprint>/`에 소스, 원문 계획 참조, 기준 스냅샷 해시, 허용 소스 집합과 파일별 해시가 있는 manifest, 추가 전용 SQLite 영수증을 보존한다. 상대 경로와 파일 바이트 해시의 정규화된 매핑으로 후보를 식별하므로 계획 이름, 기대 효과, 원본의 절대 디렉터리 별칭은 중복을 숨기지 못한다. 상대 경로는 진입점·import·설정 탐색의 의미가 있으므로 파일 이름 변경이나 두 파일의 내용 교환은 서로 다른 구현으로 보존한다. 의미가 같은 프로그램을 일반적으로 판별하는 중복 제거는 구현하지 않는다. 내용이 같은 변경은 거부한다. 독점 디렉터리 예약을 먼저 수행하여 성공, 정적 검사 실패와 중단된 후보 모두 재예약되지 않는다.

저장 시 Python은 `compile(..., 'exec')`로 구문만 검사하며 실행하거나 import하지 않는다. JSON은 파싱만 한다. 별도 검증 제공자의 성공도 모델 성능을 뜻하지 않는다. 검증과 학습 뒤, 평가 뒤에 소스와 manifest가 그대로인지 다시 확인한다. 학습 산출물은 파이프라인이 독점 생성한 `runtime/training/<job identity>/` 아래에 있어야 하며 파일 핀과 내용 해시를 평가 전후 확인한다.

`FrozenEvaluationBinding`은 서버가 등록한 데이터 지문, 평가 계약 지문, `ExpectedCounts`, 전체 표본 ID와 등록 참조를 고정한다. 계획이나 후보가 이를 다시 정의할 수 없다. 학습 자료 참조와 지문은 별도 필드다. `EvaluationOutcome.report`에는 다음 필드가 필요하다.

실제 실행 제공자는 `runtime_fingerprint`도 바인딩한다. 이 값은 제공자 구성과 등록된 구현·자산의 지문이며 작업 식별에 포함된다. 바인딩에 값이 있으면 평가 보고서도 같은 실행 지문을 가져야 한다. 명시적인 단순 합성 제공자는 이 선택 필드를 생략할 수 있다.

- `artifact_fingerprint`, `data_fingerprint`, `evaluation_contract_fingerprint`, `trained_artifact_fingerprint` (`학습 없음`은 `None`).
- 전체 `sample_ids`, `complete=True`, `missing_sample_ids=[]`, `engine_errors={}`.
- `counts`: `expected_samples`, `completed_samples`, `positive_images`, `negative_images`, `physical_groups`, `ground_truth_instances`, `tp`, `fn`, `fp`, `tn`, `matched_instances`, `predicted_boxes`.
- `metrics`: `image_recall`, `normal_image_fpr`, `image_precision`, `image_f1`, `location_recall`, `box_precision`. 분모가 없는 비율은 `None`이다.

표본 누락, 중복 ID, 실패 표본, 전체 수 불일치, 지문 불일치와 혼동행렬 불일치는 실패다. 보고된 비율을 계수로 다시 계산하여 확인한다. 선택적 `balanced_accuracy`도 재계산한다. `image_location_hit_recall`을 전달하려면 `counts.located_positive_images`도 필요하다. 클래스별 위치 재현율을 전달하면 클래스별 계수와 전체 계수의 합도 확인한다. 제공자가 출력한 임의의 점수나 불완전 평가를 성능 수치로 반환하지 않는다.

각 제공자는 실제 `TokenUsage(input_tokens, output_tokens, ...)`와 `cleanup_verified`를 반환한다. 합계는 입력+출력이며 캐시 입력과 추론 출력은 하위 집합이므로 더하지 않는다. 명확히 토큰을 쓰지 않은 로컬 시험 제공자는 실제 0을 보고할 수 있지만, 미확인 사용량은 `None`으로 남긴다. 실패 제공자는 `ProviderFailure(consumed_tokens=실제_합계, cleanup_verified=확인값)`로 알려진 비용을 보존한다. 앞선 단계 비용과 실패 단계 비용을 합치며 계획 모델 비용은 상위 장부에서 별도로 집계한다.

정리 실패·미확인 또는 사용량 미확인은 즉시 다음 단계를 막는다. `experiments.sqlite3`에는 단계 시작, 결과, 사용량과 최종 상태를 보존하며 중단된 실행, 실패 및 완료 작업을 자동으로 재시도하지 않는다. 상태나 비용을 초기화하여 재시작하는 API는 없다. 미확인 실행은 소유 프로세스와 실제 비용을 별도로 조사하여 조정해야 한다.

후보 구문 오류, 검증 제공자의 명시적 `passed=False`, 학습 제공자의 명시적 `passed=False`는 사용량과 정리가 모두 확인되면 실패 결과로 보존한다. 실행 제공자의 일반 후보 실패는 `candidate_fit_failed`, `candidate_predict_failed`, `candidate_interface_invalid`, `candidate_import_failed`, `worker_timeout`만 같은 방식으로 처리한다. 상위 제어기는 실패 기록을 다음 계획에 전달하여 서로 다른 후보의 진단·개선을 계속할 수 있다. 동일 후보를 다시 실행하지 않는다. 실패한 추론은 전체 표본 수와 오류 표본을 보존하며 성능 지표는 없다.

보호 자료·소스·체크포인트 변경, 평가 지문 불일치, 보안 위반, 잘못된 제공자 응답, 누락된 학습 산출물, 비용 미확인과 정리 미확인은 일반 후보 실패로 바꾸지 않는다. 이 경우 `ProviderFailure`로 중단한다. 제공자가 일반 오류 코드를 반환해도 소스와 체크포인트 무결성을 다시 확인하며, 실패 보고서의 지문·전체 계수·지표 결측을 별도로 검증한다.

이 모듈은 모델 실행 격리 장치를 구현하지 않는다. 실제 검증·학습·평가 제공자를 연결할 때는 독립 실행 환경, 쓰기 가능한 전용 출력 경로, 원본과 평가 자료에 대한 읽기 전용 접근, 실행 자식 프로세스의 소유 확인과 완전한 정리를 제공자 경계에서 보장해야 한다. 이를 확인하지 못하면 연결하거나 실행하지 않는다. 현재 기본값으로는 해당 제공자와 실제 실행이 없다.
