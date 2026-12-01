# FP32 D-FINE 고정 DEV 부모 실행기

`tools/run-lab-dfine-dev.py`와 `mnc_harness/lab_dfine_inference_guard_v2.py`는
별도 버전이다. 기존 3f3 추론 가드와 모든 실제 실행 보고서를 보존한다.

| 준비물 | SHA-256 |
|---|---|
| 부모 실행기 | `2c53687b055b7131d2e19515122e6415735074fdba31a5491ca2cbbeb2615b2c` |
| 새 추론 가드 | `acf25f51b986f26869b375bc81f2bf0eb130dd9a6dc00a5e82b5d0346193f079` |
| FP32 worker V4 | `1f2f785b928d8a734cdf3f0a544bc3a1ff40c6478fe30df55f944aa63e4eca5e` |
| FP32 assets v5 | `2c82961042a89198cd4da58b24e40530964450cc1e66bccafd6e8e24432766cf` |
| 학습 부모 V3 | `64944abc05337424102f0ecd095600f9d9f6a066e29ad208a89b3e98892e5abf` |
| 학습 가드 V3 | `6554d372abf20c87a1365a904fa1c7cf9600a6d01e5b6dea6124a330c0b42f78` |

기본 호출은 inert다. 실제 실행 진입점은 프로젝트 `.venv` Python의
`tools/run-lab-dfine-dev.py --execute`이며 host, 원본 경로, 임계값, checkpoint를
임의 CLI 인자로 지정하지 않는다. 소스 준비가 실제 추론 승인이나 학습 성공을 의미하지 않는다.
현재 검증된 학습 체크포인트 pointer는 없으며 DEV 추론을 실행하지 않았다.

## 실행 전 증거

먼저 부모 의존성 영수증 `qa-output/dfine-parent-dependencies.json`
`93d624b1c411699c12acd1de77eb98c8aefb608dffcc3d9965aeae060d4360a9`,
원본 pip 설치 보고서와 SSH lock 해시를 검증한다. 공식 PyPI의 고정 SSH 패키지 7개와
기존 Pydantic 2.14.1·Pillow 12.3.0의 실제 버전 및 import 경로를 검사하고,
Paramiko·채점기·이미지 처리 모듈을 SSH 전에 import한다. Torch·모델을 import하지 않는다.
환경이나 의존성이 부족하면 장부·SSH·GPU 작업 전에 거절한다.

DEV 입력은 실제 CPU 작업 `00000000-0000-4000-8000-f59f65babf16`의 원본 보고서와
전체 184개 파일 520,881,672바이트 해시 증거를 다시 검증한다. root published 영수증
해시는 `08ce4472dfd196f6c21e798c506d273ab9e0fad32e986896e98f3d65438a45bc`다.
이는 DEV 입력 무결성 증거이며 모델 결과가 아니다.

학습 pointer는 `qa-output/dfine-lab-training-v3/qualified-checkpoint.json`이다.
원본 immutable report path/SHA, 고정 학습 소스, 실제 typed 정리, guardian의 CPU
사후 runtime 검증, 원본 checkpoint byte SHA·크기와 sidecar, 양수 optimizer update,
정확한 학습 노출·cursor, pending gradient 없음과 FP32 메타데이터 8개를 검증한다.
정상 완료 또는 검증된 정상 시간 종료의 진전된 durable 경계만 허용한다.
폐기된 fit-probe, 수치 오류, 알 수 없는 정리, 불완전 파일은 허용하지 않는다.

추론 전체 동안 기존 학습 controller의 OS lock을 보유한다. 학습이 active이거나
자동 다음 chunk를 진행 중이면 SSH 전에 거절한다. 이 작업은 프로세스에 신호를 보내지 않는다.
첫 버전은 `latest.pth`만 허용한다. epoch10/20/40 파일은 별도 검증 계약 없이 채택하지 않는다.

## 배치와 자원

고정 175개 사진을 사전 등록된 25장씩 7개 배치로 처리한다. 원본 파일명·GT·불량 여부·
annotation을 보내지 않으며 worker 요청은 opaque ID, 고정 이미지 경로, byte/pixel SHA,
크기의 6개 필드만 포함한다. TRAIN542와 DEV175, 노출 이력 및 원본 라벨은 바꾸지 않는다.

