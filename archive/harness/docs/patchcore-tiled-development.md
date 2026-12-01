PatchCore 단일 고해상도 후보
===========================

`tools/run-patchcore-local-tiled-development.py`는 기존 whole320 후보와 별개의
새 local profile이다. 사용자는 실제 모델 실험을 승인했다. 실제 실행은 root가
소스 검토·등록과 실행 자격 확인 뒤 수행한다. 실제 두 사진 timing probe를 통과한
512 프로필을 등록했으며 기본 CLI는 도움말만 출력한다. 에이전트의 모델·Torch·GPU·SSH 실행은
없다. 기존 c55d core, V1/V2 parent/worker, 가중치, 데이터, 원래 결과는 수정하지
않았다. 기존 runtime/weights를 읽기 전용 재사용하며 설치·다운로드를 하지 않는다.

같은 SoliDAIR TRAIN499 정상만 bank에 사용한다. TRAIN43 positive는 bank와
threshold에 들어가지 않는다. DEV175/clean157, 원 GT93/59, 원래 class
surface_defect와 목표 recall≥95%/정상 FPR≤2%를 보존한다. 이미 노출된 DEV이고
별도 CAL·미사용 최종 시험·공장 제품군 전체 자격이 아니다. confidence는 None,
raw squared distance의 정규화나 확률 재명명은 없다.

핵심 변경은 `mnc_harness/patchcore_tiled.py`의 고정 `TiledRecipe`에 담긴다.
각 2448×2048 사진의 native512, stride256, 마지막 경계 보정으로 정확히63개
tile을 모두 읽고320으로 resize한다. 각 tile에서 V2 WR50-2/layer2+3/patch3,
공식 align→pool1024→pool1024 수학은 동결 구현과 동일하다. 새 adapter는 입력
tensor 진입만 tile crop으로 바꾸며 나머지 특징 연산 AST 동일성을 검사했다.

bank 후보 pool은 사진당 정확히1600개다.63개 tile에25개씩 할당하고 seed22로
미리 고정한25개 tile에1개를 추가한다. 각 tile의40×40 patch 격자를5×5개의
8×8 strata로 나누어 모든 stratum에서1개, seed22/opaque photo ID/tile index로
선택한 stratum에서 필요할 때1개를 더 뽑는다. 값/라벨/DEV에 따른 선택은 없다.
선택은 공식 full-pool recipe에 추가한 실험 변경이며 희귀 정상 패턴을 버리는
위험이 있다. 각 사진의 선택 index를 JSONL로 고정·SHA하고 부모가499행을
독립 재생한다. 원사진당1600행이므로 `selected_index//1600`으로 같은 사진의
모든 tile support를 정확히 제외할 수 있다.

기존 검토된 fit_bank를 그대로 사용해798400×1024 FP32 disk pool(3.270GB),
projection128/10starts/seed22/공식 approximate-greedy1%→7984 bank(32.70MB)를
만든다. 사진당63개의 전체 특징을 누적하지 않고 선택 부분만 tensor로 복사한다.
정상 threshold 계산에는 전체63×1600 query를 다시 추출한다. 이것은 threshold
용도의 별도 실제 계산이며 진행/비용에 기록한다. 약206GB의63배 full pool은
만들지 않는다. 정상499과 DEV175의 모든 tile query는 sampling하지 않는다.

새 NN은 bank를 GPU에 한 번32.70MB 적재하고 query256/support1024 block에서
`-2*(q@support.T) + sum(q*q) + sum(support*support)`를 FP32로 계산한다. distance
행렬은1MiB이고 q×support×1024 broadcast는 없다. TF32/autocast를 끈다.
모든 거리의 finite를 clamp 전에 검사하며 음수 수/최솟값을 보존한 뒤 명시적
clamp_min(0)을 적용한다. 부동소수점 축약 순서가 이전 direct-subtract와 달라
bit-identical이라고 주장하지 않는다. recipe/model/policy SHA도 새로 부여한다.

