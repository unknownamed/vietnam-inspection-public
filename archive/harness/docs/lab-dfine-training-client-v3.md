# 고정 FP32 학습 부모 v3

`tools/run-lab-dfine-train-v3.py`는 동결된 v2
`559ddfe1acb987dae7b569a8c4d858e14e5162700b598a5ab07b377d1798dcb3`의 별도 파일이다.
기본 호출은 `not_executed`이며 SSH·모델·GPU·장부를 시작하지 않는다. 실행은 서버 소유의
고정 command와 byte pin만 사용하고 HTTP나 모델 생성 명령을 받지 않는다.

```powershell
.venv/Scripts/python.exe tools/run-lab-dfine-train-v3.py
.venv/Scripts/python.exe tools/run-lab-dfine-train-v3.py --execute
.venv/Scripts/python.exe tools/run-lab-dfine-train-v3.py --execute --continue-until-complete
```

실제 실행 전에 전체 TRAIN 자산, pixel correction, numeric patch, FP32 patch,
CUDA/runtime 증빙과 실제 fit-v4 원본을 로컬에서 재검증한다. fit의 checkpoint validator와
numeric validator를 둘 다 통과해야 한다. 첫 chunk는 COCO에서 새로 시작하며 probe
checkpoint를 resume에 쓰지 않는다. 원본 라벨·평가 기준과 학습 settings는 바꾸지 않는다.

장부는 동일 model/runtime binding 하나에 OS lock을 걸고 chunk UUID를 시작 전에
예약한다. 한 번의 `--execute`는 한 chunk이며 `--continue-until-complete`는 정상 deadline
뒤 실제 cleanup과 증가한 durable checkpoint가 확인될 때만 이어간다. 재시작 시 장부의
active UUID가 있으면 먼저 정확히 그 UUID를 감사한다. 기존 GPU 작업의 lease를 재부여하거나
새 GPU 작업을 중복 실행하지 않는다. 아직 실행 중이거나 cleanup이 불명확하면 hold한다.
명시적 `--audit-only UUID`도 같은 소유·장부 범위를 검증한다.

압박·lease·engine·수치 오류나 unknown cleanup은 자동 반복하지 않는다. 실패 보고서,
비용, 입력 노출, 마지막 durable 이후 재생될 작업을 보존한다. 정리 후 bounded CPU readback은
실패 때도 numeric diagnostics와 failure-details를 읽는다. NaN/Inf·clip 실패를 확인하기 위해
GPU 진단을 다시 실행하지 않는다. checkpoint는 최대 2GiB를 원본 byte로 검증하고
역직렬화하지 않는다. hash는 idle I/O·64MiB/s 제한·시간 상한·own-FD cache hint를 사용한다.

GPU worker가 종료된 뒤 guardian이 원본 source/runtime full SHA를 다시 확인한다.
부모는 `guardian-runtime-postexit.json` 원본과 guardian receipt의 SHA, 동일 UUID/runtime,
GPU 작업 중단, 계속된 감시 증빙 및 fresh 실제 외부 cleanup을 연결한다. 정상 deadline에도
추가 GPU checkpoint 저장을 기다리는 유예를 늘리지 않는다. 이미 완성된 checkpoint와
sidecar만 재개하고 partial accumulation을 버린다. 실패 artifact가 관찰되면 deadline과
겹쳐도 정상 pause로 분류하지 않는다.

보고서는 `qa-output/dfine-lab-training-v3/UUID.json`에 저장한다. 각 이전 감사 변형은
`audit-history`에 byte SHA별로 남기며 source snapshot은 동일 basename의 계획 파일도
번호를 붙여 모두 보존한다. 자격이 확인된 durable checkpoint는 고정 pointer
`qa-output/dfine-lab-training-v3/qualified-checkpoint.json`에 게시한다. pointer에는 전체
원본 보고서와 `original_report_path`, `original_report_sha256`가 포함된다. 실제 원본은
`qualified-checkpoints/UUID-SHA.json`에 보존하므로 나중에 UUID 보고서를 감사 수정해도
버전이 바뀌지 않는다. 같은 binding/runtime에서 durable update가 증가할 때만 pointer를
전진시킨다. 추론 부모는 pointer boolean을 신뢰하지 않고 원본 SHA·실제 sidecar·cleanup과
고정 부모의 분류를 다시 확인해야 한다.

FP32 8필드는 실제 checkpoint sidecar와 완료 결과에 모두 필요하다. 40epoch 완료와
`qualified-checkpoint`라는 이름은 학습 상태와 자원 정리에 대한 기록이며 검사 성능이나
제품군·공장 검증을 의미하지 않는다. 고정 DEV 평가는 별도 label-free 추론과 원래 scorer로
진행한다. 본 학습의 첫 16개 accumulation update도 fit와 다른 수치 경계이므로 실제 결과를
확인해야 한다.

순수 부모 검사 50개와 guardian 검사 170개, 총 220개가 통과했다. 작성자는 SSH·ML·GPU를
실행하지 않았다. 실제 fit 성공 이후 본 학습 실행과 실측은 부모 실행자가 담당한다.
