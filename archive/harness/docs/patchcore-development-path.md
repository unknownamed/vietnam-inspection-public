# PatchCore whole320 단일 후보 준비

2026-10-16, 소스·순수 검사 단계다. Torch import, 모델 호출, CUDA context, 설치, 사진 읽기, 연구실 접속을 하지 않았다. 기존 정상 bank와 원본 프로젝트는 변경하지 않았다. 실제 D-FINE 학습과 병행할 새 연구실 실험을 시작하지 않는다.

모델은 Wide-ResNet50-2 한 개, 기존 ImageNet **IMAGENET1K_V2** 초기 가중치다. `하네스 베트남/runtime-models/public-anomaly/wide_resnet50_2-9ba9bcbe.pth`, 275,905,729B, SHA256 `9ba9bcbebc349d733a72eb7608143fd754e4689ac8d8ce2916ca0bdff6443950`. 공식의 과거 `pretrained=True`가 선택한 초기 가중치와 동일하다고 주장하지 않는다. TorchVision 코드의 BSD3과 ImageNet 학습 자료의 권리는 구분한다. 기존 원본의 `anomaly_worker.py`는 reservoir32768/bank4096/L2인 별도 축소 구현이므로 재사용하지 않았다.

기준은 [공식 고정 commit fcaa92](https://github.com/amazon-science/patchcore-inspection/tree/fcaa92f124fb1ad74a7acf56726decd4b27cbcad)이다. [공식 single WR50 IM320 recipe](https://github.com/amazon-science/patchcore-inspection/blob/fcaa92f124fb1ad74a7acf56726decd4b27cbcad/sample_training.sh)의 seed22, 1% coreset, 1024→1024, patch3, NN1을 사용한다. [Apache2 라이선스](https://github.com/amazon-science/patchcore-inspection/blob/fcaa92f124fb1ad74a7acf56726decd4b27cbcad/LICENSE)를 확인했다. 이 구현은 공식 수학을 따르는 **V2 가중치·whole320 전처리 변형**이며 논문 수치 재현을 주장하지 않는다.

`OfficialMathFeatures`는 layer2/3 특징을 3×3 zero-padded patch로 만든다. layer3의 patch 위치 축을 layer2 40×40 위치에 bilinear/align_corners=False로 정렬한 뒤, 각 layer의 C×3×3을 adaptive mean1024, 두 layer를 이어 adaptive mean1024로 집계한다. 공간 평균을 먼저 내는 기존 구현으로 바꾸지 않는다. [공식 _embed](https://github.com/amazon-science/patchcore-inspection/blob/fcaa92f124fb1ad74a7acf56726decd4b27cbcad/src/patchcore/patchcore.py), [공식 MeanMapper/Aggregator](https://github.com/amazon-science/patchcore-inspection/blob/fcaa92f124fb1ad74a7acf56726decd4b27cbcad/src/patchcore/common.py).

원본 RGB 전체를 PIL bilinear320×320으로 변환하고 ImageNet mean/std를 적용한다. crop이나 결함별 타일 선택이 없으며 전체 원 GT를 유지한다. 가로·세로 축척은 각각320/W, 320/H다. model 좌표의 역변환은 x·W/320, y·H/320이며 정규화 원본 박스는 각 좌표/320이다. 비율 왜곡과 미세 결함 해상도 손실은 이 실험의 한계로 기록한다. 원본 전체 타일 variant는 약251GB feature pool 때문에 구현하지 않았으며, whole320 결과와 자원 계획을 본 뒤 별도 판단한다.

SoliDAIR의 고정717 metadata만 읽는다. 정상 **TRAIN499**가 bank에 들어가며 양성 TRAIN43, DEV175, 보호 TEST739는 bank에 넣지 않는다. publisher split은 `unassigned`; 기존 사용자 승인 보수적 filename 그룹 분할을 보존한다. 실물·촬영 독립성은 미확인이다. opaque ID 순서와 byte/pixel SHA를 고정하고 실제 worker에는 opaque 파일 경로와 이미지 무결성 정보만 준다. 학습·DEV 라벨은 parent에 남는다. [등록 manifest](../configs/data/solidair-surface-v1.manifest.json), [고정 clean157](../configs/comparison/common-clean-dev.json).

전체499×40×40 = **798,400개** FP32 특징을 디스크에 순차 저장한다. feature3,270,246,400B, projected128 408,780,800B, 1% bank7,984×1024 =32,702,464B다. projection과 현재 최소 거리 벡터만 device에 두고 전체 N×N 행렬을 만들지 않는다. projection은 seed22의 bias 없는 Linear1024→128이고 실제 matrix SHA와 seed를 저장한다. 시작10개는 NumPy RandomState22의 중복 없는 선택이다. mean Euclidean 시작 거리, argmax→min 갱신은 [공식 approximate greedy](https://github.com/amazon-science/patchcore-inspection/blob/fcaa92f124fb1ad74a7acf56726decd4b27cbcad/src/patchcore/sampler.py)와 같다. 단일 전체 pool을 유지하며 reservoir, 계층 coreset, 임의 bank cap을 추가하지 않는다. RNG의 소비 순서는 이 구현에서 별도 고정하므로 공식 실행의 선택 index와 같다고 주장하지 않는다. 실제 선택 index·matrix·full pool·bank SHA를 보존한다. 6,374,425,600개의 projected 거리 갱신이 필요하므로 실행 시간·peak는 실제 측정 전 미확인이다.

추론은 bank1024행/query32행씩 정확한 **squared-L2**를 계산하고 NN1 거리를 사용한다. 이미지 점수는 40×40 patch 점수의 최댓값이며 softmax 재가중을 추가하지 않는다. 고정 공식 `_predict`는 해당 재가중을 적용하지 않는다. 원점수는1을 넘을 수 있으며 확률 DTO를 거치지 않는다. 공간 맵만 공식 bilinear320→Gaussian sigma4를 적용하고 원본 크기로 bilinear 복원→8픽셀 cell 평균→4연결 영역으로 만든다. 영역의 원점수/면적/y/x 순서로 native100을 보존하고 common_top5를 별도 view로 평가한다. [공식 scorer/segmentor](https://github.com/amazon-science/patchcore-inspection/blob/fcaa92f124fb1ad74a7acf56726decd4b27cbcad/src/patchcore/common.py). 이 맵→박스 규칙은 공개 bbox 평가를 위한 명시적 후처리다. bbox를 pixel mask 정답으로 바꾸지 않는다.

평가 집합 min/max 정규화는 사용하지 않는다. threshold evidence는 bank SHA와 함께 `TRAIN499_leave_one_image_out` 또는 `exposed_DEV175_development_selection`을 기록해야 한다. 전자는 해당 원본 이미지의 모든 support patch를 제외한 실제 score 증거가 필요하다. 자기 patch를 포함한 정상 점수의0거리를 threshold 근거로 쓰지 않는다. 아직 threshold 값이나 실제 LOO 실행을 만들지 않았다. 후자를 선택하면 이미 노출된 DEV의 개발 선택 이력이며 CAL/확률 보정/미사용 FINAL이 아니다. confidence는 항상 `None`이고 subtype은 추정하지 않는다.

`patchcore_evaluation.evaluate_verified_batches`는 명시적으로 주입된 **독립 실제 실행 영수증 검증기**를 요구한다. private Job/PID/start/실제 GPU 점유·정리, source/runtime/resource/bank/request/result 바인딩을 확인해야 한다. worker JSON이나 Event만으로 통과할 수 없다. 같은 원 GT의 full175 완료 후 clean157, native100/common_top5를 각각 기존 scorer로 계산한다. 누락·엔진 실패는 지표를 막는다. 현재 concrete Windows CUDA executor/runtime 등록은 없고 CLI `--execute`는 닫힌 상태다. 실제 모델 선택·95%/2% 목표 달성·factory qualification을 주장하지 않는다.

준비 명령은 모델을 실행하지 않는다.

```powershell
.venv/Scripts/python.exe tools/prepare-patchcore-source.py --prepare-source --output runtime/patchcore-development/whole320-v1
.venv/Scripts/python.exe -m pytest tests/test_patchcore.py -q
```

새 `OfficialMathFeatures(torch, torchvision, weights, device)`와 `fit_bank`/`predict_raw`는 검토된 독립 실행기에서 호출할 구체적 계산 경로다. root가 작은 정상·불량 feature 런타임 호환성을 먼저 검증한다. 모델/패키지 버전·wheel SHA·작업 소유·GPU cap·무결성·정리 증거를 등록한 뒤에만 전체499/175 실행을 연결한다. 원본 환경이나 D-FINE 환경에 설치하지 않는다.
