# D-FINE 이후 단일 모델 비교 후보

2026-10-16의 자료·공식 소스 검토다. 현재 D-FINE 실험·보호 조건·고정 파일을 변경하거나 새 모델을 실행하지 않았다. 아래 순위는 다음 **비교 순서**이며 성능 순위나 최종 모델 선정이 아니다.

현재 자료는 **SoliDAIR surface**다. `solidair-surface-v1.manifest.json`과 등록 문서에 따르면 TRAIN542는 정상499/불량43/박스56개, RGB2448×2048이며 원본 클래스는 `surface_defect` 하나다. DEV175는 이미 노출됐고, 공통 clean157은 정상122/불량35/박스59개다. TRAIN 후보 Part 그룹1/4/8/9/10과 DEV 그룹7의 외관 차이는 정상 전용 모델의 오탐 위험이다. 실물·촬영 독립성은 미확인이다. `clean`은 기존 비교 후보의 알려진 정확 학습 중복18장 제외를 뜻한다. [등록 문서](development-data.md), [고정 공통 회원](../configs/comparison/common-clean-dev.json), [실제 비교 근거](../qa-output/model-comparison-2026-10-16.json).

| 순서 | 단일 모델 | 현재 자료에서 확인할 가설 | 코드·가중치·자원 판단 |
| --- | --- | --- | --- |
| 1 | **PatchCore / Wide-ResNet50-2** | 적은 양성43장의 박스 학습 대신 정상499장의 국소 외관으로 작은 이상을 찾으면 재현율·위치가 개선되는가 | 공식 Apache2 코드, 기존 로컬 ImageNet 초기 가중치 핀 존재. 정상 bank를 새로 구성. 전체 CNN을 작은 모델로 바꿔 속도를 우선하지 않는다. |
| 2 | **Dinomaly / DINOv2-B/14 + registers** | 정상의 여러 부품 외관을 함께 재구성하는 foundation 특징이 새로운 Part의 정상/불량 분리에 유리한가 | 공식 Apache2 구현과 Meta 공개 backbone URL 존재. 기존 약한 DINOv3 박스 head와 다른 학습 방식. 공식 실험은24GB3090이므로12GB 이내 실행은 아직 미검증. |
| 3 | **SimpleNet / Wide-ResNet50 특징 + adapter/discriminator** | 정상 특징을 대상 도메인에 맞추고 합성 특징 이상을 구분하면 PatchCore의 정상 오탐을 줄이는가 | 저자 공식 MIT 코드. 정상499장으로 adapter/discriminator를 학습하며 이미지 합성이나 새 결함 라벨을 만들지 않는다. 기존 backbone 자산을 검토할 수 있다. |

