# Windows D-FINE 전용 환경 준비 V3

V3는 기존 41개 wheel 잠금과 원본 wheel 바이트를 유지하고, 게시자 JSON과 wheel METADATA 사이의 의미가 같은 표기 차이만 검사한다. 실제 V1·V2 실패 보고서와 비용은 새 parent가 원시 SHA로 확인하며 별도 이력으로 보존한다.

- V1 `6e37b389` / 원시 SHA `d66c2729…`: 1.016초, fsspec marker의 작은따옴표·큰따옴표 차이.
- V2 `83fde358` / 원시 SHA `9aa7aa50…`: 1.219초, idna 버전 비교식 주변 공백 차이.
- 두 실행 모두 정리 확인, Job 잔여 0, GPU·모델 사용 없음. 새 환경은 생성되지 않았다.

새 stdlib 토큰 검사는 배포 이름·extras·버전 조건·marker 문자열 값을 그대로 보존한다. 허용된 공백, 문자열을 둘러싼 따옴표, 괄호 표기와 같은 AND 또는 OR의 중첩만 정규화한다. Boolean 피연산자 순서, 서로 다른 AND/OR 묶음, 문자열 내부 공백, 연산자·버전·이름 변경은 허용하지 않는다. 직접 URL·이스케이프·미지원 문법은 원문이 정확히 같은 경우만 허용한다. 표현식을 실행하거나 의존성 조건을 평가하지 않는다.

loguru의 `Requires-Python`은 게시자 `<4.0,>=3.5`와 wheel `>=3.5,<4.0`가 다르다. 이 필드에 한해 comparator와 literal의 중복을 보존하는 다중집합을 비교한다. 원 잠금 파일은 바꾸지 않는다. 이 검사를 통과한 실제 METADATA 문자열의 복사본만 기존 동결 dfeb planner에 전달하므로 원본 wheel SHA·RECORD·경로 검사는 유지된다. 근거는 [PyPA 의존성 문법의 공백·문자열 규칙](https://packaging.python.org/en/latest/specifications/dependency-specifiers/#whitespace)과 [버전 조건의 comma AND 규칙](https://packaging.python.org/en/latest/specifications/version-specifiers/#version-specifiers)이다.

오프라인 감사는 보유한 34개 wheel의 bounded METADATA와 잠금 전체 1,046개 Requires-Dist를 확인했다. idna·fsspec·loguru·networkx는 실제 전체 wheel SHA를 계산하는 동결 RECORD planner 회귀도 통과했다. 전체 34개 archive의 SHA를 재검증한 것으로 주장하지 않는다. 미보유 numpy·protobuf·psutil·regex·safetensors·scipy·tokenizers 7개는 METADATA 미검증이다. 실제 준비 시 이 7개를 포함한 41개 모두 같은 검사와 전체 SHA·RECORD 검사를 통과해야 환경을 생성한다. 알 수 없는 차이는 실패로 보존한다.

CPU 전용 자원·소유·정리 경로는 V2와 동일하다: 직접 base Python `-I -S -B`, Job 4 CPU/8 GiB, host reserve 4 GiB, disk reserve 16 GiB, 최대 1,800초, 쓰기 16 MiB/s, 순차 해시 64 MiB/s. 기존 PatchCore 환경과 wheel cache 원본을 수정하거나 hardlink하지 않는다. 이 준비는 모델 import·GPU 조회·학습·평가 자격을 부여하지 않는다. Windows fit draft는 실제 설치 manifest 등록 전까지 닫힌 상태다.

Root 실행 명령:

```powershell
.venv/Scripts/python.exe tools/run-dfine-windows-runtime-preparation-v3.py --execute
```

기본 호출은 비활성이다. 검사: `tests/test_dfine_windows_preparation_v3.py` 64건 통과, skip 0. 보호 Job·네트워크의 실제 실행 대신 명시적 시험 도구를 사용한 제어 회귀와 실제 로컬 wheel/원시 실패 이력 검사를 구분했다. 상세 근거는 `qa-output/dfine-windows-preparation-v3-offline-audit.json`, `qa-output/dfine-windows-preparation-v3-junit.xml`, 새 source freeze에 보존한다.
