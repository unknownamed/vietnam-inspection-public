# 모델 탐색 확장: DINOv3-7B와 실제 양성 감독

2026-10-16 공식 자료를 조회한 **소스 준비 계획**이다. 가중치 접근 신청·약관 동의·다운로드·모델 import·ML/GPU·SSH 실행은 하지 않았다. 실행 등록은 모두 `None`이다. 이미 수행한 D-FINE·PatchCore·자율 후보의 원본, 실패·비용·장부와 노출 이력은 보존한다. 모델 크기나 외부 벤치마크를 우리 성능으로 환산하지 않는다.

주 후보는 **LVD-1689M DINOv3 ViT-7B/16을 동결하고 TRAIN43 bbox를 실제 학습하는 지역 검출 head**다. 같은 전처리·head를 쓰는 DINOv3-L/16을 대조군으로 둔다. 정상 memory 방식도 같은 backbone의 분리된 절제 실험으로 측정한다. 점수 합산·박스 합집합으로 서로 다른 후보를 섞지 않고 최종 검사 파이프라인 하나를 고른다.

## 공식 근거와 선정 범위

| 경로 | 포함 이유와 한계 | 우선순위 |
|---|---|---|
| DINOv3-7B/16 LVD + 동결 backbone + bbox 검출 head | 고해상도 dense feature와 중간층 API가 공개됐다. 범용 특징에 실제 양성 감독을 연결한다. 미세 결함·43장 일반화는 미측정이다. | 주 후보 |
| DINOv3-L/16 LVD + **동일한** head/타일 | 증류된 300M 대조군. 7B가 크기만으로 우세한지, 해상도·head가 병목인지 분리한다. | 필수 대조군 |
| PE-Spatial-G/14 + 동일 bbox head | 공간 특징용으로 정렬한 독립 backbone 계열. 전역 CLIP 점수 대신 dense feature를 사용한다. | 후속 후보 1 |
| SAM3 image detector + TRAIN bbox 적응 | 자체 detector·mask 경로가 있어 검토 가치가 있다. 자연어 “defect”만으로 정상/불량을 판정하는 경로는 채택하지 않는다. bbox-only loss의 정확한 공개 지원과 mask 필수 여부를 먼저 확인한다. | 조건부 후보 2, 현재 보류 |

