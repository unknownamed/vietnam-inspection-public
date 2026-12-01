# 선정7B의 제한 실험과 저장 결과 재사용

## 후속 현재 범위 · 원 실험 이력 보존

후속TRAIN256 fresh head200과정상CAL128의같은두DEV이미지count개선은 [Casting후속실험](casting-train256-cal128-2026-10-17.md)에분리기록했다. 기존32는16/0/0/16·추가128은63/1/0/64이며작은노출DEV범위의이미지count목표만충족했다. 원정상참조Surface0/12·원bbox0/20은그대로다. 원TRAIN bbox약한감독을추가한 [새Surface919실험](surface7b-bbox-patch-head-2026-10-17.md)은실제GPU3에서진행중이며원GT/목표/결과를소급변경하지않는다. 아래원200회/보정/실패/비용이력은각당시조건의보존기록이다.


2026-10-17의 선정7B 제한 실험 기록이다. Casting 특징 추출224장·CPU head200회와 동일32장 채점, SoliDAIR의 누락541타일 계산·동일32장 채점을 모두 완료했다. Casting head는 미검출2개가 줄었고, SoliDAIR 정상 참조 정책은 불량12장을 모두 놓쳤다. 제품별 약점을 평균으로 숨기지 않는다. 개발 주력 DINOv3-7B를 유지하며 실행 완료·학습·개선·제품 연결 범위를 구분한다. 기존 제품과 모든 저장물·정답·노출·실패 이력은 보존한다.

## 보호 중단의 확인 범위

원 Surface 실행 `00000000-0000-4000-8000-ced6ea71d257`과 Casting 특징 추출 v1 `00000000-0000-4000-8000-c1e9afb3838e`은 09:13 UTC경 host memory PSI full avg10이 1.48%로 고정 중단 기준 0.5%를 넘어 우리 작업부터 중단됐다. 당시 가용 RAM은 각각 62.0931·62.0842GiB, CPU load1은 64개 논리 CPU에서 2.717이었다. GPU3·GPU2 여유는 각각 19,668·32,933MiB이고 타인 프로세스의 식별과 점유는 그대로였다. 타인 작업 종료는 없었다.

이 관측만으로 실제 OOM이나 타인 작업 피해를 입증하지 않는다. private 메모리 제한 부근의 reclaim이 압력을 키웠을 가능성은 가설이다. 새 프로필의 MemoryHigh/MemoryMax를 각각 40/40GiB로 정하고 host RAM 여유·합산 부하·GPU·소유를 다시 확인했다. host PSI 중단 기준 0.5%, host 예비 RAM32GiB, 소유·STOP·타인 작업 보호와 종료 후 정리는 유지한다. 정상 계산을 시간만으로 끊지 않는다.

원 Surface의 저장물은 REF chunk288개와 CAL 지도323개다. 저장 고유 coverage611은 확인된 하한이며 원 실제 호출의 정확한 누적값은 아니다. 중단 직전 미저장 완료 또는 in-flight 호출 수는 미확정이다. 원 실패와 경과2643.172초를 보존하고 성공이나 성능0으로 바꾸지 않는다.

## SoliDAIR의 누락541타일만 연결

새 실행 `00000000-0000-4000-8000-b1da596a4cba`은 연구실 GPU3·CPU4·private RAM40GiB에 배치됐다. 원 REF32/CAL64/DEV32와 2448×2048 사진의 1024×1024 타일9개, 모델·거리 수식·원20 instance bbox를 유지한다. 원2GiB bank를 읽기 전용으로 재사용하고 REF 재추론0회, 보존 CAL323 지도와 겹치지 않는 CAL253·DEV288만 계산한다. 완료 시 고유 coverage는1152이며 신규 계산량은541이다. optimizer 갱신은0회다.

두 GPU 작업의 CPU 한도는 각각4개지만 실제 affinity `0..3`이 겹친다. 독립된 물리 코어8개를 확보했다는 뜻이 아니며 현재 합산 CPU·RAM·PSI와 타인 작업 영향을 함께 관측한다.

실제 사용 버전은 다음과 같다.

