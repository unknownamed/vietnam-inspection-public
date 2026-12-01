# 운영 검토 배포물과 개발 도구 분리

`mnc_harness.operator_api:create_app`는 사진 등록, 영역 지정, 작업자 검토,
수정 충돌 확인, 이력, 오프라인 근거와 한국어·베트남어 보고서를 제공한다.
기존 운영 화면의 검사 영역과 공통 스타일을 유지한 전용 화면이다.
개발 관리 탭과 개발 API 요청은 포함하지 않는다.

이 구성은 **수동 검토용 운영 구성요소**다. 모델 성능 통과, 공장 검증 완료,
자동 분석 배포 완료를 뜻하지 않는다. 모델·학습·연구실 실행을 등록하지 않으며
`analyze`는 계속 423을 반환한다. 화면은 이를 “자동 분석을 사용할 수 없습니다”로
표시한다. 미산출 신뢰도는 `None`을 유지한다.

## 코드와 데이터 경계

- 기존 `api.py`, 개발 화면, 연구 컨트롤러와 구체 RT-DETR
  `OperationalRelease` 검증·실행·이력 경로는 변경하지 않았다.
- 새 진입점은 `research`, `research_service`, `operational_release`, RT-DETR,
  `qualification`, 평가·학습·후보 실행 코드에 의존하지 않는다.
- 기본 저장 위치는 `runtime/operator-review`다. 기존 `runtime/product` 장부나
  데이터베이스를 자동 이동·변경하지 않는다. 명시적 데이터 경로로 수동 검토
  기록을 열 수 있으나, 기존 release 관련 테이블이 있으면 저장소를 변경하기
  전에 거부한다. 해당 기록은 기존 검증된 API 경로를 유지해야 한다.
- 근거 manifest와 출처별 로컬 요약은 그대로 포함하고 기존 SHA 검사를 거친다.
  근거 자료 누락·변조 시 시작을 거부한다. 근거는 원인 확정이나 사진 판독이 아니다.
- 기존 개발 API의 DI 인터페이스는 보존한다. 새 운영 진입점의 서버 측 모델 DI는
  향후 실제 실행·정리·결과·보정·검증 범위를 함께 확인하는 별도 구현이 필요하다.
  임의 adapter나 HTTP 요청으로 이를 활성화하는 기능은 제공하지 않는다.
  현재 live D-FINE 운영 분석도 등록되어 있지 않다.

## 독립 폴더 생성

다음 도구는 서버나 모델을 시작하지 않는다. 출력 경로는 새 폴더여야 하며
기존 파일을 덮어쓰지 않는다.

```powershell
.venv/Scripts/python.exe tools/build-operator-bundle.py --output <새-배포-폴더>
.venv/Scripts/python.exe tools/build-operator-bundle.py --verify <새-배포-폴더>
```

고정 allowlist는 Python 모듈 7개(`operator_api`, `contracts`, `catalog`,
`storage`, `knowledge`, `reports`, `__init__`), 운영 HTML/JS, 공통 CSS,
운영 requirements, 근거 manifest와 요약 3개다. 현재 총 15개 파일과
`BUNDLE.json`을 생성한다. 모델, 원본 사진, 라벨·분할, 자격 판정 코드,
개발 CLI, 실험 장부·환경·캐시는 포함하지 않는다.

`BUNDLE.json`은 파일 크기·SHA와 프로젝트 import 그래프를 기록한다.
allowlist 밖 파일이나 새로운 개발 의존성이 들어오면 검사가 실패한다.
이 파일은 구성 목록이며 소프트웨어 서명이나 모델 검증 증명은 아니다.

운영 요구 패키지는 기존 기본 요구와 같은 FastAPI, Pydantic, Pillow,
python-multipart, Uvicorn의 5개다. `requirements/operator-runtime.txt`는
호환 버전 범위이며 환경 고정 lockfile이 아니다. 실제 검사 환경의 설치 버전은
별도 dependency receipt에 기록한다. 이 receipt는 Python 환경과 직접 의존성
5개 및 실제 import된 런타임 모듈의 배포 패키지 이름·정확한 버전·Requires-Dist·
WHEEL 태그·설치 도구·배포 metadata의 UTF-8 텍스트 해시를 포함한다.
wheel archive 재취득·해시 검사나 설치된 바이너리 트리 전체 검사를 뜻하지 않는다.
테스트의 pytest·httpx·Playwright는
운영 배포물이나 운영 요구 패키지에 포함되지 않는다.

## 모델 없는 시작 검사

```powershell
.venv/Scripts/python.exe -I -B tools/check-operator-runtime.py --bundle <새-배포-폴더>
.venv/Scripts/python.exe -m pytest tests/test_operator_runtime.py -o addopts= -q
node tools/check-operator-ui.mjs
```

첫 검사는 새 Python 프로세스에서 개발·모델·SSH·테스트 패키지 import를 적극
거부한다. Uvicorn의 실제 factory 로딩과 직접 ASGI lifespan을 검사하고,
임시 수동 사진 등록→검토→이력·두 언어 보고서와 자동 분석 차단을 확인한다.
소켓이나 HTTP 리스너를 열지 않는다. 종료 후 임시 데이터 삭제를 확인한다.

브라우저 검사는 실제 새 API의 TestClient로 만든 명시적 수동 fixture 응답만
재생한다. 근거·원인 후보·권고·이력·보고서·KO/VI 오류 문구·모바일 폭과
개발 API 호출 부재를 확인한다. 외부 요청은 차단하고 Chromium을 닫는다.
이는 모델 판독이나 실사용 검증이 아니다.

현재 QA 폴더의 예시 배포물은 `qa-output/operator-runtime-bundle-v1`이며,
시작·의존성 결과는 `qa-output/operator-runtime-dependencies.json`, 화면 결과는
`qa-output/operator-runtime-ui.json`이다. 프로젝트의 기존 전체 wheel 빌드 설정은
바꾸지 않았으므로 운영 전용 배포에는 이 allowlist 결과를 사용한다.

실제 서비스를 기동할 때의 진입점은 다음과 같다. 이번 작업에서는 실행하지 않았다.
별도 환경에 위 requirements를 설치하고 생성된 폴더에서 실행한다.

```powershell
python -m uvicorn mnc_harness.operator_api:create_app --factory --host 127.0.0.1 --port 8765
```

이 로컬 진입점은 기존과 같은 localhost·same-origin 경계다. 외부 공장망 제공에
필요한 인증·배포 구성까지 완성했다는 주장은 하지 않는다.
