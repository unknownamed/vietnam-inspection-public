# 로컬 후보 실행의 OS 격리

`WslBubblewrapExecutor`는 Windows의 WSL2에서 bubblewrap 사용자·마운트·PID·네트워크 네임스페이스와 Linux seccomp를 집행한다. Python audit hook과 Windows Job만으로 실제 격리가 성립했다고 판단하지 않는다. 생성자와 준비 상태 조회는 WSL을 시작하거나 파일을 읽지 않는다. 신뢰된 애플리케이션 코드가 명시적으로 등록하고 실행해야 한다.

2026-10-16 로컬 확인 환경은 Windows 11 Home, WSL2 `Ubuntu-24.04`, Linux 6.18.54.1, Python 3.12.3이다. 실행 전 이 배포판은 중지 상태였고, 기존 연구실 서버에는 접속하지 않았다. Ubuntu 저장소의 bubblewrap 0.9.0-1ubuntu0.3 패키지 50.4 kB를 프로젝트의 `runtime/os-isolation/toolchain`에 내려받아 압축만 해제했다. 시스템 패키지 설치, Docker 데몬 기동, OS 설정 변경을 하지 않았다.

## 실행 경계

샌드박스의 루트는 비어 있는 독립 파일시스템에서 시작한다. `/usr`의 시스템 Python·표준 라이브러리·공유 라이브러리는 읽기 전용이다. `/bin`, `/lib`, `/lib64`는 이 시스템 런타임을 가리킨다. 사용자 홈, Windows 드라이브, 원본 프로젝트, 원본 데이터, 자격증명과 Docker 소켓은 마운트하지 않는다. `/proc`는 독립 PID 네임스페이스만 보이고 읽기 전용이다. `/dev`에는 null·random·urandom 세 ordinary 장치만 정확히 연결한다. bubblewrap 0.9의 `ro-bind`와 `remount-ro`는 `nodev`를 추가하므로 이 세 장치에는 `dev-bind`를 사용한다. GPU·기타 장치는 노출하지 않는다. 실행 전 네이티브 urandom 읽기도 검사한다.

| 경로 | 노출 내용 | 권한 |
| --- | --- | --- |
| `/trusted` | 복사·해시 확인한 고정 worker, bootstrap, 변환 요청·manifest | 읽기 전용 |
| `/stage/source` | 이번 후보의 복사본 | 읽기 전용 |
| `/stage/inputs` | 이번 TRAIN 또는 DEV의 불투명 사진 사본 | 읽기 전용 |
| `/assets`, `/artifacts` | 정확히 등록·해시 확인한 파일 각각 | 읽기 전용 |
| `/output` | 호출자가 독점 생성한 빈 산출물 폴더 | 읽기·쓰기 |
| `/work` | 이번 호출의 독립 응답·임시 페이로드 | 읽기·쓰기 |
| `/tmp` | 독립 tmpfs | 읽기·쓰기 |

루트 자체도 읽기 전용으로 다시 마운트한다. 원본 Windows 경로는 부모의 입력으로만 사용하고 Linux worker에 전달하기 전 위의 경로로 변환한다. 부모 원본 요청·manifest 해시와 변환 요청·manifest 해시를 모두 영수증에 연결한다. 산출물 manifest 안의 파일은 상대 경로이며, 반환된 manifest 위치만 부모의 정확한 출력 경로로 변환한다.

전체 환경을 비우고 정해진 CPU·오프라인·캐시 설정만 전달한다. Linux 프로세스의 CPU affinity를 최대 네 코어로 한정하고 주소 공간 제한, 열린 파일 제한, core dump 금지를 적용한다. GPU 장치는 노출하지 않는다.

고정 bootstrap이 후보를 import하기 전에 libseccomp를 적용한다. 네이티브 socket, fork, vfork, exec, 프로세스를 만드는 clone, namespace 변경, ptrace, 다른 프로세스 메모리 접근, mount, kernel keyring, io_uring 등의 시스템 호출을 차단한다. `clone3`는 ENOSYS를 반환하고, 기존 `clone`은 CLONE_THREAD가 없는 호출을 거부한다. 향후 수치 라이브러리의 스레드는 가능하되 별도 프로세스를 만들 수 없다. 추가 seccomp 규칙을 설치해도 기존 필터를 완화할 수 없다.

매 실행의 후보 import 전에 `ctypes`로 libc를 직접 호출하여 Python audit를 우회한 실제 차단 검사를 수행한다. 시스템·worker·후보 소스·사진·루트 쓰기, Windows 드라이브·홈 읽기, 네이티브 socket·fork·exec가 차단되어야 한다. 권한 비트, 환경, PID 가시성도 검사한다. 하나라도 실패하면 후보를 실행하지 않는다. 이 검사는 보안 정책의 전체적 증명이나 모든 커널 취약점에 대한 보증으로 확대하지 않는다.

