# 영역별 근거 자료와 적용 범위

`mnc_harness/knowledge.py`는 확인된 결함 유형과 검사 메타데이터에 맞는 산업 기술 자료를 로컬에서 조회한다. 사진 관찰을 만들거나 결함 유형을 추정하지 않는다. 모델·AI·외부 API를 호출하지 않으며, 학습 데이터의 출처를 개별 판단 근거로 바꾸지 않는다.

현재 근거집은 스크래치·버·용접 전 오염의 제한된 조건만 다룬다. 제품 형상은 `bracket`, `housing`, `cover`, `frame`으로 명시했다. 이 목록은 참조 문서의 조회 허용 범위이며, 해당 제품군의 검출 성능이나 현장 품질 기준이 검증되었다는 의미가 아니다. 소재와 공정은 작업자가 확인한 값이어야 한다.

## 적용 조건

제품군·소재·공정 코드와 영역의 결함 유형이 모두 맞아야 조회한다. 대소문자와 앞뒤 공백만 정규화하며, 단어 포함·유사어·사진 설명으로 조건을 추론하지 않는다. 미지정 코드, 임의 입력과 `other` 결함에는 아무 근거·원인·조치도 추가하지 않는다. 클래스 구분 없이 의심 위치만 반환하는 RT-DETR 결과가 스크래치 설명을 얻는 경로는 없다. 작업자가 영역을 실제 유형으로 수정한 뒤에도 소재·공정 조건을 별도로 만족해야 한다.

| 영역 유형 | 소재 `Inspection.material` | 공정 `Inspection.process` | 제공 내용 |
| --- | --- | --- | --- |
| `scratch` | `ahss_sheet` | `cold_stamping` | 금형 부착·마모의 가능성, 접촉면·윤활 상태 점검 |
| `burr` | `mild_steel_sheet` | `mechanical_shearing`, `blanking`, `punching` | 절삭날 마모·큰 간극의 가능성, 절삭날·간극·버 높이 점검 |
| `burr` | `ahss_sheet` | 같은 세 공정 | 절단면 균일성·손상·2차 전단 점검. 버 높이로 마모 원인을 단정하지 않음 |
| `contamination` | `metal_weldment` | `weld_preparation` | 용접 전 표면 오염 확인·제거. 오염 성분·발생 경로의 원인 후보 없음 |

균열·찍힘 등은 현재 근거집의 자동 설명 대상에 넣지 않았다. 예를 들어 용접 응고 균열 자료의 원인을 모든 균열에 적용해서는 안 된다. 부품 격리나 재검사 같은 보편적으로 보이는 조치도 이 근거집에서는 임의의 공통 문장으로 추가하지 않는다.

## 확인한 원문

조회일은 모두 **2026-10-15**다. 출판자의 공개 기술 지침을 직접 확인했고, 원문 제목·관련 절·URL을 기록했다. 한국어와 베트남어 문장은 원문의 짧은 편집 요약·번역이며, 출판자가 제공한 공식 번역이나 M&C 공장 원인 분석 결과가 아니다.

