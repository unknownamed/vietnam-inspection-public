# Windows D-FINE 고정 DEV 경로

새 경로는 `tools/run-dfine-windows-dev.py`,
`mnc_harness/adapters/dfine_windows_prediction_worker.py`,
`mnc_harness/dfine_windows_evaluation.py`다. 기존 동결된 A5, LAB 실행기,
평가 함수, 정답과 분할은 수정하지 않는다. 현재 등록 SHA는 `None`이다.
실험 실행 승인의 부재가 아니라, 별도 프로필의 구현·소스 검토·실행 자격
검증 전 상태다. 실제 모델·GPU·SSH 실행은 하지 않았다.

기존 `tools/run-lab-dfine-dev-v5.py`는 SSH/systemd와 Linux TRAIN·UID·cgroup
증거를 요구한다. `dfine_evaluation.evaluate_dfine_batches`의 실행 증거도
Linux 전용이므로 Windows SID를 UID로 바꾸거나 가짜 unit/cgroup 정보를
채우지 않는다. 새 경로는 실제 Windows Job/SID/PID 생성 시각 증거를
별도로 검증한 뒤 동결된 c1의 예측 변환·NMS·공통 지표 함수만 호출한다.

등록 전에는 실제 Windows TRAIN activation의 `validate_success`가 검증한
최종 보고서와 같은 장부의 완료 상태가 필요하다. cursor `(40,0)`, 2,520
updates, 39,920 exposures인 원본 immutable generation을 사용한다. fit의
폐기용 checkpoint나 451-update capability는 평가 모델이 될 수 없다.
pointer/commit/sidecar·payload SHA와 새 Windows binding을 그대로 보존한다.

175개 원 DEV 사진은 부모에서 opaque 이름으로 준비한다. 모델에는 사진
바이트·픽셀 핀과 원래 크기만 전달하고 정답은 보내지 않는다. 실행은
정확히 7개 청크 × 25장이다. 25장 결과로 전체 성능을 추정하지 않는다.
순번·중복·누락·원본 멤버를 검사해 175장 전체가 완료된 뒤에만 같은
clean157을 파생한다. 분모 53/122/93과 35/122/59는 그대로다.

A5 `predict` 코드 객체, FP32 모델·손실 정책, 1024/stride512 타일과 원본
좌표 복원은 유지한다. image threshold 0.3, region threshold 0.1,
score floor 0.005, NMS 0.5, native100/common5도 고정한다. 정밀도 부가
8필드를 검증한 projection만 채점하며 원시 JSON과 SHA는 남긴다.
점수는 보정 확률이 아니고 confidence는 `None`이다. subtype은 만들지
않으며 source class 0 `surface_defect`를 유지한다.

새 Windows bootstrap은 기존 Publication과 `TorchLoadProxy`를 사용해
등록된 generation만 FD 기반 `weights_only=True`, CPU 로드한다. 사용자
safe globals를 비운 뒤 빈 상태를 검사하며 unsafe fallback은 없다.
환경은 `Files.bind_runtime` 후 `runtime.file_hash=files.runtime_hash`로
검증한다. 등록된 빈 런타임 파일과 양수 크기 checkpoint 읽기는 분리한다.

공통 로컬 GPU mutex와 같은 학습 장부 lock을 잡고, 검토된 Native Job
생성·소유 검증·정리 방식을 새 고정 부모에 옮겨 공용 ParentSampler를 사용한다. GPU 6GiB allocator,
물리 여유 4GiB, Job RAM 8GiB, CPU4/BELOW_NORMAL을 유지한다. 실제 모든
Job 멤버의 SID·생성 시각과 종료 후 GPU 부재가 필요하다. GPU 단계가
완전히 정리된 뒤 별도 CPU Job이 전체 환경·소스·DEV 입력·선택 payload를
감사한다. 성공·실패 비용과 예약 UUID를 보존하고 같은 실패는 자동 재실행하지 않는다.

현재 소스는 shared parent native sampler/heartbeat의 최종 소스 핀 검토와
실제 완료 TRAIN 등록 전까지 실행을 닫는다. 해당 sampler는 Env가 소유한
`dfine_windows_parent_guard.py`를 공유하며 별도 감시 프레임워크를 만들지
않는다. 첫 버전은 latest40만 대상으로 한다. epoch10/20 선택은 해당
이전 청크의 원본 장부·raw report·publication lineage를 별도로 검증해야 한다.

순수 검사:

```
.venv/Scripts/python.exe -B -m pytest -q -p no:cacheprovider tests/test_dfine_windows_evaluation.py
```

고정 등록이 완료된 뒤 Root의 실행 명령은
`.venv/Scripts/python.exe -B tools/run-dfine-windows-dev.py --execute`다.
평가 결과가 목표를 통과하기 전 운영 등록·배포 자격은 생기지 않는다.
