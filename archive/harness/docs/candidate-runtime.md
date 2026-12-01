# 후보 소스와 CPU 실행 연결

실제 AI 제공자·모델 추론·학습·평가·GPU·연구실 실행은 계속 보류다. 이 변경의 프로세스 검사는 명시적인 표준 라이브러리 합성 후보만 사용한다. 기본 검사 알고리즘이나 가짜 현장 성능을 등록하지 않았다.

`candidate_runtime.py`는 `ExperimentPipeline`의 제공자 세 개를 구현한다. 생성자는 데이터 파일을 열거나 폴더·프로세스를 만들거나 후보 코드를 import하지 않는다.

| 제공자 | 입력 | 반환 |
| --- | --- | --- |
| `validator` | snapshot, binding | 소스·데이터 계약의 정적 검사 `PhaseOutcome` |
| `trainer` | snapshot, binding, 파이프라인이 독점 생성한 output_dir | 파일 해시가 고정된 `TrainingOutcome` |
| `evaluator` | snapshot, binding, artifact 또는 None | 부모가 계수로 계산한 `EvaluationOutcome` |

`binding_from_development_manifest(path, policy=...)`는 등록된 TRAIN/DEV 전체 회원과 역할별 지문을 만들고 고정 평가 계약 지문 `EVALUATION_CONTRACT_FINGERPRINT`를 연결한다. 이 함수는 메타데이터 감사를 수행하지만 이미지 바이트를 읽거나 모델을 실행하지 않는다. `TRAIN`과 `DEV`의 지문은 역할을 포함해 구분한다. 후보가 평가 계약·정답·전체 회원·분모·IoU 기준을 바꿀 수 없다.

## 실제 실행의 격리 차단

`CandidateCpuRuntime(..., execution_enabled=False)`가 기본이다. 켜더라도 `CpuWorkerExecutor`만으로 후보를 실행할 수 없다. 기본 `readiness()`는 `execution_paused`를, 실행 플래그만 켜면 `isolation_missing`을 반환한다. `readiness()`는 정적 연결 정보만 확인하며 파일·프로세스·격리 제공자 실행을 호출하지 않는다.

Windows의 private Job은 메모리·시간·자식 수명과 소유 정리를 위한 경계다. Python audit hook도 일반적인 Python 파일/네트워크/프로세스 접근을 차단하는 보조 장치다. 둘을 합쳐도 악의적인 네이티브 코드, CPython 확장과 우회에 대한 보안 샌드박스가 되지 않는다. 이 구현은 운영용 외부 OS/컨테이너 격리 제공자를 포함하지 않는다. 따라서 현재 기본 연결에서 실제 후보 실행은 차단된다.

신뢰된 애플리케이션 코드만 다음 제공자를 연결할 수 있다. 계획·AI 응답·HTTP 요청에서 격리 객체·명령·경로를 받지 않는다.

```python
class CandidateIsolatingExecutor(Protocol):
    boundary: CandidateIsolationBoundary

    def execute(self, request: dict, manifest: dict, *,
                cpu_executor: CpuWorkerExecutor) -> IsolatedWorkerOutcome:
        ...
```

`CandidateIsolationBoundary(mechanism="external_os_isolation", evidence_ref=...)`와 제공자의 `configuration_fingerprint`는 연결된 집행 제공자의 정적 설명이다. 단독 선언이나 bool로 실행을 허용하지 않는다. `execute`는 고정 worker와 전달된 정확한 경로를 검증한 뒤 독립 OS 경계를 실제로 집행해야 한다. 원본 프로젝트·데이터·가중치·정답·자격증명은 외부에 두고, 복사된 후보 소스/해당 단계 사진/등록 자산만 읽기 전용으로 노출하며 전용 출력과 임시 영역만 쓸 수 있어야 한다. 네트워크와 추가 프로세스 실행도 막고 자원·수명·정리를 검증해야 한다. 등록된 가중치 원본도 읽기 전용이다. 이 책임을 수행하는 운영용 제공자가 없으면 연결하지 않는다.

