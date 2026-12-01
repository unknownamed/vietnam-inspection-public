# 모델 선택 종료 계약과 제품 연결

2026-10-16. 성능을 먼저 비교하되 후보·실험·결정 시점을 고정한다. 이 문서는 **실행 전 결정 계약**이며 새 모델 실행이나 운영 등록을 하지 않는다. 기존 데이터·scorer·모델·정책·실패·비용·노출 이력을 변경하지 않는다. 사용자의 실제 실험 승인을 철회하거나 다시 요구하는 문서도 아니다. 실행은 검토된 프로필과 실제 자원 보호 조건을 충족한 경로로 진행한다.

## 이번 회차의 후보는 여기서 닫는다

| 역할 | 이번에 판단할 파이프라인 | 종료에 필요한 결과 |
| --- | --- | --- |
| A: 진행 중 기준 | 같은 실행 이력의 **D-FINE-X 최종40epoch**, 원래 FP32·TRAIN·타일·재개 계약 | 완료·정리·전체 audit가 자격을 갖춘2520 updates/39920 exposures checkpoint와 고정 DEV175/clean157 |
| B: 주 도전 후보 | **DINOv3 ViT-7B/16 LVD 동결 backbone + TRAIN43 bbox 감독 FPN/FCOS형 head** | 정상499와 실제 양성43을 사용하는 단일 고정 TRAIN recipe, 모델·정책 핀, 전체 DEV175/clean157 |
| C: 대조·접근 대안 | **DINOv3-L/16 + B와 같은 head·원본 타일·선택 규칙** | 모델 크기 효과를 분리하는 동일 조건 결과. 7B 접근·자원 보류를7B 성능 실패로 대신하지 않음 |

B는 단순 특징 하나나 정상-only 후처리가 아니다. 기존 [DINOv3 조사](model-search-expansion-2026-10-16.md)의 native512/stride256 전체63 tile→입력1024, 네 중간층, 동결 backbone/BF16 검토 프로필과 FP32 학습 head를 출발 레시피로 삼는다. 층은7B `[9,19,29,39]`, L `[5,11,17,23]`이며 bbox를 pixel-mask GT로 바꾸지 않는다. 실제 optimizer·양성 사용 근거를 기록한다. TRAIN 내부 원사진 단위3-fold 선택 후 최종542 fit을 고정하고, DEV 개인별 정답·ID를 head/threshold/normalization에 넘기지 않는다.

이번 회차에는 새 backbone 계열을 **DINOv3 하나만** 추가한다. 정상 memory 절제 실험, PE/SAM3, 새 해상도·새 모델 가족·추가 자율 후처리를 자동으로 붙이지 않는다. 기존 PatchCore·R18·Faster R-CNN·자율 회차는 비교 근거로 남기되 목표 미달 후보를 무근거로 반복하지 않는다. 이전 조사에 있는 후보 목록 전체를 실행하겠다는 뜻은 아니다.

## 시간·시도 예산과 결정 체크포인트

