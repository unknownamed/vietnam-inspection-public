# 실패 학습 메타데이터 복구 감사

`tools/audit-lab-dfine-training-metadata.py`는 동결된64944 학습 부모와6554 guardian을
변경하지 않는 별도 읽기 전용 도구다. 기본 호출은 inert다.

```powershell
.venv/Scripts/python.exe tools/audit-lab-dfine-training-metadata.py --audit --job <canonical-UUID>
```

실패 UUID `00000000-0000-4000-8000-5b95028fe82a`의 기존 parent helper source_line124는
`dfine_fit_post_ours_stop_first_host_pressure`다. PSI full avg10이 .5를 넘거나 비유한 값,
MemAvailable이32GiB 미만이면 metadata를 읽기 전에 예외가 발생한다. 기존 parent는 앞서 얻은
cheap cleanup audit를 이 예외 뒤 보고서에 보존하지 않아 cleanup을 unknown으로 남긴다.
이 위치는 worker 자체의 학습 오류를 입증하지 않는다.

부모 실행자가 수행한 별도 basic audit 두 번은 실제 unit inactive·cgroup0·ownedGPU0·
guardian absent·complete proc/NVML을 확인했다. 원본 guard는
`resource_pressure_stop_ours_first`와 `host_memory_pressure`를 기록했다. 원본 실패 보고서의
cleanup unknown을 true로 덮어쓰지 않는다. 이 도구도 기존 장부·비용·보고서를 변경하지 않고
새 감사 디렉터리에 원본 byte SHA와 별도 관찰을 보존한다.

새 helper는 고정 cuda.POST_AUDIT의 작은 guardian/worker/Python/assets/spec pin과 실제
unit·proc·NVML cleanup 관찰을 사용한다. 선택한 source pin 범위는 명시하며 전체 모델·학습
inventory 또는 runtime payload를 다시 검증했다고 주장하지 않는다. unit이 inactive일 때만
training-result512KiB·latest sidecar128KiB·numeric256KiB·failure-details32KiB·postexit512KiB와
최대16개32KiB failure receipt를 private FD로 읽는다. 한 artifact의 누락·변조·비유한 JSON이
다른 artifact와 cleanup 관찰을 지우지 않는다. 압박 측정은 그대로 기록하며 bulk hash는 항상
생략한다. 모델 패키지 import·checkpoint 본문·GPU context·signal·lease 조작은 없다.

메타데이터 읽기 뒤 별도 새 basic audit로 실제 unit·proc·typed NVML을 다시 확인한다.
결과의 `external_cleanup_verified`는 이 새 관찰만 나타낸다. 원본
`original_cleanup_verified`와 `original_state`는 보존한다. 기본 helper15초 alarm·부모20초
timeout·metadata 출력3MiB, 후속 cleanup15초 상한이 있다. 성공·실패 모두 SSH client를 닫는다.

새 artifact는 `qa-output/dfine-training-metadata-audit/JOB/AUDIT_UUID/`에 한 번만 쓴다.
`training_qualification_allowed=false`와 `checkpoint_bytes_reverified=false`를 유지한다.
이 도구는 학습을 재개하거나 duplicate 방지 장부를 초기화하지 않는다. 실제 재개에는 별도
보호된 CPU runtime/checkpoint 재검증과 자원 원인 해소 증빙이 필요하다.

14개 순수 검사는 압박이 높아도 작은 실패 metadata가 보존되는지, 부분 artifact 실패와
unknown 정리 상태가 유지되는지, 후속 fresh cleanup과 SSH 종료, 원본 비용 보존을 확인한다.
작성자는 SSH·ML·GPU 작업을 실행하지 않았다. 실제 원격 감사는 부모 실행자가 수행한다.
