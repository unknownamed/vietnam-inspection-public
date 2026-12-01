# 별도 full FP32 fit scope

`mnc_harness/lab_fp32_fit_guard.py`는 기본 guardian3a7의 별도 버전이다.
원본 SHA는
`3a7e2ba6cc694620ab6cd3c712ff5301a22ca15197e46cad21d7597c36a20659`이며,
원본 파일·CUDA 부모b3·AMP fit client·학습 보호기는 수정하지 않는다.

변경은 `FIT_PROBE_SCOPE`와 같은 값의 `ReviewedCommand.fit_probe_scope` Literal뿐이다.
새 값은 `dfine_x_fp32_micro1_one_optimizer_step_peak_only`이다. 모듈 설명을 제외하고
scope 문자열을 정규화하면 실행 AST 전체가 원본과 같다. 새 학습 모드·재시도·
resource 한도·수명 또는 정리 경로를 추가하지 않는다.

shared fit의 원래 300초 상한, CPU4·cgroup RAM8GiB·swap0·nice19·OOM1000,
allocator fraction .25 이하, GPU 여유·lease·압박 조건은 그대로다. 실제 고정 부모는
기존 12,000MiB/context1,024MiB/free16GiB 정책과 검토된 full-FP32 worker byte pin을
함께 사용해야 한다. AMP worker나 기존 AMP fit 결과를 새 scope로 바꿔 쓰지 않는다.

scope 이름만으로 실제 계산 dtype이 입증되지 않는다. 고정 부모는 별도의 FP32 worker,
source/assets/runtime pin, 정상·불량 두 입력의 FP32 forward/backward와 실제 optimizer
step 한 번, 유한한 gradient·checkpoint roundtrip 및 peak VRAM을 실제 receipt로
검증해야 한다. 기존 AMP 실패 기록은 보존한다. fit 성공도 본 학습이나 성능·공장
검증 성공을 뜻하지 않는다.

본 버전은 기존 private PGID·UID·시작 시각·cwd·cgroup 소유 검증과 ours-first 중단,
짧은 lease·실제 커널 readback·NVML 압박 감시, 외부 unit/proc/GPU 정리 검증을 그대로
사용한다. GPU fraction과 주기적 감시만으로 타인의 갑작스러운 할당까지 보장하지 않는다.
모듈 import는 inert하며 SSH·모델·GPU를 시작하지 않는다.

`tests/test_lab_fp32_fit_guard.py`는 원본 byte SHA 보존, 실행 AST 전체 동등성,
기존 모든 모드의 한도 동등성, 새 scope의 명시적 모드와 구 AMP scope 거절,
Python3.10 syntax/import inert를 확인한다. 실제 ML·프로세스·연구실 실행은 하지 않는다.