1. **접근 상태를 먼저 닫는다.** 계약을 채택한 뒤24시간 안에7B/L 가중치의 접근·라이선스·전체 SHA·고정 소스·예산 상태를 `ready / access_hold / resource_hold / implementation_hold`로 기록한다. 신청 미응답은 실패 성적이 아니다. 접근 대기 중 다른 모델 목록을 계속 늘리지 않는다.
2. **작은 capability는 backbone당 한 번이다.** 검토된 소유 실행에서 고정 TRAIN 정상/양성 입력으로 실제 load peak·전체 tile 시간·finite·좌표·반복 수치·head gradient·정리를 확인한다. 이는 성능 평가가 아니다. 최대1시간의 보호 deadline 안에서 실행하고, 실패는 비용과 원인을 남긴다. 동일 실패·완료를 그대로 재실행하지 않는다.
3. **본 실험 예산은 시작 전에 pin한다.** 실제 작은 측정으로 feature 추출·TRAIN 선택/최종 fit·DEV175·CPU audit 시간을 합산해 backbone별 `gpu_seconds / cpu_seconds / wall_deadline / disk_bytes`와 Root 소스 검토를 등록한다. 동일 head recipe 하나, backbone별 최종 fit 하나와 전체 DEV 수집 하나가 기본이다. 자원 중단의 검증된 checkpoint 재개는 같은 비용 장부에서 이어가며 새 회차로 초기화하지 않는다. 보호 한도 안에서 완결할 근거가 없으면 보류하고, 입력·epoch·성능 목표를 몰래 줄이지 않는다.
4. **결정 시한은 A의 자격 있는40epoch 전체 DEV 완료 후72시간이다.** 이때까지 B/C의 실제 결과 또는 구체적 보류 사유를 함께 닫는다. 7B가 준비되면72시간 창 안의 등록 예산으로 한 번 완결한다. C는 같은 창·잔여 예산 안에서만 수행한다. 미완료를 성공으로 보지 않고, 시한에 `selected_public_development / no_target_passing_candidate / comparison_incomplete_hold` 결정을 남긴다. 이 시한은 기존 학습의 안전 deadline이나 현재 실행을 강제로 바꾸지 않는다.
5. **동일 가중치 반복은 조건부 한 번뿐이다.** 수치 불안정 또는 아래 작은 차이를 확인할 때만 전체 원결과를 보존해 재검증한다. 같은 가중치·같은 DEV 반복은 새로운 일반화 표본이나 독립 시험이 아니다. 시간 창·비용 예산을 다시 시작하지 않는다. 추가 후보나 더 큰 실험은 이 회차의 결과·실패·제품 미완료를 먼저 닫은 별도 결정이어야 한다.

7B의 명목 가중치만 FP32 약25.019GiB/BF16 약12.510GiB이고 실제 peak는 미측정이다. 로컬12GiB 또는 과거 LAB12,000MiB 제한에 맞지 않는다는 사실만으로 성능 후보에서 제외하지 않는다. 새로 검토한 공유 자원 예산 또는 실제 검증된 exact-weight streaming/offload를 사용할 수 있다. 단순 `device_map=auto`는 보호 증거가 아니다. 접근·자원 미충족은 **미측정 보류**로 남긴다. LAB 공유 승인은 타인 프로세스0 조건이 아니며, 현재 보호 프로필의 소유 증거·지속 감시·우리 먼저 중단·모든 자식 정리 조건을 유지한다. 새 실제 입장 검사는 Root가 수행한다.

## 성능 수락과 보류

- 원래 SoliDAIR TRAIN542=정상499/양성43, DEV175=53/122·GT93, clean157=35/122·GT59를 고정한다. 전체175의 정확히 한 번 수집·원본/픽셀·좌표·실행/정리·source/model/policy 핀과 재채점이 먼저다. native 정책과 common first5는 별도로 보고한다. 누락·중복·불명 정리·변경된 GT는 `evidence_hold`다.
- 내부 개발 목표는 **두 native 뷰 모두 recall≥95%, FPR≤2%**, 즉 full TP≥51/53, clean TP≥34/35, 각각 FP≤2/122다. 공식 해커톤 배점이나 공장 모집단 보장을 뜻하지 않는다. 동일 동결 산술의 IoU≥0.5 matched/GT93·59, box precision과 위치별 누락도 함께 비교하되 새 위치 합격선을 만들지 않는다. 기존 selector 순위·원시 결과는 그대로 보존한다.
- 목표를 통과한 후보 중 이미지 검출·위치·오탐의 안정적인 우위를 먼저 택한다. 큰 후보만 통과하거나, 신뢰할 주석이 있는 중요한 결함의 누락을 더 줄이는 명확한 이득이 있으면 운영 비용이 커도 큰 후보를 우선한다. 작거나 빠르다는 이유로 성능 이득을 버리지 않는다.
- **가벼운 후보를 택할 수 있는 작은 차이**는 두 뷰의 FP가 같고, TP와 위치 matched 차이가 각각1개 이내이며 조건부 동일 가중치 재검증에서 일관된 성능 우위가 없을 때다. 모든 결과가 원 목표를 통과하고, 등록된 중요 결함 누락도 더 나쁘지 않아야 한다. 이때 실제 측정된 peak 메모리·필요 장비·안정적인 실행/복구·유지 부담을 비교한다. 추론 속도는 성능보다 앞선 합격선이 아니다. 작은 표본의 통계적 동등성을 입증했다는 주장은 하지 않는다. 별도 결정 기록에 frozen selector의 원 순위와 선택 이유를 모두 남긴다.
- 현재 원 클래스는 `surface_defect` 하나이고 신뢰할 subtype·중요도·미세결함·어려운 촬영 조건 태그가 없다. 해당 strata 수치는 `not_available`이다. 원 bbox 크기 분포는 설명할 수 있으나 임의 subtype/critical GT로 바꾸지 않는다. 나중에 출처·주석이 검증된 별도 층이 있으면 그 고정 분모의 누락을 함께 확인한다. 회사 빨간 박스는 ROI이며 결함 GT가 아니다.
- 전부 목표 미달이면 **주력 검사 모델 미선정**으로 닫는다. D-FINE-X나 가장 큰 모델을 자동 승자로 만들지 않는다. raw 거리·logit을 확률로 바꾸지 않고 `confidence=None`을 유지한다. 새 모델 가족/threshold 탐색을 자동 시작하지 않는다.