DINOv3 논문은 Gram anchoring과 해상도 적응을 설명한다. 이는 후보 선정 근거이지 SoliDAIR의 95%/2% 증거가 아니다. 확인한 논문은 arXiv v1(2025-08-13)이다. 공식 저장소에는 후속 segmentation linear-probe와 head 코드가 추가되어 있다. 실행 전 **mutable main을 실제 commit·전체 source SHA로 고정**해야 한다. [논문](https://arxiv.org/abs/2508.10104), [고해상도 절](https://arxiv.org/html/2508.10104v1#S5.SS1), [공식 저장소](https://github.com/facebookresearch/dinov3).

7B 공개 constructor는 40 blocks·4096 channels·32 heads·patch16·4 storage tokens와 별도 norm/RoPE 설정을 사용한다. LVD 가중치 파일명의 `a955f4ea`는 **짧은 식별자이며 전체 바이트 SHA가 아니다**. SAT-493M 가중치는 위성 영상용이므로 이번 표면 사진 기본값으로 선택하지 않는다. [constructor](https://github.com/facebookresearch/dinov3/blob/main/dinov3/hub/backbones.py#L431), [공식 모델 카드](https://huggingface.co/facebook/dinov3-vit7b16-pretrain-lvd1689m).

모델 카드는 가중치 접근에 연락처 공유·조건 확인이 필요하다고 표시한다. Meta 다운로드 경로도 신청 후 전달되는 URL을 안내한다. 에이전트는 가입·토큰 조회·약관 수락을 하지 않았다. DINOv3는 Apache/MIT가 아닌 자체 라이선스다. 현 문서의 사용·수정·배포 허용, 재배포 시 라이선스 전달, 연구 발표 시 사용 인정과 적용 법규 조항을 실제 취득·배포 시 보존한다. 법률 자격이나 접근 완료를 주장하지 않는다. [가중치 안내](https://github.com/facebookresearch/dinov3#pretrained-models), [DINOv3 라이선스](https://github.com/facebookresearch/dinov3/blob/main/LICENSE.md).

PE는 vision G tower를 약1.88B로 명시하고 `forward_features(..., layer_idx=...)`를 제공한다. 공간용 checkpoint와 PE 라이선스는 별도 확인 대상이며, 같은 저장소의 **PLM 비상업 라이선스를 PE에 혼동하지 않는다**. PE checkpoint 페이지와 `LICENSE.PE`는 Apache2.0을 명시한다. 코드·의존성 NOTICE도 고정 전 확인한다. [공식 PE 설명](https://github.com/facebookresearch/perception_models/blob/main/apps/pe/README.md), [PE 논문](https://arxiv.org/abs/2504.13181), [LICENSE.PE](https://github.com/facebookresearch/perception_models/blob/main/LICENSE.PE), [공식 spatial checkpoint](https://huggingface.co/facebook/PE-Spatial-G14-448).

SAM3는 공식 자료상 848M detector/tracker 모델이다. 현재 저장소는 SAM3.1(2026-03-27)도 안내하지만 주요 변경은 공동 추적이므로 정적 부품 사진의 개선으로 간주하지 않는다. checkpoint 접근과 자체 SAM License가 필요하다. TRAIN43 bbox를 TEST/DEV prompt로 주거나 bbox를 pixel-mask GT로 바꾸는 편법은 금지한다. mask 감독이 필수라면 이 후보는 현재 자료로 실행 보류한다. [공식 SAM3](https://github.com/facebookresearch/sam3), [SAM License](https://github.com/facebookresearch/sam3/blob/main/LICENSE).

## 데이터와 실제 학습 레시피

출처는 SoliDAIR이며 KSDD2가 아니다. TRAIN542=정상499+불량43의 원본 bbox·단일 source class `surface_defect`를 보존한다. 불량 subtype을 만들지 않는다. DEV175(53+/122−, GT93)와 그 전체 수집 후 파생하는 clean157(35+/122−, GT59)은 이미 노출된 개발 자료다. TEST/CAL을 새로 열지 않는다. 데이터·clean manifest SHA는 각각 `79b8f52b…`/`401de4de…`, 동결 c1 산술은 `c1b60547…`다.

1. **해상도**: 2448×2048 전체를 native512/stride256의 63개 tile로 빠짐없이 덮는다. 기본 성능 후보는 tile512→입력1024, 대조는 tile512→512다. patch16의 원본 간격은 각각8/16px다. 2배 보간이 새 정보를 만들지는 않는다. 타일 수·padding·원본 역좌표·경계 박스를 고정하고 center crop으로 GT를 버리지 않는다. 입력은 공식 LVD의 고정 ImageNet mean/std 변환을 별도 pin하고 DEV min/max로 정규화하지 않는다.
2. **특징**: `get_intermediate_layers(n=[9,19,29,39], reshape=True, norm=True)`의 7B 네 층을 사용한다. L은 같은 상대 깊이 `[5,11,17,23]`다. class/storage token을 공간 격자에 끼우지 않는다. 최종층만 쓰는 절제 실험도 따로 기록한다. 기존 API 그대로이며 D-FINE/PatchCore 특징과 결합하지 않는다. [공식 중간층 소스](https://github.com/facebookresearch/dinov3/blob/main/dinov3/models/vision_transformer.py#L255).
3. **주 head**: 층별256-channel projection과 작은 FPN/FCOS형 class·centerness·box head를 학습한다. 원 bbox를 쓰는 focal/classification·box regression·GIoU 계열 loss를 사용하고, box 안을 전부 결함 pixel GT로 간주하지 않는다. 정상499장의 hard negatives와 양성43장을 모두 실제 optimizer 학습에 사용한다. 이 head는 **새 SoliDAIR 레시피**이며 Meta의 완성 결함 detector가 아니다. [FCOS 원 논문](https://arxiv.org/abs/1904.01355).
4. **정상 memory 절제 실험**: 최종층 L2-normalized patch의 cosine/명시된 L2 거리를 사용한다. normal499만 seed20261016·사진별1600 stratified sample·최대8,000 support로 구성한다. 같은 사진의 모든 tile support를 제외한 TRAIN 정상 진단과 full-bank DEV를 구분한다. 전역 coreset에 참여한 normal499를 독립 LOO/CAL이라고 부르지 않는다. 주 head와 점수를 합쳐 목표를 맞추지 않는다.
5. **학습/선택**: head의 초기 seed, class-balanced sampling, 실제 bbox loss, epoch·LR·정규화·augmentation·positive 사용 수·optimizer updates를 실행 전 recipe에 고정한다. 원본 식별자 단위 TRAIN 내부3-fold로 head/epoch와 threshold를 선택하고 마지막에542장으로 재학습한다. `q={.98,.99,.995}` 정상 out-of-fold cutoff와 양성 recall의 선택 순서를 미리 기록한다. 이는 TRAIN 개발 선택이며 독립 확률 보정이 아니다. DEV label/개별 ID를 head·bank·threshold·normalization에 전달하지 않는다.

## 자원: 하한 산술과 실제 peak를 분리

공식 parameter 수를 단순 곱한 **uniform storage 하한**이다. buffers·norm 예외·CUDA context·activations·allocator·loader 중복·head는 미포함이다. 모델 카드의7B 배포 tensor type은 F32이며 BF16 저장 실행은 별도로 검증할 precision profile이다.

| 모델 | 명목 params | FP32 가중치만 | BF16 가중치만 |
|---|---:|---:|---:|
| DINOv3-7B | 6,716M | 25.019GiB | 12.510GiB |
| DINOv3-L | 300M | 1.118GiB | 0.559GiB |
| DINOv3-H+ (예산 참고, 별도 선택 아님) | 840M | 3.129GiB | 1.565GiB |
| PE visual G (nominal, exact checkpoint inventory 대기) | 약1,880M | 7.004GiB | 3.502GiB |
| SAM3 전체 nominal | 848M | 3.159GiB | 1.580GiB |

7B FP32 Adam 전체 학습은 weight+grad+2moments만 최소100.076GiB이므로 제안하지 않는다. backbone은 `requires_grad=False`/eval, head FP32 loss·gradient로 시작한다. BF16 attention/linear와 공식 FP32 RoPE·norm 처리의 실제 동작을 검증하며 FP16 overflow를 통과 처리하지 않는다. BF16/FP32 차이를 bit-identical이라고 하지 않고 NaN/Inf·재현성·head gradient 검사를 남긴다.

로컬4070Ti12GiB 및 기존 LAB12,000MiB allocator/fraction.25에는 7B BF16 가중치 하한조차 들어가지 않는다. **기존 guard를 몰래 완화하지 않는다.** 7B는 (a) 새로 검토한 자원 예산이 실제 공유 headroom을 충족하거나, (b) exact-weight block streaming/offload가 CPU8GiB·GPU 기존 한도에서 실제 검증될 때만 실행한다. 단순 `device_map='auto'`나 full FP32 CPU state 로드는 검증된 bounded loader가 아니다. 양자화는 이번 기본 후보에서 제외한다. smaller L은 기존 보호 한도로 먼저 연결 검증할 수 있으나 실제 peak는 미측정이다.

기존 읽기 전용 inventory는 LAB **RTX A6000×4, 각49,140MiB**를 기록한다. 이는 새 SSH 검증이 아니다. 최신 보존 관측의 free24,802~33,684MiB도 현재 입장권은 아니다. 현재 한도12,000+context1,024+reserve16,384=29,408MiB를 보존한다. 7B용 새 한도는 Root의 독립 source/resource 검토 전 `None`이며, 타인 작업·기존 장부를 변경하지 않는다. host32GiB reserve/CPU4/RAM8GiB/PSI≤.5, lease/owner/allchildren cleanup과 우리 먼저 중단 조건을 유지한다.

입력1024에서 공간4096 token과5개의 추가 token이 생긴다. 32-head BF16 attention 행렬을 단순 실체화하면 한 층만 약1.002GiB다. 공식 소스는 SDPA를 호출하지만 실제 fused backend 사용은 실행 영수증으로 확인해야 한다. 네 층4096-channel BF16 출력만128MiB/tile이며63개를 GPU에 보관하지 않는다. 8k×4096 FP32 bank는125MiB다. `499×1600×4096×4bytes` 원 특징 풀은 약12.18GiB 디스크이므로 chunk/memmap·실제 byte SHA·spool 한도·disk reserve를 둔다. 네 층 전체 또는 모든 tile 특징은 별도 산술 없이 저장하지 않는다. [공식 attention](https://github.com/facebookresearch/dinov3/blob/main/dinov3/layers/attention.py#L94).

## Root 실제 측정 순서와 통과 조건

| 단계 | 남길 실제 증거 | 다음 단계 조건 |
|---|---|---|
| 접근·metadata | 승인된 가중치 원본 URL/버전/전체SHA/라이선스, exact code commit·wheel/runtime closure | token/URL secret을 로그에 남기지 않고 독립 환경에 고정 |
| 작은 소유 실행 | TRAIN의 고정 정상/양성 사진, geometry·네 층 shape·finite·repeat·BF16지원·SDPA backend·load peak/allocated/reserved/NVML/native host peak | 실제 한도와 cleanup 통과; 성공을 성능으로 승격하지 않음 |
| TRAIN head fit | bbox/normal 사용 수와 source 근거, 실제 per-phase updates·finite gradient·durable roundtrip, 내부fold 선택 이력 | 양성43 실제 사용과 모델/정책·threshold 전체 pin 완료 |
| label-free DEV175 | 같은 원사진175 전체, 원좌표 boxes·native100/common5 순서·원점수와 byte SHA·실행/정리/runtime pre/post | 누락·중복·엔진실패·불명 cleanup이면 metrics 미발행 |
| 고정 산술 비교 | full175/clean157 confusion·ROC·IoU≥.5 matched/GT·box precision, 노출된DEV 후보 선택 기록 | 기존 목표 그대로 full TP≥51/53·clean TP≥34/35, 두 뷰 FP≤2/122. location93/59는 수량을 공개하며 임의 새 합격선을 만들지 않음 |

동결 c1의 공통 좌표/NMS/매칭·지표 산술만 재사용하고 새 모델의 raw schema·실제 실행 verifier를 별도로 만든다. Linux UID를 Windows SID로 위장하거나 D-FINE executor proof를 합성하지 않는다. 모델의 거리·logit·sigmoid 출력은 보정된 결함 확률이 아니며 `confidence=None`이다. 이 단계의 통과도 공장·독립 FINAL·운영 승격을 자동 부여하지 않는다. 현재 모든 새 후보는 **계획만 존재하며 측정·실행 자격 없음**이다.
