# 로컬 D-FINE 정상 학습 메모리 파일럿 V6

이 프로필은 공개 데이터 성능을 측정하는 평가가 아니라, 현재 검증된 650 상태에서 정상 학습을 최대 700까지 진행하며 로컬 메모리 사용을 관측하는 한 번의 실험이다. 실제 실행은 Root가 검토 후 수행한다. 기존 V4/V5 소스·실패·비용·5개 장부 행은 그대로 보존한다.

| 항목 | 고정 계약 |
|---|---|
| 출발점 | 별도 CPU 검증 `9f67445f…`의 650 업데이트 / 10,300 노출 / epoch10 index320 / payload `45d6b9a8…` |
| 학습 | 원본 A5의 FP32 forward/loss/optimizer/RNG, TRAIN542 및 기존 설정 그대로 |
| 첫 종료 경계 | 기존 publisher가 700 저장을 완료한 뒤, 기존 A5 own `request_stop` handler를 직접 호출하여 다음 crop 전에 종료 |
| 시간 대안 | soft900초 / hard1080초. 정상 deadline이면 실제 durable 지점과 미저장 tail을 그대로 기록한다. 700 완료를 가장하지 않는다. |
| 로컬 입장 여유 | **9512MiB = 과거 TRAIN peak4392 + 잠정 allowance1024 + live floor4096** |
| 실행 중 보호 | GPU 여유4096MiB, allocator6GiB, private Job12GiB, CPU4/BELOW_NORMAL, host 입장16GiB/유지4GiB, 기존5초 감시·소유·전체 자식 정리 |
| 다른 앱 | 새 PID 자체는 압력으로 단정하지 않는다. 장치 전체 여유·필수 관측·우리 소유 증거가 실패하면 우리 작업을 종료한다. 다른 프로세스는 조작하지 않는다. |
| 종료 후 | CUDA Job 전체 정리와 모든 관측 own PID의 GPU 부재 → 별도 CPU 전체 환경·원입력·새 checkpoint SHA 감사 → 기존 장부에 새 한 행 추가 |

4392MiB 근거는 원본 GPU stage `46a8a1be…`, raw SHA `5163125e…`의 `peak_reserved_bytes=4,605,345,792`이다. 원본 A5는 재개 후 peak를 reset하므로 이 수치는 **시작·로딩 구간이나 장치 전체의 peak가 아니다.** 1024MiB는 실측한 외부 할당량이 아닌 잠정 측정 allowance다. 따라서 9512 입장이나 이 실험 자체가 최종 reserve 축소를 정당화하지 않는다.

새 wrapper는 원본 reset 직전의 startup allocator peak를 보존하고 원본 reset을 인자·반환값 그대로 한 번 호출한다. 종료 시 원래 TRAIN peak는 별도로 남는다. 부모는 시작 전 두 관측부터 종료 후까지 whole-device free/used의 표본 수·최대 간격·min/max·sequence SHA 및 새 PID 목록 요약을 기록한다. 표본 사이의 진짜 peak는 알 수 없다. 장치 used는 다른 앱을 포함하며, 서로 다른 시점의 allocator peak와 차감하여 우리 context 메모리로 귀속하지 않는다.

추가 Windows 관측은 DWM composition 상태와 최근 System `Display/4101` 또는 `nvlddmkm` 이벤트의 제한된 메타데이터뿐이다. 새로 관측한 해당 driver event가 있으면 우리 작업을 중단한다. 접근 불가·느린 조회·잘린 이벤트 목록은 unknown으로 남긴다. 이벤트 메시지·환경·사용자 내용은 저장하지 않는다. DWM enabled나 이벤트 미관측은 GUI 응답성·디스플레이 안정성·driver fault 부재의 증명이 아니다. 필수 GPU/소유/메모리 관측의 unknown은 계속 입장 또는 실행을 막는다.

학습 장부는 **같은 `runtime/dfine-windows-training-v2/run.json`**이다. 원래 f0 controller lock과 공통 local execution mutex를 GPU부터 CPU 감사와 정리 완료까지 유지한다. 새 `runtime/dfine-backend-owner-v1.json`은 현재 qualified TRAIN tip과 active backend를 보완 기록하며, 원본 검증을 대체하지 않는다. 초기화와 backend 선택은 Root만 두 잠금 안에서 수행한다. 코드에는 initializer나 owner reset 기능이 없다.

초기 source-only 제안은 `qa-output/dfine-windows-training-v6/initial-backend-owner.proposed.json`이다. 초기 선택 None에서는 V6 실행이 닫힌다. Root가 명시적으로 windows_cuda를 선택한 뒤에만 기존 검증된650·현재 장부·owner SID를 대조할 수 있다. 동일 업데이트의 migration은 logical TRAIN tip을 바꾸지 않는다. 실제 qualified700 이후 예전650 소비자는 거부된다. 정리가 unknown이면 active record는 유지된다. 새 실패는 원래 비용과 행을 남기며 동일 작업을 자동 재시도하지 않는다.

한 번의 파일럿 후 자동 연속 실행은 닫힌다. 성능 평가·95%/2% 내부 목표·175/clean157·GT·임계값·회사 데이터 허용 범위는 바뀌지 않는다. LAB의 타인 작업 우선 보호 정책도 바뀌지 않는다.

Root 검토용 명령(실제 실행은 아직 수행하지 않음):

```powershell
.venv/Scripts/python.exe -B -m pytest -q tests/test_dfine_windows_training_v6.py tests/test_dfine_windows_local_pilot.py tests/test_dfine_backend_owner.py -o addopts= -p no:cacheprovider --tb=short
.venv/Scripts/python.exe -B tools/run-dfine-windows-training-activated-v6.py
# Root가 두 기존 잠금 아래 actual650 검증·registry 초기화/선택을 완료한 뒤:
.venv/Scripts/python.exe -B tools/run-dfine-windows-training-activated-v6.py --execute
```