현재 실제 비교에서 clean157 기준 R18은31/35·FP47/122·위치35/59, PatchCore512는2/35·FP3/122·위치2/59로 목표 미달이다. 고정512 raw 이미지 점수는 FP≤2일 때 clean recall0/35였으므로 단순 threshold 변경을 다음 본 실험으로 삼지 않는다. 실제 자율4회차도 clean1/35·FP1/122·위치0/59였고, 검증된 source/metadata상 원 양성43의 fit 사용은0이었다. 이를 양성 감독 후보의 성능으로 일반화하지 않는다. D-FINE40epoch DEV와 DINOv3 결과는 이 계약에서 새로 측정하지 않았다. [보존 비교](model-comparison-results.md), [4회차 독립 근거](../qa-output/comparison-autonomy-actual-v1/independent-fourth-cycle-replay.json).

## 모델 결정과 동시에 제품 경로를 끝낸다

공개 범위에서 목표를 통과한 주력 **한 파이프라인**을 동일 model/policy/runtime/evidence bundle로 등록한다. 원사진/픽셀·품번/면·명시 ROI·revision→실제 trusted executor→원좌표 의심 영역→관찰과 출처 근거→작업자 수정→같은 revision의 KO/VI 보고서를 실제로 연결한다. whole-image와 ROI 요청 역할을 혼용하지 않고, 같은 입력·모델·정책의 실행/정리 영수증을 저장한다. 작업자가 확정한 판단과 모델 관찰을 분리한다. subtype·확률을 만들어 화면을 채우지 않는다.

기능 완성은 별도 [제품 증거 계획](hackathon-evaluation-evidence-plan.md)대로 병렬 진행한다. 성능 미달이면 수동 검토/보고서와 개발 시연을 완성하되 실패 모델의 자동 검사 gate를 열지 않는다. 공개 범위 통과 후에도 **M&C 공장 배포 자격은 별도 보류**할 수 있으며, 이 때문에 제품 기능 연결 전체를 미완료로 방치하지 않는다. [공장 대표성 감사](factory-data-representativeness-audit-2026-10-16.md)의 회사31장은 NG 위치 참고자료로 정상/불량 GT·개별 공장 실촬영 출처·학습 허용이 미확인이다. 공개 DEV를 새 TEST/CAL/현장 FINAL로 승격하지 않고, 현장 판정 자료는 허용 범위와 실물·세션·LOT를 분리한 외부 검증층으로 추가한다.

기계 판독 계약과 출처 핀: [decision-contract-v1.json](../qa-output/model-selection-decision-2026-10-16/decision-contract-v1.json). 실행 등록 권한은 없으며, 선택 결과에는 모든 후보의 원본 report/scoring proof·모델/정책·누적 비용·노출과 보류 사유를 연결한다. 원래 실패·진행 중 학습·분할을 초기화하지 않는다.
