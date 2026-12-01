# V3 수치 계약 fit 클라이언트

`tools/run-lab-dfine-fit-v3.py`는 고정 클라이언트20a에서 분리한 새 경로다. 기본 호출은 접속·자격증명·모델·GPU·보고서 생성을 하지 않는다. 원래 fit·진단 클라이언트와 워커83ad·6f86, 실패 기록을 수정하지 않는다.

실행 전에 원본701개 자산·픽셀 수정5개 파일·새 수치 수정5개 파일의 실제 소유 CPU SHA 검증과 외부 정리 영수증이 필요하다. 새 root는 `/tmp/mnc-harness-1015/assets/dfine-numerics-v4`, 계획 SHA는4aac3699…, helper는c5ff59d1…, 워커는6f86ba1a…다.5개 파일·73,401바이트와 실제 게시 root 영수증 SHA를 고정한다. 게시 영수증 SHA가 아직 등록되지 않았거나 성공 원본 UUID 보고서와 포인터가 다르면 접속 전에 멈춘다. 원래 TRAIN542 manifest·settings·공식 소스·COCO 가중치 root는 v2를 유지한다.

이전14f 진단의 원래 `worker_cleanup_verified=False`와 전체 cleanup False를 보존한다. 별도 SHA 고정 외부 quiescence 증거 f76a9a65…가 원본 보고서5b78eea9… 및 auditor328a481c…와 연결돼야 한다. 원래 worker/guardian의 UID·PID·시작 시각을 묶은 신원, 비활성 unit·빈 cgroup·프로세스 소멸·완전한 실제 NVML의 두 관찰을 다시 검사한다. 이 증거는 자원이 사라졌음을 증명하며 fit 성공이나 런타임 전체 사후 해시를 대신하지 않는다. aa24·2f·14f 실패의 원본 SHA와 각각81.40·82.80·80.27초 비용도 새 보고서에 연결한다.

부모 검토 후 실행하는 명령은 다음 하나다. 에이전트는 실제 실행하지 않았다.

```powershell
.\.venv\Scripts\python.exe -B tools/run-lab-dfine-fit-v3.py --execute
```

정책은 기존 guard3a7의 `shared_fit_probe`300초, lease15초, allocator12,000MiB·fraction0.25·context1,024MiB·reserve16GiB, CPU4·RAM8GiB·swap0·nice19다. 새 NVML headroom 사전 검사와 자기 작업 우선 중단, 정확한 자기 unit 종료·GPU/자식/guardian 소멸 검증을 유지한다. 임의 entrypoint·데이터·resume·precision 인자는 없다.

종료 후 자기 UUID의 checkpoint를 기존 최대1GiB raw reader로 검증하고, `numeric-diagnostics.json` 최대256KiB와 `failure-details.json` 최대32KiB를 항상 읽는다. 모델이나 checkpoint를 deserialize하지 않는다. fit 성공은 기존 정상/불량 loss·optimizer update1·discard checkpoint roundtrip·전체 runtime 전후 검증·외부 정리와 새 수치 영수증을 모두 요구한다.

수치 영수증의 raw SHA가 실제 fit receipt와 일치해야 한다. precision은 `model_amp_fp16_loss_explicit_fp32_v1`, phase는 `probe_completed`, label은 정확히 negative/positive다. 두 loss map은 fit receipt와 같아야 하며 합도 유한하고 일치해야 한다. 세 gradient phase는 negative scaled, positive scaled, unscale 직후 순서다. 각각 NaN·양/음 Inf count0, 유한한 최대값·FP64 norm, 실제 gradient 변경 False여야 한다. 초기 scale65536, 성공 step1·exposure2·자동 retry0·비유한 loss 치환 False를 요구한다. 실패 상세가 있으면 성공으로 인정하지 않는다.

수치 검증은 기존 checkpoint·runtime 검증을 대체하지 않는다. 본학습 재입장도 `fit_result_verified`와 `numeric_result_verified`를 모두 호출하고, 실제 numeric 영수증 경로와 SHA를 readonly pin으로 추가해야 한다. fit 성공은 개발 recall95%·FPR2% 또는 공장 제품군 적합성의 달성이 아니다.

실제 CPU staging UUID `00000000-0000-4000-8000-d119567854c6`가 성공했고, 원본 UUID 보고서·외부 정리·게시 root 영수증 SHA `38ed594da57b22c0a10e368b58a23295e794e8a3477913fffe813f6cafffc80a`를 클라이언트에 고정했다.

V3 전용37개와 고정 v2·진단 검사까지88개 로컬 검사가 통과했다. 실제 원본 실패·외부 정리·CPU staging 증거는 로컬 JSON/SHA로만 확인했다. SSH·Torch/model import·학습·GPU 실행은 없었다.
