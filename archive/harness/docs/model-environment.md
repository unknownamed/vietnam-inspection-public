# 로컬 CPU 모델 환경

RT-DETR 비교 후보의 실행 준비용 독립 환경이다. 원본 환경과 개발용 `.venv`를 변경하지 않는다. 패키지 설치와 설치 메타데이터 검사만 수행한다. 모델 import, 가중치 로드, 추론, 성능평가, 학습, GPU 작업, 연구실 접속은 실행하지 않는다.

## 고정 범위

- 대상: Windows x86-64, CPython 3.12.
- 경로: `runtime/environments/rtdetr-cpu`.
- 잠금 파일: `requirements/model-runtime-cpu.lock.txt`.
- 모델 manifest의 25개 기본 버전을 그대로 유지한다. PyTorch만 같은 기본 버전의 `+cpu` 배포판으로 고정한다.
- `torch==2.9.1+cpu`, `torchvision==0.24.1+cpu`는 공식 CPU 인덱스에 게시된 휠 URL과 SHA-256으로 잠근다. 이 조합의 CPU 설치 경로는 [PyTorch 공식 이전 버전 안내](https://pytorch.org/get-started/previous-versions/#v291)를 확인했다.
- 모델 패키지 25개와 제품 의존성을 합친 39개 휠 전체를 직접 URL·SHA-256으로 고정한다. 임의의 최신 버전 대체나 버전 완화를 하지 않는다.
- 설치는 `--only-binary=:all:`, `--require-hashes`, `--no-deps`를 적용한다. 외부 소스 배포판과 네이티브 소스 빌드는 허용하지 않는다. 별도 단계의 editable 설치는 이 로컬 프로젝트만 대상으로 하며 `--no-build-isolation --no-deps`를 적용한다.

## 준비 도구

아래 명령은 이 프로젝트 루트의 PowerShell에서 실행한다. 기본 명령은 파일을 변경하지 않는 계획 확인이다.

```powershell
.\.venv\Scripts\python.exe tools/prepare-model-environment.py
```

패키지 설치는 명시적인 옵션이 있어야 수행한다. 이 옵션으로 모델 실행 보류가 해제되지 않는다.

```powershell
.\.venv\Scripts\python.exe tools/prepare-model-environment.py --install
```

기존 독립 환경의 메타데이터와 의존성을 다시 확인할 수 있다.

```powershell
.\.venv\Scripts\python.exe tools/prepare-model-environment.py --check
```

기존 대상 폴더에 이 프로젝트의 소유 표식이 없거나 경로가 심볼릭 링크·junction이면 수정하지 않고 중단한다. 환경 경로를 명령행에서 바꿀 수 없다. 원본 프로젝트의 환경 경로를 설치 대상으로 전달할 수 없다.

설치 프로그램과 자식 프로세스는 시작 전 전용 Windows Job에 배정한다. 각 작업의 SID·시작 시각·PID·작업 디렉터리·전용 Job 정보를 남기고, 종료·실패·시간 초과·중단 모두 해당 Job만 정리한다. 남은 자식 프로세스가 0인지 확인한다. 인증값이 있는 환경 변수·프록시·사용자 pip 설정은 전달하지 않는다.

## 검사 결과의 의미

`qa-output/model-environment.json`은 가장 최근 준비 상태를 기록한다. 시도별 보고서와 추가형 이벤트 원장은 독립 환경의 `.preparation/`에 남긴다. 실패나 중단 기록을 지우거나 완료 상태로 바꾸지 않는다.

`prepared_metadata_verified`가 되려면 다음 조건을 만족해야 한다.

1. 모든 고정 패키지의 설치 버전이 잠금 파일과 일치한다.
2. `direct_url.json`의 휠 출처와 SHA-256이 잠금 파일과 일치한다. PyTorch 두 패키지는 `+cpu` 휠이다.
3. `pip check`가 성공한다.
4. 제품 패키지가 이 프로젝트를 가리키는 editable 설치다.
5. 준비 작업의 자식 프로세스 정리가 확인됐다.

2026-10-15 준비 결과: 39개 고정 휠과 이 프로젝트의 editable 설치를 완료했다. 고정 버전·휠 출처·SHA-256·CPU 배포판·`pip check`를 모두 확인했다. 마지막 메타데이터 검사 작업의 자식 프로세스는 0개다. 최초 검사에서 작업 디렉터리의 `.egg-info`가 설치 메타데이터를 가리는 문제가 있어 차단 기록을 남겼고, 이후 Python `-I` 격리 검사로 재확인했다. 이전 실패 기록은 유지한다.

메타데이터 검사에서는 `importlib.metadata`로 배포 정보만 읽는다. `torch`, `torchvision`, 검사 하네스 모듈을 import하지 않는다. 환경 준비 완료는 실제 DLL 로드, 연산 호환성, 모델 추론 성공 또는 검사 성능을 보증하지 않는다. `runtime_compatibility_verified`는 `false`, `execution_authorization`은 `held`를 유지한다.
