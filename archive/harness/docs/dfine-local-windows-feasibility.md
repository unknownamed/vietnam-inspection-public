# D-FINE 로컬 Windows 경로 검토

소스·배포 메타데이터만 확인했다. Torch import, 모델 실행, 설치, 연구실 접속은 하지 않았다. 실행 등록은 닫혀 있다.

현재 `runtime/environments/patchcore-cuda-cp312-v1`은 Torch 2.9.1+cu128·TorchVision 0.24.1+cu128을 보유한다. 연구실과 이 두 버전은 같지만 Python은 3.12.14 대 3.10이며 SciPy도 1.18.1 대 1.15.3이다. 이 동결 환경은 수정하지 않는다. 공식 소스·COCO 가중치·TRAIN 701개 파일은 로컬에 존재한다.

즉시 실행을 막는 경계는 두 가지다. A5 worker의 `_runtime_environment`는 Linux UID/PGID·`/proc`·cgroup을 필수로 검사한다. 공식 `src`의 eager import는 현재 로컬 환경에 없는 PyYAML·tensorboard·faster-coco-eval·calflops와 그 의존성을 가져온다. calflops는 transformers/accelerate까지 이어진다. Windows CP312 wheel과 전체 잠금 목록은 아직 검증하지 않았다. HGNetV2 경로에 필요 없는 timm은 함수 안에서 지연 import된다.

최소 이식은 새 독립 환경과 고정 Windows frontend다. 기존 WindowsJob의 실행 전 할당, SID·생성 시각·전체 Job 구성원 증거, CPU 4개·RAM 8GiB·낮은 우선순위·종료 후 점유 확인을 재사용한다. 새 profile은 allocator 상한 6GiB, GPU 여유 최소 4GiB, 호스트 여유 최소 4GiB를 요구한다. allocator 외 CUDA 메모리도 있어 실제 여유가 먼저 부족하면 우리 작업을 중단한다. WindowsJob을 파일·네트워크 격리로 표현하지 않는다.

worker의 Linux 자원 검증과 import 직후 allocator 설정만 별도 구현하고 모델·loss·optimizer·FP32·기하·generation publication 함수 AST가 A5와 같은지 검사한다. 새 환경에서 COCO로 한 단계 fit을 먼저 검증한다. 연구실의 관측 메모리만으로 Windows fit 성공이나 처리 속도를 보장하지 않는다.

450 상태는 보호 CPU의 실제 qualification 후에만 가져온다. payload·pointer·commit·sidecar·전체 읽기 closure를 함께 보존하고, 별도 소유 복사본에서 새 runtime binding으로 명시적 이행한다. model/optimizer/cursor/횟수/RNG의 보존을 검사하며 호환 실패 시 seed 초기화로 우회하지 않는다. 이는 같은 데이터·학습 계보를 잇는 새 backend 분기이며 원 연구실 run·실패·비용·원본 가중치는 바꾸지 않는다. 비트 단위 동일성은 주장하지 않는다.

근거: `qa-output/dfine-local-windows-feasibility.json`. 실제 학습·재개·성능 검증은 모두 미실행이다.
