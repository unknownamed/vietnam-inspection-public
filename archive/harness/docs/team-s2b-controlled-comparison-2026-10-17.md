# S2b 고정 정상 참조 비교 — 2026-10-17

최신 결론: 7B의 같은 Casting512 비교도 TP14/FN2/FP0/TN16·AUROC0.98046875로 완료했다. 2026-10-17 개발 주력은7B 정상 참조 v3으로 확정했고 후보 비교를 닫았다. [최신 선정·실제 실행·제품 연결 범위](development-focus-selection-v3-2026-10-17.md)를 우선하며 아래 단계 기록과 모든 S2b 결과는 보존한다.


기존 팀 S2b 가중치를 MPDD32·SoliDAIR32·Casting32의 같은 사진과 원 정답으로 한 번씩 비교하고 채점을 완료했다. 세 결과 모두 원래 검출률95%·정상 오탐률2% 목표에 미달했다. S2b로 개발 주력이나 제품을 교체할 근거는 확보되지 않았다. 완료한 추론·채점은 재사용한다.

DINOv3-7B의 같은 MPDD 정상 참조 비교도 종료·정리·채점을 완료했다. TP10/FN6/FP0/TN16으로 L과 같고 AUROC0.96875다. 같은 raw64→native1024 semantic 지표는 평균 IoU0.20010495·GT 픽셀 재현율0.26290929·픽셀 정밀도0.56272978로 L의0.15860751·0.23853999·0.48220486보다 높다. 실제128forward·부모740.796초·worker721.891초이며 연구실 GPU3의 타인 작업 보호·두 번의 종료/소유/GPU 정리와 동결 소스 보존을 확인했다. 공유 quiet 대기와 서로 다른 장비 조건이 포함된 wall을 순수 GPU 속도 비교로 쓰지 않는다. 이 위치 개선 근거로 기존 Casting512의 같은 REF32/CAL64/DEV32 한 번만 추가 확인한 뒤 오늘 검사 구성을 정리한다. 새 계열·장기 재학습은 추가하지 않는다. 종료 영수증과 소유 작업·GPU 정리를 확인하면 보존 출력으로 즉시 같은 평가를 연결한다. 다음 예약 실행을 기다리거나 새 계열·무제한 탐색을 추가하지 않는다. 기존 개발 주력 설정과 동작 제품은 보존하며, 미측정 결과를 성능0이나 계열의 한계로 바꾸지 않는다.

## 자격을 확인한 결과

| 기존 DEV cohort | 불량·정상 분모 | TP / FN / FP / TN | 검출률 / 정상 오탐률 | 이미지 AUROC | 위치 평가 |
| --- | --- | --- | --- | --- | --- |
| MPDD bracket_white32 | 16 / 16 | 10 / 6 / 0 / 16 | 62.5% / 0% | 1.000000 | top5 예측 박스 합집합과 원 semantic mask: 양성 평균 IoU 0.07299987 |
| SoliDAIR screen32 | 12 / 20 | 0 / 12 / 0 / 20 | 0% / 0% | 0.59583333 | 원본 class0 bbox 20개 중 0개 일치; 예측 0개, 박스 정밀도 결측 |
| Casting original51232 | 16 / 16 | 8 / 8 / 0 / 16 | 50% / 0% | 0.93359375 | 이미지 정답만 있으므로 위치 미측정 |

MPDD의 AUROC1.0은 보존 점수의 양성·정상 순위 분리를 나타낸다. 사전 고정 CAL 기준의 불량 미검출6건을 해소한 결과는 아니다. DEV 결과에 맞춰 절단값을 바꾸지 않았다. 정상16장 또는20장의 오탐0건으로 모집단 오탐률2%를 인증하지 않는다.

SoliDAIR는 기존 `match_boxes`의 IoU≥0.5 최대 cardinality 1:1 매칭을 사용한다. 원본 class0·YOLO center 좌표·20개 bbox를 그대로 보존했고, native top5와 화면 cap5는 같은 예측이므로 두 결과 모두 위치 재현율0/20이다. 예측 박스가 없어 정밀도 분모는0이며 실제 정밀도0%로 치환하지 않는다. 원 bbox 재현율·정밀도90%와 defect-type F1 0.9 목표를 낮추지 않았다. S2b에는 타입 head가 없어 타입 F1은 미측정이다.

MPDD 위치 결과는 원 supplier semantic mask에 예측 박스의 합집합을 rasterize한 지표다. GT 픽셀 재현율0.30123457·픽셀 정밀도0.08670127이며 instance bbox 정밀도가 아니다. Casting의 위치 정답이나 MPDD의 instance 정답을 만들지 않았다. 제품별로 다른 위치 표현을 평균해 하나의 위치 정확도로 표시하지 않는다.

## 입력·적응·고정 정책

각 제품은 기존 REF 정상32장·CAL 정상64장·DEV32장의 역할과 image SHA·decoded RGB SHA를 재사용했다. 제품 간 bank나 CAL 점수는 섞지 않았다. 정상 등록은 제품별 적응이며 추가 optimizer 갱신은0회다. 기존 DEV·공개 TEST 노출 이력을 보존하며 새로운 미사용 FINAL로 부르지 않는다.

