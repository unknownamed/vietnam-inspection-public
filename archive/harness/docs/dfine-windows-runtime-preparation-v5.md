# Windows D-FINE 환경 준비 V5

V4는 41개 wheel을 모두 확보한 뒤 환경 생성 전에 불일치 두 건을 한꺼번에 보고했다. 원시 보고서 `87318648…`, 301.281초의 비용, 정리 확인·Job 잔여 0과 39/41 감사 결과는 새 parent에서 그대로 보존한다. V1·V2·V3 원시 실패와 비용도 유지한다. 실제 실행된 모든 이전 소스는 바꾸지 않았다.

두 차이를 오프라인에서 확인했다.

- tokenizers의 `huggingface-hub<2.0,>=0.16.4`와 wheel의 `huggingface-hub>=0.16.4,<2.0`는 comma로 결합한 같은 조건이다. [PyPA 버전 조건 명세](https://packaging.python.org/en/latest/specifications/version-specifiers/#version-specifiers)에 따라 comparator·literal의 다중집합을 비교한다. 중복 개수·연산자·버전 literal은 유지하며 버전 값을 계산하거나 단순화하지 않는다. extras 순서와 Boolean marker 피연산자 순서·문자열은 그대로 보존한다.
- Windows torchvision RECORD는 203개 경로에 모두 역슬래시를 사용하고 ZIP 항목은 정슬래시를 사용한다. [PyPA RECORD 명세](https://packaging.python.org/en/latest/specifications/recording-installed-packages/#the-record-file)는 Windows에서 두 구분자를 허용한다. 새 adapter는 동결 dfeb planner 모듈의 `csv` 이름에만 전용 reader를 제공한다. 전역 `csv.reader`와 wheel·RECORD 원본 바이트는 수정하지 않는다. 상대 경로만 해석하며 절대 경로·drive·`..`·비정규 경로·중복·대소문자 또는 구분자 alias를 거부한다. 기존 planner의 전체 archive SHA, 정확한 전체 membership, digest 형식·크기·coverage 검사는 남아 있다. 실제 추출에서는 각 payload 해시를 다시 확인한다.

torchvision archive SHA는 `33ecea57…3384`, 원본 RECORD SHA는 `b5782c58…4473`이다. 정확한 구성은 해시·크기가 있는 일반 항목 202개와 빈 해시·크기의 RECORD 자기 항목 1개다. 202개 실제 압축 해제 바이트의 SHA·크기를 확인했고, 203개 전체 경로가 alias·누락 없이 ZIP의 일반 항목과 일대일로 대응했다. RECORD 자기 바이트는 별도 원시 SHA 및 전체 archive SHA로 묶인다. 기존 검증된 PatchCore Windows verifier도 구분자를 해석하지만, 새 adapter는 동일한 내용의 alias도 합치지 않고 거부한다.

설치 없이 41개 실제 wheel의 전체 SHA·METADATA·strict RECORD 계획을 전부 재검증했다. 이 검사는 모든 wheel payload를 추출해 검증한 것으로 과장하지 않는다. 실제 준비 시 각 payload 추출 해시와 설치 전체 tree manifest를 추가로 확인한다. 검토 근거는 `qa-output/dfine-windows-preparation-v5-all41-offline-audit.json`에 보존한다.

V4의 전체 수집·불일치 집계·ENV 생성 전 41/41 완료 gate와 CPU 보호는 동일하다. CPU 4개, Job 8 GiB, host reserve 4 GiB, disk reserve 16 GiB, 최대 1,800초, 쓰기 16 MiB/s, 순차 해시 64 MiB/s다. 기존 14-package 환경, 원본 캐시, LAB 소스·정답·모델 연산은 변경하지 않는다. 직접 base Python `-I -S -B`로 시작하며 `.pth`를 실행하지 않는다. GPU 조회·모델 import·설치는 이 오프라인 검사에서 실행하지 않았다. fit은 실제 설치 manifest 등록 전까지 닫혀 있다.

Root가 소스를 검토한 뒤 실행하는 명령:

```powershell
.venv/Scripts/python.exe tools/run-dfine-windows-runtime-preparation-v5.py --execute
```

기본 호출은 비활성이다. 동결 source freeze와 JUnit에는 순수 제어 회귀, 실제 로컬 wheel 검사, 가짜 Job 제어 범위를 각각 기록한다. 준비 성공이 실제 Windows fit 또는 성능 목표 통과를 뜻하지 않는다.

이번 검사는 102건 통과, skip 0이다. 독립 peer는 같은 production 소스의 101건을 확인했고, 이후 추가한 한 건은 설치 없는 실제 41개 감사 영수증의 소스·잠금·바이트 핀 연결을 확인한다. 별도 전체 archive·METADATA·계획 감사는 56.359초였으며 설치 준비 작업이나 모델 성능 비용으로 바꾸어 기록하지 않는다.
