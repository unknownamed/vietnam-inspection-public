# 불변 세대와 commit pointer

새 `dfine_worker_v5.py`는 동결된 `1f2f785b928d8a734cdf3f0a544bc3a1ff40c6478fe30df55f944aa63e4eca5e`의 별도 버전이다. 모델 구성, stock loss, gradient 처리, optimizer, 학습률, TRAIN geometry, 설정, FP32·TF32 정책은 같다. runtime pin은 worker와 기존 geometry 모듈 두 개다. 새 소스는 아직 실제 서버 실행 근거가 아니다.

학습 저장 경로는 다음과 같다.

| 역할 | `training/` 아래 경로 |
|---|---|
| 불변 payload | `checkpoints/checkpoint-u00000063-<32hex>.pth` |
| 불변 sidecar | 같은 이름의 `.receipt.json` |
| 불변 commit | 같은 이름의 `.commit.json` |
| 현재 선택 | `latest.checkpoint.json` |
| 고정 epoch 선택 | `epoch-10.checkpoint.json`, `epoch-20.checkpoint.json`, `epoch-40.checkpoint.json` |

protocol은 `immutable_generation_commit_pointer_v1`이다. `latest.pth`는 실제 학습 산출물로 게시하지 않는다. fit probe는 새 UUID의 기존 `probe-roundtrip.pth` 형식을 유지하며 실제 학습 재개에 사용하지 않는다.

게시 순서는 payload의 exclusive 생성·flush·fsync → 실제 SHA 읽기 → sidecar exclusive 생성·fsync → commit exclusive 생성·fsync → 저장 디렉터리 fsync → 작은 pointer 임시 파일 fsync → pointer 원자 교체 → 출력 디렉터리 fsync다. SHA 읽기는 최대 2GiB, 64MiB/s와 Linux cache advice를 사용한다. pointer 교체 전 중단되면 이전 pointer가 선택된다. 교체 뒤 중단되면 새 pointer는 이미 완성된 불변 파일만 가리킨다. 프로세스 종료와 시스템 장애에서 이전 또는 새 완성본을 선택할 수 있도록 디렉터리도 동기화한다. 실제 디스크·파일시스템 실행 증거는 별도 필요하다.

pointer에는 schema·protocol·selection·generation ID와 commit의 상대 경로·SHA·바이트 수가 있다. commit은 payload와 sidecar의 경로·SHA·바이트 수, 이전 commit pin, binding·settings·cursor·update·exposure·FP32 정책을 묶는다. sidecar는 전체 binding과 실제 payload SHA를 담는다. 모든 상대 경로는 고정 `checkpoints/` 형식이며 owner·mode·link·파일 유형·FD identity를 확인한다. metadata 읽기는 각 16KiB로 제한한다. 원문 JSON은 중복 key와 비정상 숫자를 거부한다.

`resolve_training_checkpoint(pointer_path, ..., verify_payload=True)`는 pointer를 통해서만 선택한다. 후보 파일을 열거해 최신으로 추정하지 않는다. 기본값은 실제 payload SHA를 읽는다. `verify_payload=False`는 metadata 및 파일 identity·크기만 확인하며 반환값의 `payload_bytes_reverified=False`를 유지한다. worker의 저장 직후에는 이미 읽은 payload SHA를 사용하고, 외부 부모는 별도 보호 CPU 읽기로 바이트를 검증해야 한다.

`--resume <payload> --resume-sha256 <SHA>`와 predict의 payload/SHA CLI는 유지한다. worker는 해당 세대가 같은 출력 폴더의 현재 또는 고정 epoch pointer로 선택돼 있는지 확인한다. 완성된 payload·sidecar·commit 세 개가 남아도 pointer로 게시되지 않은 세대는 재개하지 않는다. restore는 실제 바이트 SHA, binding·settings, cursor·update·exposure, gradient 없음, FP32 선언과 disabled scaler를 확인한 뒤 `weights_only=True`, `map_location='cpu'`로 읽는다.

각 작업은 재개 후에도 새 UUID 아래에 초기 세대를 게시한다. 이전 UUID의 읽기 전용 재개 파일은 변경하거나 정리하지 않는다. 현재·직전 세대와 epoch10/20/40의 payload·sidecar를 보존하고, 현재 private store의 검증된 나머지 세대만 정리한다. 작은 불변 commit 기록은 계보로 남긴다. 불명확한 파일·소유·핀은 보존하고 실패한다. 다른 UUID와 기존 제출물은 정리 대상이 아니다. 작업 사이의 오래된 대용량 산출물 정리는 별도 부모 소유·보존 정책으로 처리한다.

**단일 writer는 실제 부모의 전역 OS lock과 원격 claim으로 보장해야 한다.** helper의 이전 pointer SHA 확인과 교체만으로 범용 atomic CAS를 구현했다고 주장하지 않는다. 검사·재개·추론 중인 경로에 대해 동시에 정리하지 않는다. 기존 부모의 lock과 claim을 유지한 새 source profile이 연결돼야 실행할 수 있다.

새 worker의 SHA가 runtime binding을 바꾸므로 legacy 파일에 대한 binding 우회는 없다. 기존 실제 fit을 새 worker 실행으로 다시 표시하지 않으며, 새 소스로 실제 작은 FP32 fit을 수행해야 한다. legacy 복구는 먼저 실제 payload·내부 상태를 보호 CPU 검사로 확인한 후 별도의 검토된 migration 작업이 **새 소유 디렉터리**에 사본을 만든다. 원본 payload·sidecar는 보존한다. 사본의 새 binding과 publication protocol 외에 모델 tensor·optimizer·RNG·settings·cursor·update·exposure가 같다는 증거가 필요하다. 원본 실제 SHA·binding과 새 사본 SHA·binding을 migration attestation에 함께 남긴다. sidecar/commit의 `migration_attestation_sha256`는 이 증거를 가리키며 검증 자체를 대신하지 않는다.

검사에는 가짜 serializer와 실제 작은 로컬 파일만 사용한다. 이전 저장본 유무 각각 8개 게시 단계에서 중단을 주입하고, 실제 IO 실패, 미게시 세대, 메타데이터·payload 손상, 보존 범위, 복원 상태와 원본 모델 계산 AST를 검증한다. 작성자는 SSH·모델·GPU 작업을 실행하지 않았다. 실제 legacy payload의 update나 무결성은 이 문서가 확정하지 않는다.
