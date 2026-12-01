PatchCore whole320 진단과 다음 단일 후보
=====================================

고정 whole320 후보는 통과하지 못했다. 명시적 codec 재검증의 원래 metrics
SHA `14a34f471a14cec6829da21e855204dd695612546f0dbe0da143c5a9903a6f56`,
proof SHA `f2e422fecee3e006ce6efdc474dd8d52c42c91d0fcf04853dce2999849784a47`
와 원실패·비용·정답·임계값은 변경하지 않았다.

새 집계 진단은 `qa-output/patchcore-whole320-posthoc-v1/diagnostic.json`, SHA
`e05a90625cd74764d4cb4b6d6b757af3db2e923238cbeb7767dccc2000aed43a`이다.
raw prediction·score grid·샘플별 라벨은 출력하지 않는다. 모델·GPU·SSH·추론
없이 기존 25개 batch를 하나씩 읽은 CPU 산술이며, 고정 native counts와
정확히 일치하는지 확인했다. 새 실행 정책이나 성능 자격 증명이 아니다.

| 진단 | 전체 DEV175 | 공통 clean157 |
|---|---:|---:|
| 이미지 AUC, 동점 1/2 처리 | 0.641664 | 0.644731 |
| 정상 FP≤2/122에서 관측상 가능한 최대 TP | 1/53 | 1/35 |
| 해당 사후 관측 TPR | 1.89% | 2.86% |
| 고정 이미지 gate/영역 임계값의 위치 정답 | 0/93 | 0/59 |
| 이미지 gate만 제거한 고정 영역 임계값의 위치 정답 | 3/93 | 2/59 |

사후 ROC의 관측 최선 threshold는 이미 노출된 DEV의 진단용이다. 이를 CAL이나
새 검증 정책으로 채택하지 않는다. 같은 image score에 어떤 단조 threshold를
적용해도 이 DEV에서 95% recall과 FP≤2를 함께 얻을 수 없다는 결과다. 영역
임계값까지 모든 경우를 탐색한 결과라는 주장은 하지 않는다. 현재 영역 임계값을
유지하고 gate를 없애면 정상 113/122장에 영역이 존재한다.

원래 93개 GT의 짧은 변은 whole320의 40×40 특징 격자에서 중앙값 1.47칸,
24/93개는 1칸 미만, 57/93개는 2칸 미만이다. sigma4 smoothing과 전역 최대점수가
미세 결함/배경을 구별하기 어려운 원인일 가능성이 있다. 이것만으로 고해상도
후보의 개선을 입증하지는 않는다. TRAIN499 threshold 점수는 같은 원사진의
선택 support를 모두 제외한 거리이고 DEV는 전체 normal bank의 거리다.
두 분포를 같은 독립 calibration 점수로 간주하지 않는다. TRAIN43 positive의
raw cache는 현재 없으며, 이 진단에 그 사진을 추가 추론하지 않았다.

권고하는 다음 후보는 하나다: WR50-2 V2의 원래 patch aggregation을 유지한
`native1024_tile320_stratified1600_matrix_fp32_v1` 실험이다. 사용자는 실제 ML
실험을 승인했다. 별도 프로필의 구현·소스 검토·실행 자격 검증 전이며 기존
후보와 별개의 새 프로필이 필요하다. 실제 실행은 root가 담당한다.

- 각 2448×2048 원사진에 1024×1024, stride512, 끝 경계 고정 tile12개를
  배치한다. 모든 tile을320으로 입력하고 원 좌표로 정확히 역변환한다.
  320 한 장으로 축소하는 경우보다 원공간 특징 간격이 약2~2.39배 촘촘하다.
  GT 자르기나 결함 위치에 따른 tile 선택은 하지 않는다.
