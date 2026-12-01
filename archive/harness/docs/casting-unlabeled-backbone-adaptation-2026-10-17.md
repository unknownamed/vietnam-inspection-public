# Casting 무라벨 본체 적응 B50와 같은 다운스트림 비교

B50은 선정 DINOv3-7B의 실제 본체 일부를 갱신한 실험이다. native512 student forward 50회와 AdamW 50회를 완료했고, 마지막 블록 `layer.39.norm1/norm2`의 weight/bias 4개, 16,384개 파라미터에 유한한 비영 gradient와 BF16 bit 변화가 기록됐다. 나머지 본체 파라미터의 version은 유지됐다. head 학습이나 특징 추출만 수행한 결과가 아니다.

입력은 A의 적격 TRAIN512에서 원 JPEG SHA 순으로 고정한 32장이다. 라벨을 읽지 않았고 REF/CAL/DEV/TEST는 적응에 넣지 않았다. 원본 7B의 clean 특징 32개는 닫힌 기존 TRAIN 특징 17개와 A 신규 특징 15개에서 재사용했다. 각 patch L2 → 평균 → L2의 4096차원 표현과 같은 native512 geometry를 유지하고, 밝기만 바꾼 student와 clean 특징의 cosine 일치 및 고정 anchor 손실로 학습했다. 새 teacher forward·teacher 모델 복사·head optimizer는 모두 0회다.

종료 후 원 A cohort 라벨로 노출만 집계하면 32장은 원래 불량23·정상9, 50회 draw는 불량36·정상14다. 이 사후 집계는 worker 입력이나 손실에 라벨을 넣은 것이 아니다. 미상 자료를 정상으로 등록하지 않았으며 새 무라벨 데이터셋을 확보했다는 뜻도 아니다. 기존 허용 TRAIN을 라벨 없이 활용한 view-consistency 실험이다.

원 BF16 본체의 실제 gradient를 FP32 master AdamW에 연결하고 같은 4개 BF16 파라미터에 복사했다. 원본 가중치 파일과 기존 최고 head를 바꾸지 않았으며, checkpoint 1/25/50·마지막 optimizer/RNG 상태와 사진별 50회 노출 원장을 보존했다. 최종 50회만 다운스트림에 사용하며 DEV로 중간 상태를 선택하지 않는다. [실제 B50 실행 프로필](../configs/training/dinov3-7b-lastnorm-ssl-B50-owned-v1.plan.json).

실제 부모 실행은 97.266초, worker는 86.341초였다. GPU peak allocated는 13,666,223,104바이트, reserved는 13,755,219,968바이트다. 앞선 A의 고정 본체 추론 peak allocated 13,519,611,392바이트는 추론 측정이며 B의 학습 측정과 구분한다. 이 작은 파라미터·batch·해상도·환경에서 확인한 값으로, 전체 7B 학습 VRAM을 뜻하지 않는다. 두 번의 소유 프로세스/GPU 부재·cgroup 비움·source/runtime-post·SSH close를 확인했다. 원본 source와 전체 가중치의 기존 SHA/유효 FD identity를 재사용했으며 전체 환경·가중치를 다시 다운로드하지 않았다.

| 비교 구성 | 본체 optimizer | 다운스트림 head | 기존 DEV32 TP/FN/FP/TN | 추가 DEV128 TP/FN/FP/TN |
|---|---:|---|---|---|
| A: 원본 고정 7B + TRAIN512 | 0 | 실제 fresh200 완료 | 16/0/0/16 | 64/0/0/64 |
| B: 본체 norm B50 + 같은 TRAIN512 | 실제 50 | 실제 fresh200 완료 | 16/0/0/16 | 64/0/0/64 |

A는 같은 정상 CAL128의 MAX logit·strict `>`로 cut -2.891763687133789를 정했고 두 DEV 범위의 AUROC는 1.0이다. B800은 적응된 최종 B50에서 **같은 TRAIN512/CAL128/DEV160 사진**의 특징 800개를 새로 계산한 뒤 같은 head200·seed·정상 CAL MAX 규칙으로 비교했다. 특징 추출·정리 부모는 519.063초, 후속 CPU head200은 5.0128초였고 불량/정상 노출은 각 51,200회다. B의 정상 CAL cut은 -2.879155397415161이며 두 DEV의 AUROC도 각각 1.0이다. 새 특징 추출의 optimizer는 0회이고 새 CPU head의 실제 optimizer 200회와 구분한다. 두 소유/GPU 정리·source-post/SSH close와 후속 CPU Job 잔여0을 확인했다.

800장 계산은 B50 시작의 선행 조건이 아니었으며 별도 실행으로 이었다. 원 A 특징을 B 특징처럼 재사용하지 않았다. 새 표현에 맞춰 TRAIN512만으로 표준화를 다시 구하고 정상 CAL128 MAX 숫자 cut을 계산했으며, 정책·사진·평가 분모는 바꾸지 않았다. B50 학습 완료 자체를 성능 개선 근거로 쓰지 않고 같은 다운스트림 결과로 판단했다.

B는 A보다 미검출·정상 오탐이 줄지 않았으므로 **원본 고정 backbone+A512를 개발 최고 구성으로 유지하고 이 B 설정의 추가 학습을 연장하지 않는다.** 작은 DEV에서의 count·AUROC 동률이며 7B 본체 적응 전체의 상한을 뜻하지 않는다. B 가중치·head·optimizer/RNG·비용·노출은 보존한다. 위치·유형은 이 Casting 이미지 GT에서 미측정으로 유지한다. 반복 노출 DEV, known300 TRAIN-only 노출, 기존 CAL의 TEST alias 3장과 촬영/세션 독립성 unknown을 보존하며 독립 FINAL·전 제품·공장 자격으로 확대하지 않는다. 제품/API를 자동 교체한 결과도 아니다.

실행 방법은 검토·동결된 신규 부모의 `--freeze <Root 실행 동결> --prepare`, 이어 같은 동결로 `--execute`다. 실제 실행권자는 메인 하나이며 동일 세션을 중복 시작하지 않는다. 연구실 타인 보호·QUIET/STOP·현재 자원과 정확 UID/start/cwd/PGID/cgroup·두 정리 확인을 유지한다. 새 부모 v2는 보호 중단으로 최종 worker 결과가 없을 때만 닫힌 progress·원 update·부분 checkpoint를 회수하고 실패 상태와 실제 호출 unknown을 보존한다. 과거 v1도 별도로 보존한다.
