# 노출된 DEV175 입력 전용 전송

`tools/upload-dfine-dev-inputs.py`와 `tools/verify-dfine-dev-inputs.py`는 별도 버전이다. 기존 TRAIN701 업로더·검증기·원본 CPU client·모델 소스는 수정하지 않았다. 기본 호출은 inert이며 `--execute`만 실제 작업을 허용한다. 이 구현 과정에서는 SSH·GPU·모델을 실행하지 않았다.

고정 전송 계획은 `runtime/dfine-development/dev175-v1/transfer-plan.json`, SHA `9b789edeed8ba0aec72c1c3231edff67a1396f971cf9a20e48d6bee93620c3af`다. 원격 root는 `/tmp/mnc-harness-1015/assets/dfine-dev175-v1`, UID1015, 184파일·520,881,672바이트다. 이미지175개, 전체 요청1개, 연속25개씩7배치, 기존 고정 정책1개만 허용한다.

전송할 요청의 top-level은 `schema_version`, `role`, `samples`뿐이고 role은 `DEV_INPUTS_ONLY`다. 각 sample은 `sample_id`, `image_path`, `image_sha256`, `decoded_pixel_sha256`, `width`, `height`만 가진다. 모든 ID는 불투명 SHA, 경로는 고정 root 아래 동일 ID의 `.image`이며 이미지 SHA와 전체 파일 목록을 대조한다. GT·정상 여부·박스·주석·원래 파일명·원본 경로·split 필드는 허용하지 않는다. 배치7개의 순서와 회원은 전체175와 정확히 일치해야 한다. 정책의 필드·타입·값도 고정하며 점수를 보정 확률로 표시하지 않는다.

이 데이터는 이미 노출된 개발용 DEV다. 원본 split·회원·이미지 바이트·노출 이력을 보존한다. `qualified_for_final=false`, `physical_identity_verified=false`, `ground_truth_transferred=false`를 유지한다. 미사용 FINAL이나 회사 실물 제품 검증 증거로 바꾸지 않는다.

업로더는 실제 성공한 CUDA runtime 전후 해시·정리 보고서를 확인하고, 완료된 원본 TRAIN701 및5파일 correction의 원 UUID 보고서 SHA·published receipt SHA·typed 실제 정리 증거를 별도로 확인한다. 이 조건이 없으면 접속하지 않는다. 단순 전송은 CPU/GPU 계산을 시작하지 않으며, 실제 fit/train과의 일정 조정 및 이후 보호된 CPU 작업 배치는 부모가 담당한다.

전송은 검증된 기존 패턴과 동일하다. 단일 SFTP 채널, 쓰기 전8MiB/s 제한, 최대256KiB 청크, pipeline 비활성, 신선한 host PSI≤.5·RAM≥32GiB·disk≥16GiB+남은 파일 용량 확인을 사용한다. 소유700 디렉터리·600 파일, exclusive partial과 hardlink publication만 허용한다. 실패·경합·중단 때 우리 연결을 닫고 partial 및 append journal을 보존한다. 알 수 없는 기존 파일은 덮어쓰거나 삭제하지 않는다. 완료된 동일 전송은 접속 전에 로컬 보고서로 중복 실행을 차단한다. SFTP 크기/로컬 stream SHA는 원격 바이트 SHA 검증으로 표시하지 않는다.

CPU 검증기는 Linux CPython3.10 `-I -S -B`, 실제 UID/cwd/affinity/nice/OOM 조건과 고정26fe helper를 요구한다. root 소유 `/usr/bin/python3.10`만 별도 read-only FD로 확인한다. private UID1015 파일 검사에 시스템 Python을 잘못 통과시키지 않는다. tree 전체의 소유·모드·단일 링크·정확한 inventory와 실제 모든 바이트 SHA를64MiB/s 및 SEQUENTIAL/DONTNEED 힌트로 확인한다. JSON의 label-free 계약도 다시 확인한다. cache 힌트는 advisory이며 filesystem OS 격리로 주장하지 않는다. 실제 실행은 부모의 보호된 CPU unit과 외부 정리 검증이 필요하다.