## 신원과 정리 영수증

Windows 부모가 생성한 UUID 실행 폴더와 영수증은 샌드박스에 노출하지 않는다. Linux supervisor의 제어 파일과 증거도 이 부모 폴더에 둔다. 게스트가 쓸 수 있는 `/work`만 별도 하위 폴더다.

supervisor는 새 POSIX 세션으로 bubblewrap을 시작한다. `--info-fd`의 신뢰된 파이프로 샌드박스 init PID를 받고, `--block-fd`로 후보 실행을 멈춘 상태에서 UID·PID 시작 tick·실제 PID 네임스페이스를 확인한다. supervisor와 샌드박스의 PID 네임스페이스가 달라야 한다. 이 확인 후에만 실행을 해제한다.

성공·실패·시간 초과·호스트 인터럽트 모두 supervisor가 자신의 세션만 정리한다. 종료 신호 전에 UID, 시작 tick과 프로세스 그룹을 대조한다. `--die-with-parent`는 supervisor가 강제로 사라지는 경우에도 샌드박스 자식을 종료한다. Windows의 `wsl.exe` 종료를 Linux 정리 증거로 간주하지 않는다. 부모 인터럽트는 게스트에서 보이지 않는 취소 파일로 supervisor에 전달한다.

정리 완료는 프로세스 그룹과 기록한 정확한 PID 네임스페이스의 잔여 프로세스가 모두 0이고, 부모가 페이로드를 삭제한 뒤에만 True다. 다른 프로세스를 종료하거나 WSL 전체를 종료하지 않는다. 증거가 없거나 경로·해시·소유가 다르면 미확인으로 유지하고 다음 단계로 진행하지 않는다. supervisor가 비정상 종료했을 때는 자동으로 성공 영수증을 만들지 않는다.

`verify_cleanup_receipt`는 이번 원본 요청·manifest, UUID/CWD, 제공자 구성, bubblewrap·supervisor·worker·실제 Linux Python·libseccomp 핀, 변환 입력 핀, CPU·메모리 제한, namespace handshake, 잔여 계수와 페이로드 정리를 대조한다. `CandidateCpuRuntime`은 정확한 소유 경로 확인 후 이 검증자를 호출한다. 기존 합성 표준 라이브러리 시험 경계와 Windows Job 영수증 계약은 별도로 유지된다.

## 등록과 검증

제공자 등록에는 `distribution`, `bubblewrap_path`, `bubblewrap_sha256`, `supervisor_sha256`, `linux_python_sha256`, `seccomp_library_sha256`, `evidence_ref`를 신뢰된 애플리케이션 코드가 전달한다. 해시는 파일을 명시적으로 감사할 때 계산한다. 실행할 때 다시 확인하며 임의 HTTP·AI 응답에서 명령·경로·제공자 객체를 받지 않는다. 호스트 Python 핀은 기존 런타임 무결성 계약이며 실제 Linux 인터프리터 핀은 별도로 기록한다.

```powershell
$env:MNC_WSL_ISOLATION_TEST = '1'
.\.venv\Scripts\python.exe -m pytest tests/test_os_isolation.py -q
```

기본 테스트는 OS 실행을 하지 않는다. 명시적 opt-in 검사는 실제 WSL에서 합성 표준 라이브러리 후보만 실행한다. 네이티브 차단, 정상 종료, 시간 초과, 호스트 인터럽트, 검증한 자기 supervisor의 강제 종료 후 parent-death 정리와 전체 `CandidateCpuRuntime`의 합성 fit→artifact→DEV 부모 점수를 확인한다. 합성 점수는 현장 모델 성능이 아니다.

시스템 Python·패키지는 변경하지 않았다. 별도의 고정 Linux CPU wheel tree를 읽기 전용으로 연결하여 Torch·NumPy·Pillow import와 작은 실제 tensor fit→artifact→predict를 검증했다. 전체 모델·검사 성능·공개 DEV 평가는 이 검사의 범위가 아니다. 등록·준비·검사와 영수증은 [Linux ML 환경](os-isolation-linux-ml.md)에 설명한다. ML이 필요한 `CandidateCpuRuntime`은 `require_ml=True`로 등록하여 stdlib 제공자가 ML 경계로 표시되지 않게 해야 한다.

참조: [bubblewrap 공식 매뉴얼](https://github.com/containers/bubblewrap/blob/main/bwrap.xml), [Linux seccomp 문서](https://www.kernel.org/doc/html/latest/userspace-api/seccomp_filter.html).
