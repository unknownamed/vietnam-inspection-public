# 성능 우선 모델 개발 계획

현재 실행과 이 최초 제안을 구분한다. FP16의 실제 수치 오류를 확인한 뒤 연산 정책은 **전체 FP32·autocast/TF32 비활성**으로 고정했다. 새 불변 세대별 저장 코드의 실제 FP32 시험 `f90668c8…`은 정상·불량 역전파와 갱신 1회·저장본 재로드·정리를 통과했다. 원래 학습 본문은 별도 CPU 검사에서 갱신 63회·확정 노출 998회를 확인했으며, 명시적 상태 이전 후 같은 학습 장부로 이어간다. 아래 AMP 출발 제안은 과거 계획이며 재사용할 현재 설정이 아니다. 실제 증거는 [수치 오류 복구](dfine-numerics-recovery.md), [자원 중단과 내용 검사](dfine-training-pressure-recovery.md), `qa-output/continuation-state.json`을 따른다.

2026-10-16. 다음 권장 후보는 **공식 COCO 사전학습 D-FINE-X를 원본 해상도 타일에서 재학습한 단일 검출기**다. 대안은 정상 자료를 학습하는 **Wide-ResNet50-2 PatchCore**다. 아래 수치는 후보를 조사한 근거와 제안한 실험 설정이며 새 학습·추론 결과가 아니다. 이 문서 작성 작업에서는 서버 접속·모델 다운로드·모델 import·GPU 계산을 하지 않았고 실행 중인 비교 파일도 변경하지 않았다.

CPU 적합성이나 처리속도로 최종 모델을 제한하지 않는다. 승인된 공유 GPU 자원 안에서 성능을 검증한다. 다른 사람의 작업 보호가 우선이며, GPU 메모리·호스트 자원 보호를 확인할 수 없거나 경합이 생기면 우리 작업부터 중단한다.

## 권장: D-FINE-X의 전체 검출 경로 학습

