후속 D10·고유 REF 정상 보강·native 문맥 양성 증강은 모두 실제 학습/동일864평가/같은 원GT 후 미채택으로 끝났다. 현재 GT기여도200 최선 TP3/FN9/FP0/TN20·위치2/20을 유지한다. [native 증강 결과와 연속 진단](selected7b-native-context-augmentation-2026-10-18.md)·[D10 비교](selected7b-GTweighted-D10-controlled-comparison-2026-10-18.md)·[정상 특징 보강](selected7b-REFappend-normal-support-2026-10-18.md). 아래 기존 학습·양자화 측정·실패는 보존하며 추가 양자화는 개발 완료 후다.

# TRAIN 응답 진단 연결과 로컬 양자화 시험

## 완료 결과와 유지할 모델

Surface residual200은 원 CAL64·DEV32(불량12/정상20)·원 bbox20에서 TP3/FN9/FP0/TN20, 위치1/20·예측4·정밀도1/4다. 이어학습400은 같은 특징·정답에서 TP2/FN10/FP0/TN20, 위치1/20·예측2·정밀도1/2다. AUROC는 각각0.7291666667/0.8166666667이다. 400의 검출 악화와 사전 gate 실패를 보존하고 residual200 실험 분기를 유지한다. 원95%/2%·위치90% 목표는 미달이며 Casting A512 API12·기존 R18 제품을 교체하지 않았다.

유형 T7은 정답 위치를 제공한 Thread DEV27 ROI(14불량사진)에서26/27·조건부 macro F1 0.9610389610이다. 이는 검출부터의 유형 성능이나 제품 유형 연결이 아니다. [기존 학습·같은 평가·조건부 유형의 실제 기록](selected7b-residual32-context25-progress-2026-10-18.md)을 재사용하며 완료한 계산은 반복하지 않는다.

## 하네스의 실제 계획·코드 생성

기존 최소 연결은 평가 종료 확인→소유 GT채점→108보존지도 진단→다음 제한 준비를 실제8.078초에 수행했다. 전체 독립 개발 순환이 완성된 것은 아니다. [최초 연결 범위](continued400-transition-actual-scope-2026-10-18.md)를 보존한다.

그 후 원 TRAIN56 GT 지원·크기·보존200/400 적합도 메타데이터 감사를 소유 CPU에서0.328초에 완료했다. 43양성사진의56 GT 모두 선택 양성행을 갖지만, 저장된 요약에는 각 행·GT의 고정 CAL 기준 대비 점수가 없다. 이 공백을 측정할 진단을 기존 planning provider가 실제 한 번 제안했고 Root가 과학 계약을 검토했다.

| 실제 호출 | 요청 설정 | 결과 | 보고 토큰 | 종료·정리 |
| --- | --- | --- | --- | --- |
| 기존 planning provider1회 | gpt-6.1-sol/high | 구조화 제안1개 | 24,992 | lease·Job잔여0·source-post 확인 |
| 기존 CodexCandidateBuilder1회 | gpt-6.1-sol/medium | 단일 `src/diagnostic.py` 생성·물질화 | 32,740 | 107.047초·lease·Job잔여0·source-post 확인 |

요청한 식별자는 CLI가 수용했다. 실제 backend 모델은 별도 확인되지 않아 null로 유지한다. 보고 토큰의 unknown 기록은 모두0이며 reasoning 토큰은 input/output 합계에 다시 더하지 않는다.

새 진단은 원 TRAIN/REF33,259행(양성2,795/음성30,464)·544,915,456바이트 특징을 한 번 읽어 보존200/400 head의66,518행-view를 비교한다. optimizer·새7B·DEV추론은0이다. 각 head의 원 CALcut(200:10.280920028686523, 400:17.4913272857666) strict `>`를 유지한다. 원 GT 식별은 `(사진 SHA, 사진 내 원 GT index)`이며56 GT를 임의 전역 라벨로 바꾸지 않는다.

생성물의 첫 정적 검사는 `sys.byteorder` 읽기를 import 허용 목록이 차단해 실패했다. 모델의 `eval()` 모드 호출을 동적 내장 `eval()`과 함께 금지하는 규칙 충돌도 확인했다. 원 생성물·실패·토큰 기록을 보존하며 AI를 재호출하지 않는다. 새 검증 버전에서 이 두 사용만 좁게 검토한다. 생성물의 사용되지 않는 초기화 SHA 상수 오기는 별도 파생 사본에서만 원 seed 값으로 복원한다. 원본 생성 소스는 수정하지 않는다.

