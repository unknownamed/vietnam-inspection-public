# Windows 동일 run TRAIN 경로

상태: **소스 구현·순수 검사 단계, 실행 등록 닫힘**. 실제 Windows TRAIN, 재개 능력, 성능을 검증했다는 뜻이 아니다. 기본 실행은 아무 작업도 시작하지 않는다.

대상은 run `00000000-0000-4000-8000-9b15371571e9`의 검증된 LAB 체크포인트 450 updates / 7130 exposures / epoch 7, index 144다. 원 LAB 네 번의 실패·중단 비용과 CPU 복구 기록은 읽기 전용 원장 앵커로 유지한다. 새 COCO 학습이나 노출 횟수 초기화 경로는 없다.

새 파일은 `dfine_windows_training_contract.py`, `dfine_windows_training_io.py`, `adapters/dfine_windows_training_worker.py`, `tools/run-dfine-windows-training.py`다. 원 A5 전체를 해시 검증해 컴파일하고 `train`·모델·손실·optimizer·crop·seed·settings 코드는 바꾸지 않는다. Windows 소유 확인, 제한된 파일 I/O, 체크포인트 발행·복원 및 progress 기록의 관찰만 별도 bootstrap으로 연결한다.

등록 전제는 실제 fresh Windows fit V2, 보호된 transfer V3, 별도 CPU 상태 이관 V2의 원시 보고서와 정확한 소스·등록 SHA다. 새 고정 activation parent의 `prepare`와 `validate_success`를 다시 호출하며, 예전 migration parent의 namespace에 새 등록을 주입하지 않는다. 해당 증거가 없는 현재 TRAIN 등록 SHA는 `None`이다. 미완료 증거를 성공 fixture나 fit probe 가중치로 대신하지 않는다.

첫 실제 실행은 재개 능력 검사다. 원 `_restore_checkpoint`를 `weights_only=True`, CPU map, 소유 FD로 그대로 호출하고 Python·Torch CPU·CUDA RNG를 저장 상태와 비교한다. 세 RNG 중 하나라도 다르면 업데이트 전에 중단한다. 그 뒤 원 학습 함수의 451번째 optimizer update / 7146 exposures / epoch 7, index 160을 저장한 다음, 원 함수가 설치한 현재 프로세스의 중단 handler를 호출한다. 별도 PID 신호나 상태 재설정은 하지 않는다. 이는 한 번의 재개 업데이트 검증이며 전체 학습·정확도 검증이 아니다.

Windows 발행자는 실제 I/O adapter SHA를 기록한다. immutable payload → 인접 receipt → commit → atomic pointer 순서이며, pointer가 가리키지 않는 후보를 재개하지 않는다. 원 migration의 발행자 SHA는 별도로 등록하고 그대로 보존한다. 마지막 두 generation과 epoch 10/20/40을 보존하며 다른 UUID의 파일을 지우지 않는다. 파일 flush/fsync와 Windows write-through 교체를 사용하되 Linux directory fsync나 전원 장애 내구성을 주장하지 않는다.

저장과 복원 직전에 사용하지 않는 CUDA cache만 반환한다. 원 save/restore 객체·인자·동작을 그대로 전달하고, 세 단계의 실제 소유 process/Job/CUDA 메모리를 남긴다. 부분 accumulation의 gradient가 남은 저장은 거부한다. Job 8 GiB, allocator 6 GiB, physical GPU reserve 4 GiB, CPU 4개 및 below-normal priority를 늘리지 않는다.

부모는 기존 동일 LAB run OS lock과 공통 로컬 GPU mutex를 전체 구간 동안 보유한다. own stage UUID를 원장에 먼저 기록한 뒤 suspended private Job을 시작하고, SID·시작 시각·모든 관찰된 구성원과 제어값을 보존한다. GPU stage를 정리하고 모든 관찰된 own PID의 GPU 부재를 확인한 뒤에만 별도 CPU Job을 시작한다. CPU stage는 Torch/CUDA를 가져오지 않고 환경 전체·원 입력 542개·선택된 새 payload를 다시 SHA 검증한다. 기본 정리 결과는 후속 artifact 읽기 실패에도 보존한다. 정리 결측, 자원 불확실, 실패는 hold이며 자동 재실행하지 않는다.

실제 재개 능력 보고서가 동일 새 원장에 존재한 뒤에만 `--continue-until-complete`가 허용된다. 정상 chunk는 이전의 검증된 immutable generation에서 이어가며, 원 A5의 기존 deadline 중단·노출 계약을 유지한다. 각 GPU·CPU stage와 전체 시도 비용은 별도 원시 보고서에 남는다. backend 간 후속 연산의 bit identity나 성능 자격을 주장하지 않는다.

향후 등록 후 루트가 실행할 고정 CLI:

```powershell
.venv/Scripts/python.exe -B tools/run-dfine-windows-training.py --execute
.venv/Scripts/python.exe -B tools/run-dfine-windows-training.py --execute --continue-until-complete
```

현재 두 명령은 등록 결측으로 시작 전에 닫힌다. 순수 검사 명령은 다음과 같다. 명시적 fake tensor, file owner, native Job만 사용하며 모델·GPU·SSH·실제 child process를 실행하지 않는다.

```powershell
.venv/Scripts/python.exe -B -m pytest tests/test_dfine_windows_training.py -q
```