PatchCore는 정상 patch memory와 coreset을 사용하는 검출·위치 모델이다. [논문](https://arxiv.org/abs/2106.08265), [공식 고정 소스](https://github.com/amazon-science/patchcore-inspection/tree/fcaa92f124fb1ad74a7acf56726decd4b27cbcad), [코드 라이선스](https://github.com/amazon-science/patchcore-inspection/blob/fcaa92f124fb1ad74a7acf56726decd4b27cbcad/LICENSE)를 확인했다. 초기 경로는 기존 [개발 계획](performance-development-plan.md)의 읽기 전용 `wide_resnet50_2-9ba9bcbe.pth` SHA `9ba9bcbebc349d733a72eb7608143fd754e4689ac8d8ce2916ca0bdff6443950`이다. **기존 bank를 재사용하지 않는다.** layer2/3, native512/stride410 전체 타일 커버리지에서 시작하고, coreset 예산·seed·거리·맵 합성 정책을 결과 전에 고정한다. bank를 디스크로 분할하고 거리 계산을 chunk 처리한다. bank 축소는 속도 최적화가 아닌 별도 성능 변수로 기록한다.

Dinomaly는 frozen encoder의 특징을 bottleneck/Transformer decoder로 재구성한다. [논문](https://arxiv.org/abs/2405.14325)과 [저자 구현](https://github.com/guojiajeremy/Dinomaly)은 MVTec AD·VisA·Real-IAD를 평가하며 SoliDAIR의95%/2%를 입증하지 않는다. [기본 학습 소스](https://github.com/guojiajeremy/Dinomaly/blob/master/dinomaly_mvtec_uni.py)는 B/14-registers, 선택8개 encoder 층, dropout0.2 bottleneck과8 decoder block을 사용한다. [Meta DINOv2](https://github.com/facebookresearch/dinov2)는 공개 backbone을 제공한다. 새 backbone의 실제 바이트 SHA·라이선스와 코드 commit은 실행 전 별도 고정해야 한다. 벤치마크용 학습 완료 head를 그대로 가져오지 않는다. 기본448 resize/392 center crop을 원본 전체 타일·역좌표로 바꾸면 논문 재현이 아닌 별도 레시피다. 경계 결함을 자르는 기본 crop은 허용하지 않는다.

SimpleNet은 정상 특징에 Gaussian noise를 더해 discriminator를 학습한다. [CVPR 논문](https://openaccess.thecvf.com/content/CVPR2023/html/Liu_SimpleNet_A_Simple_Network_for_Image_Anomaly_Detection_and_Localization_CVPR_2023_paper.html), [저자 코드·MIT 명시](https://github.com/DonaldRR/SimpleNet)를 확인했다. 양성43장은 bank/정상 학습에 섞지 않는다. 합성 특징이 실제 미세 결함을 대표하는지는 DEV에서 확인할 가설이다. [공식 test 함수](https://github.com/DonaldRR/SimpleNet/blob/main/simplenet.py)의 평가 집합 min/max 정규화는 고정 운영 threshold로 쓰지 않는다. 모델·맵·이미지 점수는 한 번 정한 TRAIN 기반 변환으로 산출해야 한다.

공통 비교는 다음처럼 제한한다.

1. 새 모델 하나씩 정상 TRAIN499만 fitting에 사용한다. 양성43장과 기존 DEV를 사용하는 개발 선택은 별도 이력으로 남긴다. 정상 bank에 DEV 정상122장을 넣거나 TEST739를 열지 않는다. 후보별 모델·runtime·정밀도·타일/패딩·맵 복원·원점수·threshold·connected component/박스 정책을 묶어 고정한다. 원래 bbox를 pixel mask 정답으로 바꾸지 않는다.
2. 후보 worker에는 사진·불투명 ID만 전달한다. 전체175장 완료 후 동일 원본 GT로 full175와 clean157을 각각 계산한다. 누락·엔진 실패는 지표 산출을 막는다. 이미지 재현율/FPR와 위치 IoU0.5 수량을 모두 보존하며 모델을 합쳐 목표를 맞추지 않는다. heatmap 점수는 불량 확률이 아니다.
3. clean157의 점 추정 목표는 **TP≥34/35, FP≤2/122**다. 임의 위치50% 기준은 없다. 전체 ROC/운영점과 위치 결과를 함께 검토하고, 어떤 threshold도95%/2%를 만족하지 않으면 미달로 남긴다. 이미 노출된 DEV의 threshold 선택은 보정·최종 검증을 대신하지 않는다. 미산출 신뢰도는 `None`이다.
4. 동일12,000MiB allocator 한도·fraction0.25·context1024MiB·잔여16GiB와 기존 CPU/RAM/호스트32GiB/PSI0.5 보호를 유지한다. 실제 학습·전체 해상도 추론 peak를 먼저 확인한다. 논문 GPU 메모리나 처리량을 이 서버의 실측으로 기록하지 않는다. 다른 작업에 영향 가능성이 있으면 우리 작업부터 멈춘다.

KolektorSDD2는 별도 공개 자료다. [배포자](https://www.vicos.si/resources/kolektorsdd2/)와 [저자 SegDecNet 구현](https://github.com/vicoslab/mixed-segdec-net-comind2021)은 해당 데이터·혼합 감독 연구의 근거이며 현재542장의 출처가 아니다. 후자의 코드·자료는 CC BY-NC-SA4.0을 명시하므로 회사용 기본 후보에 자동 편입하지 않았다. 이 데이터의 논문 AP나 다른 모델의 MVTec AUROC를 현재 저오탐 operating point로 환산하지 않는다.

현재 lab lock56개에는 `timm`, FAISS, scikit-learn이 없다. 후보의 원 스크립트를 그대로 실행하거나 D-FINE의 고정 환경을 변경하지 않는다. 추가 의존성이 필요하면 새 버전 환경·wheel SHA·검토된 worker와 실제 자원/정리 증거가 필요하다. **이번 문서는 실행 준비 완료나 새 모델 선택을 주장하지 않는다.**