각 tile의 unsmoothed40×40 patch max가 tile score다. bilinear320/sigma4 후
native512로 복원하여 원사진 좌표에 pixel max로 합친 뒤 원공간 cell8 평균을
구한다. 모든 원 경계가 포함되며 GT를 crop하지 않는다. image score는63개 tile
score의 최대값이다. TRAIN499도 이와 동일하게 처리하고 같은 사진 support를
전부 제외한 score로 기존99%/99.5% nearest-rank quantile을 고정한다. 그 정상
점수와 DEV 점수는 독립 calibration score가 아니다. native100와 common5를
분리하여 동결 `score_complete_dev`/one-to-one IoU.5 산술을 사용한다.

전체 bank/threshold/DEV peak는 아직 검증되지 않았다. 정적 주요 buffer는 projected409MB,
bank32.70MB, support4MiB, query1MiB, distance1MiB, 원공간 fusion20.05MB다.
backbone/라이브러리/workspace와 coreset 임시 tensor는 이 표에 포함되지 않는다.
전체 runtime에서 reset 없이 실제 allocator peak와 단계별 사용량을 기록한다.

새 parent는 동결 V2의 private Windows Job/CREATE_SUSPENDED→assign→resume,
모든 native 자식 PID+시작 시각/SID, GPU PID baseline, 새 외부 GPU client 등장 시
우리 Job 중단, 실제 전체 잔여0 확인을 유지한다. 해당 보호 함수 AST는 같고 자원
상수 모듈 경로만 달라진다.4GiB private Job/CPU4/BELOW_NORMAL/allocator.30,
GPU free6GiB 입장→4GiB reserve, host RAM8→4GiB, disk24→16GiB,4시간 상한과
whole17158 runtime pre/post hash를 유지한다. Unicode JSON은 request/master/
batch에 모두 ensure_ascii=False/sorted/compact/UTF8의 단일 codec을 쓴다.
정리·source/input hash·완전175장·sampling/threshold/은행 SHA가 불분명하면
정답 채점을 하지 않는다. 원 V1 실패121.64초, V2 실패806.766초와 명시적 복구
metrics/proof를 provenance에 남기며 기존 bank를 새 전처리 후보에 채택하지 않는다.

순수 검사:

```powershell
.venv/Scripts/python.exe -B -m pytest tests/test_patchcore_tiled.py tests/test_patchcore_tiled_probe.py -q -o addopts='' --disable-warnings
```

43개 순수 검사가 native tile 전 경계/역변환, seed-stratified sampling, 실제499행
byte plan, float64 직접거리/블록 분할/제외, 실제 GEMM 함수의 명시적 fake FP32
tensor, 실제 fusion 함수의 좌표 fixture, 동결 특징/보호 AST, UTF8, 실제 parent
main+fake Job source/input/spec/cleanup 및 unknown/resource 중단을 확인했다.
이 검사는 실제 Tensor/PIL/NumPy/GPU 조합이나 새 peak의 실측 증명이 아니다.
root의 실제 두 사진12/63-tile 특징+GEMM compatibility probe(3c46b0b7)는
완전한 runtime/source/input 전후 검증과 private Job/GPU 정리를 통과했다.
512의 사진당 전체 경로는2.703/2.719초, 그중 feature1.045/1.051초,
GEMM1.386/1.321초였다. 이 probe는 기존 whole320 support bank를 timing에만
사용했으며 새 bank fit·threshold·성능을 검증하지 않는다. root는 성능 우선으로
63개 tile의512/1600 후보 하나를 선택했다. 성능 향상은 실제 고정 DEV 결과
전에는 미확인이다. coreset·추가 I/O·정확 quantile 비용은 작은 probe에 포함되지
않으며4시간 상한 내 완료를 보장하지 않는다.

root 실행 명령:

```powershell
.venv/Scripts/python.exe -B tools/run-patchcore-local-tiled-development.py --execute
```

동결 근거는 `qa-output/patchcore-local-tiled-v1/source-freeze-v1.json`에 보존한다.
