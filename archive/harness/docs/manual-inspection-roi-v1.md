# 수동 검사 ROI · 별도 운영 프로필 v1

사용자가 제시한 참고 사진의 박스는 결함이 자주 발생하는 **검사 영역**이다.
ROI 박스 자체는 결함 위치, 결함 정답, 양품·불량 판정이 아니다. 작업자가
여러 검사 영역을 설정·변경하는 기능이 핵심이며 자동 ROI 모델은 선택 기능이다.

이 프로필은 기존 운영 콘솔과 Store·사진 등록·제품 용어·검토 이력을 재사용한
별도 소스다. 동결된 운영 번들15개, 모델 provider, D-FINE/비교 실행 소스,
공개 TRAIN/DEV175/clean157 정답·분할·95/2 기준을 수정하지 않는다.

## 지금 사용할 수 있는 기능

- 한국어·베트남어 수동 ROI 화면, 여러 박스 그리기·선택·이동·크기 변경·좌표 편집·삭제
- 파란 점선 **검사 영역**과 빨간 실선 **결함 의심 위치**를 구분
- 저장된 ROI 내부에 작업자가 의심 위치·관찰 유형·관찰 내용을 별도로 기록
- 제품 분류+명시적 품번+촬영 방향별 프리셋 저장·적용, 원본 크기가 다르면 거부
- 이미지 encoded/pixel SHA, Store identity, inspection revision, ROI version과 이력의 원자 저장

ROI 변경은 inspection revision과 ROI version을 함께 올린다. 이전 모델/작업자
관찰은 현재 결과에서 제외하고 원래 inspection/ROI 이력은 보존한다. ROI를
전부 지운 경우에도 정상 모델 판정으로 바꾸지 않는다. 미저장 ROI에서 의심 위치
저장은 차단하고, 동시 편집의 이전 revision·ROI/preset version은 충돌로 거부한다.
프리셋은 새 사진에 명시적으로 적용하며 그 사진의 자체 SHA에 다시 바인딩한다.

사진 좌표는 EXIF 방향을 반영한 전체 RGB PNG의 원본 해상도를 기준으로 한다.
화면 축소·확대나 SVG letterbox는 저장 좌표를 바꾸지 않는다. 모든 ROI는 원본
픽셀의 정수 `x,y,width,height`이며 이미지 내부에 있어야 한다. 등록 한도는
가로·세로8192 이하,2000만 픽셀 이하, 정규화 PNG64MiB 이하이다. 원본을
ROI로 잘라 덮어쓰지 않는다. 별도 crop inverse 함수는 padding 없는 resize의
역변환과 ROI 안 clipping만 명시하며, 실제 crop/추론은 수행하지 않는다.

## API와 실행 경계

진입점은 `mnc_harness.manual_roi_api:create_app`이다. 기본 데이터는 새
`runtime/operator-roi-v1`이며 기존 provider 또는 수동 기록 DB를 조용히
채택·마이그레이션하지 않는다.

| 경로 | 역할 |
|---|---|
| `GET/PUT /api/inspections/{id}/roi` | 현재 ROI 조회·버전 검사 저장 |
| `PATCH /api/inspections/{id}/roi-product` | 품번 원자 저장·제품 범위 재바인딩 |
| `POST /api/inspections/{id}/roi-preset` | 제품·방향 프리셋 버전 발행 |
| `POST /api/inspections/{id}/roi-preset/apply` | 정확한 최신 프리셋을 새 이미지에 적용 |
| `PUT /api/inspections/{id}/roi-observations` | 해당 ROI 내부 작업자 관찰 저장 |
| `POST /api/inspections/{id}/roi-request` | 서버 모델 binding이 있을 때 메타데이터 요청 미리보기만 |
| `POST /api/inspections/{id}/analyze` | 현재423, ROI executor 미등록 |

