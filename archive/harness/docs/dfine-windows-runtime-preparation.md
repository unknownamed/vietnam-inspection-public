# Windows D-FINE 독립 환경 준비

이 경로는 라이브러리 준비만 수행한다. 모델 import·CUDA 조회·학습·평가는 하지 않는다. 기존 PatchCore 환경과 연구실 파일은 수정하지 않는다. 실제 다운로드·설치는 검토한 소스를 동결한 뒤 root만 실행한다.

`requirements/dfine-windows-cp312.lock.json`에는 Windows CP312 wheel 41개와 정확한 SHA256·공식 URL·활성 의존성 간선이 들어 있다. 연구실 잠금의 버전을 사용하며 NumPy 2.2.6·SciPy 1.15.3도 유지한다. Windows의 colorama/win32-setctime 및 calflops의 미선언 transformers import를 포함했다. 배포 메타데이터는 [PyPI JSON](https://pypi.org/pypi/faster-coco-eval/1.8.0/json)과 [PyTorch 공식 cu128 인덱스](https://download.pytorch.org/whl/cu128/torch/)에서 확인했다. 메타데이터 검증은 다운로드된 wheel 내부 METADATA·RECORD 검증을 대신하지 않는다.

`tools/run-dfine-windows-runtime-preparation.py`는 별도 CPU 소유 잠금을 사용하므로 기존 로컬 GPU 잠금·작업에는 관여하지 않는다. 직접 base Python 실행 파일과 DLL을 고정하며, venv launcher의 PID를 실제 worker PID로 오인하지 않는다. 새 비공개 WindowsJob에 실행 전 배정하고 SID·생성 시각·구성원을 기록한다. CPU 4개, 낮은 우선순위, Job private commit 8GiB, 호스트 여유 4GiB, 디스크 여유 16GiB, 총 1800초를 적용한다. Job 한도는 물리 RAM 예약이나 파일·네트워크 OS 격리가 아니다. 경합·불명·시간 초과·중단 시 소유 Job부터 내리고 잔류 프로세스를 확인한다.

child `tools/install-dfine-windows-runtime.py`는 `-I -S -B`로 시작한다. 고정된 기존 wheel 캐시는 읽기 전용으로 재사용하되 새 파일에 바이트를 복사하고 hardlink는 허용하지 않는다. 없는 wheel은 잠금의 공식 HTTPS URL에서만 가져온다. payload 쓰기는 256KiB 이하로 나누고 **쓰기 전에** 16MiB/s 한도를 적용한다. 순차 해시는 64MiB/s다. frozen dfeb wheel planner의 METADATA·RECORD 검증을 재사용하며 Windows 태그 판별과 제한된 해시 함수만 별도 바인딩한다.

새 `runtime/environments/dfine-cuda-cp312-v1`을 pip 없이 만들고 검증한 purelib/platlib 항목만 전개한다. 미사용 명령 스크립트·headers/data·숨김 항목은 planner가 명시적으로 제외한다. `.pth`는 실행하지 않는다. 전체 새 환경과 base Python의 Lib/DLL 파일 목록·바이트 SHA를 manifest에 기록한다. 실패한 환경·부분 파일·보고서는 보존하며 알 수 없는 기존 대상을 덮어쓰지 않는다.

준비 성공은 `private_runtime_prepared_and_cpu_cleanup_verified`다. 모델 준비 완료를 뜻하지 않는다. 이후 별도 Windows fit 경로가 전체 runtime 사전·사후 검증과 COCO의 두 TRAIN 사진 forward/backward·한 optimizer step·저장/재읽기를 검증해야 한다. 450 checkpoint의 전송·명시적 backend 이행은 또 다른 단계이며 이 도구에는 포함하지 않는다.
