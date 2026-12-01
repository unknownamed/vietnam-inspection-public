# 학습 진행 상태 관찰

`tools/check-lab-dfine-training-status.py`는 고정 FP32 학습 부모64944와 guardian6554의
정확히 활성 상태인 UUID를 읽는 도구다. 기본 호출은 inert이며 접속·ML import·모델 로드·GPU
context를 시작하지 않는다. 실제 관찰은 실행 담당자가 다음처럼 명시한다.

```powershell
.venv/Scripts/python.exe tools/check-lab-dfine-training-status.py --observe --job <canonical-UUID>
```

관찰 전에 로컬 원본 보고서의 source pin과 `reconstruct_spec` 결과, 동일 model/runtime
binding 장부의 active UUID·run ID·chunk index를 확인한다. 학습 장부에 lock을 걸거나 내용을
바꾸지 않는다. 관찰 도중 정상 chunk가 끝나면 같은 UUID의 상태를 읽은 시점의 기록만 남긴다.
후속 chunk를 자동 선택하거나 학습을 시작·취소·재개하지 않는다.

원격 helper는 고정 Python의 `-I -S -B`로 실행된다. 자신의 CPU affinity 1개·nice19·idle I/O만
설정하고 guardian/spec/worker/assets의 작은 source pin을 확인한다. 모델 패키지나 checkpoint
본문·전체 weight·데이터셋은 읽지 않는다. 12초 alarm과 부모 15초 timeout, 출력 128KiB 상한이
있다. NVML은 실제 라이브러리로 읽으며 CUDA context를 만들지 않는다.

정확한 own unit의 MainPID와 UID·시작 tick·cwd·process group·cgroup, worker-ready 원본과
실제 `/proc` identity를 대조한다. cgroup의 CPU quota 또는 kernel affinity/nice19,
MemoryMax·swap0·OOM1000·KillMode와 runtime 제한을 읽는다. 대상 cgroup의 최대 64개
member만 확인하며 다른 사용자의 cmdline·환경·세션을 수집하지 않는다. 선택 GPU는 실제
free/total/utilization과 우리 process의 집계 메모리·개수만 남긴다. 외부 프로세스는 집계
개수만 남긴다. 관측을 검증하지 못하면 해당 필드는 `null`과 고정 error code로 유지한다.

`training/progress.jsonl`은 마지막 최대 64KiB만 FD로 읽는다. 시작과 끝의 잘린 행은 버리고
완성된 optimizer commit의 cursor·update·committed exposure·loss·peak memory 요약과
꼬리 구간의 crop event 개수만 표시한다. `recorded_crop_events_in_tail`은 전체 학습 입력
횟수가 아니다. 전체 진행은 마지막 optimizer commit의 누적값을 참고한다. 원본 sample ID,
anchor·crop 식별자와 원시 로그는 출력·저장하지 않는다. 아직 로그나 commit이 없으면
미상 상태를 유지한다.

`training/latest.receipt.json`은 최대 128KiB의 atomic metadata만 읽고 raw receipt SHA와
declared checkpoint SHA·cursor·update·exposure, binding/FP32 precision 일치를 요약한다.
checkpoint 파일의 실제 byte hash나 모델 내용은 검증하지 않는다. 모든 관찰에
`advisory_status_only=true`, `checkpoint_bytes_reverified=false`, `qualification_granted=false`를
유지한다. 관찰 결과로 checkpoint·학습 성공·성능·공장 검증을 승인할 수 없다.

각 관찰은 `qa-output/dfine-lab-training-status/JOB/OBSERVATION_UUID/`에 새 파일로 남긴다.
관찰 소스·고정 부모·guardian snapshot과 source pin, 정확한 로컬 보고서/장부의 byte SHA를
남기고 기존 관찰을 덮어쓰지 않는다. 학습 spec의 이미지 inventory와 원본 진행 로그는 복사하지
않는다. 성공·실패 모두 관찰 SSH client를 닫으며 독립 채널만 사용한다. 학습 lease FD,
unit·PID·GPU 상태를 변경하는 명령이나 signal은 없다. 감시와 중단 책임은 기존 학습 guardian에
그대로 있다.

31개 순수 검사는 명시적 fixture만 사용하며 실제 로컬 파일을 이용한 tail 경계·부분행 제거와
익명 집계도 확인한다. 작성자는 SSH·ML·GPU를 실행하지 않았다. 실제 서버 관찰 결과는 별도
원본 관찰 보고서로 확인해야 한다.