- worker: `tools/lab-dinov3-7b-surface-normal-reference-tail541-v1.py`
- 보호 실행기: `mnc_harness/dinov3_7b_surface_tail541_guard_v1.py`
- parent: `tools/run-lab-dinov3-7b-surface-normal-reference-tail541-v2.py`
- 계획: `configs/comparison/surface-7b-normal-reference-tail541-v2.plan.json`

계획 v1은 보존했다. v2는 특징 추출224장 전체 완료를 기다리는 대신 해당 모델의 CPU 로딩 완료와 현재 RAM≥72GiB·PSI≤0.5%·GPU3·합산 부하 확인으로 시작 조건만 조정했다. 학습·정답·계산량을 바꾼 것이 아니다. 원 실행의29핀과 새 실행의46핀을 함께 보존한다.

현재 로컬 실행은 `runtime/dino-7B-surface-normal-reference-tail541-v1/run.json`, 실제 영수증과 지도는 `qa-output/dino-7B-surface-normal-reference-tail541-v1/`에 남긴다. 이미 시작한 작업에 `--prepare`나 `--execute`를 다시 호출하지 않는다. 준비·지표·bank는 로컬 실행 자산이며 저장소만 복제해 즉시 재실행할 수 있는 배포물로 주장하지 않는다.

종료 후 두 번의 소유/GPU 정리, source-post, SSH 종료와 전체864 CAL/DEV 지도 출처를 확인해 같은32장·원20 bbox를 채점했다. CAL64의 사진별 최대 점수 중 최댓값 `0.521236777305603`을 고정 임계값으로 사용하며 strict `>`만 불량이다. native 상위200개·공통 상위5개를 각각 IoU≥0.5의 일대일 매칭으로 기록했다. semantic GT나 지원 유형을 새로 만들지 않았다.

동결 v1 채점기의 준비 폴더와 실제 영수증 폴더가 다른 경로 오류를 계산 시작 후 발견했다. 활성46핀·원 wrapper를 수정하지 않는다. 원 자동 채점 오류를 그대로 남기고, 종료·정리를 확인한 뒤 실제 폴더의 같은 지도를 새 CPU 채점기 v2로 채점한다. 별도 CPU 소스 동결 `qa-output/dino-7B-surface-normal-reference-tail541-v1/CPU-score-v2-source-freeze-v2.json`의 SHA는 `e793f80514c4b7528fc3b2af4e64102eee8176b7315555033210ea4728801944`다.

실제 watcher PID40908·session1·로컬 실행2143은 원 wrapper 자연 종료와 원 v1 경로 오류 보존을 확인한 뒤 CPU 채점기 v2를 한 번 실행해19:26:30 KST에 완료했다. 새 모델 추론·optimizer·SSH는0회이며 CPU 자식 종료·정리를 확인했다. 앞 watcher v1의 신원 상수 불일치는 claim·계산 전에 차단됐고 [원 실패 영수증](../qa-output/dino-7B-surface-normal-reference-tail541-v1/CPU-watcher-start-mismatch-v1.json)을 보존했다(로컬 증거·Git 제외). v2는 해당 상수만 고친 새 파일이며 기존 실행 소스를 바꾸지 않았다.

같은 DEV32(불량12·정상20)의 실제 결과는 TP0/FN12/FP0/TN20이다. 원20 bbox의 native200/common5 위치 일치는 모두0/20이고 예측 box가0개여서 정밀도는 `null`이다. 이를 정밀도0%나 통과로 바꾸지 않는다. 이 정상 참조 레시피는 해당 범위의 검출·위치 목표에 미달했으며, 작은 공개 개발 범위의 결과를 모델 계열의 이론적 상한·현장 성능으로 단정하지 않는다. bank 확대·임계값 sweep이나 같은 계산을 반복하지 않는다. Casting 화면/API를 이 표면 제품에 자동 확대하지 않는다.

## Casting의 image head 한 가지

