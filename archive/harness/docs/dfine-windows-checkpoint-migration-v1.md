# LAB 450 → Windows 체크포인트 이전 소스 계획

이 구현은 기존 학습 상태를 새 환경의 독립 generation으로 옮기는 CPU 전용 준비다. 실제 이전·전송·Torch 실행·학습을 수행하지 않았다. Windows fresh fit 9412는 체크포인트 재읽기 단계에서 실패했으므로 성공 증거로 사용하지 않는다. 보호된 전송도 아직 등록되지 않았다. `REGISTRATION_SHA=None`이며 실행은 잠금, 출력 디렉터리, 프로세스를 만들기 전에 차단된다.

## 보존할 원본

- 같은 학습 run: `00000000-0000-4000-8000-9b15371571e9`. 기존 네 실패/중단 행과 모든 복구 비용을 유지한다.
- LAB 체크포인트: **450 updates / 7,130 exposures / epoch 7, index 144**. 진행 로그의 더 큰 수치를 대신 채택하지 않는다.
- payload: `f5ca5b0cc4fd2d4dd94bea8b24ba3ff8039704cedd551c8fd02e7735b06219d9`, 751,602,840 bytes.
- c287 보호 CPU 원시 보고서: `6b104154778985296e25a136e03be98203ba494893d2a2cb7d0745a67753304c`. 기존 동결 검증자를 그대로 실행해 immutable pointer/commit/sidecar와 전체 바이트 SHA 검증 기록을 재확인한다. 이 단계 자체는 tensor 역직렬화나 새 추론이 아니다.
- 원본 현재 장부 raw SHA: `08f700a9f7afdf393c9349373acf2fb88587708f9ec5eb0e24846ac1052dea12`. LAB GPU 및 보호 CPU가 비활성이어야 한다. 실행 시 같은 `controller.lock`을 유지하며 원장을 전후 읽어 바이트 일치를 확인한다. 원장에 새 실험이나 fresh COCO 행을 쓰지 않는다.
- Windows 환경 manifest: `runtime/environments/dfine-cuda-cp312-v1/installed-runtime-manifest.json`, `4054c1e7a00ad657b4cad27fb3e4a7afcac9f9e0a383fcedf2272a9ba24f18a2`. A5·geometry·settings·TRAIN 분할은 변경하지 않는다.

## 별도 소스와 등록

`mnc_harness/dfine_windows_checkpoint_migration.py`는 ML을 import하지 않는 계약이다. `tools/migrate-dfine-windows-checkpoint.py`는 보호된 CPU worker이고 `tools/run-dfine-windows-checkpoint-migration.py`는 고정 parent다. 기존 Linux migration은 읽기 전용 참조이며, 기존 exact tensor byte/typed-container fingerprint 함수를 소스 SHA 확인 후 재사용한다.

등록 파일은 고정 경로 `configs/dfine-windows-checkpoint-migration-v1.json`과 별도 검토된 raw SHA로 묶는다. 현재 존재하지 않는 활성 등록을 만들지 않았다. 등록에는 다음 실제 증거가 필요하다.

1. 성공한 **새 Windows fresh fit** 원시 보고서와 해당 실제 parent/validator 소스 핀. 실패한 9412의 일부 finite gradient 결과는 대체 증거가 아니다. fit checkpoint는 `fit_probe_discarded`이며 이전할 payload로 사용하지 않는다.
2. 별도 보호된 V2 전송 원시 보고서. 동결 `dfine_checkpoint_transfer.py`의 `validate_receipt`를 다시 실행하는 명시적 V2 parent 검증자를 등록한다. 전송 목적지는 `runtime/dfine-development/local-windows-source-450-v1/payload/source-checkpoint.pth`이며 원본 바이트를 수정하지 않는다. V2 인터페이스 및 실제 증거는 아직 미등록이다.
3. 이 새 migration module/worker/parent의 정확한 소스 핀. 모델·HTTP·임의 CLI가 등록을 제공하지 않는다. 보정된 fresh-fit 버전은 명시된 버전 파일명 범위 안에서도 정확한 경로와 raw SHA를 새 등록으로 검토해야 한다.

