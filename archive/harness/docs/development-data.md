# 개발 데이터 등록

2026-10-15의 정적 등록이다. 새 모델 호출·추론·학습·평가·GPU·연구실 접속을 실행하지 않았다. 데이터 등록과 개발용 접근 정책은 실제 실행 승인을 대신하지 않는다.

## 첫 코호트: SoliDAIR surface

`configs/data/solidair-surface-v1.manifest.json`은 공개 알루미늄 고압 다이캐스팅 표면 자료 중 기존 TRAIN과 VALIDATION만 등록한다. 원본 사진을 복사하거나 이동하지 않고 원본 경로를 참조한다. 원본 분할·라벨·장부·실험 상태를 변경하지 않았다.

| 역할 | 원래 분할 | 사진 | 정상 | 불량 | 원본 박스 | 후보 그룹 | 노출 이력 |
| --- | --- | ---: | ---: | ---: | ---: | ---: | --- |
| TRAIN | train | 542 | 499 | 43 | 56 | 5 | 기존 학습·학습 적합 진단에 사용 |
| DEV | validation | 175 | 122 | 53 | 93 | 1 | 기존 모델/기준 선택·진단에 사용 |

배포자 원본에는 공식 TRAIN/VAL/TEST가 없다. 이 분할은 이전 프로젝트에서 사용자가 승인한 2026-10-12의 보수적 파일명 그룹 분할이며 2026-10-13에 유지 지침이 기록됐다. 따라서 `publisher_split=unassigned`와 `original_split_authority`를 보존한다. 기존 TEST 739장의 사진·주석은 이 등록에 포함하지 않으며 열지 않았다. 금속 표면 84장 진단 비교 자료는 가져오지 않았다.

사진은 원본 RGB 2448×2048이다. 원래 YOLO 클래스 `0`을 `surface defect` → `surface_defect`로 명시적으로 대응한다. 원본 중심 좌표 `(center_x, center_y, width, height)`를 그대로 저장하며 모델/평가용 좌상단 박스는 별도 메서드에서 변환한다. 스크래치·균열·원인 등 원본에 없는 유형을 만들지 않는다. 정상 사진의 주석 파일 부재는 이 출처의 정상 폴더 규칙으로만 해석한다.

라이선스는 기존 보존 배포자 문서의 CC BY-SA 4.0이고 귀속은 Panagiota Moraiti / Tech Hive Labs, Panagiotis Mavridis / TWI-Hellas다. 원본 배포 페이지, 원본 아카이브의 이전 검증 SHA-256, README·클래스 설명·라이선스 문서·분할·노출 기록 각각의 SHA-256을 manifest에 고정했다. 이번 등록은 4.1GB 아카이브나 전체 사진을 재해시한 작업이 아니다. 원본 사진별 SHA-256·복호 픽셀 SHA-256은 기존 검증 manifest에서 그대로 이어받고, 실제 사용 시 선택한 사진의 크기와 SHA-256을 다시 확인한다. 이용조건 검토나 현장 배포 가능성 확정은 이 등록의 결론이 아니다.

## 후보 그룹의 한계와 기본 차단

그룹은 `part_number_1/4/8/9/10`(TRAIN), `part_number_7`(DEV)이며 같은 Part 번호의 접미·시점·촬영을 보수적으로 묶은 후보 그룹이다. 확인된 실제 부품 ID가 아니다. `physical_identity_verified=false`, `physical_part_id=null`, `qualified_for_final=false`를 유지한다. 후보 그룹, 사진 바이트 해시, 복호 픽셀 해시가 TRAIN/DEV 사이에 겹치지 않는지는 검사한다. 이것만으로 같은 실물·촬영 세션·근접 중복의 분할 누수가 없다고 주장할 수 없다. DEV의 후보 그룹도 하나뿐이다.

기본 정책은 이 자료의 모델 입력과 학습/평가용 정답 전달을 차단한다. 신뢰 영역의 호출자가 `allow_provisional_grouping=True`를 명시할 때만 잠정적인 TRAIN/DEV 개발 재료로 전달한다. 이 옵션은 최종 시험 자격, 미사용 상태, 공장 전체 검증 또는 실제 실행 권한을 부여하지 않는다. 기본 차단을 전역적으로 없애거나 파일의 물리 실물 검증 상태를 바꾸어 우회하지 않는다.

