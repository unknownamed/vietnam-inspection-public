# Surface 7B: 같은 TRAIN의 밝기 변형 한 조건

선정한 원 정밀도 DINOv3-7B를 유지하고, 원 TRAIN crop 55개에 밝기 0.70 변형 한 종류를 추가했다. 기존 TRAIN 양성 fitting은 높지만 노출 DEV의 위치 성능이 낮고, REF 정상 꼬리 보강도 개선되지 않았다는 저장 진단에서 출발했다. 조명 변화가 실제 원인이라고 확정하거나 모델 계열의 상한을 주장하는 실험은 아니다.

## 사전에 고정한 비교

- 원 TRAIN 43사진·56개 bbox GT의 crop 55개만 변환한다. RGB8의 각 값 `v`에 정수 LUT `T[v]=(7*v+5)//10`을 적용한다. 원 사진·crop·GT·좌표·export index·patch label은 보존한다. 합성 변형이며 새 실사진 55장이 아니다.
- 원 33,259행과 REF32의 기존 정상 선별을 유지하고, 같은 TRAIN의 변형 특징 16,875행만 추가한다. 총 50,134행은 양성 5,590·음성 44,544행이다. 원 backbone은 고정하고 기존 통계·초기화·seed·residual32·AdamW·class 50:50·GT별 균등 기여 공식을 유지한다.
- fresh head 200회, 총 10,026,800 optimizer rowviews로 제한한다. 원 대조군의 6,651,800회보다 노출량도 늘어나므로 효과를 광도 변형 하나의 인과로 단정하지 않는다. 체크포인트 50/100/200과 optimizer/RNG를 보존하고 final200만 평가한다.
- 같은 정상 CAL64의 사진별 MAX 중 최댓값을 cut으로 삼고 strict `>`를 사용한다. 같은 노출 DEV32(불량12·정상20), 원 instance bbox20개, IoU≥0.5·1:1 매칭과 기존 예측 박스 정책을 유지한다. TRAIN/REF/CAL/DEV 역할을 바꾸거나 DEV에서 cut을 고르지 않는다.
- 사전 채택 gate는 TP≥3·FP0·원 bbox 매칭≥3·예측 박스 정밀도≥2/3이다. 미달이면 기존 최선을 유지하며 같은 설정 연장·재학습·cut sweep을 하지 않는다. 원95%/2%와 위치 재현율·정밀도 각90% 목표를 대체하지 않는다.

대조군 GTweighted200의 같은32장/원20GT 결과는 TP3/FN9/FP0/TN20·위치2/20·예측3·정밀도2/3·AUROC0.8041667이다. 기존 결과와 최고 저장물·제품 정책은 보존한다.

## 실제 실행과 보존

연구실 GPU3·CPU8–11·private RAM40GiB에서 신규 TRAIN 특징55회만 계산했다. worker146.913초, 두 소유 정리·수신까지293.313초이며, REF/CAL/DEV backbone 추론과 optimizer 갱신은0회다. 정확한 원 crop38,498,496B를 사용했고, 새 FP32 특징276,480,000B만 FD·SHA 검증을 거쳐 받았다. 원 특징을 재추출하지 않았다.

실제 로컬 CPU4·private Job8GiB의 fresh head200은44.328초에 끝났다. 다섯 파라미터 그룹의 실제200 업데이트, 원+변형 특징821,395,456B 단일 application read, optimizer/RNG·노출 원장, source-post·Job잔여0을 확인했다. 이 학습은 재실행하지 않는다.

두 연결 오류는 원 실패로 보존했다. 첫 caller는 Root가 등록한 절대경로를 상대경로 literal과 비교해 학습 전 optimizer0에서 멈췄다. 별도 caller 승인과 경로 정규화로 해결했다. 학습 종료 후 qualifier도 같은 가중치 파일의 상대·절대경로를 다르게 취급했다. 동일 SHA·크기·실제 파일과 다른 모든 자격 검사를 유지한 새 qualifier와 필요한 고정 SHA 연결만 추가했고, 완료200을 재사용했다. 빈 stdout 때문에 실패 영수증이 남지 않던 호출부도 해당 로그에만 빈 파일 핀을 허용하도록 좁게 보완했다. 원 소스·freeze·실패·비용은 변경하지 않았다.

