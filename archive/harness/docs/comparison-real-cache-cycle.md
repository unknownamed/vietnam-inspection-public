# 고정512 특징 캐시에서 실제 자율 후보 한 회차

```mermaid
flowchart LR
  A[실제 fixed512 WR50·동일 bank] --> B[TRAIN499 원점수 spool]
  A --> C[새 TRAIN43 원점수 export]
  A --> D[라벨 없는 DEV175 원점수]
  B --> E[검증된 단계별 index·f32 pack]
  C --> E
  D --> E
  E --> F[기존 native Codex planner → codegen]
  F --> G[WSL bwrap CPU TRAIN542 fit]
  G --> H[WSL bwrap CPU DEV175 predict]
  H --> I[소유 namespace 정리 검증]
  I --> J[부모 전체175·clean157 common5 고정 평가]
  J --> K[원장·실제 토큰·진단 feedback]
```

이는 고정 특징에 대한 새 후처리 후보다. 캐시 사용을 새 backbone 실행,
새 WR50·bank 학습, 임의 사진의 실시간 모델 추론으로 표시하지 않는다.
원 raw 격자는 cell8이며 2448×2048 사진은306×256 FP32 값을 가진다.
resize·smooth·정규화하지 않고 little-endian 원바이트를 포장한다.
사진 점수의 원래63tile max와 grid로 학습한 새 사진 판정은 다른 정책이다.

normal499는 자기 원본 사진에서 선택한 bank 행을 제외한 기존 spool을
재사용한다. 단, 전499장이 전역 coreset 선택에 영향을 주었으며 독립적인
leave-one-image-out 재학습이 아니다. 추가 TRAIN43과 DEV175는 동일한
고정 full bank를 사용한다. 각 index는 원본 encoded SHA·opaque ID·크기·
offset·격자 SHA·bank scope만 보유하며 정답이나 박스를 넣지 않는다.

`seeds/patchcore512-postprocess-v1/src/algorithm.py`는 실제 Torch CPU
학습 구현이다. 전체 TRAIN542의 사진 정답과56개 박스만으로 dense3×3
head와 사진 Linear head를 학습한다. normal499의 log-score 평균·표준편차,
고정 seed42, 한 epoch, BCE, finite loss/gradient/최종 파라미터 검사를
사용한다. 저장한 CPU weights를 실제 `weights_only=True`로 불러 DEV
격자를 예측한다. learned logit은 확률이나 CAL 신뢰도로 부르지 않는다.
모델의 실제 성능은 아직 측정하지 않았다.

`comparison_cache.py`의 새 정확한 runtime 형식은 기존 학습·평가 함수를
상속하고 `_run`의 단계에서만 cache asset을 선택한다. fit에는 TRAIN
index·pack 두 개만, predict에는 DEV 두 개만 마운트한다. fit 중 DEV
특징 파일도 읽을 수 없다. 원사진 bytes도 기존 runtime이 opaque ID의
`.image`로 staging하며 cache의 원본 SHA와 대응한다. 신규 factory는 이
정확한 runtime 형식만 추가 등록한다. 원 factory와 실행 소스는 수정하지
않으며 planner·pipeline·controller·scorer·취소 함수는 그대로 재사용한다.

실제 실행은 기존 native Codex transport 두 개, planner/codegen 각각의
private Windows Job, 하나의 owned cancellation scope, runtime의 WSL
namespace 취소를 연결한다. 등록한 Ubuntu-24.04 매핑과799MB Linux
Torch2.9.1 CPU bundle을 사용한다. torchvision이나 새 패키지 설치가
필요하지 않다. 현재 bundle의 실제 실증은 합성 tensor fit/predict이며,
이 seed의 실제 모델 실행이나 성능 실증을 대신하지 않는다.

새 launcher는 기본 비활성이고 첫 실제 회차를 한 번으로 제한한다.
등록 root·source SHA·seed·cache·ML bundle·원래79b8 데이터와401de cohort,
native 실행 파일·패키지·host bootstrap을 묶는다. planner 이전에 실제
cache 원점수 실행·정리 증빙의 고정 검증자가 반드시 필요하다. auth 파일
내용을 검사·출력하지 않으며 constructor 정보로 인증 유효성을 주장하지
않는다. 기존 SQLite의 실패·완료 dedupe와 실제 토큰을 보존한다. 토큰
결측은 None이고 기존 정리 불명확 lease를 초기화하지 않는다.

첫 planner에는 같은 실제 fixed512 보고서에서 독립 재검증한 full175 native,
clean157 native/common5의 TP·FN·FP·TN·정답 영역 대응 수와95/2 미달 여부를
8KiB 이하 집계로 전달한다. 사진 ID·원점수·박스 정답은 planner 문맥에
넣지 않는다. 목표 미달은 실제 후처리 후보를 개선할 관측이며 운영 승격은
아니다. 후보 평가 후에는 기존 controller가 검증한 진단 feedback을 보존한다.

`configs/comparison/patchcore512-autonomy-v1.json`은 실제 seed·데이터·
기존 환경의 source-only 등록 초안이다. **현재 cache는 null**이다.
추가43 export, 원 DEV175와 normal499의 검증된 pack, actual raw origin
검증자가 준비되기 전에는 AI·WSL·모델 실행을 거부한다. 이 차단은 가짜
cache나 synthetic fit을 실제 성능으로 대체하지 않기 위한 것이다.

