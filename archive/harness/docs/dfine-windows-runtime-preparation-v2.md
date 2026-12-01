# Windows 환경 준비 V2

원 준비 작업 `00000000-0000-4000-8000-cc1911bb654a`은 fsspec wheel의 의존성 문자열 비교에서 종료됐다. 정리는 확인됐으며 환경 디렉터리는 아직 생성되지 않았다. 원 보고서 SHA `d66c272956beffa3ae0e47f451858a0173e17e71a9b36dc3de3177199f3b1d99`와 1.016초 비용, 원 소스, 완료된 wheel 캐시는 보존한다.

오프라인 재현에서 wheel의 바이트 SHA는 정확했다. PyPI JSON과 wheel METADATA가 같은 103개 의존성을 작은따옴표·큰따옴표 및 불필요한 괄호로 다르게 표시했다. [공식 dependency specifier 문법](https://packaging.python.org/en/latest/specifications/dependency-specifiers/)은 두 인용 형식과 marker 괄호를 허용한다.

새 `install-dfine-windows-runtime-v2.py`는 wheel의 실제 METADATA를 먼저 읽는다. 의존성 이름·specifier는 그대로 비교하고, marker는 허용된 변수·문자열·비교·and/or 노드의 구조가 완전히 같은지만 stdlib AST로 확인한다. 표현식은 실행하지 않으며 문자열 값·조건·연산자·논리 구조가 바뀌면 거부한다. 지원하지 않는 구문은 원 문자열이 정확히 같아야 한다. 이 확인 뒤 실제 문자열의 복사본만 기존 dfeb의 엄격한 RECORD planner에 전달한다. 원 41개 잠금은 수정하지 않는다. 실제·원 METADATA 지문과 동등성 근거를 별도로 기록한다.

새 parent는 원 실패의 원시 SHA와 비용을 연결한다. V1과 같은 CPU 소유 잠금을 공유하고 새 UUID·보고서 경로를 사용한다. 원 자원 한도·직접 base Python·정리 계약은 유지한다. frozen planner의 `PrepareError`도 제한된 코드 목록으로 기록한다. 새 모델·GPU 실행은 없다.

보존된 9개 wheel은 새 의미 검사와 원 planner의 오프라인 검증을 통과했다. 이는 환경 설치나 실제 fit 성공을 뜻하지 않는다. 진단 근거는 `qa-output/dfine-windows-preparation-v2-diagnosis.json`에 있다.
