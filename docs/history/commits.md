# 커밋별 개발 기록

[이전 개발 기록으로 돌아가기](README.md)

원본 커밋 번호를 누르면 해당 단계의 공개 변경 내역을 볼 수 있습니다. 초기 앱과 발표 패키지는 원래 Git 이력입니다. 하네스와 배포 이력은 원본의 순서와 날짜에 맞춰 재구성했습니다. 각 단계의 `HISTORY-NOTE.md`에 원본 번호와 변경 범위를 적었습니다.

## 10월 8일 · 검사 앱 기획과 초기 구현

| 날짜 | 변경 내용 | 커밋 |
| --- | --- | --- |
| 10.08 | 개발 명세와 재현 가능한 검사 코드 작성 | [f45f7ea](https://github.com/unknownamed/vietnam-inspection-public/commit/f45f7ea8f0c36b8e23af7612b099f90672fff3fa) |
| 10.08 | 검수자의 작업 순서와 서비스 구조를 도식화 | [f1cffeb](https://github.com/unknownamed/vietnam-inspection-public/commit/f1cffebe5926e449cb78e1632825d4444e1f2f65) |
| 10.08 | 공개 산업 이미지 사례를 사용한 기획서 작성 | [f12efbc](https://github.com/unknownamed/vietnam-inspection-public/commit/f12efbc7aabfb95c5453d06ee09fe8326d0aa97f) |

## 10월 16~17일 · 중단 복구와 후보 모델 비교

| 날짜 | 변경 내용 | 커밋 |
| --- | --- | --- |
| 10.16 | 검사 하네스 코드와 개발 문서를 첫 스냅샷으로 보관 | [724f53a](https://github.com/unknownamed/vietnam-inspection-public/commit/fcee4e8fd3ad383cc58c099b5aaeb843e8019046) |
| 10.16 | 자원 경합으로 중단된 학습을 재개하는 절차와 모델 비교 계획 추가 | [3894f15](https://github.com/unknownamed/vietnam-inspection-public/commit/eb34afb0d83468922da60a22a8587690501d9f8d) |
| 10.16 | 학습 상태를 넘겨받아 검사 영역 후보를 교체할 수 있게 구성 | [c98b7c9](https://github.com/unknownamed/vietnam-inspection-public/commit/9ae823c0e40a06dcf38334ab084f47f886f91677) |
| 10.16 | 학습을 이어가고 DINO 후보의 실행 조건 확인 | [4445947](https://github.com/unknownamed/vietnam-inspection-public/commit/992a6e4a68eef455310e6ec8f31b13a5fc7f4a7a) |
| 10.17 | 모델 상태 복구와 중단 기록 보존 확인 | [ffc613a](https://github.com/unknownamed/vietnam-inspection-public/commit/474b03937936a5970f81153e686d2671f6ea42b2) |
| 10.17 | 저장된 체크포인트에서 후보 학습 재개 | [61ac7a9](https://github.com/unknownamed/vietnam-inspection-public/commit/0e6ebe7693032d06be3c626dd2d51ea820ff6dc9) |
| 10.17 | 체크포인트를 기록하는 중에 검사가 시작되는 타이밍 오류 수정 | [3c915db](https://github.com/unknownamed/vietnam-inspection-public/commit/e2018f36456bbc10cb4cbc2f73535d4457c532cf) |
| 10.17 | 자원 부족으로 멈춘 지점에서 같은 학습 상태 복구 | [95dc2f4](https://github.com/unknownamed/vietnam-inspection-public/commit/66446477833d489a15637676e9c37129fa84e697) |
| 10.17 | 모델 후보를 같은 조건에서 비교하는 평가 절차 정리 | [76e2a90](https://github.com/unknownamed/vietnam-inspection-public/commit/5b71f8df89860e3eca2ce8a2c2934108fcc0673c) |
| 10.17 | 중간 DINO 체크포인트를 고정 표본에서 비교 | [a8aebb0](https://github.com/unknownamed/vietnam-inspection-public/commit/20e95cd533ee570b41cf8ef47e90d145cf58bf31) |
| 10.17 | 추가 학습 범위와 후보 선택 기준 설정 | [516275e](https://github.com/unknownamed/vietnam-inspection-public/commit/aa0843078d8233376eea293c02f2766819b5788c) |
| 10.17 | 선정한 7B 체크포인트에서 제한된 추가 학습 진행 | [0c576a8](https://github.com/unknownamed/vietnam-inspection-public/commit/951931ae62a449460eef6a0636f8f27d4f8cfbc7) |
| 10.17 | 7B 추가 학습 범위와 단계별 비교 계획 정리 | [a5f5633](https://github.com/unknownamed/vietnam-inspection-public/commit/fd21686105b8bb7fae98916d08d3ef71db50fcdb) |
| 10.17 | 7B 상태 메시지를 한 번에 기록하고 D-FINE CPU 비교 범위 설정 | [0259adf](https://github.com/unknownamed/vietnam-inspection-public/commit/55493c114fa45933e74245c424af3ff820c2fbe0) |
| 10.17 | D-FINE 후보를 CPU에서 별도로 비교하는 설정 추가 | [35cf529](https://github.com/unknownamed/vietnam-inspection-public/commit/a4ab396f3c01b4477a0df2262de36a49547daaad) |
| 10.17 | 기존 D-FINE 결과를 재사용해 고정 표본 157개 비교 | [fed213c](https://github.com/unknownamed/vietnam-inspection-public/commit/cffa7e6b05752d8f0da8fa9abb6fc52cbb14db05) |
| 10.17 | 7B 모델의 78개 부분 표본 평가 추가 | [9fe34d7](https://github.com/unknownamed/vietnam-inspection-public/commit/33bbf4c56809fc8b1396f4445aa595e9e34fb7bd) |
| 10.17 | 완료된 7B 추론을 재사용해 공개 표본으로 적용 범위 점검 | [3cf8708](https://github.com/unknownamed/vietnam-inspection-public/commit/c85fd898f60533a04d40dd76545bfaed21014c3c) |
| 10.17 | 7B 평가와 별도로 D-FINE의 전이 결과 확인 | [db0926f](https://github.com/unknownamed/vietnam-inspection-public/commit/0e95b166cbf740697269052214bd85e92331a26c) |
| 10.17 | R18을 우선 후보로 선택하고 학습 세트에서만 개선 실험 | [fd68e99](https://github.com/unknownamed/vietnam-inspection-public/commit/72e91fa13466d590f52f46233ee8a646eb6f7d67) |
| 10.17 | 같은 157개 표본으로 R18 변경 효과 측정 | [78fcc05](https://github.com/unknownamed/vietnam-inspection-public/commit/cf9c814ed355cd6f8c8882c3bee31a81219d6e03) |
| 10.17 | R18의 기존 표본 선별 결과를 재사용하고 검사 영역 연결 | [44103d6](https://github.com/unknownamed/vietnam-inspection-public/commit/e8b3cfbe96a9c4e1802c2dda078718102b84b54b) |
| 10.17 | R18 학습에서 양성 표본을 제한적으로 복원 | [de9fa09](https://github.com/unknownamed/vietnam-inspection-public/commit/7abb94d177b3f0f77b5b1ed2d143edce07d13d4b) |
| 10.17 | R18의 관심 영역과 어려운 정상 표본 추출 방식 조정 | [65b9df9](https://github.com/unknownamed/vietnam-inspection-public/commit/a2ead23daad2b3b385592c1f14ccd4fab8e8fbc2) |
| 10.17 | 양성 학습 표본의 범위를 실제 추론 타일에 맞춤 | [7a57db0](https://github.com/unknownamed/vietnam-inspection-public/commit/77dd27c176e007f66ac0a88b7d40cf224adda65b) |
| 10.17 | R18 모델을 단독으로 내보내고 이동한 환경에서 검사 영역 재확인 | [99702b6](https://github.com/unknownamed/vietnam-inspection-public/commit/d339caa872e89ef8e6fe5442541c4a9391e9a05c) |
| 10.17 | 정상 이미지에서 균일하게 영역을 잘라 학습하는 방식 비교 | [75fa3e7](https://github.com/unknownamed/vietnam-inspection-public/commit/e4f7183db5487538ab199d802947c856b19fb02a) |
| 10.17 | R18 학습률을 안정화하는 단계를 한 차례 시험 | [9693e72](https://github.com/unknownamed/vietnam-inspection-public/commit/92b0ca72f41bdba017a7f3d7463b6d6c0fe6893b) |
| 10.17 | 새 COCO R18 설정과 고정 모델의 제품 적용 비교 | [d412041](https://github.com/unknownamed/vietnam-inspection-public/commit/4148c4bba70cebe451704140e0faff59602e7e3f) |
| 10.17 | 주조 부품의 정상 참조 후보를 비교하고 실패 사례 보존 | [fc89caa](https://github.com/unknownamed/vietnam-inspection-public/commit/4c73ebbd1a40b95e751bb8b76825ce7856bef565) |
| 10.17 | MPDD 비교 후 DINO-L 정상 참조 방식에 집중 | [e7df60c](https://github.com/unknownamed/vietnam-inspection-public/commit/366759e435990da6bcdb18f10e1241893669a9db) |
| 10.17 | 공통 평가 자료의 버전과 비교 절차 기록 | [4f8e786](https://github.com/unknownamed/vietnam-inspection-public/commit/19dbcd81df7e07c2d0fce0bc2d6d9ec25f40f8a3) |
| 10.17 | DINO 추가 학습 결과와 R18의 한 배치 제품 비교 기록 | [4885f14](https://github.com/unknownamed/vietnam-inspection-public/commit/404e24fd257c6d0105e712795af98aef86d33baa) |
| 10.17 | 통제된 S2b 실험과 기존 7B 정상 참조 결과 비교 | [e2ed9fc](https://github.com/unknownamed/vietnam-inspection-public/commit/1a5ac4a0d14debb7e7e171c93f277c31223af1b3) |
| 10.17 | DINOv3-7B 정상 참조 방식을 후속 개발 대상으로 선택 | [515d93f](https://github.com/unknownamed/vietnam-inspection-public/commit/246366bc7a079259b783a8559ee9e7141ae1bef9) |

## 10월 17~18일 · 검사 영역과 보고서 연결

| 날짜 | 변경 내용 | 커밋 |
| --- | --- | --- |
| 10.17 | 정상 특징을 모은 참조 데이터로 제품 사진 한 건 조회 | [dc0b1ad](https://github.com/unknownamed/vietnam-inspection-public/commit/ee1610e776b4be2b62fefec845cbbdc72cb56a96) |
| 10.17 | 검사 영역 설정과 검수자의 조작 순서 문서화 | [02d1ceb](https://github.com/unknownamed/vietnam-inspection-public/commit/5cd2d07bad11696ffd0d6ad257dcedea60215c96) |
| 10.17 | 선택 영역의 7B 검사 API와 저장 보고서 연결 | [886016b](https://github.com/unknownamed/vietnam-inspection-public/commit/94950fb909f10861977abb89aebd3aa20654c96a) |
| 10.17 | 팀의 대체 실행 자료를 보존하고 기업 로고 표시 옵션 추가 | [46f38af](https://github.com/unknownamed/vietnam-inspection-public/commit/6c0f81fe17ac4c72e979074068585df9fb605b1a) |
| 10.17 | 브랜드 색상과 검사 결과 문구 정리 | [62fcedd](https://github.com/unknownamed/vietnam-inspection-public/commit/2279a3c35738ae74814460573bc3a0a1a8c1893f) |
| 10.17 | 대규모 리팩터링을 최종 전달 준비 단계로 연기 | [40e539c](https://github.com/unknownamed/vietnam-inspection-public/commit/6e59a4075920f21d6f3527cfc44d943d8a6126d3) |
| 10.17 | 확정한 검사 영역의 참조 버전을 7B 검사에 연결 | [cbc9c34](https://github.com/unknownamed/vietnam-inspection-public/commit/3869810123a27af9cb201acfb94c85ed5af1998e) |
| 10.17 | 고정한 7B 모델의 표면 측정 경로 추가 | [d52dfec](https://github.com/unknownamed/vietnam-inspection-public/commit/00f2084f7df22a69435c0a706e540d045c4979d1) |
| 10.17 | 한국어·베트남어 검사 화면에 브랜드와 간결한 문구 적용 | [9016bb4](https://github.com/unknownamed/vietnam-inspection-public/commit/98f46deb971a506c80d9c8e0d2c0fafb07a84da1) |
| 10.17 | 선택한 7B 실행 경로와 CPU 분류기 평가 결과 기록 | [ca927b0](https://github.com/unknownamed/vietnam-inspection-public/commit/814717796c8cf7e0ea04f24e98e5016e42a1280a) |
| 10.17 | MPDD 검사 API와 추가 개발 표본 평가 기록 | [1c30b89](https://github.com/unknownamed/vietnam-inspection-public/commit/061fc67e84b5914cd11be51f664afc26d819f259) |
| 10.17 | 주조 부품 학습·보정 실험과 표면 패치 분류 코드 보존 | [17ac700](https://github.com/unknownamed/vietnam-inspection-public/commit/87788e0a73c94f8d03fe81576d17d6a464770beb) |
| 10.17 | 주조 부품 분류 결과를 확정 영역과 이중언어 보고서에 연결 | [2c70ec2](https://github.com/unknownamed/vietnam-inspection-public/commit/554701c1d9c0f73362b8da5d1821c151619455c9) |
| 10.17 | 표면 위치 학습 결과를 기존 기록에서 확인 | [a919ebb](https://github.com/unknownamed/vietnam-inspection-public/commit/74cd7a8299bdab38e58f82d2232013b37eb8b90d) |
| 10.17 | 주조 부품 학습량을 늘린 결과와 표면 오탐 후보 학습 결과 기록 | [526a54c](https://github.com/unknownamed/vietnam-inspection-public/commit/d2c3f8013266ee6cf49d424df6af89921df5e386) |
| 10.17 | 7B 모델 일부를 추가 학습한 뒤 주조 부품 결과 비교 | [c7eafdc](https://github.com/unknownamed/vietnam-inspection-public/commit/0f2cabb70fdff012cb5a893fd34281b5517a43df) |
| 10.18 | 7B 위치 검출 결과를 확인하고 기존 정책 보존 | [9877c0f](https://github.com/unknownamed/vietnam-inspection-public/commit/7d3d97db163d0ad2bd1d2bc5f45d9453da73680d) |
| 10.18 | 위치 보정 방법과 지원 가능한 불량 유형 평가 | [5ef0bf1](https://github.com/unknownamed/vietnam-inspection-public/commit/247deadf6341e977898b06726d61088116faf248) |
| 10.18 | 전체 표본에서 목적함수를 비교하고 빠진 항목만 평가 | [ca47118](https://github.com/unknownamed/vietnam-inspection-public/commit/e6446bdfcaeabacde0aed0544af219522fed4e04) |
| 10.18 | 위치 분류기의 용량과 주변 영역 설정을 바꾼 실행 코드 추가 | [480e3f6](https://github.com/unknownamed/vietnam-inspection-public/commit/e72d4fe876ef0ad9b64ca70e061edb613dd14a79) |
| 10.18 | 위치 분류 실험을 마치고 후속 평가 범위 확정 | [543431f](https://github.com/unknownamed/vietnam-inspection-public/commit/03411dae19b38a0463b17ea47be40902e28a1e10) |
| 10.18 | 7B 위치 분류기를 개선하고 선택 영역 번역 검토 옵션 추가 | [c92f9d5](https://github.com/unknownamed/vietnam-inspection-public/commit/983b512e6e10dbe8a1af1f6e7d5e565147f1b9ce) |
| 10.18 | D10 학습 표본 확장 실험 기록 | [74a3665](https://github.com/unknownamed/vietnam-inspection-public/commit/020f923327e77c41e95d9078d3c4218913380b0f) |
| 10.18 | 정상 참조 표본을 추가하고 채택 조건 점검 | [3290f21](https://github.com/unknownamed/vietnam-inspection-public/commit/605b13c5002e21892f5e51b692881f1ecd0eff6c) |
| 10.18 | 주변 문맥을 추가했을 때 위치 검출이 나빠져 기존 기준 유지 | [abc81de](https://github.com/unknownamed/vietnam-inspection-public/commit/5e2ac51d7d81bce0b5b0d26a7fe215c1c1d5c6f5) |

## 10월 18일 · 표면·나사산 평가와 검수 흐름

| 날짜 | 변경 내용 | 커밋 |
| --- | --- | --- |
| 10.18 | 나사산의 확정 영역을 유형 조회와 한국어·베트남어 보고서에 연결 | [43cf621](https://github.com/unknownamed/vietnam-inspection-public/commit/ec7ef9a9764da526ffc14d532d97341fabd048e2) |
| 10.18 | 최근 나사산 검사와 저장한 원본 보고서 이력 복원 | [e34f26f](https://github.com/unknownamed/vietnam-inspection-public/commit/88d408c6ada3e68bd704a37742ed00411bb491d2) |
| 10.18 | 정상 참조 표본 추가 실험의 기각 결과 기록 | [1d302d6](https://github.com/unknownamed/vietnam-inspection-public/commit/aad61764efcd665342c1f220fbdaa5f533624f97) |
| 10.18 | 주조 부품 계산 결과를 검토한 영역 버전에 묶고 조명 실험 기록 | [e9f5c53](https://github.com/unknownamed/vietnam-inspection-public/commit/4162b16429629d271676b927f1aade20989a61d1) |
| 10.18 | 양성 영역에 여백을 주었을 때 위치 성능이 떨어진 결과 기록 | [89c63b3](https://github.com/unknownamed/vietnam-inspection-public/commit/4b324716f592cf4af636b0f5d6802193b063d6c2) |
| 10.18 | 고정한 후보 상자의 위치 보정 결과 기록 | [84fa075](https://github.com/unknownamed/vietnam-inspection-public/commit/64cc8ac211a2bc9011888cf5899884911ebc0bcb) |
| 10.18 | 표면 사진을 9개 타일로 검사하고 개선에 실패한 실험도 보존 | [ba768cc](https://github.com/unknownamed/vietnam-inspection-public/commit/17ed8d5e2d8d304adc8ff3808a262c2bdc3c1b63) |
| 10.18 | 검토된 실행 흐름과 표면 적응 학습 기록 보존 | [39d76b4](https://github.com/unknownamed/vietnam-inspection-public/commit/636c00c3ab565adee8389d6c3805072ef15d1e5c) |
| 10.18 | 채널 변환 실험 결과를 확인하고 기존 표면 모델 유지 | [4fd6a2b](https://github.com/unknownamed/vietnam-inspection-public/commit/dad7ae83ea2ad25e584a48758ee53a438beb614a) |
| 10.18 | 기존 적응 학습 상태를 재사용하는 범위 정리 | [10bc830](https://github.com/unknownamed/vietnam-inspection-public/commit/db9c5b4dd297427ae9d07db2e35df63668a3c943) |
| 10.18 | 표면 학습 표본 446개 실험의 코드와 근거 보존 | [b78a90a](https://github.com/unknownamed/vietnam-inspection-public/commit/685b866140b14f240523752ba98fa00a3c2d1f27) |
| 10.18 | 표면 비교 실험 종료와 자원 보호 중단, 나사산 후속 실험 시작 기록 | [571835c](https://github.com/unknownamed/vietnam-inspection-public/commit/d530dd8f7350ac34e7570085d973567f16a91fac) |
| 10.18 | 나사산 검사의 전체 흐름 평가와 표면 후속 실험 기록 | [e88bdd6](https://github.com/unknownamed/vietnam-inspection-public/commit/561d18e33b50cec4c2b6e9fbef6138fb93d5f2ef) |
| 10.18 | 표면 446개 실험을 마치고 검토된 D10 실험 이어가기 | [7f3bd51](https://github.com/unknownamed/vietnam-inspection-public/commit/98d2957231c269132b13d3ff47e864de0fc3c110) |
| 10.18 | 팀 간 비교 기준과 분류기의 직접 평가 결과 기록 | [f7c2244](https://github.com/unknownamed/vietnam-inspection-public/commit/2245a092290a1c92f5076dfbd9a181851f8d18ed) |
| 10.18 | 나사산 모델 비교 결과와 저장된 점수 지도를 이용한 평가 정리 | [5cfd750](https://github.com/unknownamed/vietnam-inspection-public/commit/9fb639ac96afad99f7860134b0613735925b9a79) |
| 10.18 | 추가 성능 실험보다 제출용 제품 완성을 우선하기로 결정 | [4041dc0](https://github.com/unknownamed/vietnam-inspection-public/commit/d6bfcd6f34659f5e3f372a60f512ead0be9a674b) |
| 10.18 | 나사산·주조 부품 검사 요청 취소와 재시작 흐름 확인 | [0d1caf4](https://github.com/unknownamed/vietnam-inspection-public/commit/8370a856dd4b58b36e819a9bc798ade023ef7b25) |
| 10.18 | 검수 작업 흐름을 하나의 실행기에 연결 | [31a63ad](https://github.com/unknownamed/vietnam-inspection-public/commit/e7044e66d73d075930e6e4450aa5563e3f993e58) |
| 10.18 | 복수 검사 영역과 메모리에 적재된 모델을 재사용하는 흐름 확인 | [89c519b](https://github.com/unknownamed/vietnam-inspection-public/commit/14aacf412918f1c48695a4368e851b7e982a247c) |

## 10월 19~20일 · 검수 화면과 안정 버전

| 날짜 | 변경 내용 | 커밋 |
| --- | --- | --- |
| 10.19 | 상주 모델의 입력 검증을 수정하고 복수 영역 보고서 확인 | [2614e74](https://github.com/unknownamed/vietnam-inspection-public/commit/0e35db914f339c302f2a5dfa00ef67f63058e41f) |
| 10.19 | 이름을 붙인 영역의 저장 보고서와 HTTPS 프런트엔드 연결 | [bc373e2](https://github.com/unknownamed/vietnam-inspection-public/commit/11d87676e6ac8a34bd40a53164952f4258384f68) |
| 10.19 | 상주 모델의 보호 상태 전달을 고치고 제품의 남은 문제 기록 | [9e7d205](https://github.com/unknownamed/vietnam-inspection-public/commit/034adad185c0c95bf1aeecec8b38905ce99e4429) |
| 10.19 | 모델 소유 상태를 유지하고 저장 보고서 요약 표시 수정 | [4365d36](https://github.com/unknownamed/vietnam-inspection-public/commit/bb1e35acc12702f605aae1a35b79832839a95f5b) |
| 10.19 | 저장 보고서 인쇄 시 마지막 부분 출력 문제 수정 | [e5e7ed9](https://github.com/unknownamed/vietnam-inspection-public/commit/be96ccd90b877d96a13afae1f52f0d5294622088) |
| 10.19 | 등록 사진의 촬영 안내를 연결하고 대기 중 상태 조회를 줄임 | [28b52df](https://github.com/unknownamed/vietnam-inspection-public/commit/b5b38cfa9bfc64d28e0574b7fd773496fe26eb75) |
| 10.19 | 참조 사진 검토와 팀 모델의 보호된 추론 흐름 복구 | [83c0815](https://github.com/unknownamed/vietnam-inspection-public/commit/0263826fba25e64d9b2ec4164ebfef73df28e86a) |
| 10.19 | 부품 유형과 보고서 관찰 기록 연결 | [d626c2b](https://github.com/unknownamed/vietnam-inspection-public/commit/08fe7d70ca7bfc7b72ff25742c3fc23a88ffe90a) |
| 10.19 | 공통 검사 문구와 원본 결과 탐색 흐름 연결 | [b0ef763](https://github.com/unknownamed/vietnam-inspection-public/commit/314764c83aa56f52671b58ea7a640923a7e6cf46) |
| 10.20 | 요청 취소 동작을 유지하고 릴리스의 기존 결과 조회 확인 | [4390326](https://github.com/unknownamed/vietnam-inspection-public/commit/f47132a1f88fa3016c4a0ecae85ca6f25a97fbc3) |
| 10.20 | 검증한 ZIP을 로컬 안정 버전으로 고정 | [3b01d84](https://github.com/unknownamed/vietnam-inspection-public/commit/7c9842ea4fd9dae3e11da5d84eaad93efcc1e38f) |
| 10.20 | 한국어·베트남어 로컬 시연, 구조, 측정 결과 안내 | [a1fdd2b](https://github.com/unknownamed/vietnam-inspection-public/commit/6960191da1c805c14937ae7eb2c09afd6bf03448) |
| 10.20 | 베트남어 시연 자막에서 빠진 글자 표시 수정 | [ca5fd2d](https://github.com/unknownamed/vietnam-inspection-public/commit/77172f093ff5d2cd9e548a8e36a612b87d1e7775) |
| 10.20 | 전체 설치본의 검증 범위와 새 보고서 생성 문제 기록 | [fb468ed](https://github.com/unknownamed/vietnam-inspection-public/commit/2f2b3e098fefb365b0643390155b553164d89001) |
| 10.20 | 검수 절차를 보여주는 한국어·베트남어 도식 추가 | [1153975](https://github.com/unknownamed/vietnam-inspection-public/commit/5c29e04662d424feac0147fde46d5bd6ba4394fa) |

## 10월 20일 · 로컬 배포와 사용 안내

| 날짜 | 변경 내용 | 커밋 |
| --- | --- | --- |
| 10.20 | 배포 저장소 시작 | [37c8f1a](https://github.com/unknownamed/vietnam-inspection-public/commit/330fad964498f31437710f6c4ed04273f1d67b09) |
| 10.20 | 한국어·베트남어 배포 안내와 실제 화면 녹화 추가 | [a3bbf9f](https://github.com/unknownamed/vietnam-inspection-public/commit/56164b2c3d810d0ee69bf05a389728a0c6d5b342) |
| 10.20 | 시연 GIF를 브라우저 표시 크기로 다시 인코딩 | [83b760a](https://github.com/unknownamed/vietnam-inspection-public/commit/19f4b9a8c9948fe56c184c8dd6b5e10404ebee1f) |
| 10.20 | 로컬 제출 패키지와 실행 가능 범위 문서화 | [bcedf4e](https://github.com/unknownamed/vietnam-inspection-public/commit/24c18d5f67f9e0c81b51e009128956e16aed2f14) |
| 10.20 | 검사 하네스의 폴더 구성과 역할 안내 | [b3d8c70](https://github.com/unknownamed/vietnam-inspection-public/commit/991eb665abb25d5f3ecf7752f000ab2699e20e09) |
| 10.20 | 화면·하네스·모델이 요청을 처리하는 과정 설명 | [bb8712a](https://github.com/unknownamed/vietnam-inspection-public/commit/e08f60a8de07d8cba6c05ce2fa7bf90c33f36b22) |
| 10.20 | 검사 버튼에서 모델·보고서까지 이어지는 처리 흐름 정리 | [9803ffb](https://github.com/unknownamed/vietnam-inspection-public/commit/8ccf2a359e79d9e487e52e814f6037cc7b7971d7) |
| 10.20 | 제출 구성에서 사용하지 않는 소스 복사본 항목 제거 | [b9411a5](https://github.com/unknownamed/vietnam-inspection-public/commit/62f31e3c1b29bae2d8f1b850d32ef2c42b4ce754) |
| 10.20 | 한국어·베트남어 안내에 배포 링크 추가 | [30718bf](https://github.com/unknownamed/vietnam-inspection-public/commit/9209456ae74d5b6ad91abd542c88f3347b05b70e) |

## 10월 21일 · 최종 발표 패키지

| 날짜 | 변경 내용 | 커밋 |
| --- | --- | --- |
| 10.21 | 3개 언어의 시연·보고서·평가 그래프 공개용 패키지 구성 | [a011ded](https://github.com/unknownamed/vietnam-inspection-public/commit/a011ded6eef09383f3b292b50d8104e328fbfe80) |
| 10.21 | 제출 소스와 발표 녹화를 각각 ZIP으로 연결 | [5a5adac](https://github.com/unknownamed/vietnam-inspection-public/commit/5a5adac859cece5155f0b57a28c6a56ef1feabd5) |
| 10.21 | 최종 시연에서 저장한 한국어·영어·베트남어 보고서 연결 | [86116d4](https://github.com/unknownamed/vietnam-inspection-public/commit/86116d4571fa681afab3f5638fdbbe9135aae081) |
