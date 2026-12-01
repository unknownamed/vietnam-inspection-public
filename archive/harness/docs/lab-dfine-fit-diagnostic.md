# 고정 D-FINE fit 실패 진단

새 전용 클라이언트 `tools/run-lab-dfine-fit-diagnostic.py`와 고정 wrapper `tools/lab-dfine-fit-diagnostic.py`는 실제 실패 `00000000-0000-4000-8000-7a9d73966109`에서 누락된 예외 정보를 확보하기 위한 한 번의 진단 경로다. 기존 워커83ad·fit 클라이언트20a·실패 영수증은 수정하지 않는다. 기본 호출은 접속·모델·GPU·보고서 생성을 하지 않는다. 에이전트는 모델 없는 fixture 검사만 수행했다.

부모 검토 후 실행하는 명령은 다음 하나다.

```powershell
.\.venv\Scripts\python.exe -B tools/run-lab-dfine-fit-diagnostic.py --execute
```

실제 CUDA 전체 전후 검증, 원본701개 자산과 수정5개 파일의 실제 CPU SHA·외부 정리, 이전 aa24·2f 실패의 원본 보고서 SHA를 접속 전에 확인한다. 새 UUID의 wrapper만 SFTP로 복사하고 readonly SHA를 고정한다. wrapper는 정확한 워커83ad의 소유·파일 신원·SHA를 확인한 뒤 `runpy.run_path`의 비 main 이름으로 정의를 읽는다. 원래 `main.__globals__['train']`의 호출을 감싸며 인자·반환값·수치 계산·optimizer·입력·판정 기준을 바꾸지 않는다. 정상/불량 crop 하나씩의 기존 fit 호출만 허용한다.

예외를 다시 던지기 전에 자기 UUID의 `fit-diagnostic.json`에 최대32KiB를 원자적으로 게시한다. 예외 chain 최대3개, 각 최대24개 소스 프레임에 상대 소스 경로·함수·행 번호를 남긴다. 고정 워커·공식 소스·고정 runtime 밖 경로는 제외한다. OOM·비유한 값·shape·autograd inplace·누락 속성·키 등 유한 category, 허용된 keyword/속성/키 식별자와 숫자 shape만 추출한다. 원문 메시지·strerror·절대 경로·locals·tensor·사진·환경·자격증명을 기록하지 않는다.

핵심 진단을 먼저 저장한 뒤 이미 로드된 Torch의 버전·CUDA 버전·초기화된 자기 context의 cached peak 통계를 선택적으로 보완한다. 패키지를 추가로 import하거나 새 CUDA context를 요청하지 않는다. 보완 실패가 핵심 진단을 지우지 않는다.

기존 `shared_fit_probe`300초·lease15초·allocator12,000MiB·fraction0.25·context1,024MiB·reserve16GiB·CPU4·RAM8GiB·swap0·nice19와 자기 작업 우선 중단·외부 NVML/프로세스/unit 정리 검증을 유지한다. 종료 후 자기 UUID의 진단 JSON만 제한된 reader로 읽는다. 같은 wrapper의 실제 진단 실행 기록이 있으면 중복 실행을 차단하며, 원인 정보 확보를 위한 실행이라는 이유와 이전 실패 SHA를 새 원장에 보존한다.

진단 확보와 외부 정리가 모두 확인되면 `diagnostic_captured_and_cleanup_verified`다. 이 상태는 `fit_probe_verified=False`, `fit_promotion_allowed=False`, `training_completed=False`, `performance_targets_achieved=False`를 유지한다. 원래 fit 실패를 성공으로 승격하거나 진단 checkpoint를 본학습에 사용하지 않는다. 원인을 수정한 새 워커에는 이 제한된 진단을 상시 포함하는 후속 검토가 필요하다.

로컬 검사24개와 고정 v2 검사27개가 통과했다. 진단 body 변조·원문 유출·경로 탈출·잘못된 worker binding·중복 실행·기본 무동작과 실제2f 원본 SHA를 검사했다. 모든 수치 호출은 명시적인 fake 함수이며 SSH·ML·GPU를 실행하지 않았다.
