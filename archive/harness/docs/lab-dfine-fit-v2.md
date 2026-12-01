# D-FINE 픽셀 계약 수정 후 호환성 점검

`tools/run-lab-dfine-fit-v2.py`는 부모가 검토 후 실행하는 고정 fit 클라이언트다. 기본 호출은 접속하거나 모델·GPU를 실행하지 않는다. 원본 `run-lab-dfine-fit.py`와 실패 UUID `00000000-0000-4000-8000-a99eb5854997`의 기록·소스는 그대로 보존한다.

이 버전은 decoded RGB SHA의 원본 계약인 ASCII `RGB:<width>x<height>:` 접두부를 포함한 워커 `83ad4bff…`만 사용한다. 원래 이미지·라벨·분할·공식 소스·COCO 가중치를 바꾸지 않는다. 원본701개 자산의 전체 SHA 검증과 새 수정5개 파일의 별도 CPU 검증을 모두 접속 전에 확인한다. 수정 계획은 `5825fabf…`, 검증 helper는 `8828f6de…`다. 원본 실패 helper `d5d20a69…`의 기록도 지우지 않는다.

수정 성공 포인터 `qa-output/dfine-worker-patch/success.json`은 원본 UUID 보고서와 전체 필드 및 `original_report_sha256`이 일치해야 한다. 실제 CPU 작업 `00000000-0000-4000-8000-2a5b54280b89`의 게시 영수증 SHA는 `26dd5d9e104adac8586e2bdc0e6cc45463156497cbfc1ab0da4fde0e3ca7da8d`다. 정확한5개 파일·60,265바이트·원본 자산 영수증·새 워커 SHA, 비활성 unit·자기 프로세스0·완전한 새 NVML·외부 정리를 요구한다. CPU 모드에서도 NVML 누락을 성공으로 처리하지 않는다.

진입점과 `--assets`만 `/tmp/mnc-harness-1015/assets/dfine-pixel-contract-v3`를 사용한다. TRAIN542 manifest와 설정, 공식 소스 및 가중치는 기존 `/tmp/mnc-harness-1015/assets/dfine-train-seed42-v2`에 고정된다. 수정5개 파일과 게시 영수증·owner SHA도 guardian readonly pin에 포함한다. 새 보고서는 `qa-output/dfine-lab-fit-v2/<UUID>.json`에 남기며, 과거 실패 보고서 SHA를 함께 보존한다.

부모 실행 명령은 다음 하나다. 에이전트는 이 명령을 실행하지 않았다.

```powershell
.\.venv\Scripts\python.exe -B tools/run-lab-dfine-fit-v2.py --execute
```

정책과 종료 검증은 고정 원본 fit 클라이언트와 같다. `shared_fit_probe`300초, lease15초, allocator12,000MiB·fraction0.25·context1,024MiB·GPU reserve16GiB, CPU4·RAM8GiB·swap0·nice19를 유지한다. 타인 작업에 영향 가능성이 생기면 우리 작업부터 중단한다. 실제 CUDA 산술·런타임 전체 전후 검증, 정상/불량 crop의 한 번 optimizer step, checkpoint 저장·복구와 전체 외부 정리가 모두 확인되어야 `fit_probe_and_cleanup_verified`다. checkpoint는 `fit_probe_discarded`이며 본학습 재개에 사용할 수 없다. 모델 성능이나 공장 배포 적합성의 근거로 사용하지 않는다.

종료 후 정확한 자기 unit의 비활성 확인, 자기 UUID 안 checkpoint의 최대1GiB raw SHA, sidecar와 fit 영수증 일치, 새 NVML·자기 프로세스·guardian 소멸을 확인한다. raw 읽기는 별도 CPU 보호 안에서 실행한 것으로 주장하지 않으며, 검토된 자체 affinity·nice·idle I/O·64MiB/s·40초 및 호스트 압력 감시 제한을 유지한다. 모델이나 checkpoint를 deserialize하지 않는다. 근거가 없는 모델/GPU 상태와 정리는 결측으로 남긴다.

모델 없는 검사:

```powershell
.\.venv\Scripts\python.exe -B -m pytest -q tests/test_lab_dfine_fit_v2_client.py tests/test_lab_dfine_fit_client.py tests/test_lab_cuda_client.py
```

27개 v2 계약 검사와 기존 검사까지88개가 통과했다. 실제 원본701 검증·수정5개 검증·CUDA 성공 기록은 로컬 JSON/SHA로만 읽었다. SSH·자격증명·모델·GPU를 호출하지 않았다.
