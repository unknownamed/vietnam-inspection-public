# 수치 계산 수정 번들 CPU 게시

새 `tools/stage-dfine-numerics-patch.py`는 기존8828 helper의 독립 버전이다. 고정 source SHA는 `c5ff59d1d3408940a12104da229cfacf06eee2a73cc73b89bd88c41201181b01`이다. 기존 helper·worker·TRAIN701·DEV175·실제 실행 보고서와 snapshot은 수정하지 않는다. 이 구현 과정에서는 SSH·ML·GPU를 실행하지 않았다.

계획은 `runtime/dfine-development/numerics-v4/patch-plan.json`, SHA `4aac369904269c2f44965ca8d581f4c8ac8ac0f1f0ab203c8c669f3a51a82fdd`다. 목적은 `official_loss_precision_and_gradient_diagnostics_v4`, root는 `/tmp/mnc-harness-1015/assets/dfine-numerics-v4`다. 5파일·73,401바이트이며 worker는 `6f86ba1a43ef5f06f7558c8a1b4002b1297fc54eaf24ca1e1ab1caae285a1045`다. 원격 worker 이름은 `dfine_worker.py`, 설정 파일은 `assets.v4.json`이다.

기본 호출은 inert다. 부모의 고정 CPU unit이 다음 인자만 전달한다.

```text
stage-dfine-numerics-patch.py --execute
  --plan OWN_UUID/patch-plan.json
  --plan-sha256 4aac369904269c2f44965ca8d581f4c8ac8ac0f1f0ab203c8c669f3a51a82fdd
  --source-sha256 c5ff59d1d3408940a12104da229cfacf06eee2a73cc73b89bd88c41201181b01
```

고정26fe primitives, root 소유 CPython3.10의 a2f SHA, UID1015·private700/600·단일 링크·FD identity·`-I -S -B` 시작·affinity/nice/OOM 제한을 확인한다. 시스템 Python은 UID0의 쓰기 제한을 별도로 확인하며 private UID1015 규칙에 섞지 않는다. 원본 TRAIN701의 실제 receipt SHA `c5685ea2756167fbeb47cf10952f7841d28620f7467bb3df906ce8fdfcf307c6`를 읽기 전용으로 고정한다. 이미지·원본 라벨·분할은 복사하거나 변경하지 않는다.

`.numerics-owner.json`과5파일은 exclusive 임시 파일·hardlink publication·전체 byte SHA로 게시한다. unknown 파일과 충돌 receipt는 보존하고 실패한다. root receipt는 `.numerics-receipt.json`, job result는 `OWN_UUID/numerics-patch-result.json`이다. 성공 state는 `dfine_numerics_patch_sha256_verified`이며 `published_receipt_sha256`은 원 receipt 게시 후 job result에만 추가한다.

CPU client SHA는 `7a381e802b3ad52673738e3126ee76855db020efde57114f2773ddd0eeeb34da`다. CLI는 `tools/check-lab-guardian.py --scenario stage_dfine_numerics_patch`이며 CPU120초·TTL15초를 사용한다. 기존 실제 TRAIN 전송·전체 검증을 먼저 확인하고 plan·26fe helper·5payload만 staging한다. 8개의 readonly pin에는 원본 TRAIN receipt도 포함된다. metadata를 읽은 뒤 검토된 b3 protocol로 fresh typed NVML·proc/unit·source 정리를 확인한다.

부모 필드는 `numerics_patch_result`, `numerics_patch_receipt`, `numerics_patch_receipt_sha256`이며 flag는 `numerics_patch_verified`다. 실제 exit0·정확한 source/plan/worker/파일·CPU policy·typed 정리·SSH 종료가 모두 맞아야 `qa-output/dfine-numerics-patch/success.json`에 원 UUID 보고서와 `original_report_sha256`을 게시한다. 동일 source의 성공·실패는 다시 실행하지 않는다. audit-only는 별도 파일에만 기록하며 원 보고서나 기존 성공을 바꾸지 않는다.

helper31개와 부모 gate26개, 기존 DEV57개·TRAIN67개·patch50개 총231개 합성 검사가 통과했다. 실제 로컬5payload의 bytes/SHA·exclusive 게시·원본 자산 보존·root0755 Python FD를 확인했다. 이전 실제37fea snapshot의 DEV 및 TRAIN handler10개는 AST가 동일하다. 이 검사는 원격 실제 게시 성공이나 모델 fit·성능 증거를 대신하지 않는다.
