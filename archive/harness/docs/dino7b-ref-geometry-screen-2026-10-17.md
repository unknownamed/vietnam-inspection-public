# 선정7B 정상 참조 외곽 규칙의 기능 검토

선정7B의 배경 점수 영향을 줄이기 위해 Casting 정상 REF32장에서 원형·타원형 외곽으로 검사 패치를 한정하는 규칙을 CPU로 검토했다. 원사진·REF/CAL/DEV 역할과 점수 계약은 보존했다. 이 단계는 정상 사진에서 부품 전체가 보존되는지 확인하는 기능 검토이며 모델 학습이나 DEV 성능 평가가 아니다.

원형 규칙은 REF19·21·28의 실제 상부 경계와 겹치는 패치를 제외했다. 타원형 규칙은 REF02·22·25·29의 내부 링을 외곽으로 잡아 넓은 금속 표면을 제외했다. 형상 적합 수치만으로 검사 대상 전체의 보존을 입증할 수 없어 두 규칙을 채택하지 않았다.

각 규칙은 REF32장만 확인했다. CAL/DEV 정책 점수·새 모델 forward·optimizer 갱신은 모두0회다. 따라서 검출률·정상 오탐·위치 성능의 향상 또는 실패 수치로 바꾸지 않는다. 원래 전체 화면 MAX 점수 정책·정상 bank·보정 기준을 유지하며 이 회차에서 반지름·여유폭·형상 탐색을 더 진행하지 않는다. 원 실패·노출·비용과 활성 SoliDAIR 작업을 보존한다.

로컬 영수증:

- 원형 REF 결과: `qa-output/casting-ref-circle-envelope-v1/REF32-result-v2.json`, SHA `fb3fb2a3a8d373f091107d7f18b18166884345a23f238808ad8b697d7018f0aa`.
- 원형 검토 판정: 같은 폴더 `Root-REF-review-rejection-v1.json`, SHA `17f7f31cd411b479857288356c00d6900bfa97a868cde649fc8c043364319e10`.
- 타원 REF 결과: `qa-output/casting-ref-ellipse-envelope-v1/REF32-result-v1.json`, SHA `4841fb1afe598746ec46ba92a857a5fcb544adf8f0e000181e0252d44d6a34f6`.
- 타원 검토 판정: 같은 폴더 `Root-REF-review-rejection-v1.json`, SHA `8b910361866432b8376a1a941d9950eea06723d705fe194fd2dd315a75d79ea3`.

사진·지도·원시 실행 산출물은 GitHub에 포함하지 않는다. 원95% 검출·2% 정상 오탐·위치90%·지원 유형F1 .90 목표와 정답·분모는 바꾸지 않았다.