```python
from mnc_harness.development_data import (
    DevelopmentDataPolicy,
    load_development_dataset,
)

# 메타데이터 감사: 사진 바이트를 열지 않는다.
audited = load_development_dataset("configs/data/solidair-surface-v1.manifest.json")

# 신뢰 영역의 명시 정책. 모델 실행 승인은 별도로 필요하다.
dataset = load_development_dataset(
    "configs/data/solidair-surface-v1.manifest.json",
    policy=DevelopmentDataPolicy(allow_provisional_grouping=True),
)
inputs = dataset.model_inputs("DEV")
labels = dataset.trusted_labels("DEV")  # 신뢰된 점수 계산기만 보관

# 실제 사용 승인 뒤 신뢰된 입력 작업자가 한 사진씩 읽는다.
# image_bytes = dataset.read_model_image(inputs[0].sample_id)
```

`ModelImageDescriptor`는 불투명 ID, 이미지 참조/해시, 폭과 높이만 포함한다. 원래 파일명이나 `OK_images/NOK_images` 경로도 정답을 암시할 수 있어 모델 입력에서 제외했다. `read_model_image`가 불투명 ID를 내부 원본 경로로 해결한 뒤 검증된 바이트만 반환한다. `DevelopmentRecord`, 원본 경로, 노출·분할·그룹 정보, `TrustedDevelopmentLabel`은 신뢰 영역용이며 추론 모델에 직렬화하지 않는다. 학습기는 TRAIN 입력과 TRAIN 정답만 결합하고 DEV 정답은 선택/평가 과정에서 별도로 관리한다.

## 검증과 변경 방지

로더는 manifest와 frozen Pydantic 계약, 원본/스냅샷/근거 문서 해시, 전체 등록 회원, 클래스·원본 주석, 역할별 사진·정상·불량·그룹·박스 수를 확인한다. 원본 TEST·qualification·final-test·보정 역할은 허용하지 않는다. 이미지·주석의 경로 탈출, 보호 경로, 누락/크기 변경, 원본 역할 변경, 미등록 클래스, 바뀐 주석 좌표, TRAIN/DEV 그룹·바이트·픽셀 해시 중복을 거절한다. 실제 사진 읽기 시에는 SHA-256까지 확인하므로 같은 크기의 내용 변경도 사용할 수 없다. 크기만 확인한 감사 결과를 이미지 바이트 검증 완료라고 표시하지 않는다.

원본 JSONL에는 기존 TEST 메타데이터도 있다. 무결성 핀을 확인하기 위해 메타데이터 파일 자체는 읽지만, TEST 행은 분할 필드로 제외하고 그 행의 사진 경로·주석·박스는 처리하지 않는다. 어떤 TEST 사진·주석 파일도 열지 않는다.

원본 TRAIN에서 새 DEV를 파생해야 하는 다른 자료를 위해 `deterministic_train_group_roles`를 제공한다. 원래 TRAIN만 받아 seed와 그룹 단위로 결정하며 결과는 등록 records와 수량에 영속화해야 한다. 로더는 파생 역할이 같은 seed의 결과인지 대조한다. 기존 exposure는 이어받으며, 과거 학습한 자료를 DEV로 이동해도 미사용 일반화 자료가 되지 않는다. 현재 SoliDAIR 등록은 기존 TRAIN/VALIDATION을 보존하므로 재분할하지 않았다.

## 후속 데이터 선택

공유 카탈로그에서 3CAD, RobustAD MetalParts, Fraunhofer 실사, 가공부품 메타데이터도 읽었다. 3CAD의 공식 TRAIN은 정상 전용이고 기존 감사에는 TRAIN/TEST 복호 픽셀 중복이 있다. 나머지 자료도 현재 감사 문서에서 실제 실물 그룹 검증이 확인되지 않는다. 이들을 이 코호트의 검증 완료 제품군으로 합치지 않았다. 별도의 독립 최종 시험, 현장 제품군·실물 정체·촬영 세션 확인, 근접 중복 조사와 운영 도메인 검증은 남아 있다.

검증은 합성 파일과 명시 시험 데이터만 사용한다: `tests/test_development_data.py`. 보호 역할 차단, 노출·분할 보존, 경로와 해시 누수, 주석·수량·근거 변경, 기본 정책과 잠정 정책, 입력/정답 분리, 원본 TRAIN 그룹 파생을 검사한다.
