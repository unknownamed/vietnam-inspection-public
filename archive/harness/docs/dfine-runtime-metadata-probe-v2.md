# CPU 메타데이터 진단 V2

첫 진단 `91060996...`는 exit 1·외부 정리 확인으로 끝났고 원보고서 SHA `a0bdf07b...`를 보존한다. 원래 manifest prefix 처리 시간 0.552초는 실제 관찰이다. 새 prefix는 첫 control 조회에서 `CalledProcessError`가 발생해 시작하지 못했다. `3aa7...`의 최소 worker 환경은 사용자 버스 주소를 포함하지 않는다. 실패 영수증에는 stderr가 없으므로 다른 systemctl 오류 가능성을 배제하지 않는다.

새 worker는 `/run`, `/run/user`의 root 소유·비쓰기 권한, `/run/user/1015`의 UID 1015·0700, 같은 소유의 실제 bus socket을 확인한다. 이후 `XDG_RUNTIME_DIR=/run/user/1015`와 `DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/1015/bus` 두 항목만 지정한다. 명령은 기존 고정 `systemctl --user show`다. 실패한 읽기 시간도 finally에서 남기며, 반환 코드·검토된 함수·행·단계만 기록한다. argv, 출력, 환경, 예외 원문은 기록하지 않는다.

CPU 45초·RAM 8GiB·swap 0·affinity 4·nice 19·OOM 1000·lease 5초·host reserve 32GiB, 기존 source SHA·같은 TRAIN 잠금·정리 검증·0.5초 감시 제한은 유지한다. 설치 payload·체크포인트·Torch·모델·CUDA context를 사용하지 않는다. 기본 실행은 비활성이다. Root의 다른 CPU 검증과 직렬로 실행하며, 원래 실패나 TRAIN 상태를 재분류하지 않는다.

```powershell
.venv/Scripts/python.exe tools/run-lab-runtime-metadata-probe-v2.py --execute
```

순수 53개 통과(V2 42개와 V6 11개), 독립 peer 동일 결과. 실제 새 prefix 통과 증거는 아직 없다. 성공해도 전체 런타임 byte 검증이나 학습 자격을 의미하지 않는다.
