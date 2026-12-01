# Casting TRAIN256 head200과 CAL128의 제한 개선

후속 실제 제품 연결은 [Casting 이미지 head API·KO/VI·이력 검증](casting-head200-cal128-api-2026-10-17.md)에서 확인한다. 아래 실험 당시의 미연결 문구·원 결과/정책은 이력으로 보존하며 기존 제품을 자동 교체하지 않았다.

2026-10-17 공개 Casting 개발 평가에서 선정7B의 고정 평균 특징과 감독 image head를 제한 개선했다. 원 head200·정상참조·원 사진/정답·95%검출/2%정상오탐 목표·노출/실패/비용 이력은 보존했다. 새 계열 탐색이나 제품/API 자동 교체가 아니다. 새 CAL128 정책은 아래 두 작은 노출 DEV의 **이미지 count 목표**를 만족했지만 위치·유형·독립 FINAL·전체 제품·실제 공장 자격을 입증하지 않는다.

## 한 번씩 변경한 조건과 실제 결과

| 고정 평가 조건 | 기존 DEV32 · 불량16/정상16 TP/FN/FP/TN | 추가 DEV128 · 불량64/정상64 TP/FN/FP/TN | 해석 |
| --- | --- | --- | --- |
| TRAIN128 head200 · CAL64 | 16/0/0/16 | 59/5/1/63 | 추가128 검출률92.1875%로 목표미달 |
| 새 TRAIN256 fresh head200 · 같은 CAL64 | 16/0/1/15 | 64/0/1/63 | 미검출5→0, 기존32 오탐0→1; 보조160 오탐2/80=2.5%로 동시목표미달 |
| 같은 TRAIN256 head200 · 정상 CAL128 | **16/0/0/16** | **63/1/0/64** | 새128 검출98.4375%/오탐0%, 기존32 검출100%/오탐0%; 두 DEV 이미지count 목표충족 |

최종 보조 합산160은 TP79/FN1/FP0/TN80·검출률98.75%·정상오탐0/80이다. 기존32와 새128을 각각 보고하며 합산으로 약점을 숨기지 않는다. 원모델보다 좋아 보이는 조건을 같은 조건으로 가장하지 않는다. 처음 정상참조는 정상만의 적응이며 새 head는 양성·정상 TRAIN 감독적응이다. 모든 DEV는 이미 노출된 개발자료이고 미사용 시험이나 물리 촬영 세션 독립성이 보장되지 않는다. 원 위치·세부유형 GT와 해당 head가 없어 이 성능은 미측정이다. logit은 보정 확률이 아니다.

## TRAIN 범위 확대 · 실제200회 새 학습

기존 평가·REF/CAL·TRAIN과 확인된 원파일명/ID/JPEG·RGB SHA·알려진 파생파일의 basename 중복을 제외한 불량64·정상64장만 새로 고정해128forward·parent141.297초로 특징을 수집했다. 보존 특징352개를 재사용했고 기존 특징을 다시 계산하지 않았다. 원 TRAIN128+새128=TRAIN256(불량128·정상128)만으로 새 표준화·fresh Linear4096→1과 AdamW를 구성했다. 이전 head/optimizer를 읽어 중단점 재개로 가장하지 않았다.

CPU4.538초에 실제 weight/bias optimizer step 각각200·학습 전후 head SHA 변화·총51,200개 사진 노출(양성/정상 각각25,600)·200행 원장·50/100/200 저장물과 optimizer/RNG를 확인했다. 최종200회만 평가하고 DEV로 checkpoint를 고르지 않았다. 같은 정상CAL64의 새 head 최대 logit `-2.7589328289031982`·strict `>`로 채점했으며 원 head의 cutoff `0.8369177579879761`과 최고 저장물을 보존했다. 이 단계의 추가128 FN0과 기존32 FP1을 함께 기록하고 고정200회 뒤 추가 TRAIN 학습을 멈췄다.

## 정상 보정 범위 확대 · optimizer0회

