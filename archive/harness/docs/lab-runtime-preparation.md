# 연구실 런타임의 메타데이터 설치

`tools/lab-runtime-prepare.py`는 검토한 CPU guardian 안에서 Linux CPython 3.10 wheel을 독립 트리로 조립한다. 기본 호출과 `--help`는 설치하지 않는다. 이 단계는 패키지·모델·CUDA를 호출하지 않으며 GPU 실행 준비 여부는 `None`이다. 로컬 검증에서도 서버 접속이나 모델 import를 하지 않았다.

## 고정 입력과 호출 계약

| 입력 | SHA-256 |
| --- | --- |
| 설치기 | `dfeb0eb638df85326dd4e6b2cb37ea93ac81f5b63c59418d8554076068931316` |
| `requirements/model-runtime-lab.lock.json` | `58a21022c69d465c9569e8ffeb4cf0ba2920316b755291a08909d793cf4dda36` |
| `requirements/model-runtime-lab.in` | `e0d0072768ccc8890ce08fa945d0dae7be30eaf6c829165ab5c031aba98153c3` |
| 실제 `/usr/bin/python3.10` | `a2f33a6e006989270f4340528eb61f8f97366e00a5d1b602ac8672ea44fc56ae` |

guardian의 작업 디렉터리는 소유를 확인한 `/tmp/mnc-harness-1015/<새 UUID>`다. 설치기·lock·입력을 각각 그 안의 `lab-runtime-prepare.py`, `runtime.lock.json`, `runtime.in`으로 복사하고 해시를 확인한다. 환경은 작업 디렉터리와 별개인 `/tmp/mnc-harness-1015/environments/cuda-cp310-v1` 하나로 고정한다. 기존 소유·핀과 다르면 덮어쓰지 않는다.

다음은 검토한 guardian이 `/usr/bin/python3.10 -I -S -B` worker에 전달할 정확한 진입 인자다. `<owned-job>`만 위에서 생성한 UUID 경로로 치환한다. 보호 장치 밖에서 직접 실행하는 명령이 아니다.

```text
<owned-job>/lab-runtime-prepare.py
--execute
--lock <owned-job>/runtime.lock.json
--lock-sha256 58a21022c69d465c9569e8ffeb4cf0ba2920316b755291a08909d793cf4dda36
--requirements-input <owned-job>/runtime.in
--source-sha256 dfeb0eb638df85326dd4e6b2cb37ea93ac81f5b63c59418d8554076068931316
--python-sha256 a2f33a6e006989270f4340528eb61f8f97366e00a5d1b602ac8672ea44fc56ae
--target /tmp/mnc-harness-1015/environments/cuda-cp310-v1
```

부모의 `tools/check-lab-guardian.py --scenario prepare_runtime`가 이 인자와 source/lock/input 핀을 고정하며 원격 전송·lease·사후 정리를 담당한다. 이 설치기 자체는 SSH를 사용하지 않는다. 실행 수명 1,800초, lease TTL 5초와 기존 8 GiB RAM·swap 0·4코어 affinity·nice 19 보호 조건을 사용한다. CPU quota와 하드 I/O quota를 확인한 것으로 표시하지 않는다.

## 실제 파일 계획과 보호

고정 Linux marker 감사에서 필요한 패키지는 56개다. lock의 58개 행 중 Windows 전용 `colorama`, `win32-setctime` 두 개는 설치하지 않는다. 대상 readback은 CPython 3.10.12·Linux x86_64이며 Linux kernel/version을 포함한 marker 필드, 실제 glibc와 시스템 `_ssl`의 파일 SHA·OpenSSL 버전을 실행 시 다시 확인한다. 의존성 marker를 로컬 Windows 환경으로 재평가하지 않는다.

`qa-output/lab-runtime-wheel-plan-audit.json`은 이미 받은 공식 wheel을 로컬에서 읽은 결과다. 패키지 코드를 실행하지 않고 56개 전부의 publisher 고정 SHA·크기, ZIP 경로·타입, Linux CPython 3.10 호환 태그, METADATA 의존성, RECORD 회원·해시 형식을 확인했다. 선택한 압축 파일은 4,175,574,789바이트, 추출 payload는 7,294,966,618바이트, 최종 파일 계획은 21,218개다. 각 파일의 실제 RECORD 해시는 추출하면서 다시 검증한다. 0바이트 `nvidia/__init__.py`의 동일한 namespace 충돌 10건만 허용한다.

HTTPS 다운로드·각 redirect는 `files.pythonhosted.org`, `download.pytorch.org`, `download-r2.pytorch.org`, `pypi.nvidia.com`만 허용한다. 프록시 환경을 사용하지 않으며 URL 자격증명·query·fragment를 거절한다. publisher 고정 크기·SHA가 맞기 전에는 추출하지 않는다.