CLI는 다음과 같다. 경로·host·entrypoint를 고르는 다른 CLI는 없다.

```text
upload-dfine-dev-inputs.py --execute
verify-dfine-dev-inputs.py --execute
  --plan OWN_UUID/transfer-plan.json
  --plan-sha256 9b789edeed8ba0aec72c1c3231edff67a1396f971cf9a20e48d6bee93620c3af
  --source-sha256 REVIEWED_VERIFIER_SHA
  --python-sha256 a2f33a6e006989270f4340528eb61f8f97366e00a5d1b602ac8672ea44fc56ae
```

부모가 같은 UUID에 고정 helper `finalize-lab-runtime-permissions.py` SHA `26febd704ffd52fa1f332d3a52a4b0efea9172387886f762c0f114eb0362a22a`를 공급한다. 검증 성공 job result는 `OWN_UUID/dev-input-verification-result.json`, published 원본은 `DEV_ROOT/.transfer/verification-receipt.json`이다. state는 `dfine_dev_inputs_full_sha256_verified`다. 바이트로 직렬화한 published body를 먼저 쓰고, job result에만 `verification_receipt_sha256`을 추가한다. 부모는 published body 자체와 실제 바이트 SHA를 별도로 읽어야 한다. 재검증은 원 published body를 보존하므로 job ID·memory trace·IO priority를 제외한 계약 필드를 대조한다.

후속 inference 승인에 필요한 부모 필드는 `post_exit_audit.dev_input_verification_result`, `dev_input_verification_receipt`, `dev_input_verification_receipt_sha256`다. root receipt가 실제 full SHA를 확인했다는 것과 별도로, 실제 exit0·unit inactive·guardian absent·empty owned cgroup/proc scan·fresh typed NVML 정리·SSH 종료를 확인해야 한다. CPU helper만으로 최종 cleanup을 선언하지 않는다.

정확한 source/owner/inventory 핀과 전체 receipt 계약은 `qa-output/dfine-dev-input-staging-contract.json`에 있다. 단위 검사는 합성 파일·transport·Linux UID/mode seam이며 실제 로컬175 팩 전체 바이트 해시는 따로 확인한다. 원격 전송·CPU 실제 검증·모델 성능의 증거는 후속 부모 실행 보고서에만 남긴다.

고정 CPU client는 `tools/check-lab-guardian.py --scenario verify_dfine_dev_inputs`다. 검토 버전 SHA는 `37fea42906cf9399cf4253e1476fdd3cf94b6615951b3bb911769aac41f3456a`이며 CPU900초·lease15초를 사용한다. 새 성공 flag는 `dev_input_verification_verified`, pointer는 `qa-output/dfine-dev-input-upload/verification-success.json`이다. pointer에는 원 UUID 전체 CPU 보고서와 `original_report_sha256`을 보존한다. 동일 helper source의 성공·실패는 재실행하지 않는다. DEV audit-only는 별도 audit 파일만 쓰고 원 보고서를 수정하거나 새 성공으로 승격하지 않는다.

client의 새 DEV57개·기존 TRAIN67개·기존 patch50개 총174개 합성 검사가 통과했다. 별도 fake transport로 실제 `main()` 경로를 실행하여 고정 연결·no-site SETUP·네 개의 작은 파일만 staging·CPU900/TTL15·typed 정리·pointer 게시를 검증했다. 기존 TRAIN/patch 함수7개는 실제 과거856af 성공 작업에 보존된 source와 AST가 동일하다. 이 사실은 원격 실제 검증 성공을 뜻하지 않는다. 기계 판독 계약은 `qa-output/dfine-dev-input-cpu-client-contract.json`에 있다.