Casting 특징 추출 v2 `00000000-0000-4000-8000-27bc1e31d31c`는 연구실 GPU2·CPU4·private RAM40GiB에서 동결7B의 특징224개 수집을 완료했다. 원본512×512 RGB를 유지하고 TRAIN128→정상 CAL64→DEV32 순서로 사진당1회 추론했다. 각 patch의 FP32 L2 특징을 평균한 뒤 다시 L2 정규화한4096차원 특징만 head 입력으로 사용했다. CLS는 이 head에 쓰지 않았다. 이 단계의 optimizer 갱신과 기존 정상 REF bank 재계산은0회다. 적재·보호·정리를 포함한 parent wall은2314.656초이며 순수 추론 속도가 아니다. 두 번의 소유/GPU 정리·source-post·SSH 종료를 확인했다.

실제 소스는 `tools/lab-dinov3-7b-casting-image-feature224-v2.py`, `mnc_harness/dinov3_7b_casting_image_feature224_guard_v2.py`, `tools/run-lab-dinov3-7b-casting-image-feature224-v2.py`다. 원 v1 소스와 실패는 보존한다. v2는 자원 프로필의 원인 가설을 검증하는 새 실행이며 이미 학습한 head의 재개가 아니다.

TRAIN은 기존 REF/CAL/DEV와 확인된 이름·원본 식별·SHA·RGB 중복을 제외해 별도 역할을 명시한 공개 개발 사진128장(불량64·정상64)이다. 공식 TRAIN이나 독립 현장 세션으로 주장하지 않으며 알려지지 않은 근접 중복·과거 노출의 한계를 보존한다. 기존 CAL64와 이미 노출된 DEV32(불량16·정상16)는 그대로 둔다.

특징 실행의 자연 종료·정리와224개 특징의 출처·순서·유한값·SHA를 검증한 뒤 로컬 CPU2 thread의 `Linear(4096,1)` head를 AdamW로 실제200회 갱신했다. TRAIN 통계만으로 표준화하고 seed20261017·lr0.001·weight decay0.01·full batch128을 고정했다. weight·bias의 optimizer step은 각각200이며 head SHA가 바뀌었다. 양성·정상 노출은 각각12,800회다. 50/100/200회 저장물과 optimizer·CPU RNG·노출 원장을 보존하고 비교에는 최종200회만 사용했다. head 단계 CPU wall은16.646초, CUDA 초기화와 새 backbone 추론은0회다. 로컬 자식의 정상 종료와 소유 정리를 확인했다.

같은 Casting32의 결과는 TP16/FN0/FP0/TN16·AUROC1.0이다. 기존 정상 참조 baseline TP14/FN2/FP0/TN16보다 미검출2개가 줄어 사전 유망 기준(FP0·FN≤2를 유지하며 count를 엄격히 개선)을 만족했다. 정상 CAL64 logit MAX `0.8369177579879761`을 strict `>`하는 경우만 불량으로 판정했으며 logit은 확률이 아니다. DEV로 저장물·임계값·초매개변수를 고르지 않았다.

새 양성·정상 TRAIN 감독 적응을 추가한 결과이므로 순수 구조의 우위로 해석하지 않는다. 작은 이미 노출된 DEV16불량·16정상에서 관측 검출률100%·오탐0%이며 모집단 오탐률2%·전 제품·실제 공장 성능을 인증하지 않는다. Casting에는 위치·세부 유형 GT가 없어 해당 성능은 미측정이다. 고정 유망 기준을 만족한 제한 개선 결과로 보존하며 정상 참조 제품/API·개발 주력·기존 정책을 자동 교체하지 않는다.

원 결과는 로컬 `qa-output/dino7b-casting-linearhead-v1/actual-oncechain-v1/CPU-qualified/head200/result-v1.json`(SHA `521ddfbd453096c9532e727f577c346023bd01136c8543247cf2c79193ef217e`), CPU 종료는 같은 `CPU-qualified/completion-v1.json`(SHA `f05f00603b68d53d46dfc9554a7a22194617a59965f2701f763e99ba047e8db5`), 특징 실행은 `qa-output/dino-7B-casting-image-feature224-v2/00000000-0000-4000-8000-27bc1e31d31c.json`(SHA `44097650bd4c0c7e142c2dda594ac3fdfbb7ac76d2e2cae12cad8e1c78ee74c0`)에 보존했다. 원장200행·원 종료/정리 검증을 재사용하며 학습·평가를 반복하지 않는다.

