# OS 격리 Linux CPU ML 환경

2026-10-16 로컬 WSL2의 기존 OS 경계에서 Torch `2.9.1+cpu`, NumPy `2.4.3`, Pillow `12.3.0` import와 작은 실제 CPU autograd 학습·산출물 재로드·예측을 확인했다. 공개 데이터·175장 DEV·실제 검사 모델·외부 AI·연구실은 사용하지 않았다. 수치 fixture의 성공을 부품 검사 성능으로 해석하지 않는다.

## 고정 환경 준비

```powershell
.\.venv\Scripts\python.exe tools/prepare-linux-ml-bundle.py
```

이 도구는 `requirements/linux-ml-cpu.lock.json`의 고정 URL/SHA-256 휠만 내려받아 `runtime/os-isolation/linux-ml-cpu-v1/site-packages`에 직접 추출한다. 시스템 `/usr`, 원본 프로젝트·환경을 변경하지 않고 sudo·apt·pip install·setup 코드·`.pth`를 실행하지 않는다. 기존/부분 생성 bundle이 있으면 덮어쓰거나 삭제하지 않는다. 별도 wheelhouse를 유지하며 재시도는 검증된 기존 다운로드를 사용할 수 있다.

Torch CPU 휠의 출처는 [공식 CPU index](https://download.pytorch.org/whl/cpu/torch/)이며 CPython 3.12/manylinux_2_28_x86_64의 SHA는 `7417d8c565f219d3455654cb431c6d892a3eb40246055e14d645422de13b9ea1`이다. 나머지는 PyPI의 개별 배포 URL과 공급 SHA를 고정했다. 12개 배포판의 Linux/CPython 3.12 활성 의존성 9개가 모두 충족됨을 metadata로 확인했다.

준비된 tree는 15,515파일, 799,373,192 bytes다. `bundle.json`은 모든 파일의 상대 경로·크기·SHA, 휠 URL/SHA·lock 지문을 가진다. manifest SHA는 `3b1b76dabcc2e416043e66ff49e45d20adb38cc252fe4612aa94ccd8960f2149`, tree SHA는 `927e2be0ee9dcc9a6d2329e094d1ba39bff8521213bf569a699cb7a116eea4af`다. 라이선스·배포 metadata도 wheel tree에 보존한다. SymPy의 사용하지 않는 man page만 site-packages 추출에서 제외하고 manifest에 기록했다.

## 등록과 실행 경계

신뢰된 부모 코드가 `inspect_linux_ml_bundle(path)`로 전체 tree를 검사해 frozen `LinuxMlBundle`을 등록하고, `WslBubblewrapExecutor(..., ml_bundle=bundle)`에 전달한다. 후보 요청·config·manifest는 library root를 등록할 권한이 없다. 제공자는 전달된 manifest의 runtime 항목을 부모 등록값으로 교체한다. 추가·삭제·변조된 파일, symlink·junction, 출력·stage와 겹치는 bundle은 거절한다.

번들은 `/ml-runtime`으로 전체 읽기 전용 mount된다. `-I -S -B` Python으로 시작하고 `.pth` 처리 함수 없이 검증된 `site-packages` 하나를 `sys.path`에 명시적으로 추가한다. 포함된 `distutils-precedence.pth`도 자동 실행하지 않는다. namespace·capability·seccomp와 네이티브 socket/fork/exec·파일 쓰기 차단을 먼저 검사한 후, 고정 package를 trusted bootstrap에서 import한다. 실제 module origin이 `/ml-runtime/site-packages`인지 확인한다. 후보 Python audit는 그 뒤 후보 import 전에 설치되며, 정확히 이 부모 등록 root만 library 읽기 범위로 받는다. ctypes 제한과 다른 파일·네트워크·프로세스 차단은 유지한다.

provider 구성, 원본/변환 manifest, 실행 계획과 부모 전용 영수증은 bundle manifest/tree 지문을 연결한다. ML import 증거에는 실제 버전·origin, CPU tensor 연산, `isolated`/`no_site`, `.pth` 자동 처리 없음이 있다. `CandidateCpuRuntime(..., require_ml=True)`는 bundle 없는 stdlib 제공자를 준비 완료로 인정하지 않는다. `readiness()`는 파일·WSL을 실행하지 않는 등록 상태 검사이며, 실제 파일과 import 호환성은 매 invocation에서 다시 검사한다.

## 실제 확인 결과

```powershell
$env:MNC_WSL_ML_TEST = '1'
.\.venv\Scripts\python.exe -m pytest tests/test_linux_ml_runtime.py -q
$env:MNC_WSL_ISOLATION_TEST = '1'
.\.venv\Scripts\python.exe -m pytest tests/test_os_isolation.py -q
```

실제 ML 검사는 네 개의 명시적 수치 fixture에서 `y=3x-2`를 80 step autograd로 학습했다. MSE는 `26.5`에서 `1.4210854715202004e-14`로 감소했다. 출력 manifest에 고정한 checkpoint를 별도 새 OS invocation에서 읽어 예측한 값이 기대값과 일치했다. Torch·NumPy·Pillow는 모두 고정 bundle에서 로드되었다.

실제 ML fit/predict 검사 1개는 146.46초에 통과했다. 이 시간에는 양쪽 전체 tree 검증이 포함되므로 모델 속도 수치가 아니다. native 경계 전체 13개 검사도 opt-in으로 통과했고, 관련 candidate/autonomy/ML 계약 47개가 통과했다. 별도 opt-in을 주지 않은 일반 실행에서는 ML 검사가 보류된다. 최종 전체 pytest는 다른 구현 작업 종료 후 별도로 수행한다.

시스템·worker·후보·입력·ML library·root 쓰기와 native socket/fork/exec 차단은 모두 통과했다. 성공한 두 실행 모두 payload 정리와 process/namespace 잔여 0을 확인했고, 마지막 WSL worker inventory도 빈 목록이었다. 작은 실제 학습 산출물과 시험 입력은 전용 runtime 검사 폴더에 남기며 상주 계산 프로세스는 없다.

`qa-output/os-isolation-ml/summary.json`, `fit-receipt.json`, `predict-receipt.json`에 결과·환경·코드·사용량 범위와 정리 증거를 보존했다. urandom `nodev` 실패 영수증도 `failed-v1-receipt.json`, `failed-v2-receipt.json`에 남겼으며 해당 namespace·payload 정리를 확인했다. 초기 tree 검사 시간 초과는 `failed-attempts.json`에 관측한 검증 출력으로 기록했다. 그 임시 pytest 폴더는 이후 pytest가 정리하여 원 영수증이 남아 있지 않으며 이 한계를 명시했다. 마지막 전체 worker inventory는 빈 목록이었다.

실제 검사 모델의 추가 package·전처리·학습·전체 DEV 평가, API 자율 실행 수명주기와 recall 95%·FPR 2% 자격 판정은 별도 단계다. 이 CPU bundle에는 torchvision·Transformers를 등록하지 않았고, 이를 필요로 하는 모델의 준비 완료를 주장하지 않는다.