새 정적 검토와 Root 소스 검토 뒤 기존 WSL/bubblewrap/seccomp 경계의 좁은 worker에서 **실제 진단을153.532초에 완료**했다. 새 namespace·seccomp·native import 검증을 후보 import 전에 수행했고, 원 특징544,915,456바이트를 한 번만 읽었다.33,259행·66,518행-view·정확16,630행/head 중간점과 저장된 기존 logit0 개수·극값 비교가 모두 통과했다. 원행/GT/역할·고정cut의 저장 출력도 신뢰 worker가 별도로 대조했으며 재추론0·optimizer0·DEV추론0이다. OS namespace·payload·Windows Job 정리와 source-post를 확인했다. 전체 독립 개발 순환의 완성으로 확대하지 않는다.

| 보존 head | 원 TRAIN 양성 중 고정 CALcut 초과 | 해당 행이 있는 원 TRAIN GT | 원 TRAIN/REF 음성의 cut 초과 |
| --- | --- | --- | --- |
| 200 | 1,045/2,795 | 40/56 | 0/30,464 |
| 400 | 633/2,795 | 36/56 | 0/30,464 |

이는 **TRAIN 진단**이며 DEV 위치 검출률이 아니다.400의 logit0 적합도 개선에도 더 높은 원 CALcut 대비 양성 지원은 감소했다. 단순 추가 update가 위치 개선을 보장하지 않는 관측이며 인과나 모델 계열의 상한을 입증하지 않는다. cut은 조정하지 않는다.

실제 실행 중 준비에 약99초가 걸렸다. 기존 경로에는69회의 개별 `wslpath` 호출과 지정 Linux runtime 무결성 검사가 있으며, 개별 소요시간 기록이 없어99초 전부를 한 원인으로 단정하지 않는다. 실행은 자연 종료했으므로 중단·재실행하지 않았다. 게시·화면은 이 경로의 선행조건이 아니었다.

## 로컬 INT8 실제 실패와 측정 범위

RTX4070Ti12GiB의 단일 LLM.int8 프로필을 실제 시도했다. 원9개7B 가중치와 별도 bitsandbytes0.50.2 설치 사본을 재사용하고 원 환경은 변경하지 않았다. 고정 A512 QUERY1/native512·원 head·원 CALcut에 대한 기술 시험이며, 새로운 GT 정확도 평가나 제품 교체가 아니다.

| 항목 | 실제 관측 |
| --- | --- |
| 배치 | 로컬 GPU4070Ti·CPU4·독립 Windows Job16GiB |
| 실제 실행 | 58.204초, 모델 로드 중 종료 코드 `0xC0000005` |
| 완료 경계 | 모델 로드 완료0·추론 완료0·optimizer0 |
| GPU 여유 | 시작10,345MiB·최소5,134MiB |
| 시스템 RAM 여유 | 시작42,532,937,728B·최소36,649,742,336B |
| 우리 프로세스 | peak commit17,173,323,776B·peak working set6,062,039,040B |
| 종료 확인 | 독립 Job잔여0·두 PID/GPU 부재 확인·source-post 통과 |

프로세스 커밋은 설정한16GiB 한도17,179,869,184B에 근접했다. 한도가 기여했을 가능성과 네이티브 오류를 구분해야 하며 OOM이나 GPU 용량 부족으로 확정하지 않는다. 이 시도의 정확도는 미측정이고 실패를 성능0으로 바꾸지 않는다.

## 로컬 INT4 NF4 실제 구동 완료

사용자 계약에 따라 같은 INT8을 재시도하지 않고 별도 NF4 한 프로필을 실행했다. 원 가중치·별도 bitsandbytes0.50.2 site·A512 head·CALcut은 재사용했다.280 Linear는 NF4 packed uint8/BF16 compute·double quantization 없음이며 나머지 파라미터는 BF16이다. CPU/disk offload는 없다.

| 항목 | 실제 관측 |
| --- | --- |
| 소유 실행 | 로컬4070Ti·CPU4·28.250초, 새 로드1회·같은 QUERY1의4 forward |
| 로드·추론 시간 | cold load18.983초, 첫0.541초, warm0.317/0.288/0.333초 |
| GPU 최대 | allocated5,152,702,464B(약4.80GiB), reserved5,328,863,232B |
| RAM·커밋 | 시스템 여유 최소36,691,312,640B, 우리 peak commit17,116,405,760B·peak working set5,938,462,720B |
| 설정 한도 | 독립 Job24GiB,20GiB soft notification의 violation flags0; 한도는 실제 수요가 아님 |
| 보존 BF16 대비 | feature cosine0.9988507628·L2 0.0479411259·최대차0.0050779879 |
| 고정 head 점수 | BF16 logit6.3360013962→NF4 7.0499477386; 원 cut-2.8917636871에서 판정 일치 |
| 반복·정리 | 네 특징 SHA/점수 동일·반복차0·technical gate 통과·Job0·두 PID/GPU 부재·source-post 확인 |

