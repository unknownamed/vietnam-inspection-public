# V4 전체 FP32 실험 계약

V3 실제 fit UUID `00000000-0000-4000-8000-29301e4fc0d4`는 유한 loss를 계산했지만 positive scaled backward 뒤33,522,680개 NaN, 양의 Inf5개·음의 Inf19개로 실패했다. normal scaled backward는 유한했다. scale65536, loss normal약0.05253·positive약73.10095, optimizer update0·checkpoint 없음이다. 실제 외부 정리는 True였다. 이 결과를 AMP 정상 동작이나 모델 성능의 근거로 승격하지 않는다.

새 `dfine_worker_v4.py`는 전체 FP32를 독립적으로 검증한다. V3 소스6f86·기존 실패·TRAIN542·geometry410·원래 설정·COCO·공식 소스는 그대로 보존한다. 아키텍처·수치 loss 식·학습률·데이터·판정 기준을 바꾸지 않는다.

모델·floating buffer·입력·loss·backward는 FP32다. autocast를 호출하지 않으며 진입 시 ambient CUDA autocast가 켜져 있으면 거부한다. 자기 프로세스의 CUDA matmul·cuDNN TF32도 끄고 읽어 확인한다. 다른 프로세스·GPU 설정은 바꾸지 않는다. 모델 floating parameter/buffer가 FP32인지 검사한다. 추론도 FP32로 실행한다.

`TrainSettings410.amp="fp16"`은 변경하지 않고 원래 선언으로 보존한다. 이 워커에서는 그 선언이 실행 precision을 선택하지 않는다. fit·numeric·checkpoint 본체·sidecar·prediction 영수증에 아래 필드를 명시한다.

| 필드 | 값 |
|---|---|
| precision_policy | full_fp32_model_loss_backward_v1 |
| runtime_precision_override | true |
| settings_amp_declaration | fp16 |
| settings_amp_controls_runtime | false |
| scaler_enabled | false |
| autocast_enabled | false |
| tf32_allowed | false |
| effective_grad_scaler_scale | 1 |

기존 checkpoint API를 유지하기 위해 `GradScaler(enabled=False)`를 사용한다. 실제 effective scale1·disabled를 확인하며 checkpoint의 scaler state는 빈 dict다. 재개·추론은 해당 precision metadata와 빈 scaler state를 검사한다. 기존 AMP checkpoint를 새 precision checkpoint로 조용히 취급하지 않는다.

fit scope는 `dfine_x_fp32_micro1_one_optimizer_step_peak_only`다. 정상·불량2개 exposure를 평균내 실제 optimizer step1과 discard 목적 checkpoint roundtrip을 확인한다. raw/weighted loss의 비유한 값은 실패하며 gradient를 sanitize하지 않는다. gradient phase는 `negative_after_fp32_backward`, `positive_after_fp32_backward`, `after_disabled_scaler_unscale_before_clip`이고 각각 scale1이다. 비유한 개수·finite 최대·FP64 norm·phase 및 안전한 예외 위치를 기존 제한된 numeric/failure 영수증에 보존한다. 자동 재시도·backoff는 없다.

FP32 fit 성공에는 새 전용 guardian scope·worker/asset/source SHA·실제 환경·전체 runtime 전후 검증·실제 peak 및 외부 정리가 필요하다. allocator12,000MiB·fraction0.25·context1,024MiB·reserve16GiB·RAM8GiB 제한은 확대하지 않는다. 기존 AMP peak 약3GiB로 FP32 메모리 충족을 보장하지 않는다. 자원 압력은 우리 작업 우선 중단 조건이다.

V4 전용30개·V3 20개·기존 TRAIN36개를 합쳐86개 로컬 검사가 통과했다. fake tensor/직렬화 fixture로 precision 경계·disabled scaler metadata·checkpoint sidecar·strict loss·gradient·기존 source 보존을 검사했다. 실제 Torch/model import·backward·SSH·GPU 실행은 하지 않았다. 실제 안정성·개발 목표·공장 제품군 적합성은 아직 확인되지 않았다.
