# Legacy checkpoint migration

This is a separate protected CPU copy. It preserves the original failed TRAIN
report, its 553.0418-second cost, stale sidecar and payload. It does not reset the
00000000-0000-4000-8000-9b15371571e9 training run or authorize GPU resume.

The actual V3 inspection attests the legacy payload at 63 optimizer updates,
998 crop exposures and cursor `(epoch=1,index=0)`. The old sidecar still declares
50 updates; it is retained unchanged. The migration plan binds the inspection's
original raw report and separate attestation, plus the successful fresh
transaction-worker fit. Both reviewed fit validators run before any connection.

`run-lab-dfine-checkpoint-migration.py` defaults to inert. Its explicit `--execute`
holds the original training controller's OS lock without editing the ledger.
The server job uses the reviewed CPU guardian: 900-second bound, 15-second lease,
8 GiB memory, zero swap, at most four CPUs, nice 19, OOM score 1000 and a 32 GiB
host reserve. Resource pressure stops our job first. Basic cleanup is retained
even if later metadata collection fails; failure cannot publish a success.

The helper verifies all five transaction source files before the worker's inert
import. It verifies the complete original runtime and source pins before and
after migration. CPU `weights_only` reads and serialization compare typed tensor
bytes, container types, optimizer state, all RNG mappings, settings and counters.
Only `binding.runtime_pins_fingerprint` and the transaction protocol may change.
It neither constructs a model/optimizer nor restores RNG state or creates CUDA.
Hash and serializer I/O use owned descriptors, 64 MiB/s and cache advice, while
independent host-pressure checks continue.

The new UUID receives an immutable generation payload, adjacent receipt, commit
and atomic pointer through frozen worker `a5f637...`. A pre-publication equality
attestation is pinned in the sidecar; the final migration receipt separately pins
the destination and a second CPU reload equality proof. Runtime/cleanup evidence
is required in addition to publication. Partial artifacts never qualify.

The success pointer retains the full original CPU report plus its raw SHA/path.
The next training profile must independently validate that proof, preserve the
same original ledger and perform an explicit remote claim binding migration.
Migration success itself reports `training_resume_authorized=false`.

Verification uses explicit small serializer fixtures, publication fault windows,
raw metadata mutations, actual retained JSON admission checks and fake transport.
These tests execute no SSH, ML, model or GPU workload.

## 실제 실행 확인

2026-10-16 실행 `00000000-0000-4000-8000-14c82b8192d2`은 500.69초에 완료됐다. 원본 보고서 SHA는 `b2619c426a0e430bd817951adc1e1fafc1d1e8f50f85768e4b32d6ac3438cd48`, migration receipt SHA는 `84299fd8005f0af23a1d5b68e6acb6b77765118a6d3107537fa1060e855b7568`이다. 독립 재검증도 동결 부모와 production 보호기의 실제 자료형으로 통과했다.

새 저장본 SHA는 `94bc98b6e583b115b2ac31d8c04a897373d6408c4c5614c44faab38f32163bdd`다. 텐서 3,327개·750,613,844바이트와 컨테이너·스칼라를 포함한 보존 상태 지문 `3903430420898d951da6c17381089060aed5550009946dd7ce2740b64a25250f`가 원본·직렬화 전·CPU 재로드 뒤 모두 일치했다. 갱신 63회·확정 노출 998회·cursor `(1,0)`을 유지했다. 변경은 실행 코드 binding 지문과 저장 프로토콜 두 항목뿐이다.

원래 장부 SHA `6071d03e…`와 과거 실패 보고서는 그대로다. 전체 런타임 검사, 프로세스·GPU 잔여 점유 없음과 SSH 종료를 확인했다. 이 결과는 GPU 학습 재개 승인이나 성능 목표 달성이 아니다. 같은 run의 새 TRAIN 프로파일이 이 증거와 이전 claim을 검증한 뒤 다음 구간을 예약해야 한다.
