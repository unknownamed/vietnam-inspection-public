# 중단된 체크포인트 쌍의 별도 검사 계획

실제 CPU2 `00000000-0000-4000-8000-724b3dbd997a`는 `checkpoint_payload` 단계의 전체 SHA 비교에서 실패했다. 원본 보고서 SHA는 `39972d46…`, 비용은 217.81754326820374초이고 외부 정리·SSH 종료는 확인됐다. 실패한 helper는 계산한 본문 SHA를 출력하지 않았으므로 현재 실제 본문 SHA와 내부 업데이트 번호는 미확인이다. 기존 50/800 sidecar와 선언 SHA `00ccc636…`를 통과한 것으로 처리할 수 없다.

고정 worker `1f2f785b…`의 `_save_checkpoint`(554행)는 CPU 상태를 임시 파일에 저장·fsync하고 `latest.pth`를 replace한 **뒤**, 전체 SHA를 읽고 sidecar를 별도로 원자 게시한다. 두 파일은 하나의 트랜잭션이 아니다. SIGTERM 처리기는 stop flag만 설정하며 guardian은 0.5초 뒤에도 살아 있는 자기 worker를 종료할 수 있다. 새 본문·옛 sidecar가 남는 창이 존재한다. 이는 소스로 확인한 가능성이며 실제 실패 원인 확정은 아니다. 종료 분기에서 별도 stop-save는 하지 않는다.

다음 실제 검사는 두 단계로 나눈다.

1. 가벼운 소유 메타데이터 검사: 원래 unit/PID/cgroup/GPU 부재를 먼저 확인한다. private 조상, UID1015·0600·단일 링크·정규 파일의 실제 크기/정체성을 읽고, 고정 이름 패턴의 `.tmp`·`epoch-10/20/40` 쌍만 상한을 두어 나열한다. `progress.jsonl`은 최대 256KiB tail에서 완결된 optimizer commit 수치만 추출한다. 사진·라벨·가중치 내용은 출력하지 않는다. 원본 파일은 변경하지 않는다.
2. 별도 보호 CPU 검사: 새 소스/원본 실패 이력·소유·전체 private Linux 런타임을 검증한 뒤 실제 본문 전체 SHA를 기록한다. `torch.load`는 소유 NOFOLLOW FD에 대해 `weights_only=True`, `map_location='cpu'`, `mmap=False`로만 호출한다. 모델·optimizer 객체 생성, D-FINE 모델 모듈 import, forward/backward, CUDA 초기화, safe-globals 추가, 무제한 pickle fallback을 하지 않는다. 원본 source/binding/settings 및 FP32 메타데이터, cursor·updates·exposures·pending=False, 빈 scaler, RNG 텐서 구조, 모델/optimizer의 CPU 텐서 구조와 유한성, progress commit과의 일관성을 검사한다. 실제 크기와 파일 정체성·SHA 및 런타임을 검사 전후 다시 확인한다.

CPU4·RAM8GiB·swap0·호스트 여유32GiB·PSI≤0.5·원래 lease/ours-first 보호를 유지한다. 큰 SHA 읽기에는 64MiB/s와 소유 FD의 cache advice를 적용하고, tensor 검사는 작은 chunk로 제한한다. 실제 정리 영수증이 있어야 검사 결과를 승인한다. 검사 helper/실행 recipe는 별도 소스 검토·등록 후에만 실행한다.

고정 학습은 epoch당 998노출·63 optimizer updates이며 accumulation16, 마지막 그룹은 6개다. 정상 경계는 `exposures=998*epoch+index`, `updates=63*epoch+ceil(index/16)`으로 검증한다. 따라서 50 이후의 다음 게시가 epoch-end 63/998/cursor1,0일 가능성이 있다. 실제 내부 상태를 읽기 전에 이를 결과로 채우지 않는다. optimizer의 일부 비활성 파라미터는 step이 적을 수 있으므로 모든 step을 일괄 동일값으로 강제하지 않으며, 원본 optimizer/state 구조를 확인해야 한다.

검사가 완전한 새 본문을 확인하더라도 원본 `latest.receipt.json`은 고치지 않는다. 고정 `_restore_checkpoint`는 본문 옆 sidecar를 읽으므로, 재개하려면 새 소유 복사본과 별도 새 attestation sidecar 또는 별도 attestation을 받는 검토된 새 worker/guard 프로파일이 필요하다. 복사는 자기 신규 경로·비덮어쓰기·전체 SHA·16MiB/s 쓰기 상한·디스크 reserve를 지켜야 한다. 원본과 hardlink를 만들어 단일 링크 보호를 깨지 않는다.

새 attestation은 원본 실패, 이전 sidecar와 불일치, 실제 본문 SHA, 내부 상태, 원본 binding/장부/비용, 검사 소스/런타임/정리 증거를 모두 연결한다. 원래 50 sidecar를 유효했던 것으로 바꾸거나 학습을 0부터 조용히 재시작하지 않는다. 전체 구조·optimizer·진행 정합성을 증명하지 못하면 재개를 차단한다. 명명된 이전 쌍은 실제 존재와 완전한 검증이 확인된 경우에만 별도 후보가 된다.