실제 fit과 전송 보고서를 재검증해 새 binding을 계산한다. 원래 8개 binding 필드 중 `runtime_pins_fingerprint`만 Windows의 A5·geometry 경로 핀으로 바뀐다. 나머지 source/COCO/TRAIN/contract/settings binding은 같아야 한다. Windows runtime manifest는 별도 이전 provenance에도 남긴다.

## 실행 시 지켜야 할 경계

parent는 기존 LAB run 잠금과 공통 로컬 실행 mutex를 함께 유지한다. CPU private Windows Job의 메모리 한도 8 GiB, CPU affinity 4개, below-normal 우선순위, breakaway 금지, 최대 900초를 적용한다. `CUDA_VISIBLE_DEVICES=''`, `-I -S -B`를 사용하고 GPU를 조회하지 않는다. 호스트 여유 메모리 4 GiB, 디스크 16 GiB 조건과 실제 SID/start/Job 통제를 계속 확인한다. 성공·실패·시간 초과·중단에서 자신의 Job을 정리하고 실제 정리 결과를 보존한다. 뒤이은 metadata 수집 실패가 이미 얻은 basic cleanup을 지우지 않는다.

원래 전송 copy의 stat/SID/단일 링크/전체 SHA를 확인하고 **열린 FD**를 통해서만 `torch.load(map_location='cpu', weights_only=True)`한다. PATH 재시도, safe-global 추가, 임의 pickle, 모델 생성, optimizer 생성, 학습, RNG 초기화는 없다. CUDA context가 초기화되면 실패한다. 저장된 Python·Torch·CUDA RNG byte와 model/optimizer/scaler/settings/cursor를 이전 전·직렬화 전·재읽기 후 대조한다. 실제 CUDA RNG 복원은 이 CPU 단계에서 하지 않는다.

전체 runtime payload hash를 전후 확인한다. payload와 runtime 읽기/쓰기에는 하나의 64 MiB/s 예산을 적용한다. Windows sequential-read hint와 fresh host checks를 쓰며 Linux `DONTNEED`나 시스템 캐시 완전 제거를 주장하지 않는다. 작은 phase/failure artifact에는 허용된 코드·함수·줄 번호만 남기고 예외의 임의 메시지, 환경, 자격 증명을 남기지 않는다.

새 목적 디렉터리는 없어야 한다. payload의 파일 flush, CPU 재읽기와 동일성 확인, attestation, sidecar, commit이 끝난 뒤 마지막에 atomic pointer를 게시한다. Windows `MoveFileExW(WRITE_THROUGH)`와 파일 `fsync`를 사용한다. Linux 디렉터리 fsync 또는 전원 손실에 대한 디렉터리 내구성을 주장하지 않는다. 중간 실패에서 원본을 덮어쓰지 않으며, orphan/부분 generation을 최종 이전 증거로 승격하지 않는다.

새 receipt/commit의 `publication_source_sha256`은 **실제 새 migration worker SHA**다. 수학 원본 A5 SHA는 별도로 기록한다. frozen A5 resolver가 이 새로운 publisher를 자동 신뢰하게 만들지 않는다. 차후 Windows TRAIN I/O/resume adapter가 실제 publisher와 원본 RNG 복원 가능성을 검증·등록해야 한다. 현재 결과는 항상 `training_resume_authorized=False`, `backend_training_bitwise_identity_claimed=False`다. backend가 달라진 후 학습 연산의 bit identity는 주장하지 않는다.

## 현재 사용할 수 있는 검사

아래 첫 명령은 default inert이며, 두 번째는 보관된 작은 보고서와 소스만 읽는다. 실제 payload/모델은 열지 않는다.

```powershell
.venv/Scripts/python.exe -B tools/run-dfine-windows-checkpoint-migration.py
.venv/Scripts/python.exe -B tools/run-dfine-windows-checkpoint-migration.py --inspect-plan
.venv/Scripts/python.exe -B -m pytest -q tests/test_dfine_windows_checkpoint_migration.py
```

42개 순수 검사는 실제 c287 원시 metadata 검증, 원래 네 행/비용, 다른 backend binding과 450 cursor, 명시적인 가짜 tensor/serializer를 사용한 상태 동일성, 8개 publication 중단 지점, RNG·optimizer·설정 변조, default 실행 차단, parent 정리 증거 보존을 확인한다. 실제 Windows migration·전송·Torch/CUDA·학습 성공 증거는 아니다.