`tools/prepare-comparison-score-cache.py`는 실제 complete512 원보고서와 새
TRAIN43 영수증을 받는 CPU 바이트 준비 명령이다. 검토된 exporter6189를
정확히 불러 원 normal499 spool과43·175 raw result를 독립 재검증하고
모든717개 격자를 대응한다. 기본 실행은 비활성이며 실제 모델을 불러오지
않는다. 원격·GPU·AI·WSL·프로세스 실행도 없다. 출력은 다음의 새 경로다.

- `runtime/comparison-autonomy-cache/patchcore512-v1/TRAIN/{index.json,score-grids.f32}`
- `runtime/comparison-autonomy-cache/patchcore512-v1/DEV/{index.json,score-grids.f32}`
- 같은 디렉터리의 `execution-proof.json`
- `configs/comparison/patchcore512-autonomy-cache-v1.json`

기존 출력은 덮어쓰지 않는다. 불완전 pack이나 최종 검증 실패로 남은 파일은
실행 등록이 아니며 조사·비용 기록을 지우고 재시도하지 않는다. 원래 대기
등록2456과 초기38건 source candidate는 당시 상태로 보존한다.

실제512 완료·43 export 후 Root가 실행하는 순서는 다음과 같다. 꺾쇠는
그때 확인한 실제 경로와 SHA이며 대체 수치나 임의 보고서를 넣지 않는다.

```powershell
.venv/Scripts/python.exe -B tools/prepare-comparison-score-cache.py --prepare --development-report <actual512-receipt.json> --development-report-sha256 <actual512SHA> --train43-report <actual43-receipt.json> --train43-report-sha256 <actual43SHA>
.venv/Scripts/python.exe -B tools/run-comparison-autonomy.py --inspect-registration --registration configs/comparison/patchcore512-autonomy-cache-v1.json --registration-sha256 <publishedRegistrationSHA>
.venv/Scripts/python.exe -B tools/run-comparison-autonomy.py --execute-one-cycle --registration configs/comparison/patchcore512-autonomy-cache-v1.json --registration-sha256 <publishedRegistrationSHA>
```

현재 검증52건은 pure cache·geometry·원runtime staging·source AST·정확한
생산 graph constructor와 명시적 byte fixture 검사다. Torch·이미지·WSL·
AI·연구실을 실행하지 않는다. 고정 full175가 모두 완료된 후에만 clean157
공통 비교를 산출하며, 공개 노출 DEV를 CAL/미사용 FINAL/공장 검증으로
승격하지 않는다.

## 실제 첫 회차: 실행·평가 완료, 성능 목표 미달

2026-10-16 실제 등록4a62와 같은 영구 원장으로 첫 planner→codegen→격리
CPU fit→전체 DEV175 predict→고정 평가가 완료됐다. 생성 후보는
`ef2fccbf...`이며 원 seed·고정 WR50·bank·평가 기준은 그대로다.
생성된 fit은 normal499의 다중 공간 스케일 통계 분포와 TRAIN 임계값을
추정했다. 통계 추정3pass/normal 격자1497회 읽기, optimizer update0,
TRAIN positive43 격자 읽기0이다. 최초 seed의 gradient head 구현과 실제
생성 후보를 구분하며, 이를 역전파 학습으로 기록하지 않는다.

| 실제 고정 평가 | TP | FN | FP | TN | 위치 대응 |
|---|---:|---:|---:|---:|---:|
| full175 native·common5 | 4 | 49 | 6 | 116 | 0/93 |
| clean157 native·common5 | 3 | 32 | 6 | 116 | 0/59 |

검출률은 full175에서4/53, clean157에서3/35이고 정상 오탐은6/122다.
95% 검출·2% 이하 오탐 목표를 통과하지 못했으며 위치 대응도 없다.
결과는 개선용 공개 DEV 증거이며 운영 선정·최종 자격·공장 검증이 아니다.

실제 AI 사용량은 planner16,165 +codegen26,764 =42,929토큰이다.
두 native Windows Job과 CPU fit/predict의 두 WSL namespace 정리 영수증을
보존했고, 독립 읽기 검증에서 동결 `score_predictions`로 원시175개 예측을
재계산해 저장 지표와 정확히 일치했다. 후보 snapshot·학습 파일·고정 binding,
동결 OS cleanup validator와 native cleanup validator, 원장 사용량·dedupe도
대조했다. 검증 전후 전체 실행 디렉터리 바이트는 그대로였다.

독립 증거는 `qa-output/comparison-autonomy-actual-v1/independent-first-cycle-replay.json`
(SHA `4ddbbc0f9c0aaa712bae20e167f6d4e56ec6d9af1223a48a1c4bdbc3e4920d8f`)다.
`tools/verify-comparison-real-cycle.py`는 full assembly나 cache 원점수 재처리,
DB 쓰기·AI·WSL·모델 실행 없이 보관된 첫 회차만 읽어 검증한다. 이 검증은
새 프로세스 관측을 수행했다는 뜻이 아니다.

service 종료 이유는 `loop_finished`다. controller에 남은 `user_paused`는
기존 자동 shutdown의 저장 라벨이며 실제 사용자가 일시 중지했다고
추론하지 않는다. 후속 회차는 같은 등록·원장·실패·토큰·feedback을 유지하고
새 후보를 계획해야 한다. 완료한 동일 후보의 무근거 재실행은 금지한다.