절대 경로, `.`·`..`, 빈 경로 요소, 역슬래시·colon, 심볼릭 링크·특수 파일·암호화·중복·재배치 충돌을 거절한다. `.data/purelib`, `.data/platlib`만 `site`로 재배치한다. scripts·headers·기타 data는 실행하거나 설치하지 않는다. NumPy의 숨김 f2py 시험 자료 두 개와 setuptools의 숨김 vendor lock 하나도 추출하지 않는다. 전체 8개 제외 항목은 감사 파일과 wheel별 영수증에 남고 원래 검증된 archive에는 보존된다. `distutils-precedence.pth`는 파일로만 보관하며 처리하지 않는다. 이후 모델 진입점은 `-I -S`와 명시적인 `sys.path`를 사용해야 한다. 이 설치기는 `pip`, `site.addsitedir`, entry script나 package import를 호출하지 않는다.

환경 파일시스템은 시작 전 실제 여유 32 GiB 이상, 루트 파일시스템은 15 GiB 이상이어야 한다. 각 payload 쓰기 직전에 16 GiB + 2 MiB 이상의 여유를 보존하며 부족하면 우리 쓰기를 중단한다. 다운로드와 추출 payload 쓰기에는 하나의 합산 16 MiB/s 제한을 사용한다. 계획상 의도적인 대기만 약 684초이며 실제 네트워크·해시·디스크 시간은 별도다. 현재 PID에만 idle I/O priority를 요청하고 실제 값을 읽는다. 지원 여부를 영수증에 남기며 이를 하드 대역폭 격리라고 주장하지 않는다.

## 중단, 재개와 결과

`owner.json`은 UID·정확한 target·설치기·lock·입력·Python SHA를 결합한다. 단일 `flock`으로 동시 설치를 거절한다. `.attempts/<UUID>.json`과 `progress.json`은 atomic replace로 기록하며 이전 시도 ID·상태·해시를 연결한다. 실패·중단 기록을 지우지 않는다. 강제 종료로 `ended_at`이 없는 시도도 다음 실행에서 보존한다.

완료된 archive는 다시 크기·SHA를 확인하고, 완료된 wheel은 고정 계획·영수증·파일 전체를 확인한 뒤 재사용한다. 추출 전에 stage 계획, 최종 파일 링크 전에 merge 계획을 기록한다. 중단된 merge는 동일한 핀·파일 해시에서만 이어진다. 손상된 완료 파일·외부 충돌을 자동 삭제하거나 재학습·재시도로 숨기지 않는다. 다운로드의 `.part`는 정확한 자체 intent와 일치할 때만 정리한다. stage의 알려진 파일은 완료 후만 정리하며, 중단 시 계획과 함께 보존해 재개한다. 알 수 없는 파일은 지우지 않고 실패한다.

성공 시 환경 안에 전체 `site` 파일의 크기·mode·SHA와 합산 tree SHA를 담은 `tree-manifest.json`, 실제 의존성·marker·시스템 SSL·전후 소스 핀·I/O·디스크 readback을 담은 `requirements-audit.json`을 남긴다. 완료 트리는 다음 실행에서도 전체 파일과 audit SHA를 다시 확인한다. 부모가 읽는 `<owned-job>/runtime-result.json`은 tree SHA·audit SHA·파일 수·용량·패키지 수와 메타데이터 단계 상태만 담은 작은 결과다. `gpu_ready`는 계속 결측이며 GPU 호환성·모델 peak를 측정했다고 표시하지 않는다.

정상 종료·실패·timeout·lease 단절 모두 부모 guardian의 소유 프로세스 정리와 독립 사후 점검이 필요하다. 설치 트리·검증 archive·감사 기록은 재개 가능한 실험 자산이며 상주 프로세스가 아니다. 사용 후 디스크 제거가 필요하면 unit 비활성·cgroup 잔여 0·해당 작업 신원 부재를 먼저 확인하고 `owner.json`의 정확한 target와 파일 계획을 대조한 자체 파일만 제거한다. 공유 디렉터리·원본·알 수 없는 파일을 재귀 삭제하는 정리 경로는 없다.

## 로컬 검증

```powershell
.\.venv\Scripts\python.exe -B -m pytest tests/test_lab_runtime_prepare.py
```

합성 wheel·메타데이터 검사 56개가 통과했다. 경로 탈출·잘못된 태그·publisher pin/RECORD/의존성 변조·namespace 충돌·중단 merge 재개·손상된 완료 archive/receipt·marker 위조·디스크 압력·inert 기본 호출을 포함한다. 관련 qualification/comparison/model-port 검사와 합계 107개가 통과했다. Python 3.10 문법 AST 검사는 통과했으며 실제 Linux 실행·다운로드·GPU import 성공은 이 로컬 검사 결과에 포함하지 않는다.
