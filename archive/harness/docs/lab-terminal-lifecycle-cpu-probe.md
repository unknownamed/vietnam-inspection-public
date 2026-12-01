# 소유 CPU 자식 종료 진단 초안

이 도구는 현재 Linux의 제어된 종료 경계를 관찰한다. 과거 G2 실패의
대상 PID나 원인을 확인하지 않으며 GPU drain, 학습 또는 재개 자격을 부여하지 않는다.
기본 호출은 실행하지 않는다. 검토한 작업자 SHA를 등록한 뒤 Root만 `--execute`로
실행한다. 에이전트는 실제 연구실 실행을 하지 않았다.

새 파일은 `tools/lab-terminal-lifecycle-cpu-probe.py`와
`tools/run-lab-terminal-lifecycle-cpu-probe.py`다. 원본 b190, 3aa,
d0de 및 05f160 진단 함수는 변경하지 않는다.

부모는 기존 d0de의 수송·동일 run 잠금·짧은 lease·정리 방식을 사용한다.
별도 CPU 작업은 최대 45초, lease는 5초다. 기존 CPU/RAM/host/cgroup 보호를
유지하며 기존 원장 08f700의 전후 해시를 확인한다. 성공 판정에는 파일 수집 전후의
서로 다른 두 실제 외부 정리 관찰, SSH 종료와 모든 소유 자식의 종료가 필요하다.
실패 시 기존 정리 결과를 그대로 남긴다. 같은 소스의 중복 실행은 독점 claim으로 차단한다.

작업자는 가벼운 직접 자식 두 개만 만든다. UID·시작 시각·private PGID·cwd·cgroup·
부모 PID를 확인한 후 첫 자식의 실제 Popen을 제어된 main 등록에 넣고,
다른 자식은 main 등록에 넣지 않는다. 두 자식은 부모 소유 파이프의 EOF로 자연 종료한다.
폴링으로 먼저 reap하지 않고 실제 terminal 상태를 기록한 다음,
동결 b190의 `reconcile_retired_member`를 직접 호출한다.

각 후보의 PID, UID/start key, PPID, 상태, cgroup 포함 여부와 등록된 main key를
호출 전후에 기록한다. 실패는 원래 거부 코드로 남긴다. 이후 정확히 소유한 Popen만
wait하고 두 번의 `/proc` 및 cgroup 부재를 확인한다. 진단 관찰 함수 자체는
poll·wait·signal·퇴역 승인을 수행하지 않는다.

이는 전체 production `read_cgroup_evidence`/guardian 루프를 재현하는 시험이 아니다.
GPU 초기화·드라이버 정리·전체 runtime 스캔의 타이밍도 포함하지 않는다.
원본 CPU 보호 guardian이 먼저 종료 경합을 거부하면 최종 결과가 없을 수 있다.
따라서 각 자식의 EOF 전, terminal 관측 후, 동결 함수 호출 직전 사실을 별도 불변
파일로 먼저 기록한다. 부모는 실패해도 최대 6개·파일당 16KiB만 수집하고 원시 SHA와
출처·소유 key·등록 main 연결을 검증한다. 부분 진단은 정리나 퇴역 승인이 아니다.
최종 성공은 6개 기록과 전체 결과가 일치할 때만 인정한다. 실패는 실패로 보존하며
새로운 반복 실행이나 보호 기준 완화의 근거가 되지 않는다.

현재 검사는 명시적인 가짜 프로세스·파일·수송 객체를 사용하는 순수 24건이다.
실제 과거 CPU 프로토콜 영수증 8c5d와 소스의 읽기 전용 재검증은 포함하지만,
그 영수증을 새로운 종료 경계의 실제 관찰로 바꾸지 않는다.
