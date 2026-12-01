# D-FINE-X의 원본 TRAIN 학습·독립 DEV 추론

> 아래는 초기 FP16 설계와 당시 합성 검증 기록이다. 현재는 실제 FP32 사전 검증을 통과했으며 본 학습의 자원 보호 중단 후 체크포인트를 검사하고 있다. 본문·sidecar 두 파일의 교체는 하나의 원자적 저장이 아님을 확인했다. 최신 상태는 [수치 오류 복구](dfine-numerics-recovery.md), [중단과 저장 복구](dfine-training-pressure-recovery.md), `qa-output/continuation-state.json`을 따른다. 이 후보는 공개 데이터의 표면 불량 위치만 학습하며, 세부 불량 유형의 검증 결과는 아직 없다.

`dfine_training.py`, `adapters/dfine_worker.py`, `prepare-dfine-training.py`는 새로 검토한 D-FINE-X의 학습 실행 경로다. 기본 import는 표준 라이브러리만 사용한다. 이 구현 작업에서는 모델을 import·적재하거나 체크포인트를 역직렬화하지 않았으며 ML·GPU·SSH 실행도 하지 않았다. 실제 공유 자원 적합성과 학습 성능은 아직 검증 결과가 아니다.

## 고정 초기 모델과 손실

공식 commit `956d1709314c2c6a4df6f34de232054578a7449f`의 archive SHA는 `be84234b480b1a341fac0b55194f969976ce56941c3dc1f77763bc87800ab033`, 공식 COCO X 가중치 SHA는 `9a82252f2d0426b2c24e99905c36c33a4ea850f247c247bda76fb5f76daea123`이다. 가중치 바이트는 252,128,986이며 게시자 digest 없이 공식 release에서 얻은 바이트의 로컬 SHA다. 획득 영수증은 `runtime/model-assets/dfine-x-coco/acquisition.json`에 있다.

소스 ZIP은 별도 디렉터리에 안전하게 해제하고 모든 파일의 해시와 tree fingerprint를 기록한다. 원본 ZIP·가중치·이전 프로젝트는 변경하지 않는다. 소스·worker·순수 geometry 모듈과 COCO 가중치 핀을 실행 전후 확인한다.

YAMLConfig를 호출하지 않고 검토한 클래스를 직접 구성한다. HGNetv2-B5의 `pretrained=False`, stage 1/2/3, encoder384, decoder256·6층·query300·denoising100·reg_max32·reg_scale8을 고정한다. 별도 backbone 다운로드를 하지 않는다. 모든 네트워크·추가 프로세스 생성과 Torch hub 다운로드를 거부한다. 이 Python 보조 검사는 악성 native code 샌드박스가 아니며 검토한 고정 worker만 외부 자원 guardian 아래 실행한다.

COCO checkpoint는 CPU의 `torch.load(..., weights_only=True)`만 사용한다. 실패해도 unrestricted pickle로 다시 읽지 않는다. EMA module 또는 model state만 읽고 전체 키 집합을 대조한다. 정확히 등록한 80→1 클래스 score head와 81→2 denoising embedding만 새로 초기화하고, native1024 anchor·mask cache를 재생성한다. 나머지 구조·텐서의 누락이나 shape 변경은 거부한다. 과거 R18 가중치는 사용하지 않는다.

첫 baseline은 공식 VFL·box/GIoU·FGL·DDF를 유지한다. positive의 unmatched-query 음성 감독을 제거하는 변경은 넣지 않았다. 등록 박스를 crop 안의 완전한 annotation으로 취급하는 기본 검출기 가정을 명시하며, 이것이 공급자의 실제 주석 완전성 증명이라고 주장하지 않는다. 별도 ignore·matched-only loss 실험은 새 정책과 근거가 필요하다.

공식 criterion의 NaN→0 최종 처리를 감사했다. classifier·DDF·양성 손실이 비유한이면 실패한다. 빈 target의 box/GIoU/FGL 항만 NaN인 경우 기존 zero-term 관례를 보존하고 실제 발생 키를 probe 영수증에 기록한다. 빈 정상 target이 실제 버전에서 유효한지는 실제 guarded fit-probe가 확인해야 한다.