- [WorldAutoSteel — Tooling and Die Wear](https://ahssinsights.org/forming/tooling/tooling-and-die-wear/): `Stamping Tool Failure Modes`에서 금형 부착·마모와 강판 표면 긁힘의 관계를 설명한다. 이를 원인 가능성과 금형 확인 대상으로만 사용한다.
- [WorldAutoSteel — Cutting, Blanking, Shearing & Trimming](https://ahssinsights.org/forming/cutting/cutting-blanking-shearing-trimming/): `Cut Edge Quality`와 `Cutting Clearances: Burr Height and Tool Wear`에서 연강과 고강도 강판의 버·절단면 평가 차이를 설명한다. 보편적인 합격 한계나 금형 간극 수치는 이 근거집에 옮기지 않았다.
- [TWI — Porosity in Welding](https://www.twi-global.com/technical-knowledge/job-knowledge/defects-imperfections-in-welds-porosity-042): `Prevention`과 `Wormholes — Prevention`의 표면 청결 조치를 용접 전 준비에 한정해 사용한다. 오염 사진이 이미 기공을 입증한다는 설명은 생성하지 않는다.

자료는 일반 기술 조건을 다룬다. 현장 재질, 금형, 용접 절차와 실제 발생 이력이 연결되지 않았으므로 후보 원인은 추가 확인 대상으로 표현했다. 수리 승인, 공정 수치 변경, 자동 폐기·합격 결정은 제공하지 않는다. 신뢰도나 원인 발생 확률도 산출하지 않는다.

## 파일과 재현 가능한 출처

`configs/knowledge/manifest.json`에는 양 언어의 문장, 적용 코드, 사용 출처와 버전이 들어 있다. `sources/*.json`은 출판자 메타데이터와 짧은 번역 요약을 담은 **편집 출처 노트**다. 전체 원문 HTML이나 원문 파일의 사본이 아니다.

- 각 출처의 `snapshot.sha256`은 저장한 편집 노트의 실제 UTF-8 바이트 지문이다. 원격 웹페이지 전체의 지문으로 해석하지 않는다.
- 로더는 출처 노트의 지문과 메타데이터 일치를 확인한다. 매니페스트 디렉터리 밖의 노트 경로와 경로 탈출을 거부한다.
- 반환되는 `manifest_sha256`은 실제로 읽은 매니페스트 바이트의 지문이다. 영역 근거 ID에는 이 지문·항목 ID·출처 ID가 포함된다.
- 주장에 실제로 참조된 출처만 해당 영역의 `Evidence`로 변환한다. 다른 항목의 출처나 데이터셋 이름을 함께 붙이지 않는다.
- 근거의 양 언어 상세에는 번역 요약, 적용 조건, 관련 절과 조회일을 보존한다. 저장 문서의 번역 맵으로 언어를 전환하며 작업자 자유 입력은 자동 번역하지 않는다.

지문은 노트와 버전의 재현성을 제공한다. 기술적 타당성의 자동 인증이나 출판자 웹페이지 변경 감지를 대신하지 않는다. 원문이 바뀌거나 범위를 넓히려면 원문을 다시 확인하고 노트·주장·버전을 함께 검토한다.

## 연결 인터페이스

```python
from mnc_harness.knowledge import KnowledgeBase

knowledge = KnowledgeBase.load("configs/knowledge/manifest.json")
suggestion = knowledge.suggestions(finding, inspection, language="vi")
enriched = knowledge.enrich(finding, inspection, language="ko")
```

`suggestions`는 순수 조회 결과를 반환한다. `enrich`는 새 `Finding`을 반환하고 입력 객체를 변경하지 않는다. 관찰 문장, 좌표, 유형, 작업자/모델 구분과 기존 보정 신뢰도를 보존한다. 기본 저장 문자열은 한국어이며, 모든 근거·주장에 두 언어의 번역 맵을 함께 둔다.

같은 근거집의 이전 근거·주장은 교체하므로 반복 호출로 중복되지 않는다. 유형이나 소재·공정이 범위를 벗어나면 이 근거집에서 붙인 이전 내용도 제거한다. 독립적인 기존 근거는 보존한다. `enrich` 자체는 저장, 검토 확정이나 이력 갱신을 수행하지 않는다. 호출자는 영역·메타데이터 수정 시 기존 주장의 유효성을 무효화하고, 신뢰된 근거집의 반환 결과를 같은 검토 차수에 저장해야 한다.

배포 시 매니페스트와 모든 출처 노트를 함께 제공하고 경로를 명시한다. 이 모듈의 로딩으로 하네스 기동이나 모델 실행이 시작되지는 않는다.

## 검증

`tests/test_knowledge.py`는 실제 매니페스트와 명시적인 합성 영역·메타데이터만 사용한다. 엄격한 범위, 클래스 미분류, 언어 맵, 출처 연결, 지문·경로 검증, 반복 조회와 조건 변경 시 이전 주장 제거를 확인한다. 이미지 추론·학습·평가·GPU·연구실 접속은 수행하지 않는다.