- bank는 같은 TRAIN499 정상만 사용한다. 12×1600 patch 중 사진당 정확히
  1600개를 seed22의 고정 공간 층화 방식으로 선택한다. tile당133개와
  미리 지정한4개 tile의 추가1개를 사용하며 40×40 격자 전체를 층화한다.
  선택은 값·GT·DEV 통계와 무관하다. 이 **pre-coreset sampling은 공식 full
  pool recipe와 다른 실험 변경**이다. 희귀 정상 패턴을 버리는 위험을 기록한다.
- 선택된798400×1024 FP32 pool만3,270,246,400B disk에 저장한다. projection128,
  공식 ten-start approximate-greedy,1% coreset의7984 bank(32,702,464B)는 유지한다.
  정상 threshold 계산 시 필요한 tile 특징은 동일한 고정 입력에서 다시 추출한다.
  이는 threshold 계산을 위한 별도 용도이며 실제 반복 노출/비용을 기록한다.
  약39.2GB의 모든 고해상도 특징 cache는 만들지 않는다. DEV는 tile의 모든
  patch를 평가하며 bank sampling을 query에 적용하지 않는다.
- NN은 query256/support1024 block의 FP32
  `sum(q*q)+sum(b*b)-2*q@b.T`로 계산한다. TF32/autocast를 끄고 finite를 검사하며
  FP32 cancellation으로 생긴 음수의 수·크기를 기록한 뒤 명시적 max(0,d)를
  적용한다. 이전 direct-subtract/square/sum과 대수적으로 같은 squared-L2지만
  **부동소수점 축약 순서와 raw score가 달라질 수 있다. bit-identical이라고
  부르지 않는다.** 새 수학/정밀도·threshold·bank·source SHA가 필요하다.
- tile별 원래 bilinear320/sigma4를 원 tile로 복원하고 겹침은 원공간 pixel
  max로 합친 뒤 cell8 평균을 계산한다. image score는 12개 tile의 unsmoothed
  patch 최대값이다. native100/common5, 원본175/GT93과 clean157/GT59는 보존한다.
  새 TRAIN 정상도 동일한12-tile 처리를 거쳐 기존99%/99.5% quantile과
  same-original-image support exclusion 정책을 적용한다. DEV로 정규화·bank·
  threshold를 선택하지 않는다. raw 거리는 확률이 아니며 confidence는 None이다.
- 같은 로컬 shared-desktop private Job4GiB/CPU4/BELOW_NORMAL, allocator.30,
  GPU admission6GiB/reserve4GiB, host RAM8→4GiB, disk24→16GiB, 전체4시간 상한을
  유지한다. 예상 주 메모리는 backbone + projected409MB + bounded matrix1MiB
  수준이지만 실제 peak를 보장하지 않는다. root의 새 작은 math/feature probe로
  finite·좌표·negative cancellation·실제 peak와 cleanup을 확인한 뒤 전체 실행한다.
  LAB D-FINE와 병렬 LAB 실험은 하지 않는다.

이후 필요한 TRAIN43 positive cache는 새 요청/목적·원시 SHA·노출 기록을 갖춘
별도 TRAIN inference다. 정상499 exclusion spool을 그 cache로 재명명하거나,
DEV ID→라벨 lookup을 후처리 학습에 넣지 않는다. 현 단계에서는 source-only
설계이며, 새 모델 계산·다운로드·가중치/원본/동결 소스 변경은 없었다.

순수 검사:

```powershell
.venv/Scripts/python.exe -B -m pytest tests/test_patchcore_posthoc_diagnostic.py -q -o addopts='' --disable-warnings
```

10개 검사는 완전/역순/동점 AUC, 실제 attainable inclusive threshold와 FP cap,
동점의 임의 분할 금지, strict finite/boolean label과 사후 비자격을 확인했다.
`tools/diagnose-patchcore-whole320.py`는 기본 inert이고 `--execute`에서만 집계
진단을 새 폴더에 독점 생성한다. 현재 결과는 이미 생성되어 있으므로 동일 명령은
기존 결과를 덮어쓰지 않는다. 이후 실제 진단 재실행은 root가 결정한다.
