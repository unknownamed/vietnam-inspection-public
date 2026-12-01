# 공개 진단 자료와 공통 평가 계약

현재 단계는 **계약·연결 코드 구현과 합성 입력 단위검사**다. 실제 모델 추론·학습·실자료 성능평가는 실행하지 않았다.

## 등록한 자료

`configs/evaluation/metal_surface_diagnostic.json`은 기존 `3개 평가/mnc_eval_20261014`의 공개 금속 표면 자료에 읽기 전용으로 연결한다. 데이터·라벨·사진을 복사하거나 수정하지 않는다.

| 항목 | 범위 |
| --- | --- |
| 역할 | `exposed_diagnostic` |
| 노출 이력 | `previously_evaluated` — 이전 세 모델 비교에서 사용 |
| 입력 | 공개 사진 84장: 불량 19장, 정상 65장 |
| 실물 그룹 | 원 출처의 subset-qualified plate 14그룹; 같은 plate의 측면·시점 보존 |
| 위치 정답 | 기계적 결함 69개; 축소 후 미세한 정답도 삭제하지 않음 |
| 원 클래스 | 1 bump, 2 dent, 4 scratch: target |
| 별도 관리 | 3 fingerprint, 5 sticker, 6 water stain: nuisance |
| 제외 | 정상 대조군과 신뢰 가능한 정답이 없는 회사 참고 사진 24장 |

위 수량과 클래스 의미는 원 `protocol.json`, `inputs.json`, `ground_truth/labels.json`, `data_inventory.json`에서 확인했다. 원 프로토콜에 기록된 출처는 Fraunhofer Fordatis(doi `10.24406/fordatis/361`)다. 정답 클래스는 별도 산업용 유형으로 임의 변환하지 않는다. `fingerprint`, `water stain` 등을 회사의 오염 불량과 같은 정답으로 합치지 않는다.

이 자료는 브래킷과 다른 평면 금속 표면의 대체 자료다. 회사 전체 제품군, 버·크랙·치수·나사산 등의 검증 근거가 아니다. 이미 본 자료를 독립 최종 시험이나 신뢰도 보정 검증 자료로 승격하지 않는다. 이 진단 결과만으로 검출률 95%·정상 오탐률 2%의 제품 목표 달성을 확정할 수 없다.

## 무결성과 좌표

- 원 프로토콜·입력·라벨·인벤토리의 절대 경로와 SHA-256을 고정한다. 프로토콜에 기록된 입력·라벨·인벤토리 해시와도 교차 확인한다.
- 사진 해시·디코딩 크기, 원 출처 사진의 해시·크기·실물 그룹과 인벤토리의 일치를 확인한다. 사진 경로는 등록한 입력 폴더 안으로 제한한다.
- 원 라벨 레코드를 정규 JSON과 레코드 해시로 보존한다. 원 좌표, 클래스 코드, 실물 그룹, 변환, segmentation/instance 해시는 유지한다. 마스크 파일 자체를 새로 검증했다는 뜻은 아니다.
- 원 `bbox`는 **이미 전처리된 입력 이미지의 pixel xyxy**다. 원 촬영 해상도 좌표로 다시 축소하지 않는다. 원 변환 정보를 남기고 공통 모델 출력과 비교할 때에만 **normalized xywh**로 변환한다.
- 이미지 양성 여부는 원 기계적 target 인스턴스 존재 여부다. 폴더명, nuisance, 결함 유형 추정으로 변경하지 않는다.

## 코드 인터페이스

`mnc_harness.evaluation.load_dataset(manifest_path, verify_images=True)`는 frozen `DatasetBundle`을 반환한다. `samples`에는 입력 경로·크기·해시·양성 여부·정답 박스·원 클래스·실물 그룹·원 라벨 이력이 있다. `verify_images=False`는 메타데이터 감사용이며 이 상태의 bundle을 성능평가에 쓰면 거절한다. 모델 실행기에 정답 bundle을 전달하지 않고 입력 사진과 ID만 전달해야 한다.

`evaluate_predictions(bundle, predictions, iou_threshold=0.5)`는 이미 주어진 값을 계산하는 순수 평가 함수다. 모델·GPU·서버·새 학습을 호출하지 않는다. 실행 승인이 생기기 전에는 실제 입력을 넣어 실행하지 않는다.

예측 형식:

```python
{
    "sample-000": {"image_defective": False, "boxes": []},
    "sample-001": {
        "image_defective": True,
        "boxes": [{"x": 0.1, "y": 0.2, "width": 0.3, "height": 0.4}],
    },
    "sample-002": {"error": "engine_timeout"},
}
```

`image_defective`는 어댑터의 고정된 이미지 판정 정책에서 명시적으로 받아야 한다. 박스 유무나 원시 점수를 새 확률·임의 판정으로 바꾸지 않는다. `boxes`는 어댑터 정책이 실제 출력한 의심 영역이다. 결함 유형의 추정과 무관하게 위치만 평가한다. 숫자는 유한하며 이미지 안의 normalized xywh 범위여야 한다.

## 평가 방식

- 전체 84장 모두 성공한 실행만 지표를 산출한다. 누락·엔진 실패가 있으면 `complete=False`, `metrics=None`이고 전체 표본·양성·정상·인스턴스 분모와 실패 ID를 남긴다. 실패를 정상이나 분모 제외로 처리하지 않는다.
- 이미지: TP/FN/FP/TN, 검출률, 정상 오탐률, precision, F1, balanced accuracy.
- 위치: IoU ≥ 0.5의 **최대 개수 1:1 이분 매칭**. 예측·정답 각각 최대 한 번만 일치한다. 결함 단위 위치재현율, 박스 정밀도, 적어도 한 위치가 맞은 불량 이미지 비율을 계산한다.
- 클래스별 위치재현율은 원 GT 클래스별로 일치한 위치 수다. **유형 분류 정확도가 아니다.** nuisance 박스와의 일치는 target 적중으로 세지 않는다.
- 분모 0은 `None`이다. AUROC·AP·신뢰도 보정 지표는 이 계약에서 산출하지 않는다. 원시 점수를 실제 불량 확률로 해석하지 않는다.

원 평가의 위치 매칭은 score-order greedy top-5였다. 공통 평가는 주어진 전체 출력에 최대 개수 매칭을 적용하므로 과거 보고서의 위치 수치와 완전히 같은 정의가 아니다. `matching=maximum_cardinality_one_to_one_class_agnostic_v1`, IoU와 manifest 해시를 결과에 남겨 새 계약끼리만 비교한다. 모델 간 출력 수 제한은 후보 정책으로 사전에 고정해야 한다.

현재 14그룹·정상 65장으로는 작은 오탐률과 전체 제품군 성능을 확정할 수 없다. 새 독립 최종 시험 자료와 유형 분류 계약은 별도로 확보·고정해야 한다. 실행·단위검사 과정에서 잠금 TEST 파일은 열지 않는다.