| 제품 | 원본 크기 | S2b 처리 크기 | patch grid (높이×너비) | REF bank shape | CAL64 mean + 3 population std |
| --- | --- | --- | --- | --- | --- |
| MPDD | 1024×1024 | 798×798 | 57×57 | 103968×384 | 0.3577013836181815 |
| SoliDAIR | 2448×2048 | 798×658 | 47×57 | 85728×384 | 0.4157389917656098 |
| Casting | 512×512 | 504×504 | 36×36 | 41472×384 | 0.3319332342829463 |

Casting은 확인된 기존512 원본 cohort다. 초기300×300 가정은 사용하지 않았다. 모든 입력은 RGB로 복원한 뒤 grayscale 변환, 확대 없는 maxside800, 각 축14배수 내림과 PIL bilinear resize, 3채널 반복·ImageNet 정규화를 사용했다. SoliDAIR의 기존 decoded digest는 `sha256(b'RGB:2448x2048:' + RGBbytes)`, Casting·MPDD는 raw RGB bytes SHA 관례를 보존했다.

공식 DINOv2 ViT-S/14 고정 구현과 기존 `backbone_s2b.pt`를 오프라인에서 strict175 tensor로 로드했다. FP16 backbone, FP32 L2 정규화 특징, FP16 bank/query, bank chunk20000, FP32 running maximum과 clamp 없는 `1-max(dot)`를 사용했다. `use_fg=False`는 세 비교의 명시적 고정 적응이다. 알 수 없는 기존88/22 bank·joblib·detection head는 로드하지 않았다.

각 CAL64의 이미지 최대 patch distance에서 mean + 3×population std를 계산했다. 이미지 점수가 절단값을 **엄격히 초과**할 때만 불량이며 동점은 정상이다. patch 영역에는 기존 NumPy float32 배열의 scalar 비교 관례를 적용했다. 같은 절단값 위의 8연결 영역을 peak 내림차순으로 안정 정렬해 최대5개를 표시한다. bbox는 각 축의 원본/처리 크기 비율과 `int()`를 사용해 원좌표 half-open 좌표로 복원했다. DEV 라벨에 따른 threshold·geometry 탐색은 없다.

## 기존 DINOv3-L 결과와의 비교 범위

같은 REF32·CAL64·DEV32를 사용해도 입력과 판정 정책은 다르다. 기존 L은 RGB native1024 특징을 사용하며 SoliDAIR에서는9개 crop을 사용했다. Casting은 기존512 입력을 유지했다. L의 절단값은 CAL64 이미지 점수의 최대값이고 S2b는 위 mean+3std다. 전처리·특징·bank·절단값이 함께 달라 순수 architecture 우위로 해석하지 않는다.

기존 L의 같은 MPDD32 이미지 결과는 TP10/FN6/FP0/TN16, Casting32는 TP12/FN4/FP0/TN16이며 SoliDAIR32는 TP0/FN12/FP0/TN20이다. S2b는 이 고정 정책에서 MPDD 이미지 검출을 개선하지 않았고 Casting의 미검출은4건 더 많았다. [MPDD L 결과](../qa-output/dinov3-L-mpdd-normal-reference-v1/Root-score-v1.json), [Casting L 결과](../qa-output/dinov3-L-casting-normal-reference-v2/Root-score-v1.json), [SoliDAIR L 결과](../qa-output/dino-L-surface-normal-reference-v1/Root-score-v1.json).

L의 MPDD 평균 semantic IoU0.15860751은 thresholded raw patch map을 native mask grid로 투영한 값이다. S2b의0.07299987은 top5 bbox 합집합을 사용하므로 표현도 다르다. 두 값을 동일한 instance bbox 지표로 비교하지 않는다.

제공된 S2b checkpoint의 정확한 과거 학습 CSV와 DEV 제외 여부는 독립 검증되지 않았다. 보존 notebook은3CAD SSL을 설명하지만 해당 checkpoint의 실제 학습 membership 증명은 아니다. 역사적 학습·공개 데이터 중복과 DEV 노출은 unknown으로 유지한다. 팀 보고 정확도의 재현이나 공장·전체 제품 성능으로 주장하지 않는다.

## 실제 실행과 QA 이력

| 닫힌 실행 | 실제 forward | 모델 로드 | 부모 wall | 종료·정리 |
| --- | --- | --- | --- | --- |
| MPDD `00000000-0000-4000-8000-66bf45a64164` | 128 | 1 | 12.843초 | exit0, 소유 Job 종료·GPU 잔여 점유 없음·소스 불변 확인 |
| SoliDAIR + Casting `00000000-0000-4000-8000-3aa47e15e05f` | 256 | 1 | 23.437초 | exit0, 소유 Job 종료·GPU 잔여 점유 없음·소스 불변 확인 |