고정 레시피·CPU qualifier·trainer는 현재 `qa-output/dino7b-casting-linearhead-v1/`의 별도 동결 실행 자산이다. source-only 게시 때 실행 산출물을 함께 올리지 않으며, 이 경로를 완성형 배포 진입점으로 쓰지 않는다. 필요한 코드의 게시용 버전은 활성 작업 종료 후 바이트와 실행 계약을 보존해 별도로 검토한다.

두 경로의 미완료·환경 실패·채점 오류는 모델 성능0이 아니다. 원 검출률95%·정상 오탐률2%, 검증된 원 bbox 위치 검출률·정밀도90%, 지원 유형 macro F1 .90 목표와 기존 제품 정책은 유지한다. 후보 탐색을 다시 열거나 성능·제품 범위를 자동 교체하지 않는다.

Surface 신규541forward의 parent wall은2683.485초, worker 경과는2648.891초다. 적재·QUIET·보호·정리를 포함한 wall을 순수 GPU 추론 속도로 쓰지 않는다. 원 실패2643.172초와 원 저장 coverage611, 신규541·고유1152 및 원·누적 실제 호출 exact 미확정을 그대로 구분한다. REF·bank·CAL 임계값을 다시 등록하거나 같은 지도를 재추론하지 않았다.

최종 채점은 로컬 `qa-output/dino-7B-surface-normal-reference-tail541-v1/Root-score-v2.json`, SHA `8a8805a76f64c2857eea94b42c59dc052855e67d3f15ed3162b8db49fed18e1c`다. 새 원 실행 보고서 SHA는 `1455e00a65d91f5025d488b443cffe7934229b887ce990a268a6c0a037686481`, CPU 후속 완료 SHA는 `c9af97ec0b69507c18ee131edf2df3bbe8d81b8dba400e8f0b14f4cd3eb3fe7d`다. 원 실행·원 v1 채점 오류·source freeze·실패 원장은 성공으로 다시 쓰지 않았다. 미완료를0점으로 만든 결과가 아니라 유효한 전체 출력과 원 GT를 채점한 목표 미달이다.


## TRAIN 범위256의 제한 개선 · 두 DEV 분리

별도 TRAIN 범위 확대 실험도 완료했다. 평가사진을 제외한 새 불량64·정상64장만128forward·141.297초에 추가하고, 보존 특징352장을 재사용해 TRAIN256(불량128·정상128)으로 fresh image head를 실제200회 학습했다. 새 optimizer/RNG의 별도 run이며 이전 head200 재개가 아니다. 같은 CAL64 MAX logit 규칙으로 추가 DEV128은 TP64/FN0/FP1/TN63(검출100%·정상오탐1.5625%), 기존 DEV32는 TP16/FN0/FP1/TN15(정상오탐6.25%)였다. 원 TRAIN128 head의 추가128 미검출5개는 줄었지만 기존32장의 정상 오탐이0→1로 악화됐다. 보조 합산160은 TP80/FN0/FP2/TN78·정상오탐2.5%라 전체 동시 목표를 달성하지 못했다. 양쪽 결과·기존 최고 저장물·원 정답/분모와 두 임계값 이력을 보존하고 제품/API를 자동 교체하지 않는다. 원 위치·유형 GT가 없어 그 성능은 미측정이다. CPU4.538초·실제 weight/bias200step·각 양성/정상25600노출·학습 전후 head SHA 변화·50/100/200 저장물/optimizer/RNG·private CPU Job 잔여0을 확인했다. 새 TRAIN256 통계와 최종200회만 사용했고 새 cut -2.7589328289031982는 같은 정상CAL64의 최대 logit이며 DEV로 고르지 않았다. 고정200회 후 추가 TRAIN 학습은 멈추고 정상 보정 범위의 한 원인만 별도 사전 고정해 확인한다.
