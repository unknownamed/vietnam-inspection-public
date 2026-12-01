# D-FINE 수치 계산 v4 학습 프로필

`lab_training_guard_v2.py`는 동결된
`lab_training_guard.py` SHA
`b78575d24bee450a16f755a4a096c6bc5fc13d6bd0be93b1795f20fca1d27d57`의
별도 복사본이다. 이전 파일·3a7 기본 guardian·worker83·기존 fit client와 실험 기록은
수정하지 않는다. 자원 보호와 소유 검증, lease, 중복 실행 장부, CPU 사후 검증,
durable checkpoint 재개는 이전 버전의 동일 함수를 유지한다.

새 프로필은 model AMP FP16과 autocast 밖의 FP32 stock criterion을 사용하는 worker
`6f86ba1a43ef5f06f7558c8a1b4002b1297fc54eaf24ca1e1ab1caae285a1045`를
고정한다. 원격 경로는
`/tmp/mnc-harness-1015/assets/dfine-numerics-v4/code/mnc_harness/adapters/dfine_worker.py`이다.
assets 경로는 같은 root의 `assets.v4.json`, byte SHA는
`a6ebc6ef875ade4e940d6425d867d3267d46f4b235a56627aa558c5f051cc01e`이다.
assets의 runtime pin은 worker6f86과 기존 geometry/training 모듈410f 두 개뿐이며,
명령의 readonly pin에도 있어야 한다. 원본 COCO 초기값, TRAIN542 manifest,
settings40epoch, 데이터 라벨·분할·crop geometry와 기존 평가 기준은 바꾸지 않는다.

`TRAINING_FIT_CLIENT_SHA256=None`이면 실제 부모 등록이 없으므로 모델 시작 전 거절한다.
검토된 `run-lab-dfine-fit-v3.py`의 byte SHA가 등록된 뒤에도 실제 성공한 fit receipt,
probe checkpoint raw readback·sidecar, 같은 모델/runtime binding과 실제 정리 증빙이
모두 필요하다. 실패한 v2 fit나 예외 진단을 성공으로 바꾸지 않는다. 별도의 임의
enable 플래그나 새 사용자 승인 단계는 추가하지 않는다. import와 단위 검사는 inert다.

등록된 fit-v3 client는 `a52778ed1fd8c3a2f88e986eaf9c677e7a8d14224e7cd1390ac3c192708af8ba`이다.
실제 worker6f86 fit `00000000-0000-4000-8000-29301e4fc0d4`는 양수 입력의 scaled
gradient overflow로 실패했다. 이 프로필은 학습을 승인할 수 없다. 후속 full FP32는
별도 버전과 실제 fit 증빙을 사용하며 이 기록을 바꾸지 않는다.

## 수치 artifact 연결

기존 `training-approval.json` 필드는 그대로다. 새로운 numeric pin은 fit receipt의
`numeric_diagnostics_sha256`와 고정 경로
`<FIT_UUID>/fit-probe/numeric-diagnostics.json`에서 유도한다. 부모는 이를 readonly pin에
넣고, 실제 원본을 읽어 다음 post audit record를 보관한다.

```text
post_exit_audit.numeric_diagnostics = {value:<actual JSON>, sha256:<raw SHA>, bytes:<actual count>}
```

guard는 private 파일의 SHA·원본 byte 수와 다음 실제 결과를 확인한다.

- 같은 8개 모델 binding, precision policy `model_amp_fp16_loss_explicit_fp32_v1`,
  최종 phase `probe_completed`.
- 정상과 불량의 두 loss map이 fit receipt와 같고 모든 값과 합계가 유한함.
- 두 입력 노출, optimizer step 한 번, 자동 overflow 재시도 0회,
  nonfinite loss 대체와 raw tensor 저장 없음.
- 순서가 `negative_after_scaled_backward`, `positive_after_scaled_backward`,
  `after_unscale_before_clip`인 세 gradient 점검. 실제 gradient parameter·element 수가
  양수이며 NaN/양의 Inf/음의 Inf 원소가 0개이고 FP64 norm과 최대 절댓값이 유한함.
  진단은 gradient 자체를 수정하지 않음.

단순 `fit_passed=true`나 numeric 성공 boolean으로 원본 artifact를 대체할 수 없다.
fit-v3 부모를 읽는 후속 학습 client도 기존 `fit_result_verified`와 별도의
`numeric_result_verified`를 **둘 다** 호출해야 한다. guard는 수치 artifact를 자체적으로
다시 확인하므로 부모 success pointer 한 필드만 신뢰하지 않는다.

## 학습 chunk와 복구

scope는 기존 `dfine_x_original_train_shared_chunk_v1`이다. 기본 1,800초·최대 3,600초
chunk, CPU 사후 검증 180초 reserve, CPU4/8GiB/swap0/nice19/OOM1000,
allocator12,000MiB/fraction.25/context1,024MiB/free16GiB, lease15초 이하와 기존 압박
감시를 유지한다. 하드 deadline·압박·lease 상실 때는 동일 소유 증거를 확인한 우리
group만 먼저 종료한다. GPU에서 추가 저장 작업을 기다리는 종료 유예를 늘리지 않는다.

정상 chunk 시간 종료 뒤에도 이미 완성된 checkpoint+sidecar의 실제 byte 해시,
optimizer 경계 cursor·update·노출 수, 이전보다 증가한 durable 진행,
GPU 종료 후 CPU source/runtime 검증, 실제 외부 정리가 모두 있어야 자동 재개할 수 있다.
부분 accumulation은 버리고 이미 검증된 durable pair만 이어간다. 저장 사이에 죽어
checkpoint와 sidecar가 어긋나면 hold한다.

실제 fit는 정상·불량 각각 한 microbatch를 확인하는 두 입력 probe다. 16개 accumulation의
본 학습은 별도 경계이며 첫 optimizer update에서도 수치 오류가 발생할 수 있다.
본 학습의 clip 실패는 진단을 보존하고 중단해야 한다. 자동 scale 변경·NaN 대체·
무근거 재시도로 숨기지 않는다. 부모는 실패 때도 정리 후 bounded metadata·checkpoint
readback을 시도하되 실패 장부와 비용을 보존하고 자동 다음 chunk를 시작하지 않는다.

GPU allocator fraction과 샘플링만으로 타인의 갑작스러운 메모리 할당까지 보장하지
않는다. 실제 커널 제한과 NVML·호스트 조건이 입증되지 않거나 경합이 생기면 우리 작업을
먼저 멈춘다. 성공·실패·시간 초과·SSH 단절 모두 우리 unit, process group, watcher와
GPU 잔여 점유의 실제 외부 정리가 필수이다.

## 검증 상태

새 테스트는 기존 102개 guard 계약을 이 버전에 적용하고, b785의 보호 함수 AST 동일성,
원본 소스 보존, 새 worker/assets byte pin, 실제 numeric artifact 누락·변조·재시도·
비유한 gradient·옛 client/프로필 거절을 추가한다. 테스트는 명시적 fixture만 사용하며
ML import, 역직렬화, SSH와 GPU 실행은 하지 않는다. 실제 fit나 본 학습 성공을 이 문서가
확인하지 않는다.