공식 `denoising.py:27–30`은 모든 정답이 비면 `dn_num_group=0`, `dn_num_split=[0,300]`, `dn_positive_idx=None`을 반환한다. `dfine_decoder.py:881–925`는 이를 query 길이0의 DN 출력으로 나누므로 DN의 `loss_labels_vfl`에서 빈 평균이 NaN이 된다. compatibility fix는 **stock criterion 진입 전** 모든 target이 비고 위 metadata와 ordinary300-query·6개 auxiliary DN·DN pre logits/boxes의 batch/query/class 좌표 shape가 정확할 때만 `dn_outputs`, `dn_pre_outputs`, `dn_meta` 세 키를 shallow copy에서 제외한다. 실제 300-query 배경 VFL·DDF와 그 외 모든 출력 텐서는 같은 객체로 유지한다. 양성 DN 분기는 그대로 실행하고, metadata/shape가 다르면 실패한다. 비유한 classification을 일괄0으로 덮지 않는다. 실제 제외 횟수는 `zero_query_denoising_batches_omitted`로 기록하며 CPU·CUDA 실제 수치 검증은 fit-probe가 담당한다.

## TRAIN 경계와 native crop

학습 manifest는 역할 `TRAIN`, 원래 분할 `train`, 정확한 사진542·정상499·불량43·박스56과 클래스 `0: surface_defect`만 받는다. 허용 필드 집합을 고정하여 DEV 정답·추가 label 경로·TEST가 들어오면 거부한다. production admission은 실제 원본 등록 SHA `79b8f52b6d774cf23a0320b8b526ce67e0b4a9bee23f55b0fa8bb9c7b04f5ac6`와 실제 opaque 회원·바이트·픽셀·라벨·크기 지문 `604fe06deec0fca8348b8083b480cd3e7d2973691da0eb9e6875a4314eb0ce18`도 코드에 고정한다. 같은 개수와 TRAIN 역할을 주장하며 다른 정답을 넣는 manifest는 거부한다. 부모가 원본 파일 SHA를 확인한 TRAIN 사진만 불투명 ID 이름으로 복사한다. 원래 파일명·폴더·DEV metadata는 worker manifest에 넣지 않는다.

정상 사진은 native1024/stride512의 12개 위치를 epoch마다 순환한다. x 시작점은0/512/1024/1424, y 시작점은0/512/1024로 원본 가장자리를 포함한다. 12 epoch 안에 각 정상 사진의 전체 grid를 방문한다. 불량 사진은 anchor 박스가 온전히 들어가는 1024 crop을 결정론적으로 선택하며, 다른 알려진 박스가 잘리는 후보는 버리고 다른 위치를 찾는다. 안전한 위치가 없으면 실패하며 잘린 박스를 정상이나 완전한 정답으로 바꾸지 않는다. `crop_targets`는 complete·partial을 분리하지만 stock 학습 worker는 partial이 있는 crop을 허용하지 않는다.

등록된 실제 TRAIN metadata만으로 seed42의 40 epoch를 순수 geometry 검사했다. 19,960개의 정상 crop, 19,960개의 양성 crop, 전체56개 anchor 방문, 알려진 부분 절단0을 확인했다. 사진 바이트·모델·GPU는 열지 않았다. 결과와 epoch별 schedule 지문은 `qa-output/dfine-training/geometry-audit.json`에 있다.

499 정상 사진을 각1회, 양성43장을 순환해499회 노출하는 균형 photo epoch는 적은 양성 사진이 학습에서 사라지는 것을 피하기 위한 등록된 oversampling 정책이다. 같은 원 사진의 반복을 독립 자료로 세지 않는다. 양성 사진 안에서는 그 사진의 박스를 순환한다. seed42·43은 별도 등록 후보이며 실패·비용·진행을 지우고 재시작하지 않는다.

