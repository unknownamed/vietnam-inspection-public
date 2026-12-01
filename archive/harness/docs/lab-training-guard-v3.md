# D-FINE full FP32 학습 guardian v3

`mnc_harness/lab_training_guard_v3.py`는 동결된 v2 소스
`6c776f7c6424af2ef1a8e836c90417dcd071514202faec1c81bee89e26ff0e24`의 별도
프로필이다. b785 학습 보호 구현과 3a7 기본 guardian, 실패한 AMP 프로필과 기존
실험 증빙을 보존한다. 자원 감시·소유 검증·lease·종료·CPU 사후 검증 함수의 AST는
v2와 같다. 새 파일은 FP32 worker와 실제 fit·수치·checkpoint 증빙의 연결을 바꾼다.

고정 worker는 `dfine_worker_v4.py` SHA
`1f2f785b928d8a734cdf3f0a544bc3a1ff40c6478fe30df55f944aa63e4eca5e`이며,
원격 entry는 `/tmp/mnc-harness-1015/assets/dfine-fp32-v5/code/mnc_harness/adapters/dfine_worker.py`다.
같은 root의 `assets.v5.json` SHA는
`2c82961042a89198cd4da58b24e40530964450cc1e66bccafd6e8e24432766cf`다.
기존 TRAIN542·COCO 초기값·geometry410f·40epoch settings·원본 라벨과 분할은 유지한다.

실제 fit는 FP32 guardian caed와 `run-lab-dfine-fit-v4.py` SHA
`269270aaaba89e49342e8faac2d8d1d68c764c399f847bc3af8871b6eb6334c3`를 사용한다.
실제 UUID `00000000-0000-4000-8000-6864485a0ca4`는 두 입력과 optimizer step 한 번,
세 gradient 점검의 유한성, checkpoint roundtrip 및 외부 정리가 확인됐다. 원본 보고서
SHA는 `da50b6eb1f907cd89da14d25e5631cd9a8800733af01d1f53966dbb39f6d948e`다.
이 결과는 학습 자원 적합성 증빙이며 16개 accumulation 본 학습이나 검사 성능을
입증하지 않는다. probe checkpoint는 `fit_probe_discarded`로 유지하고 학습은 COCO에서
새로 시작한다.

부모와 guardian은 실제 raw fit receipt·numeric artifact·checkpoint readback·sidecar의
byte SHA와 동일 binding/runtime을 검증한다. 부모는 checkpoint validator와 별도의
numeric validator를 모두 호출한다. 과거 fit 실패와 진단은 성공으로 승격하지 않는다.

수치 증빙과 학습 checkpoint에는 다음 8개 필드가 필요하다.

```json
{"precision_policy":"full_fp32_model_loss_backward_v1","runtime_precision_override":true,
 "settings_amp_declaration":"fp16","settings_amp_controls_runtime":false,
 "scaler_enabled":false,"autocast_enabled":false,"tf32_allowed":false,
 "effective_grad_scaler_scale":1.0}
```

legacy settings의 `amp=fp16`은 보존하면서 실제 모델·loss·backward는 FP32로 명시한다.
세 gradient phase는 `negative_after_fp32_backward`, `positive_after_fp32_backward`,
`after_disabled_scaler_unscale_before_clip`이고 scale은 모두 1이다. NaN·Inf 대체,
자동 scale 변경, 숨긴 optimizer 재시도는 허용하지 않는다.

학습 chunk는 기본 1,800초·최대 3,600초이며 CPU 사후 검증에 180초를 남긴다.
CPU4/8GiB/swap0/nice19/OOM1000, lease15초 이하, poll 목표 .25초와 최대 감시 공백
.5초, allocator12,000MiB/fraction.25/context1,024MiB/free16GiB를 유지한다.
압박·새 외부 계산·lease 상실 때 우리 소유 group을 먼저 종료한다. 추가 GPU 저장을
기다리며 종료 유예를 늘리지 않는다. GPU allocator와 NVML 감시가 타인의 갑작스러운
할당을 완전히 보장하지는 않는다.

모델 종료 후 CPU source/runtime full SHA 검증 중에도 lease·커널 제한·자원 감시를
계속한다. 자동 다음 chunk는 이미 완성된 checkpoint+sidecar, 실제 raw SHA, optimizer
경계 cursor, 증가한 durable update, CPU 사후 검증 및 실제 외부 cleanup이 모두 있어야
한다. 부분 accumulation은 버린다. 저장 중 checkpoint와 sidecar가 어긋나면 hold한다.
성공·실패·시간 초과·SSH 단절 모두 우리 unit·process group·watcher·GPU 점유 정리가
필수다. 자격은 학습 재개에 대한 것이며 성능·공장 검증 자격을 뜻하지 않는다.

순수 검사 170개는 명시적 fixture만 사용한다. 이 구현 작성자는 SSH·ML·GPU 작업을
실행하지 않았다. 실제 fit는 부모 실행자가 수행한 보존 보고서로 별도 연결된다.
