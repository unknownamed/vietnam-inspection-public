# 같은 FP32 학습 run의 보호된 복구

`lab_training_guard_v4.py`와 `run-lab-dfine-train-v4.py`는 동결된6554 guardian과64944
부모의 새 버전이다. 원본 코드·실패 보고서·553초 비용·장부 이력을 변경하지 않는다.
기존 TRAIN542·COCO 초기값·worker1f2f·settings·학습률·precision·평가 기준도 유지한다.

원본 run은 `00000000-0000-4000-8000-9b15371571e9`, 첫 chunk는
`00000000-0000-4000-8000-5b95028fe82a`이다. 원본 보고서577c는
`not_verified/cleanup=null`을 보존한다. 실제 guard의 호스트 메모리 압박 중단과 실패한
GPU 종료 후 runtime 검증을 정상 pause나 성공으로 바꾸지 않는다. 별도 cleanup 관찰과
보호 CPU 검증은 새로운 증빙으로 연결한다.

복구는 `qa-output/dfine-training-recovery/success.json`의 실제 원본 CPU 보고서와
독립 raw receipt를 사용한다. 고정 source pin·spec·커널 제한·실제 proc/NVML cleanup,
전체 runtime의 전후 byte 검증, 원본 source/input pin, 실제 checkpoint 본문과 sidecar,
같은 boot에서 압박 중단 후 최소60초와 자원 조건 회복이 모두 필요하다. proof validator는
단순 성공 boolean을 받아들이지 않는다. 실제 CPU 증빙이 없거나 source 등록이 빠지면
모델이나 GPU 작업을 시작하기 전에 거절한다.

재개 지점은 원본 UUID의 `training/latest.pth` 하나로 고정한다. 실제 byte SHA는
`00ccc636b1e0b32191d8b69a0a209d7ab4d99682636c323e76b2026a1c025dcb`,
sidecar SHA는 `d6152005b384d1513f9435c8270fe0ce1f5958bbc4f9c505d6986497c7dc51fe`다.
cursor는 epoch0/index800, optimizer update50, committed exposure800이며 partial gradient가
없어야 한다. probe weights나 새 COCO trial을 복구로 대체할 수 없다. guardian은 이 pair를
명령의 readonly pin으로 다시 검증하고 worker도 동일 binding·precision으로 확인한다.

첫 successor는 명시적 `resume_recovered_training_checkpoint` 모드와 별도 predecessor
artifact를 사용한다. artifact는 원본577c 보고서, 원본9d75 metadata audit, 실제 CPU 보고서·
receipt와 고정 validator source를 참조한다. 원본을 수정해 정상 pause로 위장하지 않는다.
기존 원격 claim의 같은 model/runtime/run·chunk0에서 chunk1로만 이어지고 기존 crash lock을
삭제하지 않는다.

부모는 같은 `qa-output/dfine-lab-training-v3/runs/<identity>/run.json`에 기존 OS lock을
건다. 장부에 남은 ended/blocked chunk0의 stale active pointer는 실제 보호 CPU 정리 증빙이
확인된 뒤에만 새 successor UUID로 한 번에 교체한다. 원본 attempts[0]과 비용은 보존하고
`recoveries`에 전임 보고서 SHA·CPU 증빙·후속 UUID·재개50/800을 추가한다. 다른 active job,
다른 run, 변경된 원본 이력, 두 번째 무근거 복구는 거절한다. 새 trial이나 새 장부를 만들지
않는다.

```powershell
.venv/Scripts/python.exe tools/run-lab-dfine-train-v4.py
.venv/Scripts/python.exe tools/run-lab-dfine-train-v4.py --execute --continue-until-complete
```

기본 호출은 inert다. 첫 복구 chunk 뒤에는 정상 deadline·증가한 durable pair·runtime 사후
검증·실제 cleanup을 확인하며 일반 v4 chunk를 자동으로 계속한다. 재시작 시 이미 예약된
새 UUID가 있으면 해당 작업을 먼저 감사하며 중복 GPU 작업을 시작하지 않는다. engine·수치
오류·압박·lease 상실·unknown cleanup은 보존하고 구체적 복구 증빙 없이 반복하지 않는다.

새 부모는 expanded metadata/hash 감사 전에 기본 cleanup 결과를 즉시 저장한다. expanded
helper가 압박이나 hash 오류로 실패해도 이미 확인한 기본 cleanup을 지우지 않는다. 동시에
expanded 감사와 full runtime 사후 검증을 완료했다고 기록하지 않는다. 기본 cleanup 자체가
없으면 unknown을 유지한다.

자원 admission·소유 검증·모델 실행·감시·lease·종료·CPU 사후 hash 함수의 AST는6554와
동일하다. 바뀐 guardian 함수는 명시적 복구 admission과 그 모드를 허용하는 claim 조건이다.
CPU4/8GiB/swap0/nice19/OOM1000, GPU12,000MiB/.25/context1,024MiB/free16GiB,
기존 poll·deadline·우리 작업 우선 중단을 유지한다. 자원 제한을 완화하지 않는다.

이 v4 학습 이력은 기존 v3 전용 DEV·named-checkpoint validator에 자동으로 등록되지
않는다. 실제 후속 결과가 생기면 별도 버전의 비교/추론 계약에 원본 실패와 복구 경로를
연결해야 한다. 학습 재개 자격은 검사 성능·release·공장 검증 자격을 뜻하지 않는다.

순수 검사는 같은 run·stale pointer의 atomic 교체·원본 비용 보존·정확한 재개 지점·변조
거절, 실제 부모 finally 블록의 부분 감사 보존과 기존 보호 함수 AST 동등성을 확인한다.
작성자는 SSH·모델·GPU 작업을 실행하지 않는다. 실제 CPU proof와 학습 결과는 별도 보고서로
확인한다.

고정된 v4 guardian SHA는
`d130a62de16c913a8aae093f6c0d374f42a49315e10d0630632e94e7a2ee1f9c`,
부모 SHA는 `9d0ea5d1ec4677aa73d4f9686965468455497704dc7307a54a2318938351f0c9`다.
보호 CPU contract8f3e58e4·helperd1c7704f·parentb920db3f를 독립 pin으로 등록했다.
새 guardian187개와 부모62개, 총249개 순수 검사가 통과했다. 기존 v3 검사220개와 현재
보호 CPU 계약 검사30개를 함께 실행한499개 검사도 통과했다. source 등록과 실제 CPU
proof 통과는 다르며, 실제 성공 보고서가 게시되고 재검증되기 전에는 학습을 시작할 수 없다.
