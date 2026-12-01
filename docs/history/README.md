# 이전 개발 기록

처음에는 정상 부품 사진과 비교해서 의심 부위를 찾는 검사 앱으로 시작했습니다. 현장 시연을 준비하면서 **어느 영역을 검수자가 확정했는지, 그때의 결과를 나중에도 같은 보고서에서 확인할 수 있는지**가 중요해졌습니다.

| 시기 | 무엇을 만들었나 |
| --- | --- |
| 10월 8일 | 사진을 고르고 검사 결과를 검토하는 초기 앱을 만들었습니다. [초기 앱과 기획서](../../prototype) |
| 10월 16~18일 | 같은 표본에서 후보 모델을 비교하고, 선택한 모델을 사진 속 검사 영역에 연결했습니다. [모델 선택 기록](https://github.com/unknownamed/vietnam-inspection-public/commit/246366bc7a079259b783a8559ee9e7141ae1bef9) |
| 10월 18~20일 | 검수자가 여러 부위를 확정하고 이전 검사와 보고서를 다시 여는 흐름을 연결했습니다. [복수 영역 검수](https://github.com/unknownamed/vietnam-inspection-public/commit/14aacf412918f1c48695a4368e851b7e982a247c) |
| 10월 20~21일 | 로컬 배포 안내를 정리하고, 같은 검사 결과를 3개 언어의 영상과 PDF로 남겼습니다. [최종 보고서와 발표 패키지](https://github.com/unknownamed/vietnam-inspection-public/releases/tag/final009) |

## 개발하면서 달라진 점

**중단된 학습을 어디서 이어갈까?** 체크포인트를 저장하는 시점과 검사하는 시점이 겹치는 오류를 고쳤습니다. 이후 자원 부족으로 중단됐을 때는 저장한 상태에서 다시 시작하도록 했습니다. [체크포인트 검사 수정](https://github.com/unknownamed/vietnam-inspection-public/commit/e2018f36456bbc10cb4cbc2f73535d4457c532cf) · [중단 후 복구](https://github.com/unknownamed/vietnam-inspection-public/commit/66446477833d489a15637676e9c37129fa84e697)

**사진을 더 넓게 보면 불량 위치를 더 잘 찾을까?** 표면 검사에서 주변 영역까지 학습에 넣어 비교했지만 위치 검출 결과가 나빠졌습니다. 기존 기준을 유지하고 실험 결과를 남겼습니다. [비교 결과와 결정](https://github.com/unknownamed/vietnam-inspection-public/commit/5e2ac51d7d81bce0b5b0d26a7fe215c1c1d5c6f5)

**다시 연 보고서가 어느 검사 부위를 가리킬까?** 검수자가 확정한 영역의 버전과 계산 결과를 연결했습니다. 최근 나사산 검사에서 원본 보고서를 다시 열 수 있게 했고, 이후에는 저장 보고서를 인쇄할 때 마지막 부분이 출력되는 문제도 수정했습니다. [원본 보고서 복원](https://github.com/unknownamed/vietnam-inspection-public/commit/88d408c6ada3e68bd704a37742ed00411bb491d2) · [영역 버전 연결](https://github.com/unknownamed/vietnam-inspection-public/commit/4162b16429629d271676b927f1aade20989a61d1) · [인쇄 수정](https://github.com/unknownamed/vietnam-inspection-public/commit/be96ccd90b877d96a13afae1f52f0d5294622088)

**시연이 된 범위는 어디까지였나?** 기존 모델이 실행 중인 환경에서의 검수 흐름과 새 PC의 최초 설치·기동을 구분했습니다. 새 보고서 생성 시 세션 기록을 찾지 못한 사례도 배포 기록에 남아 있습니다. [당시 검증 범위와 남은 문제](../../archive/release/docs/guide/installation-status.md)

[개인 검사 하네스의 코드와 테스트](../../archive/harness/README.md) · [날짜순으로 전체 110개 변경 보기](commits.md) · [공개한 코드와 자료의 범위](../implementation.md#원본별-통합-범위)
