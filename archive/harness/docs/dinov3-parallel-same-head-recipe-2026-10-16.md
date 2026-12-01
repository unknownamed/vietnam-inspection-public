# DINOv3 두 후보의 병렬 준비: 같은 bbox head 제안

2026-10-16. 최신 사용자 지시에 따라 **D-FINE 최종 DEV를 기다리지 않고 독립 후보의 구현 준비를 병렬 진행**한다. 이전 접근 문서의 ‘ADEV 전 head 구현을 시작하지 않는다’는 순서만 이 새 제안으로 대체한다. 기존 문서·후보·비용·실패·원시 결과는 보존한다. 이번 산출물은 검토할 레시피이며 head 코드, 실행 등록, 접근 승인, 성능 결과가 아니다.

범위는 기존 `dinov3-7b-lvd-boxhead-v1`와 `dinov3-l-lvd-same-boxhead-control-v1` 둘뿐이다. 같은 TRAIN bbox 감독 head를 비교하며 공식 COCO detector, 정상 memory, 새 모델 계열을 추가하지 않는다. D-FINE을 복제해 동시 학습하는 계획도 아니다.

## 지금 먼저 고정할 것

| 항목 | 두 후보에 공통인 제안 |
| --- | --- |
| 데이터 | 기존 SoliDAIR TRAIN542=정상499/양성43/GT56. 원래 TRAIN/DEV175·clean157·GT·노출 이력 보존 |
| 공간 입력 | 원본2448×2048, native512/stride256의 끝점 포함63 tile. 각 tile을 bicubic1024로 확대, center crop 없음. 정규화는 ImageNet mean/std 한 번 |
| backbone | 동결·eval·no_grad. BF16 backbone 실행은 새 수치 프로필이며 원 배포 F32와 bit 동일하다고 하지 않음. neck/head/loss는 FP32, TF32 off |
| 중간층 | 7B `[9,19,29,39]`/4096 channels, L `[5,11,17,23]`/1024 channels. class/storage token 제외, norm=True, 각64×64 |
| neck | 각 층의 학습 가능한1×1 projection→256 channels. 깊이 순서대로 bilinear×2(align_corners=False), identity, average-pool2, average-pool4. 네 map에 TorchVision FPN256+LastLevelMaxPool: FCOS strides8/16/32/64/128 |
| head | TorchVision0.24.1 FCOSHead(256, one anchor, one foreground, four convs/branch). FCOS matcher·focal/GIoU/centerness loss와 box coder를 재사용. surface_defect=foreground0, 정상은 empty target |
| 학습 pool | 양성 bbox와 교차하는 모든 tile + 정상 사진마다2×4 공간 strata에서 seed hash로 고른8개 tile. TRAIN 메타데이터 산술상265+499×8=4,257 tile. 원 bbox는 교차부만 정확히 clip/scale하고 mask GT로 바꾸지 않음 |
| 학습 | seed20261016, 12 epochs, 매 epoch pool 전체를 결정적 shuffle. microbatch1/gradient accumulation8(마지막 잔여분은 실제 수로 나눔). AdamW lr0.0003/weight_decay0.01, 첫 epoch linear warmup 후 cosine→0, clip norm1.0. 수평 flip p=.5만 사용, 새 crop/blur/색상 선택 없음 |
| TRAIN 선택 | 원사진 단위3-fold, 같은 사진의 모든 tile은 같은 fold. 기존5개 파일명 후보 그룹과 positive 여부로 층화한 뒤 seed hash 순서 round-robin. 검증된 실물·세션 독립 fold라는 주장은 하지 않음. head 초기화/optimizer는 fold별 새 상태 |
| 최종 fit | 3-fold에서는 threshold만 선택. epoch/LR/head 탐색 없이 동일12epochs를 TRAIN542로 한 번 최종 fit. 두 backbone의 규칙은 같고 입력 projection 폭·상대 층만 다름 |

