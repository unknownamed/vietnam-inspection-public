# GPU 관측 결측 후 동일 실행의 CPU 검증

이 경로는 `00000000-0000-4000-8000-45db37dc376a`에서 확인한
`other_gpu_utilization_unverified_under_load` 중단을 외부 부하의 실측으로
바꾸지 않는다. 기존 네 TRAIN 행, 실패·비용·claim, 이전 복구 증빙과 실패한
956 workflow는 원본으로 보존한다. 동일 run은
`00000000-0000-4000-8000-9b15371571e9`다.

새 profile은 기존 core1462, readerdd1, 모델A5와 자원 정책을 고정한다.
guardian은4b26의 실행·제어·임대·정리 함수와 동일하며, 별도 안전관측
중단의 입장·claim 출처만 확장했다. 실제 GPU 입장은 연결하지 않았다.
기존 정적 인벤토리의 0 값은 NVML 프로세스별 유효 표본을 증명하지 못한다.

`tools/run-lab-dfine-train-safe-yield.py`의 기본 호출은 비활성이다.
명시적 실행은 기존 TRAIN OSlock을 보유한 채 새 CPU UUID를 먼저 원장과
SQLite에 저장한다. 새로운 CPU 자원 관측·보호된 고정 검증을 실행하며,
최대900초/호스트 RAM8GiB/swap0/affinity4/nice19/OOM1000,
호스트 여유32GiB/PSI .5/lease15초의 기존 CPU 정책을 사용한다.
실제 runtime 전체 SHA 전후, 관측된 current pointer의 정확한450 checkpoint
바이트와 metadata closure, 고정 failure 파일, 이전·현재 소유 자원 정리를
검증한다. 원래 관측한 current pointer가 잘못되면378로 fallback하지 않는다.

검증 성공 시 실제 raw CPU report·receipt·450 metadata를 보존한다.
현재 GPU 어댑터는 구조적으로 미등록이므로
`awaiting_observability_adapter_registration`을 같은 원장에 저장하고
컨트롤러가 종료한다(exit2). 이 상태는 운영 자격이나 성능 통과가 아니다.
백그라운드 SSH 조회, GPU 시작, 동일 CPU 검증의 자동 반복이 없다.
재실행은 보존한 상태만 읽는다. 향후 실제 native GPU 관측 어댑터 등록은
별도의 검토된 변경이어야 한다. 60..900초 자원 backoff는 등록된 관측자가
일시적 자원 부족을 실제로 확인하는 경우에만 해당한다.

CPU 실행 중 부모가 중단되면 알려진 UUID를 보존한다. 원격 정리가
불명확하면 재실행하지 않으며, 실제 종료한 기존 report를 별도로 검증해야
한다. 로컬 OSlock 해제는 원격 정리 증거가 아니다.

고정 source/profile pins와 검사 기록은
`qa-output/dfine-safe-yield-source-freeze.json`에 있다. source-only 검사56건은
명시적 fake CPU transport와 실제 typed validator·파일·SQLite·OSlock을
사용한다. 실제 SSH·모델·GPU 실행 또는450 payload 검증을 수행한 기록이 아니다.

Root 전용 실행 형식:

```powershell
.venv/Scripts/python.exe tools/run-lab-dfine-train-safe-yield.py --execute --continue-until-complete --chunk-seconds 1800 --runtime-profile configs/dfine-training-safe-yield-v1.json --runtime-profile-sha256 fb6eae6870be8cf70cb053eeae402baacc9be92c683d4e248c0dd2ba7de6a324
```
