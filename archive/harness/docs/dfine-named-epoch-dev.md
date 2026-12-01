# D-FINE epoch 10·20·40 고정 DEV 비교 경로

새 `run-lab-dfine-dev-v4.py`와 `lab_dfine_inference_guard_v5.py`는 사전등록한
epoch 10·20·40을 각각 선택한다. 기존 DEV V3/guard V4와 TRAIN V5, worker V5,
원본 보고서·장부·체크포인트는 변경하지 않는다. 기본 호출은 실행하지 않는다.

## 확인한 보존 계약과 검증 범위

동결 worker `a5f63712…`는 실제 epoch 경계에서 `epoch-10.checkpoint.json`,
`epoch-20.checkpoint.json`, `epoch-40.checkpoint.json`을 생성한다. 각 포인터는
그 epoch를 생성한 chunk의 immutable generation payload·receipt·commit을
가리킨다. 이후 chunk의 latest와 같은 파일이라고 가정하지 않는다. 정리 함수도
등록된 epoch generation을 보존하며 orphan을 포인터로 승격하지 않는다.

동결 TRAIN 부모의 `generation_metadata_reader()`는 현재 chunk의 실제
latest/epoch 포인터 전체, 각각의 commit·receipt와 바로 이전 commit을 원시
byte/SHA/소유 identity와 함께 보존한다. 관련 metadata는 최대 20개이며,
선택된 포인터의 payload는 최대 4개의 **stat-only** 사실을 보존한다.
부모가 독립적으로 전체 SHA를 읽은 `checkpoint_readback`은 latest 하나다.
따라서 named stat을 독립 전체 SHA 검증으로 표기해서는 안 된다.

새 부모는 같은 고정 run `00000000-0000-4000-8000-9b15371571e9`의 종료 장부를
읽고, 정상 완료 또는 정상 chunk 기한 종료/정리 보고서에 실제 포함된 named
publication을 찾는다. 후보는 하나여야 한다. 원래 latest 자격은 기존 함수로 먼저
검증하며 포인터가 정확히 `SOURCE_UUID/training/latest.checkpoint.json`인지
별도로 확인한다. 원본 durable을 named로 일관되게 바꾼 자료도 거부한다.

선택 named는 원본 latest와 별도다. exact epoch/cursor, update
630·1260·2520, committed exposure 9,980·19,960·39,920, 원 binding·settings·FP32
정밀도·worker source·publication protocol, private identity, raw metadata와
전체 closure를 검증한다. 원래 chunk의 시작보다 진행했고 원래 latest보다 앞서지
않아야 한다. 원 TRAIN 보고서의 내용을 바꾸거나 named를 latest로 저장하지 않는다.

장부 원시 bytes와 원보고서 원시 bytes는 각각 별도 승인 pin으로 전송한다.
원 run/identity/원 chunk row/원보고서 SHA와 cleanup이 모두 일치해야 한다.
로컬 부모는 동결 TRAIN `RunLedger.attach_recovery`를 메모리 사본에만 호출하여
최초 실패 577… 보고서, 553초 비용·시각과 실제 migration 연결도 보존했는지
검사한다. 장부를 저장하거나 실패 기록을 지우지 않는다.

## 추가 CPU 작업이 필요한 경우

위의 정상 원보고서와 완전한 publication closure가 있으면 **별도 CPU job은
필수 선행 조건이 아니다**. 기존 DEV 경로가 선택 payload 전체를 8 MiB/s 이하로
다운로드하면서 SHA와 전후 FD identity·호스트 압박을 확인한다. 이어 실제 inference
guardian이 모델 import 전에 readonly pin의 전체 byte SHA를 보호 경계 안에서
검증한다. 원래 latest payload pin도 보존한다. 이 실제 검증이 실패하면 추론 또는
성능 결과를 승인하지 않는다. 전체 runtime 전후 검사와 실제 kernel/NVML 정리
조건도 유지한다.

원보고서가 pressure/engine/미확인 정리 상태이거나, named metadata/closure 또는
원본 bytes가 누락·충돌하면 이 경로는 hold다. 필요하면 별도의 검토된 보호 CPU
재검증 계약이 필요하며 정상 보고서로 꾸미거나 이 경로에서 자동 복구하지 않는다.
현재 읽은 로컬 종료 장부에는 아직 평가 가능한 named10/20/40의 정상 완료 근거가
확인되지 않았다. 이 소스 작업은 실제 체크포인트 존재·성능 통과 주장이 아니다.

## 실행과 결과 추적

Root가 자원·소유·입력과 정상 학습 종료를 확인한 뒤에만 실제 실행한다.
현재 학습 컨트롤러의 OS lock을 전체 DEV 동안 보유하고, 등록된 우리 학습·보호
CPU 작업이 활성 상태이거나 장부가 바뀌면 시작하지 않는다. 다른 사용자의 작업에
대한 기존 공유·압박 보호 정책은 그대로 적용한다.

```powershell
.venv/Scripts/python.exe tools/run-lab-dfine-dev-v4.py
.venv/Scripts/python.exe tools/run-lab-dfine-dev-v4.py --execute --epoch 10
# 별도 등록된 epoch 20, 40도 같은 방식으로 각각 실행
```

각 candidate ID는 `dfine-x-full-fp32-train542-epoch10/20/40`, model version은
실제 선택 payload SHA다. 승인·guardian 영수증·평가 identity·결과에는 named
selection과 원본 training report 참조가 남는다. 결과 장부는 별도
`qa-output/dfine-lab-dev-v4`이며 이전 완료·실패 결과를 재사용해 지우지 않는다.

각 후보는 모두 175장/7×25장 완료와 구체 실행 증명을 거친 뒤에만 성능을 낸다.
중도 실패·누락이면 metrics는 `None`이다. 동결 c1 scorer와 원 라벨·분할,
image threshold .3, region .1, floor .005, NMS .5, native top100/common top5,
전체 DEV 및 common clean157 비교를 유지한다. 세 후보 비교 전 epoch40을
최선이라고 가정하거나 임계값을 조정하지 않는다. 사용한 DEV 노출 이력을
보존하며 새 미사용 FINAL·공장 검증·배포 자격으로 표기하지 않는다.

## 소스 검사

`tests/test_dfine_named_epoch_dev.py`는 명시적 작은 publication fixture와 실제
retained DEV CPU/701 plan을 사용한다. named 이전 epoch 승인, 일관된 latest
위조 거부, 원 run/원 SHA/실패 비용/migration 보존, 소유·metadata·누락·수치
실패 거부, 실제 `make_batch`에서 guardian 전체 승인까지 검사한다. 기존 resource·
retirement·runtime·lifecycle AST 동등성과 version 파일명 변경을 확인한다.
ML·SSH·GPU나 실제 모델 역직렬화는 실행하지 않는다.