새 추론 가드의 총 600초 중 180초는 GPU 작업자 종료 후 CPU 검증에 남긴다.
4 CPU·8GiB RAM·swap0·nice19·allocator 12,000MiB·fraction .25·context 여유 1,024MiB·
물리 GPU 여유 16GiB를 유지한다. 커널 제한·lease·호스트 압박·실제 NVML을 계속 읽고,
감시 간격이 .5초를 넘거나 경합·미확인 상태가 생기면 우리 작업부터 중단한다.
최초 Python은 `-I -S -B`이며 등록 runtime 검증 및 allocator 제한 후에만 모델을 호출한다.

image .3, region .1, score floor .005, NMS .5, native top100, common top5,
native1024·stride512를 고정한다. score는 보정된 확률이 아니다. 임계값 탐색·자동 채택은 없다.

## 실제 바이트와 정리 연결

학습 checkpoint는 최대 2GiB를 한 번 내려받아 원본 SHA를 검증하며 역직렬화하지 않는다.
256KiB 이하 chunk·8MiB/s·실제 소유 경로 및 host RAM/PSI 관측·로컬 disk reserve를 적용한다.
중단된 partial 파일을 보존한다. 추론 전후 checkpoint와 입력 전체 SHA 검사는 보호된 가드가 맡는다.

작업자 종료 후 고정 CPU helper가 private·단일 hardlink·0600·NOFOLLOW FD·identity를
검사하며 request, approval, predictions, guard/runtime/allocator/postexit 영수증의 원본을 수집한다.
읽기는 64MiB/s, SEQUENTIAL/DONTNEED, nice19·4 CPU·idle IO, host RAM 32GiB reserve와
PSI .5 및 최대 2초 관측 간격으로 제한한다. 모든 파일 읽기가 끝난 **뒤에** 외부 부모가
실제 unit/proc/NVML을 새로 관측한다. 빈 GPU 목록을 만들어 정리 증거로 사용하지 않는다.

`predictions.json` 원문과 SHA를 보존한다. 정확한 FP32 메타데이터 8개의 타입·값을 확인한 뒤
그 8개 필드만 뺀 `predictions-scoring-projection.json`을 별도로 생성한다. 채점용 파일을
원본 모델 출력으로 표시하지 않는다. 고정 `dfine_evaluation.py`는 변경하지 않는다.

`ConcreteDfineExecutionVerifier`는 등록된 batch report SHA와 원본 파일에서 다시 계산한다.
request·raw·projection·checkpoint·학습 provenance·approval·정책·실제 kernel readback·
runtime pre/post·allocator·PID/UID/start/cwd/PGID/cgroup·exit0·외부 정리를 모두 연결한 뒤에만
평가기 proof 객체를 반환한다. `cleanup_verified=true`나 dataclass 생성만으로 통과하지 않는다.

## 보존과 지표

`qa-output/dfine-lab-dev/runs/<recipe SHA>/run.json` 및 append journal을 OS lock으로 보호한다.
완료·실패·중단된 동일 recipe를 초기화하거나 자동 재실행하지 않는다. recipe는 checkpoint,
runtime, 소스, DEV 계획, 정책, 7배치 구성에 묶인다. 완료 캐시도 모든 실제 byte/receipt pin을
다시 검증한 뒤 사용한다. 원본 batch 보고서·출력·projection을 보존한다.

175개 전체가 검증된 경우에만 기존 scorer의 전체175 및 common clean157·top5 지표를 산출한다.
한 배치라도 실패·누락·미확인이면 전체 지표는 `None`이며 분모는 각각
53 positive/122 normal/93 GT, 35 positive/122 normal/59 GT를 유지한다.
성공과 실패 모두 full canonical 결과를 디스크에 저장하고 terminal에는 작은 요약과 경로·SHA만 출력한다.

이 결과의 역할은 노출된 DEV다. CAL·미사용 FINAL·공장 또는 회사 전체 제품군 검증으로 승격하지 않는다.
코드와 artifact 무결성은 일반 임의 코드에 대한 OS read-only filesystem sandbox 증명이 아니다.

## 검증 범위

새 부모 64개·새 가드 124개·기존 가드 107개·base 가드 56개·고정 bridge 32개,
총 383개 순수 검사가 통과했고 skip은 없다. 실제 로컬 FD 파일 바이트·alias 거절·
checkpoint stream·partial 보존·OS lock·원본 출력/projection 재계산을 검증했다.
Linux 커널·NVML·SSH transport·모델 결과는 명시적인 시험 fixture다.
실제 로컬 비ML 의존성 import와 기존 DEV CPU 영수증을 확인했지만 이 작업에서
SSH·ML·GPU·DEV 추론·성능 측정을 수행하지 않았다.
