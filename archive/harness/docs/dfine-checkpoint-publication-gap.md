# 체크포인트 파일과 sidecar의 게시 간격

동결 worker `dfine_worker_v4.py` SHA `1f2f785b928d8a734cdf3f0a544bc3a1ff40c6478fe30df55f944aa63e4eca5e`의 `_save_checkpoint`는 다음 순서로 게시한다.

1. UUID 임시 파일에 전체 상태를 저장하고 flush·fsync한다.
2. 임시 파일로 기존 `latest.pth`를 교체한다.
3. 교체된 파일의 SHA를 읽는다.
4. 다른 UUID 임시 파일에 sidecar를 쓰고 fsync한 뒤 `latest.receipt.json`을 교체한다.

각 파일의 교체는 원자적이지만 두 파일이 함께 교체되는 것은 아니다. 2번 뒤 4번 전에 강제 종료되면 새 payload와 이전 sidecar가 남을 수 있다. 이전 payload 백업과 rollback은 없다. SIGTERM 처리기는 중단 플래그만 설정하고, guardian의 자원 압력 중단은 약 0.5초 뒤 강제 종료할 수 있다. 중단 시 부분 gradient는 버리지만 현재 상태를 추가 저장하지 않는다. 정상 저장은 50 update 간격과 epoch 종료 때다.

실제 보호 CPU2 작업 `00000000-0000-4000-8000-724b3dbd997a`는 `checkpoint_payload` 단계의 `training_recovery_checkpoint_payload_sha256_changed`로 실패했다. 앞서 소유·파일 형식·링크 수·모드·크기 조건을 검사했고, 파일 변화는 별도 FD 오류로 처리하므로 해당 경로는 선언된 `00ccc…`와 실제 파일 SHA의 불일치를 뜻한다. helper는 실제 SHA를 결과로 보존하지 않았다. sidecar의 update50·exposure800·cursor0/800은 실제 payload와 일치한다고 검증되지 않았다. 원본 sidecar와 실패 보고서는 변경하지 않는다.

이 게시 간격이 실제 불일치의 원인이었다고 확정할 수는 없다. 새 테스트 `test_dfine_checkpoint_publication_contract.py`는 모델을 불러오지 않는 가짜 Torch와 실제 동결 저장 함수를 사용한다. payload 교체 뒤의 중단은 가상의 새63 payload와 이전50 sidecar를 남기며 restore는 이를 거부한다. 교체 전 중단은 이전 쌍을 보존한다. 이 결과는 소스의 취약한 게시 구간을 입증하고, 실제 파일의 update63을 입증하지 않는다.

복구는 실제 전체 파일 SHA와 내부 상태를 별도 보호 CPU 검증으로 확인하거나 유효한 다른 저장 쌍을 확인해야 한다. 원본 sidecar를 새 SHA로 덮어쓰지 않는다. CPU의 제한된 `weights_only=True`, `map_location='cpu'` 검사가 사용된다면 원본 상태의 binding·settings·cursor·optimizer·RNG·FP32 선언을 검사하고, 실제 바이트 SHA에 묶인 별도 증거를 게시해야 한다. 공식 decoder의 `anchors`에는 `valid_mask=False`인 행을 위한 의도된 `+Inf`가 있으므로, 해당 고정 buffer 관계를 명시적으로 검증해야 한다. 이를 학습 가능한 파라미터나 optimizer의 비정상 값 허용으로 확대하지 않는다.

후속 저장 구현은 payload와 sidecar를 세대별 불변 경로로 게시한 뒤, 작은 commit pointer 하나를 마지막에 원자적으로 교체하는 구조가 적합하다. 게시된 payload 경로는 덮어쓰지 않아야 한다. 유효한 이전 세대와 고정 epoch 저장을 제한된 개수로 유지하고, 소유가 검증된 이전 세대만 정리한다. 기존 학습 run과 실패·비용·노출 장부를 유지한다. 현재 V5 재개 초안은 정확한 기존50 검증을 계속 요구하므로 이 실패를 통과시키지 않는다.