합계384forward·부모 wall36.280초이며 새 학습은0회다. 두 제품군은 한 Job과 한 model load 안에서 독립 bank·CAL을 순서대로 처리했다. 기존 CUDA 환경·가중치·공식 소스 closure를 재사용했다. CPU4·private RAM16GiB·host reserve4GiB·GPU 입장4GiB/중단1GiB, STOP·소유·source/asset identity guard·장애30초 유예와 모든 종료의 Job/GPU 정리를 적용했다. 전체 wall 제한으로 중간 결과를 잘라내지 않았다.

두 제품군의 외부 QA v1은 최초 dependency origin 집합과 종료 집합이 같아야 한다는 검사 때문에 채점 전에 한 번 실패했다. 모델 구성 시 지연 로드된 공식 DINOv211개 모듈이 추가돼12개→23개가 되었으며 기존12개 출처 값은 바뀌지 않았다. v1 파일과 실패 영수증을 보존했다. 새 QA v2는 기존 출처 값의 불변과 추가 모듈의 정확한 고정 경로·SHA, critical runtime 경로·버전을 검증했다. 소스 guard·GT·정책을 완화하거나 환경 전체를 재검사하지 않았다. v2는 보존 출력의 지도 SHA·역할별 coverage·CAL 산식·top5 geometry·원 GT를 확인해 위 결과를 산출했다. QA 수정에 따른 새 모델 호출·추론·학습은 모두0이다.

### 보존 영수증

- [MPDD 실행](../qa-output/team-s2b-mpdd-normal-reference-v1/00000000-0000-4000-8000-66bf45a64164.json), [동결](../qa-output/team-s2b-mpdd-normal-reference-v1/source-freeze.json), [확정 채점](../qa-output/team-s2b-mpdd-normal-reference-v1/Root-score-v1.json): score SHA `2c84cd051751fca94b5032bb347ac76e1b819c6249d18a98bdfc6734ca05d5f8`.
- [두 제품 실행](../qa-output/team-s2b-two-product-normal-reference-v1/00000000-0000-4000-8000-3aa47e15e05f.json), [동결](../qa-output/team-s2b-two-product-normal-reference-v1/source-freeze.json), [확정 채점 v2](../qa-output/team-s2b-two-product-normal-reference-v1/Root-score-v2.json): score SHA `7e2a28071863ef904c643f4503f422decb6bf424a473e15fa769bdbbc96198e0`.
- [QA v1 실패·0ML 기록](../qa-output/team-s2b-two-product-normal-reference-v1/score-v1-failure-v1.json), [보존 v1](../qa-output/team-s2b-two-product-normal-reference-v1/score-v1.py), [v2 채점기](../qa-output/team-s2b-two-product-normal-reference-v1/score-v2.py).
- [두 제품 출처·역할 핀](../qa-output/team-s2b-two-product-normal-reference-v1/cohort-provenance-v1.json), [label-free 입력](../qa-output/team-s2b-two-product-normal-reference-v1/label-free-inputs-v1.json), [고정 계획](../configs/comparison/team-s2b-two-product-normal-reference-v1.plan.json).
- [완료된 7B MPDD 동결](../qa-output/dino-7B-mpdd-normal-reference-v1/source-freeze-v1.json), [현재 인덱스](../qa-output/continuation-state.json). 인덱스는 실제 완료·정리 영수증을 대신하지 않는다.

### 보존물 확인 명령

아래는 새 ML 없이 닫힌 실행을 요약한다.

```powershell
.venv/Scripts/python.exe tools/summarize-lab-report.py qa-output/team-s2b-mpdd-normal-reference-v1/00000000-0000-4000-8000-66bf45a64164.json
.venv/Scripts/python.exe tools/summarize-lab-report.py qa-output/team-s2b-two-product-normal-reference-v1/00000000-0000-4000-8000-3aa47e15e05f.json
```

완료 당시 채점 명령은 다음과 같다. 이 출력은 이미 존재하며 채점기는 덮어쓰기를 거부한다. 완료 확인만을 위해 다시 실행하지 않는다. 독립 재검토가 필요하면 별도 새 QA 출력 경로를 지정한다. 의존성은 기존 `.venv`의 Pillow·Pydantic과 고정 평가 모듈이며 모델을 로드하지 않는다.

```powershell
.venv/Scripts/python.exe qa-output/team-s2b-mpdd-normal-reference-v1/score-v1.py --report qa-output/team-s2b-mpdd-normal-reference-v1/00000000-0000-4000-8000-66bf45a64164.json --output qa-output/team-s2b-mpdd-normal-reference-v1/Root-score-v1.json
.venv/Scripts/python.exe qa-output/team-s2b-two-product-normal-reference-v1/score-v2.py --report qa-output/team-s2b-two-product-normal-reference-v1/00000000-0000-4000-8000-3aa47e15e05f.json --output qa-output/team-s2b-two-product-normal-reference-v1/Root-score-v2.json
```

7B 보존 출력은 [확정 채점](../qa-output/dino-7B-mpdd-normal-reference-v1/Root-score-v1.json), SHA `4a20a027f2df93dcb73281964de3bd898b2d67e4233f06945d1751c69f1118d0`이다. 원 MPDD16불량·16정상과 REF/CAL·원GT·CAL64MAX strict>를 유지했다. 위치/유형 instance GT는 새로 만들지 않았다.
