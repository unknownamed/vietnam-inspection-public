# Casting API14: 검사 결과·ROI·보고서 연결

API14는 화면의 검사 결과를 사진, 검사 revision, ROI 버전·좌표, 작업자 확정 기록에 연결한다. 같은 사진의 이전 응답이 남아 있어도 현재 연결과 다르면 결과·작업자 판정 저장·현재 보고서를 열지 않는다. 보고서와 실행 근거 링크는 화면에 표시한 assessment ID를 사용한다. 다른 검사로 이동하면 작업자 입력 초안을 섞지 않는다.

## 구현

추가된 소스는 다음 여섯 파일이다. 기존 API12·API13과 실행 영수증은 보존한다.

| 파일 | 역할 |
|---|---|
| [casting_head512_image_api_v14.py](../mnc_harness/casting_head512_image_api_v14.py) | API13 위에 화면 연결 검사와 production engine v3 등록 |
| [casting-assessment-binding-v14.js](../mnc_harness/roi_inspection_static/casting-assessment-binding-v14.js) | 현재 결과 표시·저장 차단과 assessment별 보고서 링크 |
| [casting_head512_image_engine_v3.py](../mnc_harness/casting_head512_image_engine_v3.py) | 현재 실행 등록과 원 API12 이력 검증의 분리 |
| [run-casting-head512-image-api-v14.py](../tools/run-casting-head512-image-api-v14.py) | 검토된 source freeze를 요구하는 명시적 실행 진입점 |
| [test_casting_head512_image_api_v14.py](../tests/test_casting_head512_image_api_v14.py) | 화면 연결·오래된 응답·입력 초안 회귀 검사 |
| [test_casting_head512_image_engine_v3.py](../tests/test_casting_head512_image_engine_v3.py) | 과거 등록의 제한된 검증 분기와 거부 조건 검사 |

engine v3의 현재 추론은 새 등록을 사용하는 기존 실행 경로를 유지한다. 과거 `verify_result`만 명시적 allowlist에 있는 원 API12 등록 한 개로 분기한다. 등록 경로·SHA를 고정하고 현재 freeze에도 그 원 등록을 핀으로 포함한다. 원 검증기가 사진·request·모델/recipe·확정 이력·저장 결과·종료된 소유 QUERY 영수증을 다시 확인한다. 이력 검증으로 현재 실행 등록을 바꾸거나 새 모델 호출을 시작하지 않는다. 실제 이력 검증에 fake engine이나 test-fixture 우회를 사용하지 않았다.

## 실제 확인 범위

Root가 동결한 84개 핀으로 집중 검사 6개와 실제 엔진 등록 확인을 완료했다. 기존 저장 검사를 production API14로 재열람하고 한국어·베트남어 보고서를 생성했으며, 읽기 전용 재열람 전후 DB 행 digest가 같았다.

실제 KO/VI 브라우저에서는 사진 목록에서 기존 검사를 선택하고, 현재 결과·실행 근거·보고서의 assessment ID 일치를 확인했다. 이후 전체화면 ROI를 부분 영역으로 저장·확정하고 원래 전체화면 좌표로 되돌려 다시 확정했다. 좌표가 같아져도 새 ROI 차수이므로 현재 결과·작업자 판정·보고서는 숨겨졌다. 현재 보고서 요청은 HTTP 409, 원 assessment ID를 지정한 과거 KO/VI 보고서는 HTTP 200이며 원 ROI와 과거 기록 표시를 유지했다. 원 저장 결과 바이트도 유지했다.

화면 검증은 제품 소스와 분리된 QA helper에서 수행했다. 해당 세션은 실제 production 앱을 사용하되 추론 POST를 차단했고 **새 모델 QUERY는 0회**였다. 따라서 이번 확인은 API14의 새 추론 완료나 모델 성능 개선의 증거가 아니다. 원본 512×512 전체화면 모델 범위, 기존 제품 기본값과 현장 자격은 바꾸지 않았다.

같은 사진의 지연 응답 회귀는 Node DOM double로 확인했다. 실제 브라우저에서 응답 도착 순서를 제어한 timing 검사는 수행하지 않았다. 화면 서버와 독립 CPU 작업의 실행 시간이 겹쳤으나 병렬 ML 실행으로 주장하지 않는다. 초기 QA helper 실패 두 건과 후속 종료 관측을 보존했고, 최종 세션은 소스 검증·Job 잔여 0·원 PID 종료·8796 포트 해제·새 QUERY 없음까지 확인했다.

## 로컬 실행 조건

기존 로컬 실행 자산, 모델 등록·recipe, 검토된 source freeze와 해당 저장소 identity가 필요하다. **Git clone만으로 실행할 수 없다.** 아래 변수에는 준비된 로컬 경로를 지정한다.

```powershell
$env:CUDA_VISIBLE_DEVICES = ''
& .venv/Scripts/python.exe -B tools/run-casting-head512-image-api-v14.py --source-freeze $ReviewedSourceFreeze --data-dir $ExistingProductStore --port 8796
```

이는 제품 실행 명령의 형태다. 이번 실제 화면 검증은 별도 QA helper의 추론 차단 세션에서 수행했으며, 현재 제품 추론을 재실행한 것으로 해석하지 않는다. 공유 장비에서는 기존 소유·자원 보호와 세션 정리 절차를 먼저 적용한다.

로컬 검증 근거: [Root 완료 영수증](../qa-output/product-roi-followup-2026-10-18-v1/Root-API14-product-qualification-v1.json). 해당 QA 자료·원본 사진·데이터·가중치·환경은 코드 공개 범위에 포함하지 않는다.