다음 변경은 고정 TRAIN256 head·TRAIN 통계·두 DEV·MAX/strict `>` 규칙을 유지하고 정상 CAL64장만 추가한 것이다. 기존480개 특징/점수와 head를 재사용해 새 정상64장만64forward·parent104.765초로 계산했고 CPU2.370초에 같은 head의 정상CAL128 최대 logit `-1.9374415874481201`로 보정했다. 새 optimizer/기존480 재추론은0회다. 이는 임계값을 DEV로 고른 sweep이 아니라 결과 전에 고정한 정상 CAL 확대 적응 정책이며 원 CAL64 정책/점수는 변경하지 않는다.

CAL64 대비 추가 DEV128은 FN0→1·FP1→0, 기존DEV32는 FP1→0이다. 오탐 감소에 따른 미검출1개 증가를 숨기지 않는다. 원14/2/0/16 정상참조·TRAIN128 head·TRAIN256/CAL64·CAL128 저장물과 정책을 각각 남긴다. 양쪽 작은 DEV의 관측 count 기준은 만족하지만 정상80장 무오탐으로 모집단 오탐률2%나 전제품 정확도를 인증하지 않는다. 새 head는 기존 정상참조 Casting/MPDD API에 아직 연결하지 않았고 기본 R18 제품도 보존한다.

## 보호 중단·최소 수정·실행 자료

첫 CAL 실행 `00000000-0000-4000-8000-dc009f204acd`은 host PSI full avg10 0.54%가 고정0.5%를 넘어 중단됐다. 당시 가용 RAM 약64.616GiB·외부 GPU 식별자/점유는 안정적이고 우리 cgroup은 약11.49GiB/peak11.57GiB·high/max/OOM 이벤트0이었다. private cap 기여를 입증한 것으로 쓰지 않으며 PSI기준을 낮추지 않았다. 저장 벡터0과 실제 호출 수 미확정을 보존하고 성능0으로 바꾸지 않는다.

원 cleanup은 완료 marker가 없는 dead main 경합으로 false였고 원영수증을 성공으로 고치지 않았다. 후속 두 부재 확인은 별도 원장이다. 새 guard v2는 등록된 main의 fresh UID·시작·부모·private PGID·cgroup·현재 cwd 소실을 확인한 Z/X/x에 한해 marker 없이 자연 reap하도록 좁게 수정했다. live 소유/성공/source-post/최종두부재 검사는 유지했고 focused19개 결과를 재사용했다. 새 parent v3는 별도v2 locator를 사용해 원 실패를 보존했다. 수정 후 실제 job `00000000-0000-4000-8000-5e1c023abb23`의 자연종료·두 소유/GPU정리·source-post·SSH종료·private CPU Job 잔여0·같은 회차 채점을 확인했다. 타인 작업 종료·GPU reset은0회다.

개발 소스는 `tools/*casting-additional-train128-feature-v1.py`, `tools/run-lab-dinov3-7b-casting-additional-cal64-feature-v3.py`, 관련 guard와 `configs/comparison/casting-7b-head200-{train256,cal128}-v1.plan.json`이다. 원 실패의 parent/guard v1도 보존한다. 실제 실행은 검토·동결된 source와 기존 private 환경/가중치/입력·CPU학습/채점 QA 자산·단일 준비 run이 필요하다. 저장소 복제만으로 학습이나 제품 실행이 준비되는 배포 경로가 아니며 완료 run을 다시 시작하지 않는다.

원 영수증은 로컬 `qa-output/dino7b-casting-train256-head200-v1/`와 `qa-output/dino-7B-casting-additional-cal64-feature-v{1,2}/`에 보존한다. 실제 CAL128 결과 SHA는 `7e2e350455beeeb0c9919c712cb3558c54d5bb5acc0fe2a5c37bd5a57234892a`다. 평가사진 구성은 공유v2 총357장 그대로라 점수 변화로 사진을 다시 업로드하지 않았다. [공유 구성·원본 이용조건·노출한계](shared-evaluation-data.md), [이전 추가128 평가](casting-head200-dev128-2026-10-17.md).