[D-FINE 논문](https://arxiv.org/abs/2410.13842)은 박스 분포를 점진적으로 다듬는 FDR와 GO-LSD를 제시한다. [공식 COCO 결과](https://github.com/Peterande/D-FINE/tree/956d1709314c2c6a4df6f34de232054578a7449f)는 X의 62M 파라미터·COCO AP55.8을 보고한다. 이는 이 데이터에서의 성능 보장이 아니라, R18과 별도로 검증할 충분한 용량의 완성 검출기를 고르는 근거다. 작은 고정 특징 헤드의 과거 실패만으로 DINO 계열 전체의 가능성을 배제하지도 않는다.

| 고정할 항목 | 제안 |
| --- | --- |
| 공식 소스 | `Peterande/D-FINE`, commit `956d1709314c2c6a4df6f34de232054578a7449f` |
| 정확한 구조 | `dfine_hgnetv2_x_coco.yml`: HGNetv2-B5, 출력 stage1/2/3, 384차원 HybridEncoder; 기본 256차원·6층 DFINETransformer, query300, denoising100, reg_max32, X reg_scale8 |
| 초기 가중치 | 공식 `Peterande/storage`, release `dfinev1.0`, `dfine_x_coco.pth`, asset ID `197882752`, 252,128,986바이트 |
| 게시자 다운로드 주소 | [공식 COCO X 자산](https://github.com/Peterande/storage/releases/download/dfinev1.0/dfine_x_coco.pth) |
| 획득 상태 | 공식 release API에서 자산 ID·크기·주소 확인. 바이너리는 아직 받지 않았으며 게시자 digest는 `null`. 로컬 SHA-256 확인 전에는 가중치가 완전히 고정됐다고 표시하지 않음 |
| source/config/license 조사 핀 | `references/performance-research-2026-10-16.json` |

구조는 [고정 X 설정](https://github.com/Peterande/D-FINE/blob/956d1709314c2c6a4df6f34de232054578a7449f/configs/dfine/dfine_hgnetv2_x_coco.yml)과 [공통 구조·손실 설정](https://github.com/Peterande/D-FINE/blob/956d1709314c2c6a4df6f34de232054578a7449f/configs/dfine/include/dfine_hgnetv2.yml)에 근거한다. 위 문서의 기본 입력640과 다음 실험의 native1024 차이를 명시적으로 버전 관리한다. 초기 모델을 구성할 때 HGNet의 자동 별도 다운로드를 막고, 완성 COCO 가중치를 안전하게 CPU로 읽어 전이한다. 분류·denoising의 80클래스 의존 파라미터만 확인해 단일 `surface_defect` 헤드로 교체하고 나머지 키와 텐서 전이를 검증한다. 공간 cache와 eval shape도1024로 다시 생성한다. 임의의 누락 키를 허용하거나 안전 적재 실패를 unrestricted pickle로 재시도하지 않는다.

## 실제 학습 계약

1. 현재 등록된 원본 TRAIN542장만 사용한다. 정상499장·불량43장·원본 박스56개이며 DEV175와 TEST739를 학습 입력·정규화 통계·hard-negative mining에 포함하지 않는다. 새 가중치는 과거600장 R18 가중치에서 이어받지 않는다.
2. 원본2448×2048에서 **native1024 타일을1024로** 처리한다. 추론 grid는 보폭512·가장자리 끝점 포함으로 고정한다. 사진 전체를640으로 축소하여 작은 결함을 지우는 경로를 기본값으로 삼지 않는다. TRAIN 박스56개의 최대 폭224.47·높이198.31픽셀, 최소 폭19.88·높이11.28픽셀을 메타데이터로 확인했다. 모든 TRAIN 인스턴스가 crop 안에 온전히 보이도록 양성 타일을 만든다. 일부만 보이는 다른 인스턴스는 완전 정답이나 정상으로 바꾸지 않고 경계 ignore 처리를 검증한다.
3. 단일 원 클래스 `0: surface defect`만 명시적으로 매핑한다. 마스크·세부 불량 유형·제조 원인을 만들지 않는다. 박스 밖 주석 완전성이 확인되지 않은 불량 사진의 미주석 위치에 임의의 정상 라벨을 부여하지 않는다. 기본 DETR의 unmatched-query 음성 손실을 그대로 적용할 수 있는지 먼저 감사한다. 확인되지 않으면 정상 사진에서만 음성 classification을 감독하고 불량 사진의 matched positive와 박스·localization 손실은 유지하는 명시적 criterion 변형을 별도로 시험·고정한다.
4. seed42의 첫 실험을 고정한다. 40개의 균형 photo epoch, epoch당 정상499장 각1회와 불량43장을 순환해499회, 총39,920개의 crop 노출을 기록한다. 불량 사진 안에서는 원본56개 박스를 균형 있게 순환한다. 같은 원 사진을 반복한 횟수를 독립 사진 수로 세지 않는다. 매 epoch 정상 사진 타일을 결정론적으로 순환해 배경 범위를 넓힌다.
5. AMP FP16, microbatch1, gradient accumulation16, 유효 batch16을 출발점으로 한다. AdamW `(0.9, 0.999)`, weight decay `0.000125`, head/encoder/decoder LR `0.000125`, backbone LR `0.00000125`, 처음200 optimizer update warmup 후 cosine decay를 제안한다. 이는 [공식 optimizer 설정](https://github.com/Peterande/D-FINE/blob/956d1709314c2c6a4df6f34de232054578a7449f/configs/dfine/dfine_hgnetv2_x_coco.yml)의 batch 규모를 고려한 **새 사전등록 제안**이며 공급자가 이 코호트에서 검증한 값이 아니다. stem과 norm 통계만 고정하고 나머지 backbone도 학습한다.
6. 좌우·상하 반전, bbox와 짝을 맞춘 quarter-turn, 밝기·대비±10%를 사용한다. 초기 실험에서는 Mosaic/MixUp/CopyPaste와 인위적 결함 합성을 넣지 않는다. 원본 박스·좌표 역변환·빈 정상 target의 유한 손실·AMP accumulation·저장 후 재개 일치를 합성 검사로 먼저 확인한다.
7. epoch10/20/40의 checkpoint와 optimizer·scaler·RNG·sampling cursor·실제 노출·손실·소유 자원 영수증을 보존한다. 정해진 checkpoint만 DEV에서 비교한다. 실패를 지우고 seed나 budget을 초기화하지 않는다. 두 번째 seed43은 같은 설정을 반복하는 안정성 검사로 별도 등록하며, 첫 결과를 본 뒤 설정을 바꾸면 새 후보 버전으로 기록한다.

위 손실 변형과1024 AMP 적합성은 아직 구현·실행 검증 전이다. 둘 중 하나가 미검증이면 학습을 시작하지 않는다. 실제 peak가 예산을 넘으면 먼저 우리 계산을 정리하고 activation checkpointing 등의 같은 모델 메모리 절감안을 검증한다. 원인 없이 작은 모델을 승자로 정하거나 다른 사람 점유를 비워서 해결하지 않는다.

## 공유 GPU 자원 조건

부모 작업자가 확인한 연구실 장치 상태는 실행 허가와 구분한다. 이번 전략은48GiB 장치 전체 독점을 전제하지 않는다. 보호 코드의 실제 검증 뒤 GPU1개·CPU4개·호스트 cgroup8GiB/swap0·DataLoader worker0으로 시작하고 **추정 VRAM 목표8–12GiB를 실제 측정**한다.

모델 적재, forward, 빈/양성 target backward, optimizer step, 체크포인트 저장을 포함한 짧은 적합성 검사에서 peak allocated/reserved, NVML의 우리 PID 사용량, 장치 free, 타인 점유 변화, 호스트 current/peak·memory.events를 함께 남긴다. PyTorch allocator fraction은 전체 CUDA 사용량의 완전한 격리라고 주장하지 않는다. 드라이버·외부 workspace·타인 메모리 상승까지 감시하는 보호 증거가 필요하다. 공유 GPU 여유가 안전하다고 확인되지 않으면 GPU 작업을 시작하지 않는다.

선택한 GPU UUID, 소유 UID·PID·시작 시각·독립 cwd·프로세스 그룹·cgroup을 고정한다. 타인 부하 상승·메모리 압박·보호 감시 상실 시 우리 프로세스 그룹과 자식만 중단한다. 성공·실패·시간 초과·사용자 중단 모두 GPU 컨텍스트·자식·감시 프로세스·남은 점유0을 확인한다. 다른 PID 종료·우선순위 변경·GPU reset·서버 재부팅·원본 자동화 재개를 하지 않는다.

## 평가와 신뢰도 보정의 역할

원래 TRAIN/DEV 역할을 보존한다. 새 모델의 DEV175는 불량53·정상122·정답93 전체를 사용한 노출된 개발 평가다. 과거 R18의 학습 중복18장을 제외한 **공통157장(불량35·정상122·정답59)**도 이미 고정한 회원 그대로 별도 보고한다. 새 모델은 TRAIN542만 학습하므로 과거 R18의18장 학습 중복을 승계하지 않아야 한다. 학습 회원 SHA·복호 픽셀 SHA 교집합을 새 체크포인트에도 다시 감사한다.

위치는 모든 원 GT를 보존하고 기존 공통 IoU0.5 최대 개수1:1 클래스 무관 매칭으로 평가한다. TP/FN/FP/TN·불량 검출률·정상 오탐률·위치 재현율·박스 정밀도·불량 사진 위치 적중률을 보고한다. native 출력 상한과 공통top5 결과를 구분한다. 새 모델의 global top100 class-agnostic NMS0.5·원 좌표 복원·score floor0.005를 고정한다. 12개 표시 상한을 후보 정책으로 기록하고 원시 후보는 버리지 않는다. 모든 회원이 성공해야 성능 지표를 계산한다.

새 checkpoint 선택에는 별도 버전의 AP50·AP50:95/PR 요약을 보조로 추가할 수 있다. 이때 top100·tie·IoU 범위·소형 정답 포함 규칙을 고정하고 기존 평가 함수의 정의를 바꾸지 않는다. 공급자 박스가 있는 곳만 위치 정답이며 semantic mask를 임의 instance GT로 바꾸지 않는다.

운영 점수 cutoff는 신뢰도 보정과 구분한다. 노출된 DEV에서 정상 오탐률≤2%를 만족하는 cutoff 중 검출률이 가장 높은 점을 사전등록된 규칙으로 선택하고, 검출률95% 목표를 놓치면 그대로 실패로 보고한다. recall/FPR/위치의 Pareto와 정상 오탐 사례도 보존하며 새로운 위치50% gate나 임의 종합 점수를 만들지 않는다. 이는 **개발 operating point 선택**이며 미사용 calibration이나 현장 확률 보정이 아니다.

현재 별도의 독립 CAL/FINAL은 없다. DEV175를 그 역할로 다시 이름 붙이지 않는다. 확률·퍼센트를 표시하려면 새 제품·실물·촬영 세션으로 분리한 CAL에서 보정한 뒤 다른 FINAL에서 고정 검증해야 한다. 그때까지 confidence는 결측 상태이며 원시 점수를 불량 확률로 쓰지 않는다. 정상122장에서 오탐0이어도 Wilson 양측95% 상한은 약3.05%이므로 모집단 오탐2% 달성을 입증한 것이 아니다. 실물 독립성이 미확인인 현재 자료에서는 이미지 기반 구간의 해석도 제한된다.

개발 주력 선정은 공통157장과 전체175의 실제 검출·오탐·위치·제품 범위, 학습 중복 여부, 재현성, 이용 조건을 함께 검토해 이유를 기록한다. 목표를 못 맞추는 후보만 있으면 공장 배포 자격을 강제로 만들지 않는다. 시험 후 계속 개선한 자료의 노출 이력을 남기며 TEST739는 사용하지 않는다.

## 대안: 정상 TRAIN499 기반 PatchCore

[PatchCore 논문](https://arxiv.org/abs/2106.08265)은 정상 patch 특징 메모리와 coreset으로 이상 여부·위치를 찾는다. **Wide-ResNet50-2의 layer2/3, patch aggregation3, embedding1024→384, nearest neighbor1**을 대안으로 고정한다. [공식 구현](https://github.com/amazon-science/patchcore-inspection/tree/fcaa92f124fb1ad74a7acf56726decd4b27cbcad)의 commit은 `fcaa92f124fb1ad74a7acf56726decd4b27cbcad`다. 과거 benchmark의 AUROC를 회사 검출률로 가져오지 않는다.

초기 가중치는 로컬에 이미 있는 `하네스 베트남/runtime-models/public-anomaly/wide_resnet50_2-9ba9bcbe.pth`, 275,905,729바이트, SHA `9ba9bcbebc349d733a72eb7608143fd754e4689ac8d8ce2916ca0bdff6443950`을 읽기 전용으로 재검증할 수 있다. 근거는 같은 폴더의 `pretrained.json`과 [공식 TorchVision 가중치](https://download.pytorch.org/models/wide_resnet50_2-9ba9bcbe.pth)다. 기존 anomaly bank는 새 TRAIN499 회원과 다를 수 있으므로 재사용하지 않는다.

정상499장만 bank를 구성하며 불량43장의 특징·DEV는 bank에 넣지 않는다. native512/stride410의 고정 타일과 원본 프레임 이상 맵을 사용한다. 전체 normal 특징을 RAM에 쌓지 않고 소유 디스크 memmap으로 기록하고 chunk 단위 coreset/nearest-neighbor를 사용한다. bank 예산과 sampling seed는 fitting 전 고정한다. 예컨대 dim384의 최종100,000 patch FP32 bank는 약146.5MiB이며, 이는 원 reference의 비율 기반 coreset과 다른 예산 제한 변형이므로 별도 버전·동등성 검사를 요구한다.

이상 맵에서 connected component를 의심 영역으로 변환할 경우 pixel cutoff·최소 크기·확장·NMS·상한을 개발 규칙으로 고정하고 원본 bbox 계약으로 평가한다. 의미 분할 GT나 원래 instance 정답을 만들었다고 주장하지 않는다. 정상 제품 형상·반사·촬영 변화가 이상으로 검출되는 위험이 있어, 적은43장 양성으로 학습한 검출기의 미검출을 보완할 수 있는지를 같은 DEV에서 확인한다. 두 모델을 자동 합친 앙상블을 최종 주력으로 삼지 않는다.

## 추가 공개 코호트와 제품 범위

우선 추가할 자료는 [AmazonScience RobustAD MetalParts](https://huggingface.co/datasets/AmazonScience/RobustAD)의 **공식 TRAIN만**이다. 배포자는 반사성 금속 자동차 부품의 외관 변화와 pixel mask를 제공하며 CC BY4.0을 명시한다. 현재 로컬 원본 수집 자료를 먼저 감사하고, 공식 TRAIN 안에서 원 사진·복호 픽셀·후보 그룹·노출 이력을 고정한 보조 TRAIN/DEV를 만든다. 과거 사용한 사진을 미사용으로 표시하지 않는다. 공급자의 `test0`–`test6`는 이번 개발 선택에 열지 않는다.

이 코호트의 semantic mask 평가는 별도 pixel/region 계약으로 보고하고, SoliDAIR의 원본 instance59/93과 분모를 합치지 않는다. 실제 실물·촬영 세션 독립성이 확인되지 않으면 잠정 개발 자료로 남긴다. PCB·금속판·주조 표면·나사산·치수·버·크랙의 검증 범위를 서로 대신하지 않는다.

[KolektorSDD2 공급자](https://www.vicos.si/resources/kolektorsdd2/)의 공식 TRAIN2331장은 연구 대안이지만 CC BY-NC-SA4.0이므로 회사 배포물에 자동 포함하지 않는다. 현재 우선 코호트 확대는 이용 조건과 출처가 단순한 RobustAD MetalParts TRAIN 쪽이다.

## 최신 후보와 이용 조건 판단

[DEIMv2](https://github.com/Intellindust-AI-Lab/DEIMv2/tree/1d2ca42171570c713e78fc6a766ec5104b7f4724)는 DINOv3를 검출기에 연결하는 최신 후보로 확인했다. 다만 [현재 고정 라이선스](https://github.com/Intellindust-AI-Lab/DEIMv2/blob/1d2ca42171570c713e78fc6a766ec5104b7f4724/LICENSE.md)는 비상업 사용을 허용하고 상업 사용에 별도 계약을 요구한다. 회사용 경로의 자동 기본 선택으로 삼지 않고 별도 조건이 해결된 뒤 연구 후보로 검토한다. 기존 DINOv3 접근 승인을 DEIMv2의 상업 권한으로 대신하지 않는다.

D-FINE 코드는 [Apache2.0](https://github.com/Peterande/D-FINE/blob/956d1709314c2c6a4df6f34de232054578a7449f/LICENSE), PatchCore 코드도 [Apache2.0](https://github.com/amazon-science/patchcore-inspection/blob/fcaa92f124fb1ad74a7acf56726decd4b27cbcad/LICENSE)이다. D-FINE의 [공식 모델 안내](https://github.com/Peterande/D-FINE/tree/956d1709314c2c6a4df6f34de232054578a7449f)는 Objects365 기반 가중치에 별도 데이터 조건이 있을 수 있다고 명시한다. 이번 제안은 COCO-only 자산을 구분해 고르지만, 코드 라이선스만으로 배포 가중치·훈련 이미지의 모든 권리가 확정됐다고 주장하지 않는다. [TorchVision 문서](https://docs.pytorch.org/vision/0.24/models.html) 역시 사전학습 모델의 별도 데이터 유래 조건을 확인하도록 안내한다. 현장 배포용 최종 패키지는 이 검토와 별도의 CAL/FINAL·회사 제품 검증 후 고정한다.