한 사진의 기술 구동 통과이며 정확도·위치·유형·실제 로컬 제품/배포 자격은 아직 아니다. INT8 대비 양자화 방식과 Job16→24GiB 용량이 함께 바뀌었으므로 성공 원인을4bit만으로 단정하거나 INT8 지원 불가로 결론내리지 않는다.

같은 NF4·원 head/정책의 넓은 비교도 **실제186 forward·92.516초에 완료**했다. QUERY1의 검증된 점수1개를 재사용해 Casting159+유형27만 새로 계산했다. TRAIN/CAL/REF·임계값·head 갱신은0이다. 모델 로드는16.767초,186 forward 합55.541초·중앙값0.290초다. 최대 GPU할당5,152,702,464B·시스템 RAM 여유 최소37,245,661,184B였으며 Job·두 PID/GPU 정리·source-post를 확인했다.

| 같은 원 사진·GT·운영 조건 | 보존 BF16 | NF4, 원 head/CALcut 유지 |
| --- | --- | --- |
| Casting DEV32(불량16/정상16) | TP16/FN0/FP0/TN16 | TP16/FN0/FP0/TN16 |
| Casting DEV128(불량64/정상64) | TP64/FN0/FP0/TN64 | TP64/FN0/FP1/TN63 |
| Casting160 고유 사진 | TP80/FN0/FP0/TN80 | **TP80/FN0/FP1/TN79**, AUROC1 |
| Thread GTROI 조건부 유형27 | 26/27·macroF1 0.9610389610 | 같은26/27·macroF1·혼동행렬`[[10,0],[1,16]]` |

NF4 Casting의 불량 검출률80/80·정상 오탐률1/80=1.25%는 작은 노출 DEV에서 원95%/2% 수치 안이다. 그러나 원 정밀도보다 오탐이1건 증가해 **사전 무악화 gate는 실패**했다. 유형의 조건부 무악화 gate는 통과했지만 end-to-end 유형·Casting 위치/유형 GT·독립 FINAL·공장 자격은 미측정이다. 원 실패·최고 저장물·제품 기본값을 보존하고 자동 교체하지 않는다.

정상 전용 보정도 **128 CAL forward·71.5초에 완료**했다. 원128 정상 CAL의 순서·사진·A512 head·TRAIN 통계는 유지하고, 사전에 고정한 `MAX128 정상 점수/strict >`만 적용했다. 새 cut은-2.333108425140381이며 정책을 먼저 저장한 뒤 기존160 DEV 점수를 재사용했다. 새 DEV/유형 추론·optimizer·head 학습·cut sweep은0이다. 보정 후 같은 DEV32는16/0/0/16, DEV128은64/0/0/64, 합160은 **TP80/FN0/FP0/TN80·AUROC1**이다. 원 BF16cut 전이의 오탐1건과 새 정상 보정을 별도 정책으로 보존한다. 기존 CAL의 TEST alias3장과 노출 DEV/작은 표본·위치/종단 유형 미측정 한계는 그대로다. cold load16.900초·128 forward 합38.194초·GPU allocated5,152,702,464B/reserved5,328,863,232B·Job0/두 PID·GPU 정리/source-post를 확인했다.

최신 사용자 순서에 따라 **추가 INT8 재시험과 최종8/4비트 비교·로컬 배포 판단은 제품 개발 완료 후**로 미룬다. 현재 모델 성능 개선·제품 완성을 우선하고 측정 결과를 재사용한다. Windows Application Error/WER에서 원 INT8 child PID21448과 일치하는 `torch_cpu.dll` 오프셋`0x66187b9`의 접근 위반을 확인했다. CPU 로딩/스테이징 네이티브 경로까지 좁혀졌지만16GiB 커밋 한도의 인과·OOM은 미확정이다.24GiB 재시험 초안4개는 미검증·미동결·미실행 상태로 보존했다. 원 환경과 제품을 자동 교체하지 않는다.

위치 개선은 독립 경로로 residual200의 기존 class-balanced BCE·모든 행·초기화·CPU200 recipe를 유지하면서 **양성의 원 GT별 기여도만 균등화**하는 새 학습을 실제 완료했다. 로컬 CPU4·200 optimizer update·32.688초·원 특징544,915,456B 한 번 읽기·Job0/source-post를 확인했다. 양성 가중치 `(2795/56)/해당GT행수`의 이론 합은2795이며 FP32 합2795.0000188946724의 반올림 차이를 기록했다. 기존 양성/음성50:50 균형은 유지했다. 초기 Root의 전체 행수 분모 가정은 원 trainer와 달라 **실행 전 폐기**했고 두 클래스 평균의 원 가중치를 유지했다. 기존 linear minibatch GT균등 실험과 관련된 근거이며 개념의 최초 실험으로 주장하지 않는다.