`IsolatedWorkerOutcome(result, cleanup_verified, receipt_path)`는 작은 worker 응답과 정리 결과를 반환한다. 현재 구현은 CPU executor의 이번 실행에 속한 전용 경로의 영수증을 요구한다. 새 invocation nonce를 포함한 요청·manifest 해시, UUID/CWD, 고정 worker/CPU 설정, SID·프로세스 생성 시각·Job 소유 증거, breakaway 금지와 정리 계수를 대조한다. 이전 또는 다른 요청의 영수증을 재사용할 수 없다. 외부 격리 정리와 CPU 정리가 모두 True여야 하며 False가 하나라도 있으면 실패, None이 있으면 미확인이다. 외부 제공자의 원시 `WorkerExecutionError`만 있으면 바깥 격리가 정리됐다고 가정하지 않는다. 외부 제공자 예외·미확인 정리·잘못된 응답은 다음 단계로 진행할 수 없다. `explicit_stdlib_test_boundary` 메커니즘은 검사 코드의 합성 후보 전용으로, 운영 격리 또는 실제 모델 실행의 근거가 아니다. 해당 시험 경계에서는 원본 가중치 등 등록 자산도 금지한다.

런타임 등록은 별도 감사 동작이다. `inspect_runtime_implementation()`이 고정된 일곱 서버 파일(runtime, worker, candidate store, pipeline, evaluator, development-data loader, process runner)의 스트리밍 해시 핀을 반환하며 생성자에 `implementation_pins=...`로 전달한다. 운영 격리 연결에는 `python_executable_sha256`도 필요하다. 생성자는 이 파일들을 열지 않는다. `runtime.fingerprint`는 설정·정책·자산·서버 코드·실행기·격리 제공자 구성 핀을 포함하는 캐시된 지문이며 `binding_from_development_manifest(..., runtime_fingerprint=runtime.fingerprint)` 또는 factory의 frozen binding 교체로 파이프라인 identity에 연결한다. `readiness()`는 순수한 캐시/연결 검사이고 실제 호출 전후에는 모든 핀과 구성이 그대로인지 확인한다. 서로 다른 구성으로 학습한 산출물을 같은 runtime으로 위장해 추론할 수 없다.

## 고정 플러그인 계약

worker는 서버가 정한 `src/algorithm.py`만 진입점으로 import한다. 후보 파일과 manifest를 실행 전후 검증하며 후보 저장소를 직접 실행하거나 수정하지 않는다. 명시적 worker 실행 전에 후보의 최상위 코드도 실행하지 않는다. Torch나 ML 패키지를 이 모듈의 import 부작용으로 불러오지 않는다.

```python
def fit(samples, output_dir, config):
    # TRAIN 샘플만. 실제 구현은 별도 승인·외부 격리 뒤에 생성/연결한다.
    # 반환값은 의미 이름 -> output_dir 내부 체크포인트 파일 경로다.
    ...
    return {"checkpoint": "checkpoint.bin"}

def predict(image_path, artifact_or_none, config):
    # artifact_or_none: 의미 이름 -> 읽기 전용 파일 경로, 또는 None
    ...
    return {"image_defective": False, "boxes": []}
```

위 코드는 함수 형태를 설명하는 미완성 예시이며 기본 알고리즘이 아니다. 좌표는 원본 사진 기준의 정규화된 좌상단 `(x, y, width, height)`다. 박스 좌표의 유한성·범위·양의 크기를 검사하며 이미지별 성공 판정 bool이 필요하다. 임의의 점수나 누락값을 정상 판정 또는 불량 확률로 바꾸지 않는다.

`fit`의 각 샘플에는 불투명 sample ID, image ref/hash, width/height, staged image path, TRAIN `is_defect`, TRAIN `boxes`만 전달한다. 박스는 원본 클래스 ID와 정규화 좌표다. 클래스 `0`을 다른 번호로 바꾸지 않는다. `predict` worker의 샘플에는 ID/ref/hash/크기/불투명 경로만 있으며 DEV 정답·노출 기록·그룹·원래 OK/NOK 경로를 전달하지 않는다. `predict` 함수에는 사진 경로, 학습 산출물 경로와 서버 구성만 전달한다. 신뢰된 부모만 DEV 정답과 고정 점수 계산기를 보유한다. 기존 TEST나 qualification은 어느 worker에도 전달하지 않는다.

`config`는 서버 소유 JSON 사본이다. 선택적인 `readonly_assets=(ArtifactFile(...), ...)`는 고정된 자산만 허용하며 실행 전후 스트리밍 SHA-256을 확인한다. 자산 경로는 `config["_readonly_assets"]["asset_0"]` 형식으로 제공한다. 다운로드·임의 셸·네트워크 모델 API를 지원하지 않는다. 비밀번호·토큰·자격증명·정답을 자산이나 설정에 등록하지 않는다.

## 파일 소유와 정리