검사 요청은 OPERATOR 역할, Store/image encoded+pixel SHA·원본 크기,
inspection revision, ROI version/hash와 박스, 제품·방향·preset, 모델·정책·
catalog SHA를 묶는다. 결과도 같은 request SHA와 범위를 요구하며 의심 박스는
명시된 ROI 안에 있어야 한다. `ModelBinding` 데이터만으로 실행 권한이나
검증을 얻지 못한다. 현재 결과 verifier는 미등록으로 항상 거부한다.

기존 전체 이미지 provider를 호출하거나 그 결과를 ROI 결과로 다시 표시하지
않는다. ROI 호환 모델의 실제 실행·정리 영수증과 공개95/2 성능·typed model
등록 검증을 연결한 뒤에만 제한된 pilot을 검토할 수 있다. 공개 데이터 검증을
전체 공장 제품군 검증으로 표시하지 않는다. 미산출 신뢰도는 `None`이며
임의 확률이나 세부 결함 유형을 자동 생성하지 않는다. 현재 빨간 박스와 유형은
작업자가 기록한 관찰로 표시한다.

## Root용 수동 미리보기

```powershell
.venv/Scripts/python.exe -B tools/run-manual-roi-operator.py --serve --port 8766
```

`--serve` 없이는 서버가 시작되지 않는다. 이 작업에서는 실제 서버·모델·GPU·
SSH·네트워크 실행을 하지 않았다. Root가 로컬 UI를 확인할 수 있도록 소스만
준비했으며 기존 운영 번들 배포를 바꾸지 않았다.

순수 검사는 native/crop 좌표, EXIF 기준, 원자 revision/ROI/preset 변경,
잘못된 박스·boolean count, 이미지 변경, 제품/크기/Store 충돌, 결과의
ROI/model/policy 불일치, 이전 관찰 무효화, API의423과 별도 정적 자산을
확인한다. 브라우저 실제 그리기와 검증된 ROI 모델 연결은 별도 확인 항목이다.

## Root UI 검토 후 품번 저장 보완

최초 UI 검토에서 품번 입력이 사진 기록에 반영되지 않아 프리셋 저장이
`roi_preset_product_key_required`로 거부되는 경계를 확인했다. 기존 준비 기록
`bdfdf3...`와 소스8개의 원바이트는 `qa-output/manual-roi-v1/history/`에
SHA별로 보존한다. 실제 UI Store와 원본 이미지 파일을 수정·이름 변경하지 않았다.

새 화면은 선택한 사진의 실제 저장 품번을 표시하고 **품번 저장**을 제공한다.
ROI 저장 요청에도 입력 품번을 포함해 같은 SQLite transaction에서 ROI와
품번을 함께 저장한다. 프리셋 앞에서 미저장 품번은 명확하게 안내한다.
빈 품번의 오류도 한국어·베트남어로 해야 할 작업을 표시한다.

품번만 수정하는 요청은 현재 revision과 ROI version을 검사하고 둘 다 올린다.
제품 key·ROI hash를 재바인딩하고 이전 preset 연결은 해제한다. 원본 이미지,
ROI 좌표, 현재 버전에 연결된 작업자 관찰은 보존한다. 모델 결과나 이전 자동
판정을 새 제품 범위로 옮기지 않는다. 변경 전 이력과 원래 품번도 남긴다.
같은 품번을 다시 저장하면 불필요한 버전은 만들지 않는다.

파일명이 긴 경우 목록·제목은 말줄임과 hover title을 사용한다. 화면 안내는
검사 영역과 작업자 관찰의 저장 절차로 짧게 표시한다. 자동 검사 버튼은
여전히 비활성이며 서버의 미등록423 경계도 유지한다.

38개 순수 회귀에는 실제 사용자 순서(사진 등록→품번 입력→ROI 저장→프리셋),
늦은 품번 수정 후 관찰 보존, 원자 rollback·이전 버전 충돌·모델 결과 무효화,
원본 파일명/경로/바이트 불변과 오류 안내가 포함된다. 사진은 명시적인 합성
byte fixture이며 실제 공개 사진이나 UI Store를 검사 실행에 사용하지 않았다.
