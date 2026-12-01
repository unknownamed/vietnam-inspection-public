# Windows D-FINE 환경 준비 V4

실제 V3 실패는 psutil wheel의 `sphinx-rtd-theme`와 게시자 JSON의 `sphinx_rtd_theme` 이름 표기 차이였다. V4는 [PyPA의 패키지·extras 이름 정규화 규칙](https://packaging.python.org/en/latest/specifications/name-normalization/)에 따라 소문자로 바꾸고 연속된 `-`, `_`, `.`를 하나의 `-`로 비교한다. 배포 이름과 대괄호 extras 이름에만 적용하며, 버전 literal과 marker 문자열·조건·피연산자 순서는 보존한다. 원본 41개 잠금과 wheel SHA를 바꾸지 않는다.

V1 fsspec, V2 idna, V3 psutil 실패 원시 보고서·소스·비용은 보존한다. V4 parent는 각각 `d66c2729…`, `9aa7aa50…`, `8176db58…` 원시 SHA와 정리 결과를 확인하고 세 시도의 1.016초·1.219초·3.297초를 새 기록에 연결한다. 세 시도에서 새 환경은 생성되지 않았다.

한 패키지의 METADATA 불일치 때문에 뒤의 불일치가 계속 가려지지 않도록 순서를 바꿨다.

1. 고정된 41개 wheel을 전부 확보하고 각각 전체 바이트 SHA를 확인한다. 쓰기 전 16 MiB/s 제한, host·disk 보호는 계속 적용한다.
2. 모든 wheel의 METADATA 의미 검사와 기존 동결 dfeb RECORD planner를 실행한다. 불일치는 패키지 이름·단계·오류 타입·허용된 짧은 코드만 모은다. 원시 예외 메시지는 저장하지 않는다. 자원 보호 오류는 즉시 중단한다.
3. 최대 256 KiB의 `wheel-audit.json`을 원자적으로 게시한다. 41/41 통과·불일치 0인 경우에만 새 환경을 생성한다. parent는 이 원시 감사 SHA와 worker 영수증의 같은 핀을 확인해야 준비 완료로 판정한다.

현재 오프라인 검사는 보유 37개 wheel METADATA와 잠금의 Requires-Dist 1,046개를 확인했다. regex·safetensors·scipy·tokenizers 4개는 아직 실제 wheel METADATA 미검증이다. 실제 준비 시 이들도 위의 동일한 검사와 전체 SHA·RECORD 검사를 통과해야 한다. 보유 37개 archive의 전체 SHA를 모두 재검증했다는 주장은 하지 않는다. idna·fsspec·loguru·networkx·psutil은 별도 회귀에서 실제 전체 SHA와 동결 planner를 확인했다.

CPU 전용 보호는 기존과 같다: 직접 base Python `-I -S -B`, private Job 4 CPU/8 GiB, host reserve 4 GiB, disk reserve 16 GiB, 최대 1,800초, 순차 해시 64 MiB/s. 기존 PatchCore 환경·캐시 원본을 변경하거나 hardlink하지 않는다. GPU 조회·모델 import·학습·평가를 실행하지 않는다. fit은 실제 설치 manifest 등록 전까지 닫혀 있다.

Root 검토 후 실제 준비 명령:

```powershell
.venv/Scripts/python.exe tools/run-dfine-windows-runtime-preparation-v4.py --execute
```

기본 호출은 비활성이다. 순수 검사 82건, skip 0. 실제 로컬 METADATA·잠금·실패 이력 검사와 명시적 가짜 Job·네트워크 제어 검사를 구분했다. 모든 wheel 수집 후 감사·복수 불일치 집계·자원 압력 즉시 중단·감사 누락/변조 시 완료 거부를 검증했다. 실제 설치나 모델 실행은 이 소스 검사의 범위가 아니다.
