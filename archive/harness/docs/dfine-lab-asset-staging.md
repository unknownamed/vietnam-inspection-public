# D-FINE TRAIN 자산 전송과 보호된 바이트 검증

`tools/upload-dfine-lab-assets.py`는 기본 실행 시 연결하지 않는다. `--execute`만 고정된 연결 도구와 서버를 사용하며, 임의 호스트·명령·원본 경로를 받지 않는다. 성공한 CUDA 산술 작업의 원본 보고서, 전체 런타임 사후 재검증, 종료·잔여 점유 확인이 모두 포함된 `qa-output/lab-cuda-smoke/success.json`이 먼저 필요하다. 이 산술 성공은 검사 모델의 준비나 성능을 뜻하지 않는다.

전송 계획은 `runtime/dfine-development/lab-stage-v2/transfer-plan.json`, SHA256 `f36b5081b38bb1d7a57585194f9a2c06ef6302a0d67503816f7b85ea1ca7c219`이다. TRAIN 542장의 영상과 공식 소스·초기 가중치·검토한 실행 코드 등 701개 파일, 1,931,276,571바이트만 `/tmp/mnc-harness-1015/assets/dfine-train-seed42-v2`에 보낸다. 원본 프로젝트와 분할을 수정하지 않으며 체크포인트를 역직렬화하거나 모델·CUDA를 실행하지 않는다.

전송 전에 로컬 파일의 실제 전체 SHA, 크기, 정상 파일 여부, 하드링크·심볼릭 링크·재분석 지점과 경로 충돌을 확인한다. 원격 디렉터리는 UID 1015, 0700이고 파일은 배타적으로 만든 0600 파일이다. 알 수 없는 기존 파일을 덮어쓰지 않는다. SFTP handle의 UID·정상 파일·0600·초기 크기 0을 첫 쓰기 전에, 최종 크기를 flush 뒤에 확인한다. 부분 파일을 쓴 뒤 자기 inode만 하드링크로 게시하고 알려진 부분 파일 이름만 해제한다. 전송 속도는 매 쓰기 **전에** 최대 256 KiB 청크당 대기하여 8 MiB/s 이하로 제한하고 파이프라인을 끈다. 쓰기 시간 제한은 0.5초다.

매 파일 경계와 전송 중 2초 이내에 고정 메타데이터 절차로 host `MemAvailable >= 32 GiB`, memory PSI full avg10 `<= 0.5`, 디스크 잔여 `>= 16 GiB + 해당 파일의 남은 바이트 + 1 MiB`를 다시 확인한다. 확인 불가·자원 압박·입출력 오류·중단이면 우리 연결부터 닫는다. 타인 프로세스·우선순위·GPU 상태는 변경하지 않는다. 리소스 확인은 GPU를 읽거나 초기화하지 않는다.

로컬 `qa-output/dfine-lab-upload/transfer-status.json`은 개별 UUID 보고서의 SHA를 고정한다. 각 시도와 이벤트 장부를 보존하고, 원격 `.transfer/journal.jsonl`의 소유·계획·게시 후 파일 identity가 맞는 완료 파일은 다시 보내지 않는다. 실패한 부분 파일은 지우거나 완료 파일로 간주하지 않는다. 게시와 장부 기록 사이에 중단되어 출처가 불완전한 파일은 보존하고 멈춘다. 임의 단계의 자동 복구를 약속하지 않는다.

SFTP 성공은 `upload_complete_awaiting_guarded_verification`, `remote_sha256_verified=false`이다. SFTP 크기와 로컬 전송 스트림 SHA를 원격 바이트 SHA로 취급하지 않는다. 부모는 전송 연결이 닫힌 보고서를 확인하고, 검토한 CPU guardian에서만 다음 고정 도구를 실행한다.

```text
verify-dfine-lab-assets.py --execute --plan <owned-job>/transfer-plan.json
  --plan-sha256 f36b5081b38bb1d7a57585194f9a2c06ef6302a0d67503816f7b85ea1ca7c219
  --source-sha256 <reviewed-verifier-sha256>
  --python-sha256 a2f33a6e006989270f4340528eb61f8f97366e00a5d1b602ac8672ea44fc56ae
```

같은 작업 디렉터리에는 SHA `26febd704ffd52fa1f332d3a52a4b0efea9172387886f762c0f114eb0362a22a`인 `finalize-lab-runtime-permissions.py`를 읽기 전용 소스 핀으로 둔다. 최초부터 Linux CPython 3.10 `-I -S -B`, UID 1015, 독립 0700 UUID 작업 디렉터리, CPU affinity 최대 4, nice 19, OOM score 1000인 소유 CPU 작업만 허용한다. 기존 CPU 메모리·PSI·시간·종료 보호를 적용한다.

CPU 도구는 고정 부모 계획에서 얻은 전체 inventory와 원격 owner/inventory를 대조하고, 실제 701개 파일 전체를 64 MiB/s 이하로 읽어 SHA·바이트 수·UID·0600·nlink 1·정확한 디렉터리 목록을 확인한다. 읽는 자기 FD에 SEQUENTIAL과 청크별 DONTNEED를 요청한다. 이는 캐시 힌트이며 OS 읽기 전용 샌드박스 주장은 아니다. 읽은 뒤 모든 파일·디렉터리의 identity와 owner/inventory 바이트를 다시 확인한다. `.transfer`의 과거 부분 파일·장부는 검증 대상 자산으로 승격하지 않고 보존한다. 자기 cgroup 메모리 기록은 `runtime-memory-samples.jsonl`에 남긴다.

검증 성공은 작업의 `asset-verification-result.json`과 고정 자산 루트의 `.transfer/verification-receipt.json`으로 남긴다. 결과의 `state=dfine_assets_full_sha256_verified`, `full_inventory_and_sha256_verified=true`, `sha256_bytes_actually_read=1931276571`, 전체 파일 수 701 및 예상·실제 fingerprint 일치를 확인해야 한다. `package_code_imported`, `model_loaded`, `gpu_used`는 false이고 준비 상태는 null이다. 원격 inventory SHA는 `990d50b3d49f2353a0b5b56fe6a8e8b487ba225fe97f80e401caadfbcdca2241`, 그 files map SHA는 `d48ac9fb355fd41ebf5227a84d7213c72b2390c94e1c3e6e059cbeb1e838878f`다. 후자는 로컬 경로까지 포함한 계획의 행 목록 fingerprint와 다르다.

부모의 성공 포인터는 `qa-output/dfine-lab-upload/asset-verification-success.json`이다. 이 포인터는 `verify_dfine_assets` CPU 작업의 원본 보고서와 실제 종료 확인을 포함해야 한다. `post_exit_audit.asset_verification_result`, `asset_verification_receipt`의 **실제 게시된 본문**, `asset_verification_receipt_sha256`을 함께 보존한다. 작업 결과의 `verification_receipt_sha256`은 게시 후 추가되는 필드다. 기존 일치 영수증을 재검증할 때 원래 본문을 보존하므로 작업 ID·메모리 기록은 다를 수 있다. 소비자는 게시된 본문의 실제 SHA와 고정 의미 필드, 이번 CPU 작업의 새 검증·종료 증거를 대조한다. 부모는 업로더 결과의 owner SHA 및 inventory SHA도 guardian의 읽기 전용 파일 핀에 넣는다.

로컬 검사는 실제 파일 읽기·해시·하드링크·NTFS junction을 사용한다. Windows에서 Linux UID·모드·ctime과 자원/전송 인터페이스만 합성한다. 실제 서버 전송·CPU 검증·모델 준비 완료를 이 검사로 주장하지 않는다.
