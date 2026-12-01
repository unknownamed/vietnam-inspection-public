# 중단된 Windows 체크포인트 650의 별도 CPU 검증

이 프로필은 실패한 GPU 학습 시도를 성공으로 바꾸지 않는다. 기존 같은 run의 실패 5행과 비용, 원본 GPU 영수증, LAB 장부는 유지한다. 원인 분류는 `parent_resource_observation_branch_unknown`이며 자원 압력이 확인됐다고 주장하지 않는다.

검사 대상은 게시 완료된 650 updates / 10300 exposures / epoch 10, index 320의 payload `45d6b9a8ef6c08f55dbdfb0ce92b3a0b6ba5cc5c46783a829180f6cff463edfb`다. progress journal의 669 updates와 이후 13 crops는 노출 이력으로 보존하고 재개 상태로 채택하지 않는다. latest650, named630, 직전600의 게시 메타데이터와 없는 named20/40 포인터의 부재도 전후 비교한다.

새 소유 CPU Job에서 전체 환경 20413개와 기본 Python 780개 파일, 542개 TRAIN 입력, 소스, checkpoint SHA와 같은 FD의 소유 SID를 확인한다. `weights_only=True`, CPU 로드로 내부 binding과 저장된 Python/Torch/CUDA RNG의 형식을 검사한다. CUDA context 생성, RNG 복원, 모델·optimizer 구성, GPU 질의 또는 학습은 수행하지 않는다. 모델 텐서 유한성 재검증과 GPU 학습 성공을 주장하지 않는다.

실행은 원래 LAB run 잠금과 로컬 실행 잠금을 보유하고, 실행 직전 원본 live 장부가 고정 5행/a020 SHA와 일치할 때만 허용한다. 새 CPU UUID와 one-shot claim을 먼저 저장한다. 종료 후 실제 Job 잔여 0, native/host 관측, CONTROL 최종 게시 영수증과 장부 불변성을 다시 확인한다. 불명 또는 실패는 보류하며 같은 요청을 자동 반복하지 않는다. 완료 근거의 재생은 불변 snapshot을 사용하므로 이후 정상 successor 행이 추가되어도 재검증할 수 있다.

Root 전용 실행 명령:

```powershell
.venv/Scripts/python.exe -B tools/run-dfine-windows-checkpoint-recovery-v1.py --execute
```

CPU 제한은 12 GiB Job, 4 CPU, BELOW_NORMAL, host 여유 4 GiB, disk 여유 16 GiB, 실제 native/host 관측 간격 최대 5초, 전체 단계 최대 900초다. CPU stage와 최종 보고서는 새 recovery 디렉터리에 저장한다. 실제 성공 보고서가 생성되어 독립 검증되기 전에는 650이 재개 가능한 것으로 등록되지 않는다.

공개 API는 parent의 `prepare()`와 `validate_success(report, context=...)`다. 후자는 별도 CPU 완료 보고서의 raw pin, 보호된 stage pin, durable checkpoint, 원본 snapshot/실패 보고서 pin과 `cpu_cost`를 반환한다. `cpu_cost`는 CPU stage를 포함한 외부 recovery wall time을 한 번만 합산한다. `rng_restored`, `training_attempt_qualified`, `original_failure_rewritten`은 계속 false다.

소스 등록은 cycle을 피하기 위해 설정 파일이 contract와 worker를 고정하고 parent가 그 설정 SHA를 고정한다. 실제 parent SHA도 전체 source registration과 자식 native header, 최종 게시 영수증에 기록된다. 독립 소비자는 freeze의 parent SHA를 고정한다. 기존 A5, IO25, V4 실행 소스는 수정하지 않았다.

동결 시 검사는 명시적 fake native/Job 및 메타데이터 전용 37건이 통과했다. `.pth` 읽기와 Torch import를 차단한 실제 `prepare()`도 통과했다. 이 검사는 실제 CPU 모델 바이트 검사 결과를 대신하지 않는다.
