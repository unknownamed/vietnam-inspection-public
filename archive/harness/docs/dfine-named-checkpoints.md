# 고정 epoch checkpoint 바이트 검증

새 `dfine_named_checkpoints.py`와 `verify-dfine-named-checkpoints.py`는 epoch10·20·40 checkpoint의 독립 원본 바이트와 학습 계보를 검증한다. 기본 helper 호출은 inert다. 모델·Torch/package import, 역직렬화, CUDA context, SSH, 재학습·재개를 수행하지 않는다. 기존 학습·평가·CPU 실행 도구를 수정하지 않았다.

이 첫 버전은 frozen TRAIN 부모64944abc / guardian6554d372 / worker1f2f785b / FP32 assets.v5 프로필만 허용한다. 완료된 `qa-output/dfine-lab-training-v3/runs/<identity>/run.json`의 실제 원본 바이트와 모든 chunk report 원본 SHA를 보존한 bundle을 사용한다. run ledger는 complete·active UUID 없음, chunk 번호·run ID·binding·runtime·actual typed NVML cleanup·guardian의 GPU 종료 뒤 runtime 전체 검증·durable 재개 계보가 모두 일치해야 한다. 원래 TRAIN542·source·COCO·precision8필드를 유지한다. 현재 pressure-stopped chunk는 이 계약을 통과하지 못한다. 새 recovery guardian/parent는 별도 검토된 프로필이 필요하다.

각 epoch의 저장 위치는 `initial_resume.updates < epoch*63 <= durable.updates`인 유일한 chunk UUID에서 찾는다. 최종 UUID에 모든 파일이 있다고 가정하지 않는다. 원본 컨트롤러는 먼저 latest를 저장하고 named 파일을 저장하므로 중단 경계에서 named 파일 또는 sidecar가 없을 수 있다. 이 경우 `missing`과 `named_snapshot_absent_after_clean_chunk`를 기록한다. latest 파일을 대신 쓰거나 snapshot을 재학습하지 않는다. named 비교의 부재는 기존 latest40 평가를 차단하지 않는다.

검증값은 다음과 같다.

| epoch | cursor | updates | committed exposures |
|---|---|---:|---:|
| 10 | epoch10/index0 | 630 | 9,980 |
| 20 | epoch20/index0 | 1,260 | 19,960 |
| 40 | epoch40/index0 | 2,520 | 39,920 |

원격 helper는 새 own UUID CPU job에서만 실행한다. Python3.10.12/-I/-S/-B·UID1015·cwd0700·고정 원본 경로·단일 링크 regular0600·FD/inode/mtime/ctime와 전체 SHA·sidecar 목적 training·같은 binding·precision8·cursor/count를 확인한다. 고정 Python은 root 소유·group/world 쓰기 금지이며 원래 SHA도 확인한다. named 파일은 각각2GiB 이하, metadata bundle64MiB 이하, sidecar128KiB 이하다. idle I/O를 읽어 확인하고 실제 바이트64MiB/s·SEQUENTIAL/DONTNEED·1MiB chunk·180초 deadline·host reserve16GiB·memory PSI<=0.5를 사용한다. CPU4·nice19·OOM adj1000·RAM8GiB/swap0 private cgroup을 확인하며 자원 압력은 검증을 중단한다.

각 named 파일을 가진 source chunk의 unit 비활성·cgroup 비어 있음·기록된 PID/UID/start의 소멸을 해시 전후 다시 확인한다. 다른 프로세스를 종료하거나 조작하지 않는다. 기록 원본은 읽기 전용이며 결과는 새 CPU UUID의 `named-checkpoint-inventory.json`에만 게시한다. 파일이 바뀌거나 일부 계약이 틀리면 성공 inventory를 게시하지 않는다. 누락 상태는 검증된 파일 상태와 분리한다.

신뢰 부모 사용 순서는 다음과 같다. 실제 원격 실행은 root가 별도 고정 CPU scenario에서 수행한다.

1. `build_lineage_bundle(ledger_path, project)`로 completed 원본 bytes bundle과 plan을 만든다. bundle을 `canonical(bundle)` bytes 그대로 새 job의 `named-checkpoint-lineage.json`에 복사한다.
2. 고정 `lab_guard.py`3a7e2ba6 CPU mode, CPU4/RAM8GiB/swap0/nice19/lease15, 총300초 scope로 helper를 실행한다. helper·contract·복사된 frozen `lab_training_guard_v3.py`6554·bundle·Python을 command readonly pins에 포함한다. `named-checkpoint-contract.py`는 새 계약 module의 정확한 복사본이다.
3. arguments는 `--execute --bundle <ownUUID>/named-checkpoint-lineage.json --bundle-sha256 <canonical bundle SHA> --contract-sha256 <frozen contract SHA> --source-sha256 <frozen helper SHA> --python-sha256 a2f33a6e006989270f4340528eb61f8f97366e00a5d1b602ac8672ea44fc56ae`로 고정한다. 임의 model/source/target 인수를 추가하지 않는다.
4. 성공·실패·중단 모두 parent가 새 unit 비활성·cgroup/own cwd/process/guardian 부재·실제 fresh complete typed NVML·source/input pins를 별도로 검증한다. inventory 원본 bytes를 own private FD로 읽어 `{value,sha256,bytes}`로 `post_exit_audit.named_checkpoint_inventory`에 보존한다. CPU report scenario는 `verify_dfine_named_checkpoints`다.
5. `validate_inventory_evidence(report, plan, expected_helper_sha256=..., expected_contract_sha256=..., guard=...)`가 full CPU recipe/metadata bytes와 실제 외부 정리를 재검증한다. `verified_epochs`만 후속 고정 DEV 비교에 사용할 수 있다. `all_named_epochs_verified=False`를 true로 바꾸지 않는다.

현재38개 로컬 검사는 다중 UUID 계보·원본 SHA·실패/미완료 거부·precision/count·실제 harmless 파일 FD 해시·누락 상태·typed CPU NVML/cleanup 변조를 확인했다. Windows fixture는 raw FD/inode/size를 검사하되 Linux timestamp·fadvise·UID/mode proof를 주장하지 않는다. 프로덕션 Linux 코드는 정확한 timestamp/identity와 실제 native advice를 요구한다. 실제 completed 학습이나 named artifact 검증은 수행하지 않았으며 DEV 목표 달성·공장 적합성을 선언하지 않는다.
