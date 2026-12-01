# 고정 TRAIN V5 메타데이터 리더

`run-lab-dfine-train-audited.py`는 동결된 TRAIN V5 소스
`1462272b3f213ef49d8da08b855b55b7f66cdc05d66167c274e95395a99f75c5`를
검증한 바이트에서 실행한다. 원본 파일, GPU guardian `ca1b7c9a…`, 모델,
학습 설정, 바인딩, 자원 한도, 비용 장부와 원래 실패 보고서를 바꾸지 않는다.

변경은 세 가지다. 진행 기록의 파일 식별값은 `progress_file_identity`,
세대 payload의 파일 식별값은 `payload_file_identity`로 분리한다.
소유 guardian의 `ProcessIdentity`를 그대로 보존한다. CPU 복구 후속 승인에서는
원본 보고서의 원시 SHA를 계속 검증하면서 Python 튜플과 JSON 리스트의
차이만 canonical JSON 동등성으로 비교한다. 다른 증거 검사는 그대로다.

원래 생성 리더 SHA는 `05d4e15a…`, 새 리더 SHA는 `6816fd34…`다.
새 보고서는 `audit_reader_profile`에 원 core, auditor, wrapper, 명시적 변경,
생성 리더의 해시를 남긴다. 별도의 canonical 프로필을 wrapper/auditor 동결 후
작성하므로 소스 해시 순환이 없다. 프로필 SHA는 신뢰된 실행자 또는
애플리케이션 등록에서 제공하며 HTTP·모델 출력으로 받지 않는다.

예약 전, 원격 실행 전 기존 전체 source-pin 검사, 분류·발행 전에 프로필을
다시 검증한다. 소스 snapshot에는 wrapper, auditor, 프로필 원시 바이트가
추가된다. 로컬 소스 검사가 실패해도 원래 기본 자원 정리 경로를 막지 않는다.
기본 정리 결과는 기존 방식으로 먼저 보존하고, 분류·체크포인트 승격은 닫힌다.

실행하지 않은 기본 호출은 inert다. root의 실제 이전 controller 종료,
소유 자원 정리와 기존 OS 잠금 해제를 확인한 뒤 다음 명령을 사용할 수 있다.

```powershell
.venv/Scripts/python.exe tools/run-lab-dfine-train-audited.py --execute --continue-until-complete --audit-reader-profile-sha256 <동결된-프로필-SHA>
```

새 wrapper는 active GPU/CPU UUID를 채택하거나 중단하지 않는다. 성공한 기존
CPU 복구와 이미 예약된 후속 의도를 그대로 재검증해서 사용한다. CPU 복구를
재실행하거나 실패·비용을 초기화하지 않는다. `--audit-only`는 제공하지 않는다.

과거 **정상 deadline 뒤 리더만 실패한 보고서**의 재분류·장부 승계는 아직
연결하지 않았다. 별도 derivative 증명 계약이 있어도 frozen guardian의 정상
predecessor 승인으로 위장할 수 없다. 이 경우 원본과 실패 행을 보존한 채
계속 중단한다. 현재 실제 known-pressure→검증된 CPU 복구 경로에는 이 제한이
적용되지 않는다. 단순 로컬 종료는 원격 정리 증명이 아니다.

검사는 소스·순수 fixture 범위다. 전체 생성 artifact 리더에서 작은 실제
payload/sidecar/commit/pointer와 progress 파일을 읽고 마지막 guardian 확인까지
검사한다. UID·kernel·NVML은 명시적인 시험용 fixture다. 실제 4cc CPU 보고서와
원본 90bd raw 증거를 로컬에서 다시 검증하고, 복사한 장부·SQLite와 fake SSH로
전체 main 업로드 경계를 확인했다. 새로운 ML·GPU·SSH 실행을 하지 않았다.
