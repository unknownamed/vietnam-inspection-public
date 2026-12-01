# FP32 D-FINE fit 부모 검증

`tools/run-lab-dfine-fit-v4.py`는 V4 worker1f2f와 FP32 전용 guardian caed를 사용하는 고정2사진·optimizer1step 시험이다. 기본 실행은 아무 작업도 하지 않는다. 실제 lab 실행은 root가 담당하며 명시적 `--execute`가 필요하다. 임의 모델·데이터·명령·resume 인수는 받지 않는다.

새5파일 FP32 번들의 실제 CPU 검증40e14948 및 root 영수증681de873, 원래701파일 TRAIN 검증, CUDA arithmetic 성공, 고정 환경·정리 증거를 연결한다. 이전0353327a AMP 실패의 원본 report·numeric SHA, 유한 loss·비유한 positive scaled gradient·optimizer0·실제 외부 정리를 검증하고 비용을 보존한다. 이전14f diagnostic의 original self-cleanup False와 별도 external quiescence True도 서로 바꾸지 않는다.

현재 guardian은 하나의 캐시된 모듈에서 로드한다. 현재 policy/spec/command/runtime registration은 모두 그 모듈의 타입을 사용한다. 과거 증거는 frozen CUDA 부모의 guardian3a7 및 당시 타입으로 검증한다. 기존 CUDA·fit-v3·AMP worker·guardian은 수정하지 않는다.

실행 scope는 `dfine_x_fp32_micro1_one_optimizer_step_peak_only`, 총300초·allocator12,000MiB·fraction0.25·context1,024MiB·GPU reserve16GiB·CPU4·RAM8GiB·swap0이다. 원래 TRAIN542·설정·공식 source·COCO를 보존한다. FP32 model/loss/backward, autocast False, disabled scaler1, TF32 False와 원래 settings AMP 선언에 대한 명시적 runtime override8개 필드를 fit·numeric·checkpoint sidecar에서 검증한다.

성공은 실제 optimizer1step·2exposures·checkpoint byte SHA/sidecar roundtrip·세 FP32 gradient phase의 NaN/Inf0·유한 norm·loss·재시도0·치환 False·환경 전후 전체 hash·typed NVML 외부 정리를 모두 요구한다. numeric256KiB/failure-details32KiB는 성공 여부와 관계없이 읽는다. checkpoint는 정지한 own unit의 정확한 UUID 경로에서 최대1GiB·64MiB/s·40초의 raw hash만 읽으며 모델을 역직렬화하지 않는다. 동일 실패의 근거 없는 재시작을 차단한다.

부모40개 로컬 검사는 fake serialization·변조·타입·precision·실제 보존 report의 읽기 전용 검증을 사용했다. SSH·credentials·Torch/model/GPU 실행은 하지 않았다. 실제 fit 성공·학습 완료·성능 목표 달성·공장 적합성을 선언하지 않는다.
