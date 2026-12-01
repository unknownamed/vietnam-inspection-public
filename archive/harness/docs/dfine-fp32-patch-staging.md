# FP32 v5 고정 코드 게시 준비

`tools/stage-dfine-fp32-patch.py`는 c5ff 수치 진단 게시 도구를 보존한 별도 버전이다.
FP32 worker V4, 두 빈 package 파일, 기존 pure geometry, `assets.v5.json`의
5개 파일 75,795바이트만 고정 경로에 게시한다. 원본 TRAIN/DEV 사진·라벨·분할은 복사하거나 바꾸지 않는다.

- worker: `1f2f785b928d8a734cdf3f0a544bc3a1ff40c6478fe30df55f944aa63e4eca5e`
- plan: `42bb81d3a2d6b420087b96f1413ffc053da52d222648fb6843ceeb18bdf97874`
- helper: `bc6096711164b58042da997aee9fac4d529609f42ab8d919d1ee704c851376d9`
- CPU client: `9be6208fda1d3e05112f413b969b083e0156ec00ea4a573f908576a6f7303eb8`
- target: `/tmp/mnc-harness-1015/assets/dfine-fp32-v5`

기본 helper 호출은 inert다. CPU 부모의 새 시나리오는 `--scenario stage_dfine_fp32_patch`이다.
기존 3a7 guardian의 CPU 120초·lease TTL15·4 CPU·8GiB RAM·호스트 압박 보호를 유지한다.
부모는 원본 TRAIN701 전체 SHA 검증 보고서와 게시 영수증 c568을 먼저 검증하고,
검토된 b3 연결·최초 `-I -S -B` 실행·실제 typed NVML 정리 검사를 사용한다.

보호된 private UUID 안의 helper CLI는 다음 순서를 사용한다.

```text
--execute --plan <OWN_UUID>/patch-plan.json
--plan-sha256 42bb81d3a2d6b420087b96f1413ffc053da52d222648fb6843ceeb18bdf97874
--source-sha256 bc6096711164b58042da997aee9fac4d529609f42ab8d919d1ee704c851376d9
```

부모가 plan, 고정26fe helper, `patch-0.bin`부터 `patch-4.bin`을 고정 SHA로 등록한다.
게시 전후 실제 바이트 SHA·UID1015·단일 hardlink·0600 파일·0700 디렉터리·FD identity를
검사한다. root 소유 system Python은 별도 고정 경로·UID0·0755 허용·쓰기 권한 검사와
NOFOLLOW FD 해시로 검증한다. 충돌하거나 모르는 기존 파일과 `.new` 파일은 보존하고 중단한다.

소유 표시는 `.fp32-owner.json`, immutable root 영수증은 `.fp32-receipt.json`,
작업 결과는 `<OWN_UUID>/fp32-patch-result.json`이다. 성공 state는
`dfine_fp32_patch_sha256_verified`이며 purpose는 `full_fp32_model_loss_backward_v5`이다.
작업 결과는 게시 후 `published_receipt_sha256`을 추가하므로 부모는 root 영수증 원문도 독립 수집한다.

부모 post audit 키는 `fp32_patch_result`, `fp32_patch_receipt`,
`fp32_patch_receipt_sha256`이다. 정확 계획·모든 파일 해시·정책·실제 exit0·SSH 종료·
unit 비활성·guardian 및 프로세스 부재·fresh complete NVML의 우리 점유 0이 모두 있어야
`fp32_patch_verified=true`를 만들 수 있다. 원본 UUID 보고서를 보존한 뒤에만
`qa-output/dfine-fp32-patch/success.json`에 전체 보고서와 `original_report_sha256`을 게시한다.
같은 source의 완료와 실패를 다시 실행하지 않으며 audit-only는 원본을 바꾸거나 승격하지 않는다.

로컬 순수 검사 58개, 기존 TRAIN/DEV/이전 패치 포함 289개가 통과했고 skip은 없다.
실제 로컬 5개 payload 해시·파일 게시·FD/alias/소유/변조/충돌·root Python·typed 정리
거절과 기존7a의 14개 검증 함수 AST 보존을 확인했다. Linux OS 사실과 프로세스/NVML은
명시적 fixture이며 이 검사는 실제 SSH, 모델 import, GPU, 학습, 성능 검증을 수행하지 않는다.
실제 게시와 후속 FP32 적합성 검사는 부모의 별도 실행 증거가 필요하다.
