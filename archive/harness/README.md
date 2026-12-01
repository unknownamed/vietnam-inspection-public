# 부품 검사 하네스 개발 기록

발표용 화면 뒤에서 여러 검사 모델을 비교하고, 검수자가 사진에서 고른 영역과 결과를 다시 연결하는 과정을 담았습니다. 황대겸의 개인 개발 저장소에서 옮긴 코드와 테스트입니다.

| 궁금한 점 | 살펴볼 자료 |
| --- | --- |
| 후보 모델을 같은 조건에서 어떻게 비교했나요? | [실험 입력과 평가 결과의 구조](docs/candidate-experiments.md) |
| 사진에서 선택한 부위는 어떻게 검사로 넘어가나요? | [검사 영역 API](mnc_harness/roi_inspection_api.py) · [원본 좌표 복원 테스트](tests/test_dino_surface_geometry_v1.py) |
| 저장한 검사 결과는 어떻게 다시 확인하나요? | [저장 결과를 다시 읽는 코드](mnc_harness/Surface_saved_result_replay_v3.py) · [시연에서 저장한 PDF](../../docs/demo/report-ko.pdf) |

기능별 구현은 [mnc_harness](mnc_harness), 실험 조건은 [configs](configs), 검증 사례는 [tests](tests)에 있습니다. 이 폴더는 개발 당시의 자료입니다. 모델 설치 없이 검수 과정을 체험하려면 [한국어 시연 영상](../../docs/demo/inspection-ko.mp4)이나 [브라우저 시연](../../demo/demo.html)을 이용하세요.

개인 원본의 2,267개 파일 중 2,008개를 수록했습니다. 그중 578개는 장비 등 식별자를 예시값으로 바꿨습니다. 환경별 경로와 접속 설정, 공개 범위를 확인하기 어려운 자료 등 259개는 원본 백업에 보관했습니다.

[개발 과정과 주요 수정](../../docs/history/README.md) · [검사 코드와 테스트 실행 방법](../../docs/implementation.md)
