# 수치 계산 v4의 고정 TRAIN 학습 부모

`tools/run-lab-dfine-train-v2.py`는 이전 draft
`run-lab-dfine-train.py` SHA
`e5d511cd94582d24de1ba2b73e25cc15133abdd78ad039763c54a67961f92859`의
별도 버전이다. worker6f86·assets.v4·fit-v3 a527·`lab_training_guard_v2.py` 프로필이며
원래 draft, AMP fit, 기본 guardian와 동결 이력은 수정하지 않는다.

이 프로필의 실제 fit는 실패했다. 학습은 승인되지 않으며 `GUARD_SHA=None`도 유지한다.
기본 호출은 `not_executed`를 반환하고 장부·네트워크·모델을 시작하지 않는다.
이 소스는 후속 프로필 개발용이며 full FP32 worker나 성공 결과로 재명명하지 않는다.

실행 admission은 credential이나 SSH 전에 실제 원본 fit report와 success pointer SHA,
정리된 unit/proc/NVML 결과, checkpoint raw byte·sidecar·fit receipt, 고정 전체 asset 및
numerics CPU 증빙을 확인한다. fit-v3의 `fit_result_verified`와 `numeric_result_verified`를
각각 호출한다. numeric artifact도 원래 fit UUID의 readonly pin으로 학습 guardian에
전달한다. probe checkpoint는 증거로만 사용하며 처음 본 학습은 COCO부터 시작한다.

## Chunk와 재시작

`--execute`는 하나의 고정 chunk를 수행하는 인터페이스이고,
`--continue-until-complete`는 실제 검증된 정상 시간 종료 chunk만 다음 chunk로 잇는다.
AI 호출이나 새로운 명령 생성을 chunk마다 수행하지 않는다. 40 epoch·2,520 optimizer
update·39,920 committed crop 노출과 실제 완료 receipt가 모두 있어야 학습 완료다.
단일 정상 chunk의 pause는 전체 학습 완료가 아니므로 CLI status 2와 명확한 pause
state를 반환할 수 있다. 학습 완료도 성능 목표나 공장 검증 완료를 뜻하지 않는다.

모델 binding과 runtime으로 정한 지속 장부에 OS lock을 걸고, active UUID를 먼저 예약한다.
중복 controller나 다른 UUID를 사용한 우회를 허용하지 않는다. 계속 실행 옵션으로
재시작하면 장부의 정확한 active UUID를 먼저 audit-only 경로로 수집한다. 이 단계는
새 lease·unit·GPU 실행을 시작하지 않는다. 실제 정상 pause와 정리 증빙이 확인될 때만
후속 chunk를 시작한다. 아직 활성 상태이거나 unknown·실패·압박·lease 중단이면 hold한다.

`--audit-only <UUID>`는 기존 owned 작업의 수집만 수행한다. 감사 전 원본 report bytes를
content SHA 이름의 `audit-history`에 보관하고 해당 path/SHA를 새 revision에 연결한다.
기존 실패, 비용, 진행 journal, 부분 노출과 replay 횟수를 지우지 않는다. source snapshot은
번호를 붙여 basename이 같은 두 `patch-plan.json`도 별도로 보존하고 byte SHA를 확인한다.
source pin에는 원본 failure의 별도 quiescence auditor도 들어간다.

## 실패와 bounded 수집

우리 unit이 실제 종료된 뒤에만 checkpoint·sidecar·작은 JSON·progress journal을 읽는다.
checkpoint 상한은 2GiB, 읽기 속도 64MiB/s, helper 전체 timeout 45초이며 own FD의 cache
hint와 idle IO/CPU4/nice19 및 호스트 압박 검사를 유지한다. 읽기 후 실제 새 NVML/proc/unit
관측으로 우리 잔여 점유를 확인한다. 역직렬화나 package/model import를 하지 않는다.

정리된 이전 durable checkpoint가 있어도 engine/수치/압박/lease 중단은 자동 재개하지 않는다.
특히 수치 예외 처리와 정상 deadline이 겹칠 수 있다. `failure-details.json`, worker failure
receipt나 `training_gradient_failure_recorded` numeric artifact가 있으면 guardian의
`worker_timeout`만으로 정상 pause로 바꾸지 않는다. 실제 full accumulation 첫 step의 clip
실패도 같은 방식으로 진단·비용·durable pair를 보존하고 복구 대상으로 남긴다.

테스트는 고정 fixture로 두 fit gate, numeric readonly pin, checkpoint 재개, 중복 장부,
정상 연속 chunk, active UUID 감사 재개, source snapshot 충돌 방지와 원본 report 보존,
deadline과 실패의 경합을 검증한다. 실제 SSH·모델·학습 실행은 하지 않았다.
