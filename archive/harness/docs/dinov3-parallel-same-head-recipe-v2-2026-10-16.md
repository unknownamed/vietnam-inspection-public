# DINO 병렬 레시피 v2: 정상63개 위치를 순환 학습

2026-10-16. Root의 성능 우선 검토를 반영한 **구현 전 개정 제안**이다. [첫 제안](dinov3-parallel-same-head-recipe-2026-10-16.md)(문서 SHA `54642d84…`, recipe SHA `5f38fc1c…`, QA SHA `2e469e71…`)은 수정하지 않았다. 고정 정상8개 뷰를 반복하던 선택을 아래 **사진별 epoch 순환**으로 대체한다. head 구현·학습·가중치 접근·실행 등록은 하지 않았다.

정상 사진마다 끝점 포함63개 native512 tile 좌표를 만든다. 다음 exact canonical JSON(UTF-8, ensure_ascii=False, sort_keys=True, separators=(',',':'))의 SHA256으로 정렬해63개 순열을 고정한다. 동률은 `(x,y)` 순서로 정한다.

```json
{"purpose":"dinov3_normal_tile_permutation_v2","seed":20261016,"sample_id":"<opaque TRAIN sample SHA>","tile":{"x":0,"y":0,"width":512,"height":512}}
```

0부터 세는 epoch `e`에서 순열의 `[(8*e+k) % 63 for k in range(8)]` 위치를 선택한다. 각 epoch의8개는 중복이 없고, 첫8epochs에63개 위치가 모두 포함된다. 12epochs에는 사진별96회 방문하며,63개 중33개는2회·30개는1회다. 이는 **계획된 좌표 포함 범위**이며 실제 fit·gradient 완료를 인증하는 수치가 아니다. 좌표를 모두 포함해도 독립 사진이나 일반화 표본이 늘지는 않는다.

| 구분 | v2의 정확한 수량 |
| --- | ---: |
| 양성 bbox 교차 tile | 265개를 매 epoch 유지 |
| 정상 epoch 방문 | 499사진×8=3,992 |
| 전체 epoch 방문 | 4,257, epoch마다 정상 tile 구성이 바뀜 |
| 12epochs 고유 tile 합집합 | 정상499×63 + 양성265 = **31,702** |
| 최종 fit12epochs 방문 | 정상47,904 + 양성3,180 =51,084 |
| 3-fold train 합계+최종 fit | 153,252 |
| OOF 추론 / DEV 추론 | 34,146 /11,025 |
| 후보당 총 방문 | **198,423**, capability·load/audit/I/O 제외 |

7B와 L은 **동일 사진·fold·epoch에서 같은 tile·순서·flip**을 받는다. 순환 함수는 model ID·feature 폭·가중치 값·DEV 정보에 의존하지 않는다. epoch shuffle과 수평 flip도 별도 stateless seed hash로 정해, 서로 다른 projection 초기화의 RNG 소비가 입력 순서를 바꾸지 않게 한다. 한 사진의 tile은 원사진의 fold 밖으로 이동하지 않으며 held-out 사진의 tile은 해당 fold의 학습에서 전부 제외한다. 실제 실물/촬영 세션 독립성은 여전히 미확인이다.

나머지는 첫 제안과 같다. 기존 두 DINO 후보만 사용하며 같은 four-layer FPN/FCOS head·native512→1024·동결 BF16 backbone/FP32 head·12epochs·AdamW·원래 TRAIN43 bbox 감독·TRAIN OOF cutoff 선택을 유지한다. DEV는 원사진당63개 전체 추론, 정확한175 수집 후clean157 파생, 같은 c1 산술·GT·95/2 내부 목표다. subtype·회사 ROI GT·보정 확률을 만들지 않는다. 실제 optimizer/positive-gradient 근거가 생기기 전 학습 사용을 완료로 표시하지 않는다.

순환으로 feature cache 전체를 저장할 필요는 없다. 이전과 같이 한 tile씩 처리하며 매 epoch 다른 정상 뷰를 읽는다. **198,423회라는 산술이 실행 가능성 증거는 아니다.** 실제 peak·train/infer tile timing·전체 audit/I/O·불확실성 여유로 예산을 고정한 뒤에만 activation을 검토한다. 접근·runtime·device-entry gate는 미해결이며 기존9512MiB 입장/live4GiB reserve를 낮추지 않는다. 기존 실패·비용·72h 최종 결정 창을 초기화하지 않는다.

실제 등록 TRAIN 메타데이터499정상에 대해 epoch별8개·63개 합집합·96회 분포·후보 간 일치·fold 제외와 방문 산술을 순수 검사했다. 사진/모델/원본 장부는 열거나 바꾸지 않았다. 전체 schedule hash와 제안 핀은 [v2 QA](../qa-output/dinov3-parallel-same-head-recipe-v2-2026-10-16.json)에 보존한다. 실제 head/runtime/weights/execution 핀은 계속 `null`이다.