새200 head의 같은864개 CAL/DEV 특징 평가는 연구실 CPU4·private12GiB에서 실제 시작했으나 **79.015초에 CPU PSI 보호 중단**됐다. stop은 `cpu_psi_some_avg10_risk_limit_exceeded` 한 가지이며 CPU some27.76%>기준20%, CPU full0·memory PSI0·IO some/full0.05%·RAM74,247,798,784B 여유였다. OOM·정상 wall 중단·모델 성능0으로 쓰지 않는다. 원 두 소유 정리/source-post/SSH 종료는 성공했다.

CAL0–94의 **95지도는 원 job·head·특징 SHA·geometry·metadata와 원격/로컬 지도 SHA를 대조해 재사용 자격을 확인**했다. 원 시도의 전체 호출수는 unknown을 유지하며 저장95개를 전체 시도수로 바꾸지 않는다. 남은769(CAL481/DEV288)의 특징51,606,716,416B는 원격 캐시에 있어 전체 전송·7B 재추론 대신 누락분의 head 계산만 잇는다. 원 guardian과 Torch4가 같은4 CPU를 공유한 것은 확인했지만 이것만으로 CPU PSI의 원인을 확정하지 않는다. 새 CPU 프로필은 guardian 여유를 둔 Torch3·원 PSI 보호를 유지하고 첫 누락 CAL 한 타일의4/3 thread 수치 대조1회를 별도 비용으로 고정한다.769공식 지도와 diagnostic1회를 구분하고 원95개를 재계산하지 않는다. 자연 종료·필수 소유/정리·원 소스 검증 후 기존 CAL64 MAX strict>/DEV32/20bbox의 ownedCPU2 채점으로 연결한다. 사전 gate(TP≥3·FP0·원bbox일치≥2·정밀도≥0.25)와 기존200 최고 저장물·원실패는 보존한다. 현재 소유/실행은 짧은 재개 인덱스와 새 원 영수증을 우선한다.


## GT가중200 실제 동일 채점 완료

원95 CAL 지도와 새 누락769개를 합친864고유지도를 **같은CAL64 MAX/strict >·DEV32·원20bbox**로 채점했다. 새tail은 CPU8–11/Torch3에서367.547초에 끝났고, 첫 누락 타일의4/3thread 출력 차이는9.5367431640625e-7로 사전1e-5 이내였다. 이 진단1회는 공식769지도·CALcut·GT채점에 넣지 않았다. 새실제770 head호출·7B/optimizer0·특징51,606,716,416B 원격 읽기·원95재계산0이며 원 실패79.015초/전체시도호출unknown은 보존했다. 정상wall한도 없이 자연종료·두소유정리/source-post/SSH종료 뒤 준비0.188초→ownedCPU2 GT채점7.062초를 한 고정 대기-채점 경로가 자동으로 이었다.

| 동일 조건 | matched 원 residual200 | GT기여도 가중200 |
| --- | --- | --- |
| 이미지 TP/FN/FP/TN | 3/9/0/20 | 3/9/0/20 |
| 원20GT 위치 일치 | 1/20 | **2/20** |
| 예측 박스 정밀도 | 1/4 | **2/3** |
| 이미지 AUROC | 0.7291667 | 0.8041667 |
| 정상CAL64 MAX cut | 10.280920028686523 | 8.82055950164795 |

같은규칙의 새정상CALcut이며 DEV로 cut을 고른 결과가 아니다. 사전TP≥3/FP0/위치≥2/정밀도≥.25 gate를 통과해 **선정7B의 새Surface 위치 실험 최선**으로 보존한다. 불량 검출3/12·위치2/20·박스정밀도2/3으로 원목표에는 미달한다. 작은 노출DEV·weak bbox TRAIN·95개Torch4+769개Torch3의 선언된 운영차이를 보존하며 전제품/현장 자격·제품 런타임 교체로 확대하지 않는다. `configs/comparison/surface7b-location-best-v1.json`은 실험 선택 원장이며 실제 제품 등록이 아니다. 같은200/95/769/864학습·평가를 반복하지 않는다. 다음은 이미 확보한 관련TRAIN D10의 추가양성행만 정확히 재사용 가능한지 확인하는 한 변경 준비다.