좌우·상하 반전, quarter-turn과 밝기·대비 ±10%를 crop과 bbox에 함께 적용한다. native1024를 축소하지 않고 RGB float[0,1]로 변환한다. Mosaic·MixUp·합성 결함·추가 프로세스·DataLoader worker는 사용하지 않는다.

## 학습·중단·재개

FP16 AMP microbatch1, accumulation16, AdamW·head LR0.000125·backbone LR0.00000125·weight decay0.000125, gradient clip norm0.1과 200 update warmup 뒤 cosine을 고정한다. stem과 norm 통계는 고정하고 나머지 파라미터를 학습한다. epoch의 마지막6개 crop은 실제6으로 loss를 나누고 한 update로 마친다. 따라서 epoch당63, 전체2,520 update와39,920 crop이다. 설정은 `configs/dfine/solidair-train-native1024-v1.json`에 따로 기록했다.

정상 종료·epoch10/20/40과 주기적 optimizer 경계에서 모델·optimizer·scaler·Python/Torch/CUDA RNG·sampling cursor·노출 수를 원자적으로 저장하고 SHA 영수증을 만든다. 재개는 부모가 확인한 checkpoint SHA와 같은 소스·TRAIN 회원·계약·설정 바인딩을 요구한다. 진행 JSONL은 append만 하며 attempt ID와 실제 crop 노출·optimizer commit을 남긴다. 마지막 GPU update와 마지막 디스크 checkpoint가 다를 수 있어 durable cursor/update/노출을 별도로 기록한다. 강제 중단 후에는 디스크의 마지막 checkpoint에서만 재개한다.

SIGTERM/INT handler는 중단 flag만 바꾸며 CUDA 동기화나 큰 checkpoint 저장을 하지 않는다. 다음 Python 안전 지점에서 현재 미완료 accumulation을 버리고 반환한다. guardian의 짧은 강제 종료 한도를 넘겨 새 대형 파일 저장을 시도하지 않는다. CUDA kernel 내부에 머무르면 Python만으로 즉시 중단할 수 없으므로 외부 guardian이 소유 자원만 종료하고 GPU·자식·감시 잔여0을 확인해야 한다. `empty_cache`는 자신의 allocator 정리 보조이며 GPU context 종료 증거가 아니다.

## 실제 실행 순서와 아직 필요한 증거

1. `tools/prepare-dfine-training.py --acquisition ... --development-manifest ... --output <새 경로> --stage-train-images`로 부모가 TRAIN만 복사하고 소스·설정·assets·manifest를 고정한다. 이미지 복사 옵션이 없으면 source-only 상태이며 worker 입력 준비 완료가 아니다. 빈 DN 수정 후 source-only 검토 결과는 `runtime/dfine-development/static-source-review-v3`에 있다. 기존 v2와 이미 복사한 `train-seed42-v1`의 assets/pins는 당시 기록으로 남긴다. 부모는 새 assets 파일에서 같은 staged 입력·TRAIN 계약과 수정 worker SHA를 명시적으로 다시 고정해야 한다.
2. 별도 검토한 Linux ML 환경에 공식 소스의 필수 의존성을 고정한다. 공식 requirements는 Torch·TorchVision·faster-coco-eval·PyYAML·tensorboard·SciPy·calflops·transformers·loguru를 포함한다. 설치·호환성·패키지 전체 핀은 외부 ML 환경 등록의 책임이다.
3. 서버 경로로 source·images·runtime pin 경로를 정확히 재등록하고 해시를 대조한다. worker는 private UUID cwd·PGID, 단일 GPU UUID, CPU affinity≤4, host cgroup≤8GiB/swap0·OOM adjustment1000·offline 환경을 확인한다. 부모 guardian은 실제 GPU 예산·headroom·타인 압력·lease·정리를 별도로 집행한다.
4. `python -B -m mnc_harness.adapters.dfine_worker fit-probe --assets ... --train-manifest ... --settings ... --device cuda --output <소유 cwd 안의 새 probe 폴더>`를 해당 guardian 아래 실행한다. 정상·양성의1024 forward/backward, FP16 AMP, 두 microbatch의 평균 gradient로 한 optimizer step, checkpoint safe roundtrip, allocator peak를 확인한다. 이는 training의 accumulation16을 실행한 증거가 아니다. scope는 `dfine_x_amp_micro1_one_optimizer_step_peak_only`이며 실제 학습 결과가 아니다. probe에는 resume를 허용하지 않는다. guardian의 NVML·물리 free·타인 변화·호스트 peak와 함께 적합성을 판단한다.
5. probe 성공 영수증의 실제 SHA를 부모가 고정한다. `train`에는 동일 입력·환경과 `--fit-receipt ... --fit-receipt-sha256 <실제 SHA>`가 필요하다. probe 가중치는 purpose가 다르므로 실제 학습 재개·추론에 사용할 수 없다. 본 학습은 다시 COCO-only 초기화에서 시작한다. 공유 학습 수명·GPU 예산 정책은 짧은 probe와 구분해 검토한다.
6. 재개 시 `--resume ... --resume-sha256 <실제 SHA>`를 전달한다. 결과에 training 완료가 없거나 whole DEV가 실패하면 성능 완료로 채택하지 않는다.

