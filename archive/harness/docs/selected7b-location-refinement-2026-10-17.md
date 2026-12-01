# 선정7B 위치 개선 제한 비교 · 2026-10-17

이 문서는 새 위치 개선 시도와 실제 학습을 기록한다. 기존 Casting A512 API12·같은 downstream B50 동률 비교의 완료 결과와 제품 연결은 유지하며 반복하지 않는다. 작은 반복 노출 공개 DEV의 개발 결과이며 독립 FINAL·전체 제품·실제 공장 성능 자격이 아니다.

## 팀원 변경 검토와 MPDD 보존 지도 비교

팀원 commit `557bf50849bb8df0295cc0494732614fbac48ee4`의 위치·ROI·평가·학습 레시피 변경을 읽기 전용으로 검토했다. 검토 기록은 `qa-output/team-reference-review-557bf508-v1.json`이다. 원 저장소·동결 소스는 변경하지 않았고 vendor 코드를 import/실행하거나 가중치·pickle/joblib를 읽지 않았다. 기존 S2b 비교를 반복하지 않았으며 자동 제품 교체도 하지 않았다.

보존된 선정7B MPDD 지도에서 별도 NumPy hysteresis 후처리 한 가지만 실제 CPU2로 4.328초 비교했다. 새 모델 forward·optimizer update는 0회다. 이미지 TP10/FN6/FP0/TN16은 같고 정상 양성 pixel은 양쪽 모두 0이다. 아래 위치 지표는 불량16장 전체 분모의 semantic mask 결과이며 instance bbox 성능이 아니다.

| 지표 | 기존 지도 | 후처리 |
|---|---:|---:|
| 평균 양성 mask IoU | 0.2001049463 | 0.1814496716 |
| GT pixel recall | 0.2629092861 | 0.1778851315 |
| Pixel precision | 0.5627297794 | 0.7642988930 |

정밀도 상승과 함께 recall·IoU가 하락해 결과 전 고정한 유망성 기준을 통과하지 못했다. 이 후처리는 채택·연장하지 않는다. 자체 NumPy float32 half-pixel bilinear+border clamp를 썼으므로 vendor OpenCV와 수치/바이트 동일성을 주장하지 않는다. 원 결과와 소유 종료 기록은 `qa-output/selected7b-MPDD-cached-hysteresis-team557b-v1/result-v2.json` 및 같은 폴더의 `owned-completion-v1.json`이다.

## Surface TRAIN 진단과 실제 양성 sampling 학습

보존 TRAIN55 crop·원56 GT bbox를 진단했다. 56개 모두 양성 행을 갖고 좌표/할당·음성 GT 교차·양음성 중복 재계산 오류는 0이다. 양성행 6개 이하인 작은 GT25개는 instance의 44.64%이나 원 uniform 학습에서 양성 노출의 4.59%만 차지했다. 이는 노출 불균형 근거이며 미검출 원인의 확정이나 의미 mask 정확성 검증은 아니다. 진단은 `qa-output/surface7b-next-error-diagnostic-v1/diagnostic-v1.json`에 보존한다.

한 변경은 양성 patch행 균등추출을 원 GT instance 균등→해당 양성행 균등추출로 바꾼 것이다. 대조군은 TP1/FN11/FP0/TN20·원 위치0/20인 기존 uniform-normal head이며, 미채택 hard-negative head가 아니다. 원 음성 pool과 draw sequence·TRAIN 통계·seed·구조·AdamW·fresh200회·양/음성 각51200 draw를 유지했다. 원 GT별 draw 범위는 30–3041에서 837–984로 바뀌었다. CAL/DEV를 학습이나 checkpoint 선택에 넣지 않았다.

원 uniform-normal cache 256MiB만 4.984초에 전송하고 기존 로컬 TRAIN55 cache 276,480,000바이트를 재사용했다. 로컬 CPU4/private12GiB에서 실제 새 head200 optimizer 갱신을 완료했다(학습 연산 5.329초·parent 8.157초). 새7B 적재/특징 forward·CAL/DEV 평가는 이 학습에서 0회다. 이는 본체 적응이 아닌 저장 특징의 판정 head 학습이다. `qa-output/surface7b-instance-balanced-v1/owned-training-completion-v1.json`은 final200·소유 정리·source-post 확인을 기록한다.

## Surface 동일 평가 완료 · sampling 변경 미채택

별도 CPU4 연구실 job `00000000-0000-4000-8000-1d4cc745fa97`은 보존7B 특징의 CAL/DEV tile head score864개를 371.907초에 완료했다. 새7B 적재·본체 forward·optimizer 갱신은 0회다. 정상 CAL64의 새 final200 head logit MAX24.310163497924805·strict `>`로 cut을 정했으며 DEV로 cut이나 checkpoint를 고르지 않았다. 같은 DEV32(불량12/정상20)의 결과는 **TP1/FN11/FP0/TN20**이다. AUROC는 원 uniform-normal head의0.7541666667에서0.7666666667로 소폭 상승했지만 검출 수는 같았다.

원20 bbox·IoU≥0.5·최대1:1 채점의 native200/common5 모두 **위치0/20·예측1·박스 정밀도0/1**이다. 사전 gate인 FP0/20에서 TP≥2/12와 원 위치≥1/20을 모두 만족하지 못했다. 이 sampling 변경은 채택·연장하지 않으며 DEV cut sweep이나 같은 계산을 반복하지 않는다. 원 최선과 새 checkpoint·원 실패·비용·GT·노출은 보존한다. 작은 rank 지표 상승을 미검출/위치 개선이나 원목표 달성으로 바꾸지 않는다. 위치 성능 우선 과제는 여전히 해결되지 않았다.

실행의 두 소유 부재 점검·source-post·SSH 종료를 확인했고 원격 parent 보고서 SHA는 `d684387fc46c7aa71e4136e0cb44d9731faf02d40a05fc9dd1d6162de2a4a365`다. 같은 회차의 별도 로컬 CPU GT 채점은6.438초·소유 Job잔여0·source-post 성공이다. 모든 해당 실행 세션은 exit0으로 닫혔으며 활성 소유 프로세스는 없다. 학습·cached head 평가·GT 채점을 각각 구분한다.

최종 원 채점은 `qa-output/surface7b-instance-balanced-eval864-v1/Root-score-v1.json`(155,355바이트·SHA256 `d2f6e33680db6a1635c9f4df9dbf4fdf0b932f2a67c025a7c64bbd903236f79a`)의 `qualified_scored_after_local_training_and_remote_owned_cleanup` 상태다. 로컬 종료 기록은 같은 폴더의 `owned-CPU-score-completion-v1.json`이다. 학습 종료는 별도 `qa-output/surface7b-instance-balanced-v1/owned-training-completion-v1.json`이며 평가 중 optimizer0과 실제 학습200을 혼동하지 않는다.

공유 v2/357장 구성은 동일해 사진 재업로드는 0이다. 기존 Casting 개선·Surface 실패를 보존하고 원95%검출/2%오탐·위치90%/90%·유형 F1.90 목표를 낮추지 않는다. 이 문서만으로 운영 모델을 교체하지 않는다.
