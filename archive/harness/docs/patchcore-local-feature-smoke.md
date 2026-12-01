# 로컬 PatchCore 특징 smoke

이 실행기는 모델 성능 평가나 bank 생성이 아니다. 기존 원본을 읽기 전용으로 유지하고 root가 준비한 독립 Windows CUDA 환경을 사용한다. 에이전트의 검사는 stdlib·순수 fixture·메타데이터 검사뿐이며 실제 GPU 실행은 root가 담당한다.

고정 명령은 다음과 같다. `--execute`가 없으면 도움말만 출력한다.

```powershell
.venv/Scripts/python.exe tools/run-patchcore-local-feature-smoke.py --execute
```

runtime은 `runtime/environments/patchcore-cuda-cp312-v1`이다. 14개 패키지의 pinned Windows wheel과 설치된17,158개 고유 파일4,743,630,554B를 root가 검증했다. 실제 manifest SHA는 `895faa7e3e340b936847362658f9bd1ab46c80631108d884a3ff385397279f2a`, Python launcher SHA는 `82264b3fe4248d1ff3564a0296cbb4a266ef968799bd85902ab5eaaf3e17eb62`다. [root 설치 증거](../qa-output/patchcore-local-runtime-install.json)는 모델 import/GPU 사용 증거가 아니다. smoke child는 이 manifest의 **모든 파일을 실제 바이트로 다시 해시**하여 import 전과 계산 후의 일치를 확인한다. source/core/worker/기하 모듈도 별도로 고정한다.

parent가 고정 TRAIN에서 opaque ID가 가장 작은 정상1장과 양성1장을 고른다. 모델에 라벨을 전달하지 않는다. 새 UUID 디렉터리에 사진2장과 작은 고정 source를 복사하고 byte/pixel SHA와 원본 크기를 확인한다. DEV·TEST 사진은 사용하지 않는다. 결과는 두 사진의 FP32 특징1600×1024가 유한한지와 첫 사진 반복의 특징 byte SHA가 일치하는지만 기록한다. 같은 실행 내부의 반복 검사이며 다른 driver 간 bitwise 일치를 주장하지 않는다. detection/TP/FN/FPR/위치·확률·신뢰도를 만들지 않는다.

고정 GPU는 `GPU-00000000-0000-4000-8000-755f55d0b2f8`다. parent는 fresh `nvidia-smi`에서 여유6,144MiB 이상, 다른 compute PID 부재를 확인한다. suspended child를 원본 `process_runner.py`의 **private Windows Job**에 생성하고 SID·PID·시작 FILETIME·Job 소유를 보존한다. 이미 소유가 확인된 handle에만 CPU affinity4/BELOW_NORMAL을 적용하고 다시 읽는다. Job 전체·개별 RAM4,096MiB와180초 제한을 사용한다. 같은 parent의 동시 시작은 OS 파일 잠금으로 막는다.

child는 `-I -S -B`, own empty bytecode/cache/temp/log 경로를 사용한다. `.pth`와 기존 설치 pyc를 실행하지 않는다. Torch/torchvision origin/version, 실제 CUDA UUID를 검사하고 allocator fraction0.30, FP32, deterministic 알고리즘, autocast/TF32 off를 사용한다. CUDA/확장/Inductor/트리톤 캐시도 모두 own UUID 안에 둔다. 원본 weights는 `weights=None` backbone과 `weights_only=True`로 읽으며 다운로드·Torch Hub를 호출하지 않는다. fraction은 caching allocator 제한이며 하드웨어 VRAM 격리라고 주장하지 않는다.

실행 중 global free가4,096MiB 아래이거나 다른 compute PID가 등장하면 우리 private Job을 먼저 내린다. timeout·실패·중단도 동일하다. 종료는 own Job handle만 대상으로 하며 타인 PID를 signal하지 않는다. 항상 실제 Job active-process0과 fresh fixed-GPU own PID 부재를 확인한다. GPU query 실패는 `None`, 잔여 프로세스/소스 변경은 실패이며 feature 성공만으로 cleanup 성공을 만들지 않는다. stderr를 저장하지 않고 finite 오류 코드·단계·상대 source frame만 보존한다.

입력·출력·cache는 `runtime/patchcore-feature-smoke/<UUID>`에, 작은 최종 보고서는 `qa-output/patchcore-feature-smoke/<UUID>.json`에 남는다. 원본 파일을 삭제·변경하거나 재귀 정리하지 않는다. 이 smoke의 성공도 운영 모델 등록이나 성능 목표 달성이 아니다. 전체499 bank/175 DEV 실행기는 별도 reviewed executor와 threshold 출처가 등록될 때만 연결한다.

검사:

```powershell
.venv/Scripts/python.exe -m pytest tests/test_patchcore.py tests/test_patchcore_local_feature_smoke.py -q
```

명시적인 fake Job/GPU fixture로 main의 실제 source/request/manifest 경계, suspended handle 설정, pressure 전 resume 차단, GPU cleanup 미확인 보존을 검사한다. 작은 실제 파일로 runtime FD/hash 변경·경로 탈출을 검사하고 현재 실제17,158-file manifest는 메타데이터만 확인한다. 테스트는 GPU·Torch·모델을 호출하지 않는다.