이것은 **새 SoliDAIR 검출 레시피 제안**이다. 공식 중간층 API의 네 출력은 같은 공간 해상도이므로 위 neck이 다중 해상도를 만든다. Meta 공식 detector를 재현했다거나 bilinear 확대가 새 세부 정보를 만든다고 하지 않는다. 공식 중간층의 token 분리·reshape와 정규화 상수는 [고정 DINO 소스](https://github.com/facebookresearch/dinov3/blob/6876159a11b4df116f30f667f8c9888617df0751/dinov3/models/vision_transformer.py), [변환 소스](https://github.com/facebookresearch/dinov3/blob/6876159a11b4df116f30f667f8c9888617df0751/dinov3/data/transforms.py)를 따른다. FCOS/FPN의 검출 산술은 [TorchVision FCOS](https://github.com/pytorch/vision/blob/v0.24.1/torchvision/models/detection/fcos.py), [FPN](https://github.com/pytorch/vision/blob/v0.24.1/torchvision/ops/feature_pyramid_network.py)를 고정 참조한다. 실제 head 코드의 전체 의존성 핀·동등성 검사는 구현 후 필요하다.

정상8tile 선택은 계산을 제한하는 **후보 설계 선택**이며 정상63개 뷰를 모두 학습했다고 표시하지 않는다. DEV는 원사진마다63개를 모두 추론한다. TRAIN56개 원 bbox의 최소 short side는11.280384px였지만, 이것을 subtype/미세결함 GT로 쓰지 않는다. 구현 전 순수 geometry fixture에서 모든 원 bbox가 적어도 한 tile의 FCOS foreground point에 배정되는지 확인한다. 미배정이 생기면 실제 fit 전에 레시피 successor로 수정·재고정하며 GT를 넓히지 않는다.

## 점수·선택·평가 경계

FCOS score는 `sqrt(sigmoid(class_logit)×sigmoid(centerness))`이며 보정 확률이 아니다. raw floor=.005, tile/global NMS IoU=.5, native 최대100개, common first5 별도, region threshold=.1을 고정 제안한다. 원좌표는 tile offset과 정확한2배 resize 역변환으로 복구하고 원래 이미지 범위에 clip한다. 단일 파이프라인이며 다른 후보의 박스를 합치지 않는다.

원사진 TRAIN OOF 정상499개 image-max score의 nearest-rank q={.98,.99,.995}를 image cutoff 후보로 쓴다. strict comparison/ties는 원 scorer 계약을 따라 실제 count로 검증한다. OOF FPR≤2%인 cutoff 중 positive recall→IoU matched→낮은 FP→높은 cutoff 순서로 하나를 고른다. 만족하는 cutoff가 없으면 OOF 실패를 기록하고 세 cutoff 중 낮은 FP→높은 recall→높은 cutoff 순서의 진단 정책을 한 번 평가한다. 목표 통과 정책이라고 부르지 않는다. 이는 TRAIN 선택이며 CAL이 아니다. DEV label·ID별 결과·D-FINE의 새 DEV 결과는 fit/threshold/normalization 입력이 아니다.

레시피·fold 목록·정상 tile 목록·코드·가중치·runtime·예산을 **새 ADEV 결과를 레시피에 사용하기 전에** hash로 고정한다. 이미 노출된 기존 DEV가 연구 방향에 사용된 사실은 지우지 않는다. 이후 ADEV 결과 때문에 head·epoch·tile·cutoff를 조정하면 별도 변경·노출 이력으로 남기고 이 사전 고정 비교와 구분한다. 구현자는 hash 고정 레시피와 TRAIN만 받는다.

최종 label-free175개를 정확히 한 번 수집·원시 결과/소스/입력/정리 proof와 함께 검증한 뒤에만 clean157을 파생한다. c1 산술·IoU≥.5·full GT93/clean GT59와 내부95% recall/2% FPR(각 FP≤2/122)은 유지한다. DINO용 실제 native proof를 쓰며 D-FINE 실행 영수증으로 위장하지 않는다. 학습 근거에는 실제 optimizer steps, 양성43 사용 수, foreground assignment와 positive minibatch의 finite/nonzero head gradient를 기록한다. metadata만으로 실제 gradient 사용을 인증하지 않는다. `confidence=None`, subtype 미추정, factory qualification은 별도다.

## 자원·시간: 실행 가능한지 먼저 측정

full feature pool을 미리 할당하거나 전부 디스크에 저장하지 않는다. backbone을 한 번 적재한 채 **한 tile씩** 특징→head→역전파하고 네 중간층은 해당 microbatch 뒤 해제한다. 네 출력의 BF16 저장 산술은7B128MiB/L32MiB, FP32 사본을 함께 유지하면384/96MiB다. attention workspace·head autograd·CUDA context·norm/buffer는 이 수치에 없으며 실제 peak는 미측정이다.

원격 metadata의 정확 parameter 수를 단순 곱한 가중치 저장 하한은7B FP32 26,864,140,288B/BF16 13,432,070,144B, L FP32 1,212,518,400B/BF16 606,259,200B다. 7B는 로컬12GiB에 전량 BF16 적재가 되지 않는다. 이것이 성능 탈락 근거는 아니며 다른 LAB GPU의 새 검토 예산 또는 별도 검증된 offload가 필요하다. 이번 제안은 offload 구현까지 넓히지 않는다.

총 backbone tile 방문 산술은 후보당 fit153,252(3-fold train 총2회분+최종1회분) + OOF34,146 + DEV11,025 = **198,423회**다. fold 추론·final fit·audit·load 비용을 포함해 사전 예산을 pin한다. capability 한 번에서 측정한 `train_tile_seconds`와 `infer_tile_seconds`로 `153252×train +45171×infer +load/audit/I/O`를 산정하고 불확실성 여유를 별도 명시한다. 단순 모델 크기나 두 사진 timing으로 완료를 보장하지 않는다. 보호 예산/결정 창에 못 끝내면 hold이며 몰래 epoch/해상도를 줄이지 않는다.

- **로컬 L 우선 준비**: 실제 접근이 있으면 새 독립 runtime/source bundle을 검토한다. 기존6GiB allocator/Job12GiB/CPU4, local live4GiB reserve와9512MiB 입장 기준을 임의로 낮추지 않는다. 이 한도를 DINO에 적합하다고 인증한 상태는 아니며 실제 owned capability가 필요하다.
- **7B**: D-FINE이 쓰는 LAB GPU는 제외한다. 다른 GPU의 UUID·실제 여유·shared host RAM/PSI/CPU/I/O/네트워크까지 Root가 새로 입장 검사한다. 과거 A6000 약48GiB inventory는 현재 빈 GPU 증거가 아니다. D-FINE 보호 여유가 줄면 독립 후보가 먼저 중단한다. 타인 조작은 하지 않는다.
- **잠금**: 현재 LAB D-FINE 부모가 같은 local common mutex까지 보유하므로 기존 `execution_lock()`를 무시해서 병렬로 켜지 않는다. 독립 후보의 UUID/장부/모델 RNG/전용 controller lock과 물리 device lease를 새로 검토해야 한다. 경쟁 가능한 **새로 승인되는 모든 local launcher**에도 동일 device-entry gate가 연결되지 않으면 activation은 닫는다. 기존8130은 D-FINE tip 권한 그대로이며 DINO 장부로 재사용하지 않는다. generic 생성 실행기는 현재 CPU-only이므로 GPU sandbox로 간주하지 않는다.

## 닫힌 범위의 다음 단계

1. Root가 이 **공통 레시피 한 개**를 검토한다. 공식 source commit `6876159…`, 7B revision `b803677…`, L revision `ea8dc28…`와 원격 파일 목록은 [접근 근거](dinov3-existing-candidate-access-readiness-2026-10-16.md)를 이어받는다. 둘 다 manual gate이며 계정 승인 상태는 unknown이다. 이번 작업은 인증·약관 동의·다운로드를 하지 않았다.
2. 접근 상태 `granted/pending/not_requested/unknown`의24h 준비 체크는 이 병렬 지시부터 시작할 수 있다. Root의 권한 있는 최소 확인만 남기고 계정/토큰/서명 URL을 기록하지 않는다. 미응답을 크기나 성능 실패로 바꾸지 않는다.
3. 승인된 레시피를 작은 fixed worker/parent 두 역할과 TRAIN-only geometry·gradient·roundtrip 순수 검사로 구현한다. 디바이스 gate·새 runtime·실제 가중치 SHA·소유/전체 audit/정리 closure가 닫히기 전 actual registration은 `None`이다. 한 번의 owned capability 후 예산을 고정하고 같은 레시피를 실행한다. 이 문서가 head 구현·실제 fit을 실행한 것은 아니다.
4. D-FINE A의 자격 있는40epoch DEV 후72h **최종 결정 창은 유지**한다. 그 전에 준비/측정된 B/C 결과를 그대로 사용하며 ADEV 완료 때 비용·시계를 초기화하지 않는다. 기존 bounded selection의 수락/hold·작은 차이·공장 범위 규칙을 유지하고 새 후보를 계속 추가하지 않는다.

기계 판독 제안/출처·TRAIN 산술/미측정 항목: [작은 QA](../qa-output/dinov3-parallel-same-head-recipe-2026-10-16.json). 실제 head 코드·가중치·native 실행·성능 핀은 모두 미등록이다.