동일864 특징의 CPU 평가를 연구실 CPU8–11·Torch3·private RAM12GiB에서369.344초에 완료했다. 공식 head864회와 첫 CAL의 thread 수 대조1회를 구분하며, 대조는 cut·GT 채점에서 제외했다. 새7B 추론·optimizer0회, 원 특징 재추출·재전송0회다. 자연 종료 후 두 소유 정리·source-post·SSH 종료를 확인하고, 로컬 owned CPU2의 같은 원GT 채점6.656초와 고정 gate 판단이 다음 Root 턴·예약 없이 이어졌다. 로컬 Job과 연구실 소유 프로세스 잔여0이다.

| 같은 노출 DEV32·원20 bbox | 기존 GTweighted200 | 밝기 변형 추가200 |
|---|---:|---:|
| TP / FN / FP / TN | 3 / 9 / 0 / 20 | 3 / 9 / 0 / 20 |
| 원 bbox 매칭 / 20 | 2 / 20 | 2 / 20 |
| 예측 박스·정밀도 | 3 · 2/3 | 3 · 2/3 |
| 이미지 AUROC | 0.8041667 | 0.7916667 |
| 정상 CAL64 MAX cut · strict `>` | 8.82055950164795 | 9.796365737915039 |

**사전 gate 미달로 채택하지 않는다.** 위치 매칭≥3을 충족하지 않았으며 나머지 세 조건은 충족했다. 기존 최선과 원목표·GT·노출·제품 정책을 유지하고 같은55 추출·200 학습·864 평가·cut sweep을 반복하지 않는다. 별도 cut 수치는 같은 정상 보정 규칙의 산출값이며 DEV 튜닝이 아니다.

보존 점수와 예측 박스 JSON만 비교한 후속 진단에서 32장 판정과 원 GT 매칭 대상도 모두 같았다. TP·FP·GT match의 추가/손실은0이다. 3개 예측 중2개는 같은 좌표이고 나머지1개는 높이4px 차이로 같은 GT 매칭을 유지했다. 원 GT20개 중14개는 두 head가 모두 놓친9사진에 있다. 이 저장 결과만으로 정상 CAL 응답과 TRAIN 외관 전이의 원인을 분리할 수 없어, 다음 제한 개선을 고르기 전에 원/변형 TRAIN의 고정 cut별·GT별 응답을 확인한다. 이 JSON 진단은 새 학습·추론·GT 재채점 없이 수행했다.

## 범위

약한 bbox patch supervision과 원 instance GT의 위치 평가를 구분한다. 픽셀 semantic GT나 회사 ROI를 instance GT로 만들지 않았다. 이번 작은 노출 DEV 결과는 미사용 FINAL·모집단·공장·다른 제품 성능의 증거가 아니다. 지원 유형 성능과 종단 유형은 이 실험에서 측정하지 않는다.

같은 회차의 [API14 화면·보고서 연결 검증](casting-api14-assessment-binding-2026-10-18.md)은 독립 제품 작업이다. 화면 서버와 CPU200의 실제 실행은44.321초 겹쳤지만 병렬 ML로 세지 않는다. 전체 학습→평가 자동 경로는 위 metadata 오류로 중단됐고, 보완 후 평가는 Root가 직접 이어 시작했다. 실제 평가→정리→GT 채점의 연결과 무제한 자율 개발 전체 순환을 구분한다. 추가 양자화·최종 배포 비교는 개발 완료 후다.

로컬 원 영수증은 `qa-output/surface7b-photometric70-TRAIN55-feature-v1/`, `qa-output/surface7b-residual32-GTweight-photometric70-local-head-v1/`, `qa-output/surface7b-photometric70-minimal-handoff-v1/`, `qa-output/surface7b-photometric70-minimal-handoff-v2/`, `qa-output/surface7b-residual32-GTweight-photometric70-eval864-v1/`에 보존한다. 실행 산출물·데이터·가중치는 Git 게시 대상이 아니다. 평가 사진 구성은 공유v3 그대로이며 ZIP 재업로드는 없다.