원본 사진은 부모가 `DevelopmentDataset.read_model_image()`로 SHA-256을 확인한 바이트만 `runtime_root/staging/<UUID>/inputs/<opaque-id>.image`에 준비한다. 후보 소스도 같은 UUID의 `source/`로 복사하며 사본만 worker에 보인다. TRAIN 단계와 DEV 단계는 각각 자기 역할의 사진만 준비한다. 원본 폴더명과 파일명은 전달하지 않으며 샘플 순서도 불투명 ID로 정렬해 원래 정상/불량 폴더의 나열 순서를 전달하지 않는다.

고정 `mnc_harness.candidate_worker`를 CPU 4스레드 환경의 private Windows Job으로 실행한다. worker 실행 폴더와 부모 staging UUID는 서로 다른 소유 경로다. `CpuWorkerExecutor`가 실행 폴더를 지워도 학습 산출물이 삭제되지 않도록 학습 output_dir는 파이프라인이 만든 독립·빈 폴더만 받는다. 원본 데이터/후보 저장소/등록 자산 폴더와 겹치는 학습 출력은 거부한다.

학습 성공 시 체크포인트는 JSON 응답에 싣지 않는다. output_dir 내부 파일들과 의미 이름/상대 경로/SHA-256을 가진 `output-manifest.json`을 고정하고, 모든 파일 핀의 지문을 `TrainingArtifact`로 반환한다. 등록하지 않은 추가 출력은 거부한다. 추론도 부모 staging의 `results/predictions.json`과 출력 manifest를 작성하고 worker 응답에는 작은 manifest 핀만 반환한다. 부모는 해당 파일 해시와 전체 회원을 확인한 뒤 읽는다.

성공·실패·시간 초과·중단 모두 부모 staging을 `finally`에서 정리한다. 검증한 UUID와 절대 부모 경로에 대해서만 재귀 삭제한다. 다른 작업이 들어 있는 output_dir는 건드리지 않는다. 실패한 학습의 독점 출력은 비우고 성공한 고정 산출물만 보존한다. 자식 프로세스 정리는 private Job 핸들로만 수행하며 다른 사람의 프로세스를 찾거나 종료하지 않는다. 정리 경로가 바뀌었거나 소유를 검증하지 못하면 정리 완료로 보고하지 않는다.

## 부모 측 평가

`score_development_predictions`는 정답을 가진 부모에서만 실행하며 전체 DEV 회원과 계수, 매칭 기준을 다시 확인한다. IoU 0.5, 최대 크기 1:1 class-agnostic 매칭을 사용한다. 이미지 미검출/정상 오탐과 위치 재현율/정밀도를 원수량으로 계산하고 분모가 0이면 비율은 None이다.

누락·worker 오류가 있으면 등록된 전체 분모와 ID, 누락/오류 목록을 보존하고 `metrics=None`으로 둔다. 일반 후보 추론 오류는 이 부모 작성 보고서를 `CandidateRuntimeFailure.report`에 보존하며 완료 평가로 채택하지 않는다. 일상적인 후보 코드 실패는 `candidate_fit_failed`, `candidate_predict_failed`, `candidate_interface_invalid`, `candidate_import_failed`, 소유 정리가 검증된 `worker_timeout`으로 구분한다. 보안 접근 거절은 `candidate_security_violation`이며 데이터/소스/구성/정리 변경, 입출력 인프라와 미확인 실패는 이 일상 실패 코드로 바꾸지 않는다. 따라서 루프가 다음 개선 계획을 만들 수 있는 경우와 반드시 중단할 경우를 구분할 수 있다. 외부 제공자가 보고한 실제/미확인 토큰은 정리 실패와 함께 발생해도 덮어쓰지 않는다.

보고서의 `physical_groups` 키는 공통 계약 호환성을 위한 그룹 계수이며 현재 SoliDAIR에서는 후보 파일명 그룹 수다. `physical_identity_verified=false`, 그룹 한계와 `qualified_for_final=false`를 함께 유지한다.

이 로컬 실행 경계 자체는 AI 토큰을 사용하지 않으므로 실제 0 사용량을 보고한다. 코드 작성/계획 제공자의 실제 토큰은 별도 제공자와 기존 원장이 집계한다. 사용량을 모르는 AI 호출을 0으로 처리하는 경로는 없다.

`tests/test_candidate_runtime.py`는 표준 라이브러리로 인코딩한 합성 바이트·체크포인트만 사용해 연결, 정답 분리, 기본 차단, 고정 분모, 바인딩/소스 변경, 권한 확장 거절, 실패/시간 초과 정리와 성공 산출물 보존을 검사한다. 시험의 완벽한 결과는 설계된 합성 예제의 결과이며 실제 검사 성능이 아니다.