추가 ROI/UI 작업은 별도로 실제API13 경로의68검사와 원 A512 엔진 등록 검사를 완료했다. [제품 연결과 남은 범위](roi-translation-review-2026-10-18.md). 양자화 원v1계획은 당시 동결 자료로 바이트를 보존하며 현재 실행 순서는 `configs/product/local-7b-quantization-finalization-v2.plan.json`이 우선한다. 게시에서 제외한 개인경로 포함 소스/계획은 원바이트로 로컬에 남는다. 특히 `mnc_harness/surface7b_train_response_os_v1.py`와 INT8/NF4/GT가중 학습의 개인경로 계획은 Git에 포함하지 않으므로 게시 소스만으로 실행 환경을 재현했다고 주장하지 않는다.

## 원 영수증 위치

로컬 QA 원장은 Git 게시 대상이 아니다. 공유 소스와 아래 영수증 위치 안내만으로 전체 실행 환경을 재현했다고 주장하지 않는다.

- TRAIN 감사: `qa-output/surface7b-TRAIN56-metadata-audit-v1/owned-audit-completion-v1.json`
- planning: `qa-output/surface7b-TRAIN56-planning-once-v1/owned-planning-completion-v1.json`
- 코드 생성·원 정적 실패: `qa-output/surface7b-train-response-codegen-v2/codegen-result-v1.json`, `owned-codegen-completion-v1.json`
- 정적 파생 사본 검토: `qa-output/surface7b-train-response-generated-v3/Root-reviewed-candidate-handoff-v1.json`
- 실제 OS 진단: `qa-output/surface7b-train-response-diagnostic-v1/owned-diagnostic-completion-v1.json` (SHA256 `3621e5eb1bb55fd2b7079c55ba2fb988440bc85bc677fcfae1a846decc0bc5af`)
- INT8 원 실패·비용·정리: `qa-output/local-7b-int8-preparation-v1/owned-probe-completion-v1.json` (SHA256 `88ebfa73e531acd51b66d62903c36f78b8daeefab77ac296c195775ff43edbaf`)
- NF4 실제 구동·정리: `qa-output/local-7b-int4-preparation-v1/owned-probe-completion-v1.json` (SHA256 `bb5f9d499c62bce9420d3f1ac33c539a0c16ea05b4dde0ba21dbf44424881c6e`)
- NF4 넓은 비교: `qa-output/local-7b-NF4-dev160-type27-v1/owned-probe-completion-v1.json` (SHA256 `04b93fd4d861afdeb0700d19d4b5e95d7963de2f6b597c604292d1e51eea458c`)
- GT가중 학습: `qa-output/surface7b-residual32-GTweight-local-head-v1/owned-training-completion-v1.json`
- GT가중 첫 평가/자동 채점 실패: `runtime/surface7b-residual32-GTweight-eval864-v1/prepared.json`, `qa-output/surface7b-residual32-GTweight-eval864-v1/eval-score-chain-completion-v1.json`(원 보호 중단·fail-closed 보존)
- 현재 소유·실행·후속 인덱스: `qa-output/continuation-state.json`

공개 개발의 노출 DEV·작은 표본·GT/적응 조건을 유지한다. 유형 GT나 위치 GT를 발명하지 않으며 실제 공장 성능·운영 자격·독립 로컬 배포는 입증되지 않았다. 평가 사진 구성은 바뀌지 않아 공유v3 ZIP을 다시 업로드하지 않는다.

- NF4 정상 CAL128 실제 완료: `qa-output/local-7b-NF4-CAL128-adaptation-v1/owned-probe-completion-v1.json` (SHA256 `e9fb358c0d97d98d68a98087e42279024655fec48049f2f7f9fe396908c357e1`)
- 원 INT8 충돌 근거·개발 후 보류 초안: `qa-output/local-7b-int8-retest24-v1/old-INT8-WER-diagnosis-v1.json`, `DEFERRED-draft-status-and-pins-v1.json`
- GT가중95부분 자격: `qa-output/surface7b-residual32-GTweight-eval864-v1/closed-partial95-inventory-v1.json`

- GT가중 동일채점: `qa-output/surface7b-residual32-GTweight-aggregate-v1/Root-GTW-score-v1.json` (SHA256 `ac05f5f8ac0b633980b5fc8ce7b290b70b720b81e001824f17da019bd34719a5`)
- 실제 자동 종료→채점: `qa-output/surface7b-residual32-GTweight-aggregate-v1/wait-score-result-v1.json` (SHA256 `8873152d62a08d7810b4364da2a9ac9b4e5ab9750ea50cfb00ea4ebccf4c6059`)
