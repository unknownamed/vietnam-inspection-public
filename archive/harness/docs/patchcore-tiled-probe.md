두 장의 native tile·GEMM·합성 compatibility probe
================================================

사용자가 실제 ML 실험을 승인했다. 이 source profile의 실제 실행은 root가
담당한다. 에이전트는 source/pure fixtures/metadata만 확인했다.

```powershell
.venv/Scripts/python.exe -B tools/run-patchcore-local-tiled-probe.py --execute
```

기본은 inert다. 고정된 TRAIN 두 사진(부모가 선택한 정상/불량, 자식에는 라벨
미전달)에서 동일한 typed recipe의1024/stride512/12tile과512/stride256/63tile을
각각 처리한다. 모든 tile의 FP32[1600,1024] 특징, full7984 support GEMM NN,
원공간 pixel-max fusion/cell8[256,306], 첫 tile 반복 SHA를 검사한다.
첫 feature/GEMM 시간, per-tile 집계 timing, CPU fusion overhead와 전체 실제
allocator peak를 기록한다. raw score/grid·검출 판정·확률은 출력하지 않는다.

full7984 support는 byte-qualified whole320 은행32,702,464B를 **kernel timing
support로만** 읽는다. 새 high-resolution candidate bank가 아니며 새 bank에
채택하지 않는다. threshold를 적용하지 않고 candidate fitting/성능 자격은
명시적으로 False다. 512 또는1024의 성능 우위도 이 probe로 입증하지 않는다.
full-run parent의 SELECTED_TILE_SIZE와 모델 source registration은 None으로
닫혀 있다. 실제 probe 결과 뒤 root가 한 구성을 선택하고 full source를 검토한다.

정상 bank 선택은 두 구성 모두 사진당1600으로 동일하다.1024는 tile당133/134,
10×10 strata이고512는25/26,5×5 strata다. 모든 tile/stratum을 포함하며 값/정답에
따른 선택은 없다. full pool798400, projection408,780,800B,1% bank7984가 같다.
3200/photo는 포함하지 않는다.3200과1%면 bank15968이므로 같은8k 후보가 아니다.

source는 기존 private Windows Job/all-native PID identity helper를 유지한다.
CREATE_SUSPENDED→assign→resume, RAM4GiB/CPU4/BELOW_NORMAL, allocator.30,
stable WDDM baseline/freeGPU6GiB 입장→4GiB reserve, 새 외부 GPU PID 또는
불명한 telemetry 시 우리 Job부터 중단한다. host RAM8→4GiB/disk24→16GiB도
보존한다. 전체17158개 installed-runtime pre/post SHA와 source/image/weights/
timing-bank byte SHA를 확인한다. 성공·실패·시간초과180초 모두 Job remaining0과
관찰된 모든 자체 native PID의 실제 GPU 부재를 확인한다. 다른 프로세스는
종료/변경하지 않는다. unchanged probe 재실행은 attempt index가 차단한다.

전체4시간 feasibility는 단순히 두 사진 wall time×674로 계산하지 않는다.
feature forward는 TRAIN bank499 + TRAIN threshold499 + DEV175를 합쳐1173K개,
NN query는674K개다. K=12이면14,076/8,088, K=63이면73,899/42,462다.
여기에 projection/7984-step coreset, pool3.27GB 쓰기/hash, threshold spool156MB
4-pass quantile, staging/source/runtime 검증, parent CPU 평가 및 여유를 더한다.
probe는 candidate coreset과 두 fit 단계의 IO를 측정하지 않으므로 그 시간은
별도 불확실성으로 남긴다. feature per-tile F, NN N, CPU map G를 사용한 식은
`1173*K*F + 674*K*(N+G) + coreset/IO/quantile/staging/runtime/scoring`이다.
GPU actual peak에도 full-fit projected408.8MB와 coreset 임시 buffer가 추가된다.

42개 pure 검사(25 tiled/17 probe):

```powershell
.venv/Scripts/python.exe -B -m pytest tests/test_patchcore_tiled.py tests/test_patchcore_tiled_probe.py -q -o addopts='' --disable-warnings
```

full real-main/fake Job source+input+manifest+dispatch seam, 양쪽 recipe, raw probe
scope/shape/timing/runtime 거부, timeout/new GPU/host pressure/unknown cleanup,
공식 특징/전체 runtime verifier/소유 helper AST 동일성을 검사했다. 모델·Torch·
GPU·SSH·실제 Job 실행은 없었다. 실제 metadata()는 source/runtime manifest/
timing bank byte SHA만 확인했고 NVML/GPU query나 모델 import를 하지 않았다.
