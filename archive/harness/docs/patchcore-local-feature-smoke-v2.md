# 로컬 WDDM 공유 feature smoke V2

V1 parent·probe·실패 원본을 보존한 새 parent다. V1 작업 `00000000-0000-4000-8000-4969747d45c6`는0.765초에 launch 전 거부됐으며 child/모델/GPU를 시작하지 않았다. 원시 보고서 SHA256 `d5b88d4dfc0c7160694528a3dff0eaf21678f40012b663046af7c2fc6884a8d9`와 기존 parent SHA895891을 새 사전 검사에서 확인한다. 실패·비용을 초기화하지 않는다.

Windows WDDM의 `--query-compute-apps`에는 일반 데스크톱의 C+G 프로세스도 나타난다. V2는 **종류가 미확인인 기존 PID 목록**의 공유를 명시적으로 허용한다. 그래픽 전용이라고 추정하지 않으며 개별 PID의 메모리와 시작 identity를 확인했다고 주장하지 않는다. PID inventory 완전성, device 전체 메모리 완전성과 개별 PID 메모리 미확인을 다른 필드로 보존한다. `other_gpu_idle_claimed=False`, 개별 GPU 메모리는 `None`이다. 연구실 정책은 변경하지 않는다.

정확한 명령:

```powershell
.venv/Scripts/python.exe tools/run-patchcore-local-feature-smoke-v2.py --execute
```

V1과 같은 고정4070Ti UUID, 독립14-package runtime, ddae probe, c55d core/31ee worker를 사용한다. source/사진/weights/runtime pins와 FP32·fraction0.30·4GiB Job RAM·CPU affinity4·BELOW_NORMAL·180초·원본 읽기 전용은 유지한다. V1과 같은 OS 잠금을 공유해 다른 smoke parent의 동시 실행을 막는다. 새 실행 payload와 보고서는 각각 `runtime/patchcore-feature-smoke-v2/<UUID>`, `qa-output/patchcore-feature-smoke-v2/<UUID>.json`에 보존한다.

시작 전 두 fresh snapshot의 동일 PID inventory와 free≥6,144MiB를 요구한다. suspended child의 own SID/PID/시작 시각과 private Job handle을 확인한 뒤에만 resume한다. 실행 중 기준 PID가 종료되는 것은 허용한다. **기준 목록과 own PID 이외의 새 GPU PID**, free<4,096MiB, 불완전한 PID/device-memory telemetry가 있으면 우리 Job을 먼저 내린다. 기존 PID를 종료하거나 우선순위를 변경하지 않는다. baseline PID의 재사용·개별 메모리 변화가 모두 구분된다고 주장하지 않으며 device free 감시를 함께 유지한다.

성공·실패·timeout·중단 모두 private Job active-process0과 fresh GPU own PID 부재를 확인한다. PID 조회 실패는 미확인으로 남기며 feature 성공만으로 정리를 성공 처리하지 않는다. CLI는 `overall_verified=True`일 때만 exit0, 실패·미확인은 exit1이다. 같은 probe가 산출하는 유한한1600×1024 특징2개와 반복 SHA는 **공유 중 특징 호환성 검사**이며 detection·모델 성능·확률·factory qualification이 아니다.

순수 검사28개는 안정된 WDDM baseline 허용, 새 PID/압력/unknown 거부, 실제 main의 fake private Job staging·monitor·cleanup, 원본 실패 pin, CLI 비정상 종료를 포함한다. 기존26개 알고리즘 검사와14개 V1 smoke 검사까지 합계68개가 통과했다. agent는 Torch/모델/GPU/SSH를 실행하지 않았다. 실제 V2 실행은 root가 별도 검토 후 담당한다.