현재 실제 fit-probe·학습·resume 수치 동등성·peak VRAM·모델 전이·환경 호환성은 실행 전이다. source·geometry 검사만으로 이를 완료했다고 표시하지 않는다. CUDA kernel의 bitwise 결정성도 seed만으로 주장하지 않는다.

부모의 로컬 staging 명령 예시는 다음과 같다. 이 단계는 이미지 복사·해시 확인만 수행한다.

```powershell
.venv/Scripts/python.exe -B tools/prepare-dfine-training.py --acquisition runtime/model-assets/dfine-x-coco/acquisition.json --development-manifest configs/data/solidair-surface-v1.manifest.json --output runtime/dfine-development/train-seed42-v1 --stage-train-images
```

Linux worker 배포의 최소 Python 트리는 위 두 모듈과 inert `mnc_harness/__init__.py`, `mnc_harness/adapters/__init__.py`다. worker의 Python 문법은3.10을 지원하며 전체 웹 하네스 패키지를 원격 ML 환경에 설치할 필요가 없다. 경로를 재등록한 assets·TRAIN manifest·settings·입력 사진과 source tree·COCO 가중치를 부모가 고정하고, guardian의 reviewed command에는 실제 worker 진입 파일과 파일 핀을 전달한다. CLI를 직접 호출하여 guardian을 우회하는 것은 이 문서의 실행 경로가 아니다.

## 별도 label-free 추론

`predict`는 `DEV_INPUTS_ONLY` 요청의 불투명 ID·이미지 hash/크기/경로만 받는다. 정답·정상 여부·원래 파일명은 허용하지 않는다. 부모가 고정한 `--checkpoint-sha256`과 학습 목적 checkpoint만 허용한다. native1024/stride512의 각 query 출력은 원본 좌표로 복원·clip하고 score floor0.005 이상의 원시 후보를 보존한다. 별도로 class-agnostic NMS0.5·global top100을 기록한다. 원시 점수는 보정 확률이 아니며 confidence를 만들지 않는다.

원래 DEV175 전체 정답과 공통157 회원·기존 IoU0.5 matching·recall/FPR/위치 계수·threshold 선택은 신뢰된 부모 평가기의 책임이다. worker는 정답이나 성능 지표를 받거나 계산하지 않는다. TEST739·미사용 CAL/FINAL을 가져오거나 DEV를 미노출 시험으로 승격하지 않는다.

검사 명령: `.\.venv\Scripts\python.exe -m pytest tests/test_dfine_training.py -q`. 이 검사는 ML import·모델 적재·GPU·SSH 없이 schema·전체 회원·crop·회전·좌표 복원·NMS·실제 ZIP 정적 해제만 수행한다.
