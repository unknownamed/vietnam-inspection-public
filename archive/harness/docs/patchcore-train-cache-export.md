고정512 특징 기록과 자율 CPU 후처리
================================

새 `run-patchcore-local-train-cache.py`는 실제 완료된 단일 WR50/512 후보의
TRAIN43 추가 특징을 계산하는 별도 연구 실행기다. 운영 사진 검사와 역할을
분리한다. `DEVELOPMENT_TRAIN_CACHE_ONLY`이며 운영95/2 gate를 우회하거나
가짜 operator context를 만들지 않는다. 같은 모델의 실제 전체175장 평가·
원 source/model/bank/policy/runtime·Job/GPU 정리가 검증되면 목표 미달 모델도
연구에 사용할 수 있다. 원 노출 DEV/GT/개발 목표는 그대로다. root만 실제 실행한다.

parent가 고정 원 TRAIN542 중 결함 사진43장을 opaque ID 순서로 선택하고
원 encoded/pixel SHA와 native2448×2048 크기를 묶는다. worker에는 labels,
원 sample ID, GT, DEV 입력이 없다. frozen TiledFeatures/MatrixBank/image_raw의
63개512 tile 전체를 같은 frozen full bank로 처리한다. model은1회 적재하고
43장 결과를7개 원 raw JSON batch(6×7+1)로 쓴다. image_score는 unsmoothed
63 tile score의 최대이며 원 squared-L2이다. score_grid는 원공간 cell8의
256×306 FP32 값이다. 확률·minmax·subtype 추정을 추가하지 않는다.

동일 local GPU mutex, private Windows Job 생성 시 할당/suspend→검증→resume,
CPU4/BELOW_NORMAL/Job RAM4GiB/allocator.30, GPU6/4GiB·host RAM8/4GiB·
disk24/16GiB와900초 상한을 유지한다. 새 외부 GPU client나 자원 불명이면
우리 Job부터 중단한다. 모든 native member identity를 보존하고 성공·실패·
중단 모두 Job 잔여0 및 전체 관측 PID의 실제 GPU 부재를 확인한다.17158개
runtime 전체, source와 readonly bank/weights/입력43장을 child에서 전후 검증한다.
새 고유 디렉터리와 원래 비용/결과를 남기며 같은 unchanged profile을 재실행하지
않는다. 원 full candidate·operator 소스/원본/환경은 수정하지 않는다.

```powershell
.venv/Scripts/python.exe -B tools/run-patchcore-local-train-cache.py --execute --development-report <완료된원512보고서절대경로> --development-report-sha256 <정확원SHA>
```

기본 CLI는 도움말뿐이다. 실제 완료되지 않은 full 보고서는 무결성 gate에서
막힌다. 별도 packer는 이미 계산된 정상499 spool와 기존 DEV175 raw를 재사용하므로
이674장을 다시 추론하지 않는다. 정상499의 score는 같은 원사진의 support를
제외했지만 global coreset 선택에는 모두 참여했다. 독립 LOO·CAL이라고 부르지
않는다. TRAIN43과 DEV는 동일한 전체 bank를 사용한다. 이 분포 차이를 cache
policy와 lineage에 보존한다.

`mnc_harness.patchcore_cache_export`의 연결 함수:

- `verify_research_model(full_pin)`: 원 full512 무결성을 재검증하고 모델 근거를 반환.
- `verify_export_report`(고정 parent): actual raw43·원 request·kernel controls·정리·runtime을 검증, `{report,request,result}` 반환.
- `cache_execution_document(full_pin,export_pin,phases)`: 원 report/bundle/policy/spool lineage와 phase index/data 핀을 묶은 새 proof body. 처음 phases={}로 lineage를 얻은 뒤 pack을 만들고 최종 phases로 다시 만든다.
- `validate_cache_execution(raw,cache_metadata)`: 실제 source/execution을 다시 검증하고499+43+175 각 grid의 실제 바이트 SHA에서 phase pack 각 행으로 이어지는지 재생한다. proof 자기 SHA는 외부 metadata에만 있어 순환 해시가 없다.

최종 검증 반환에는 cache lineage SHA, actual execution/cleanup 여부, exporter의
DEV label 미사용, 원 full report pin과 원 baseline aggregate가 있다. planner는
그중 고정 분모와 근거 있는 집계만 제한된 context로 전달한다. cache 자체는
새 backbone forward·독립 최종 시험·운영/공장 자격이 아니다. CPU 후처리를
학습하면 별도 model/policy와 노출 DEV 결과로 평가한다.

순수 검사는27개이며 실제 main의43 파일/source/manifest 업로드 경계를 fake
native Job으로 통과했다.717개 작은 grid의 실제 파일 pack을 사용해 raw/spool
바이트 재생, 완전히 재해시한 grid 위조·잘못된 support scope·GT 추가·부분
누락을 거부한다. 실제 Torch/GPU/프로세스/SSH 실행은 없었다. 원 운영 경로35개와
결합한62개 검사가 통과했다. 이 수치는 실제43장 export 성공을 뜻하지 않는다.
