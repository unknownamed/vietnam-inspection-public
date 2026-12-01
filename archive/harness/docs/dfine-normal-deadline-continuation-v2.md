# D-FINE 정상 종료 후속 프로필 V2

이 프로필은 같은 학습 run `00000000-0000-4000-8000-9b15371571e9`를 이어간다. 기존 V5 core `1462272b…`, guardian `ca1b7c9a…`, runtime verifier `0664eb24…`, A5 모델 코드와 원시 보고서는 변경하지 않는다.

새 파일은 다음 세 개다.

- `profiles/dfine-runtime-v6/mnc_harness/lab_training_guard_v5.py`: 실제 물리 소스가 새 artifact임을 기록하며, 원격 wire basename만 `lab_training_guard_v5.py`로 유지한다. 0664의 resource, lease, ownership, reap, cleanup, `.5s` 감시 한도, 모델 종료 후 CPU runtime 감사와 180초 예약 구간은 동일하다. 추가 변경은 명시적인 정상 deadline 복구 승인·claim 연결이다.
- `mnc_harness/dfine_deadline_continuation.py`: 별도 증거·프로필 검증과 원래 세 행 및 비용 보존 검증이다. import나 검증만으로 SSH, 작업 예약 또는 장부 쓰기를 하지 않는다.
- `tools/run-lab-dfine-train-audited-v2.py`: 검증된 프로필을 주입하는 trusted wrapper다. 원래 generated reader의 두 지역 이름 수정과 JSON list/tuple 동등성 수정은 검토된 기존 reader를 그대로 사용한다. 기존 active GPU/CPU 작업의 채택과 과거 보고서 덮어쓰기를 거부한다.

`configs/dfine-training-runtime-v6.json`은 core, reader, wrapper, helper, 새 guardian의 실제 경로·SHA와 별도 CPU/metadata 증거를 묶는 순환 없는 등록 파일이다. HTTP나 모델이 이 등록을 만들지 않는다. 기존 resource CPU parent의 코드 `067b…`는 변경하지 않고, trusted namespace의 `TRAIN_GUARD` 파일 경로를 이 프로필의 실제 물리 소스로 명시적으로 등록한다. 이 mapping도 프로필과 source snapshot에 남긴다.

첫 후속 작업은 d5fa 원본 `17bd6fb6…`의 정상 `worker_timeout`을 원인으로 사용한다. 원본 postexit audit가 실패했다는 사실을 유지하며, 자원 압력으로 바꾸지 않는다. 별도 보호 CPU 작업 81da의 실제 원시 보고서 `acc015d7…`와 `cf148…` 검증자로 whole runtime 및 정확한 immutable generation을 재검증한다. 허용 resume는 **378 updates / 5988 exposures / epoch 6 index 0 / payload SHA `6abe8cf2…`**다. journal의 392 updates는 채택하지 않는다.

실제 metadata probe `66bc4ca9…`는 cooperative prefix와 `.5s` 감시의 짧은 실행 증거다. 전체 runtime·체크포인트 검증을 대신하지 않는다. 원본 d5fa approval `5b172eac…`와 claim `2f434d1a…`를 readonly pin으로 검증하고, active 원격 claim이 그 immutable 원본과 같을 때만 새 claim을 덧붙인다.

장부는 원래 세 attempt 행·시간·실패·migration·pressure workflow를 보존한다. 새 `normal_deadline_recoveries` 링크에 실제 CPU 비용 455.6855266초와 원본 GPU 비용이 별도 attempt에 있다는 사실을 남긴다. 이후 재시작은 이 링크 전체를 다시 검증한다. 후속 chunk는 원래 normal deadline 연속 실행과 known-pressure CPU 복구 흐름을 사용한다. 미확인 cleanup·무결성·모델 실패는 계속 hold다.

기본 CLI는 inert다. Root가 실제 실행 권한과 단독 소유 상태를 확인한 뒤 사용하는 명령은 다음과 같다.

```powershell
.venv/Scripts/python.exe tools/run-lab-dfine-train-audited-v2.py --execute --continue-until-complete --runtime-profile-sha256 7c1b08c38453200510997c5cbb452320b6b68f14892207120e86744ef573df3e
```

이는 학습 재개 자격이다. 성능 목표 통과, DEV 평가 완료, 공장 자격 또는 운영 배포 자격을 뜻하지 않는다. 기존 frozen latest/named DEV와 bridge는 old guardian/profile을 고정하므로, 새 정상 보고서에 대한 별도 명시적 source-profile 등록이 후속 과제다.

검증은 실제 보존된 81da·17bd·66bc·4cc 증거를 읽는 순수 검사다. 가짜 SSH의 setup/dispatch 두 경계, 모든 readonly upload pin, 실제 compiled guardian의 전체 승인 경로, 원본 approval/claim의 exact SHA 재구성, 장부 불변성과 비용 변조 거부를 확인했다. 모델 import, 원격 접속 또는 GPU 실행은 수행하지 않았다.
