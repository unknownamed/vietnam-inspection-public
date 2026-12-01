# D-FINE-X의 고정 학습 호환성 점검

`tools/run-lab-dfine-fit.py`는 부모가 검토 후 실행하는 전용 클라이언트다. 기본 호출은 자격증명·SSH·모델·GPU를 호출하거나 보고서를 만들지 않는다. 모델 없는 fixture 검사만 에이전트가 수행했다. 임의 명령·모델·데이터·진입점·resume 인자를 받지 않는다.

부모 실행 명령은 다음 하나다.

```powershell
.\.venv\Scripts\python.exe -B tools/run-lab-dfine-fit.py --execute
```

접속 전에 실제 성공한 CUDA 산술과 전체 런타임 전후 SHA 검증·외부 정리 결과가 `qa-output/lab-cuda-smoke/success.json`에 있어야 한다. 해당 UUID 원본 보고서와 대조한다. 산술만 통과하고 전체 사후 해시가 시간 안에 끝나지 않은 작업은 충족하지 않는다. 설치와 권한 정리의 원래 실패·복구 이력도 기존 전용 클라이언트가 검증한다.

또한 `qa-output/dfine-lab-upload/asset-verification-success.json`에 실제 소유 CPU guardian 작업의 전체 성공 보고서가 필요하다. 원본 UUID 보고서는 `qa-output/lab-guard`에 보존한다. 필수 `post_exit_audit` 필드는 `asset_verification_result`, 고정 root에 게시된 실제 `asset_verification_receipt` 몸체, 실제 바이트 SHA인 `asset_verification_receipt_sha256`이다. 현재 결과와 게시 몸체는 고정 의미 필드가 모두 같아야 한다. 이전 게시물을 보존한 검증에서는 작업 UUID·memory trace·자기 I/O priority 메타데이터만 달라질 수 있다. job 결과에 publication 이후 붙는 `verification_receipt_sha256`을 root 몸체에 포함하지 않는다.

검증하는 고정 자산은 `/tmp/mnc-harness-1015/assets/dfine-train-seed42-v2`의701개 파일·1,931,276,571바이트다. 원본 TRAIN542개, 정상499/불량43, GT56개, 검토한 공식 소스와 COCO 초기 가중치, 학습 worker·설정·분할 manifest를 포함한다. 전송 계획 SHA는 `f36b5081…`, CPU 전체 SHA 검증기는 `02f40949…`다. 전체 파일 inventory의 SHA와 파일별 SHA를 검증하며, 전송 성공이나 파일 크기만으로 학습 준비 완료를 만들지 않는다. 파일 map fingerprint와 로컬 경로를 포함하는 계획 row fingerprint는 구분한다. DEV·TEST를 학습 입력으로 보내지 않는다.

실제 명령은 고정 `dfine_worker.py`의 `fit-probe`다. TRAIN의 정상 crop과 불량 crop 하나씩을 AMP fp16로 통과시켜 단 한 번의 optimizer step, 유한 loss, checkpoint 저장·복구와 peak memory를 검사한다. full training, 추론 성능 비교나 배포 적합성 평가를 수행하는 명령이 아니다. probe checkpoint의 목적은 `fit_probe_discarded`이며 이후 본학습의 초기 가중치로 사용할 수 없다. 본학습은 별도 경로에서 원래 COCO 가중치로 시작해야 한다.

새 소유 UUID 디렉터리와 고정 guardian 하나를 사용한다. 정책은 `shared_fit_probe`,300초, lease TTL15초·간격0.5초, allocator12,000MiB·fraction0.25·context 여유1,024MiB·물리 reserve16GiB, CPU4·RAM8GiB·swap0·nice19다. 새 NVML snapshot 둘에서 타인 작업과 headroom이 안정적인 GPU UUID만 선택한다. 다른 작업이 바뀌거나 자원 압력이 발생하면 우리 작업을 먼저 중단한다. 강제 GPU 격리나 다른 작업 종료를 주장하거나 수행하지 않는다. 현재 guardian은 UMask0077로 생성 파일600·디렉터리700을 유지한다.

소스·모듈·설정·manifest·가중치는 command의 readonly SHA에 들어가며 guardian이 시작과 종료에 검증한다. 이미지 전체는 소유 CPU의 전체 검증 영수증과 TRAIN manifest로 연결하고 worker가 읽을 때 다시 검사한다. CPU 보호 밖의 짧은 metadata helper로 전체 이미지나 런타임 트리를 다시 스캔하지 않는다. 큰 COCO 가중치의 최종 검증도 guardian에 속하며, 상한8MiB인 사후 metadata reader에 넣지 않는다.

종료 후 정확한 자기 unit이 비활성인 것을 먼저 확인한다. 부모가 승인한 별도 신뢰된 사후 읽기로 자기 UUID 안의 정확한 `fit-probe/probe-roundtrip.pth`만 최대1GiB까지 읽는다. source를 실행하거나 checkpoint를 deserialize하지 않는다. 파일600·소유 UID1015·nlink1·inode/FD/경로 신원 불변을 요구하고 affinity4·nice19·idle I/O·64MiB/s 및 자기 FD의 SEQUENTIAL/DONTNEED를 적용한다. 전체 helper deadline은45초이며 bulk 부분은40초 이하다. 호스트 RAM·PSI를 반복 확인하고 간격이2초를 넘거나 압력이 있으면 중단한다. 이 과정은 완료된 CPU cgroup 안에서 수행한 검증으로 표현하지 않는다.

읽기 이후 새 unit·cgroup·guardian·프로세스·전체 NVML을 확인한다. cleanup에는 실제 `GpuProcess` 객체를 사용한다. 같은 UID의 접근 불가능한 cwd는 안정적인 PID/UID/시작 시각과 cgroup이 현재 unit 및 기록된 신원 밖임이 확인될 때만 별도 제외한다. 타인 argv·환경은 읽지 않는다. fit receipt, checkpoint sidecar, 실제 checkpoint의 세 SHA와 모델·정책·TRAIN·설정 binding이 모두 맞고 정상/불량 loss·optimizer step·checkpoint roundtrip·전체 런타임 사후 SHA·외부 정리가 확인돼야 성공이다.

실패 후에도 모델/GPU 실행 여부를 임의 false로 바꾸지 않는다. 시작 후 근거가 없으면 내부적으로 결측을 유지한다. 자원 미확인·미완료는 성공이나 잔여0이 아니다. 모든 시도와 source snapshot은 `qa-output/dfine-lab-fit/<UUID>.json` 및 `<UUID>-source`에 남긴다. 같은 성공 probe를 반복하지 않고, 동일 구현의 실패도 자동 재실행하지 않는다. 실제 `resource_pressure_stop_ours_first` 실패가 외부 정리까지 확인된 경우에만, 부모가 새 read-only resource 증거와 이전 보고서 SHA를 고정한 `resource-retry-review.json`·`fresh-resource-evidence.json`으로 재시도 근거를 남길 수 있다. 모델·정책·입력·source 변경은 새 signature로 기록하며 과거 실패를 지우지 않는다.

기존 작업의 외부 정리만 다시 확인하려면 `--execute --audit-only <기존 UUID>`를 사용한다. 새 GPU·모델 작업을 시작하지 않는다. 성공한 probe도 재감사 때문에 이전 성공 이력이 없어지지 않는다. 목표95% recall·2% FPR나 공장 제품군 적합성은 이후 고정 평가에서 별도로 확인해야 한다.
