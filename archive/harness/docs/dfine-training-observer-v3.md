# TRAIN 읽기 전용 관찰 V3

`tools/check-lab-dfine-training-status-v3.py`는 runtime-v6 프로필을 사용하는 같은 TRAIN 원장의 활성 작업만 관찰한다. 새 guardian의 실제 물리 경로와 SHA를 확인하며, 이전 observer V2와 동결 원격 관찰 코드는 변경하지 않는다.

기본 실행은 연결하지 않는다. 실제 관찰은 root가 다음 명령으로 수행한다.

```powershell
.venv/Scripts/python.exe tools/check-lab-dfine-training-status-v3.py --observe
```

`--job <UUID>`를 지정하면 현재 원장의 활성 UUID와 같아야 한다. 원장·TRAIN 보고서·프로필이 다르거나 읽는 중 바뀌면 관찰을 거부한다. TRAIN 원장의 잠금, 예약, 갱신이나 작업 채택을 수행하지 않는다.

확인 범위는 해당 unit의 UID·시작 시각·작업 디렉터리·프로세스 그룹·cgroup과 커널 제한, 현재 자원, 제한된 진행 기록이다. 확인되지 않은 값은 결측으로 유지한다. 출력은 16KiB 이하이며 원시 입력 목록이나 사진 식별자를 포함하지 않는다.

관찰 결과와 프로필 근거는 `qa-output/dfine-lab-training-status-v3/<작업 UUID>/<관찰 UUID>/`에 별도로 저장한다. 기존 학습 보고서와 원장은 수정하지 않는다. 원격 연결은 성공·실패 모두 닫는다.

이 도구는 lease 갱신, 신호 전송, 작업 종료, 모델 호출, GPU 컨텍스트 생성, 체크포인트 payload 읽기를 하지 않는다. 진행 기록의 업데이트 수를 재개 가능한 체크포인트로 승격하지 않으며 모델·체크포인트·성능을 자격 검증하지 않는다.

검사는 실제 새 TRAIN 보고서의 개인 복사본, 고정 소스 검증, 명시적인 가짜 연결을 사용한다. 실제 SSH·ML·GPU·WSL 실행 검사는 포함하지 않는다.
