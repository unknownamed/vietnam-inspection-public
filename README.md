# M&C 부품 외관 검사 도우미

**검수자가 사진에서 표시한 부위와 판정 이유를 같은 보고서에 남기는 제조 AI 프로젝트입니다.**

**최우수상 · FPT코리아상 (3등)**<br>
2026년 10월 · 베트남 하노이 FPT대학교 · CWNU SW-DNA² 글로벌 프론티어 프로그램 글로벌 산학 해커톤

[한국어 시연 영상](docs/demo/inspection-ko.mp4) · [Tiếng Việt](docs/demo/inspection-vi.mp4) · [English](docs/demo/inspection-en.mp4) · [시연에서 저장한 검사 보고서 PDF](docs/demo/report-ko.pdf)

<a href="docs/demo/region-editor.png"><img src="docs/demo/region-editor.png" width="720" alt="공개 샘플 사진에서 검사 영역 세 곳을 표시하고 선택한 부위의 위치를 조정하는 화면"></a>

시연의 **부위 검토** 단계입니다. 오른쪽 목록의 번호는 사진에 표시한 위치와 대응합니다. [저장한 보고서의 같은 부위 보기](docs/demo/inspection-regions.png)

[공개 데이터 실험 결과](#무엇을-실험했나요) · [이전 개발 기록](docs/history/README.md) · [발표 자료 다운로드](https://github.com/unknownamed/vietnam-inspection-public/releases/tag/final009)

## 현장에서 가져온 질문

금속 표면에 밝은 자국이 보일 때, 다음 검수자는 사진의 어디를 다시 봐야 할까요? 팀은 M&C Electronics Vina가 제시한 제조 현장 과제에서 출발해, 의심 부위를 찾는 단계와 사람이 확인한 내용을 보고서에 옮기는 단계를 연결했습니다.

| 시연에서 하는 일 | 화면에 남는 결과 |
| --- | --- |
| 부품 사진을 열고 검사할 영역을 조정합니다. | 검수자가 확정한 부위마다 번호와 위치가 붙습니다. |
| 부위별 검사 결과와 근거를 검토합니다. | 어떤 흔적을 다시 확인할지 사진과 대조해 기록할 수 있습니다. |
| 검수 의견을 편집하고 보고서를 저장합니다. | 사진·표시 위치·의견이 한 PDF에 모입니다. |

영상은 공개 샘플 사진과 저장된 분석 결과를 사용한 대회 시연입니다. 아래 실험은 모델의 분류 성능을 별도로 측정한 기록입니다.

**직접 시연하기** · 저장소를 내려받아 [demo/demo.html](demo/demo.html)을 브라우저로 엽니다. 공개 샘플을 선택하고 검사 부위를 조정한 뒤, 검수 의견이 보고서에 어떻게 반영되는지 확인할 수 있습니다. 시연에 쓰이는 이미지와 스크립트가 모두 포함되어 있습니다.

## 무엇을 실험했나요?

같은 사진을 썼을 때 추가 자기지도학습(SSL)이 불량 유형 분류에 얼마나 도움이 되는지 확인했습니다. 원본 DINOv3와 추가 학습한 DINOv3를 각각 고정하고, 같은 분할과 학습 방법으로 각 모델의 분류기를 새로 학습했습니다.

| 공개 데이터 평가 | 원본 + 새 분류기 | 추가 SSL + 새 분류기 |
| --- | ---: | ---: |
| MSDD 불량 8유형 · macro AP | 62.31% | 62.46% |
| MSDD 불량 8유형 · macro F1 | 50.60% | 50.65% |
| GasLids 정상·균열 · F1 | 97.70% | 97.70% |

MSDD에서 추가 학습에 따른 평균 정밀도 차이는 **0.15%p**였고, GasLids의 F1은 표시 정밀도에서 같았습니다. 비교에는 두 공개 데이터셋의 고유 사진 5,779장을 사용했습니다. 이 결과의 적용 범위는 공개 데이터의 분류 과제이며, 공장 사진의 불량 위치 검출 성능은 별도 검증이 필요합니다.

## 구현과 검증

| 구성 | 확인할 수 있는 내용 |
| --- | --- |
| [초기 검사 앱](prototype/app.py) · [전처리와 점수 계산](prototype/core.py) | 사진의 비율을 유지해 입력 크기를 맞추고, 검사 점수 지도를 원래 사진 좌표로 되돌립니다. |
| [검사 영역 계산](geometry/mnc_harness/dino_surface_geometry_v1.py) | 겹치는 타일에서 검출된 부분을 원본 좌표로 합치고 연결된 영역을 찾습니다. |
| [검수 절차 도식](docs/demo/inspection-flow.svg) | 품목 선택, 사진 등록, 검수, 보고서 저장 순서를 한국어·베트남어로 볼 수 있습니다. |
| 저장된 보고서 | 같은 시연 결과를 [한국어](docs/demo/report-ko.pdf), [영어](docs/demo/report-en.pdf), [베트남어](docs/demo/report-vi.pdf) PDF로 비교할 수 있습니다. |

[검사 코드와 테스트 실행 방법](docs/implementation.md) · [원본 4개 저장소의 통합 범위](docs/implementation.md#원본별-통합-범위) · [발표 패키지](https://github.com/unknownamed/vietnam-inspection-public/releases/tag/final009)

## 대회와 팀

과학기술정보통신부와 정보통신기획평가원이 주최하고 국립창원대학교 SW중심대학사업단이 주관한 프로그램입니다. 국립창원대와 FPT대 학생 24명이 6개 연합팀을 꾸려 하노이에서 나흘간 제조 현장 과제를 개발했습니다. 우리 팀은 부품 외관 검사와 다국어 보고서 시연을 발표해 <strong>FPT코리아상(최우수상·3등)</strong>을 받았습니다.

<a href="https://www.changwon.ac.kr/portal/na/ntt/selectNttInfo.do?mi=13606&nttSn=1437157"><img src="docs/competition/hanoi-hackathon.png" width="720" alt="하노이 글로벌 AI 해커톤 무대 앞에 모인 대회 참가자 단체사진"></a>

하노이 글로벌 AI 해커톤 참가자 단체사진. 사진 제공 · 국립창원대학교.

[국립창원대 현장 기사](https://www.changwon.ac.kr/portal/na/ntt/selectNttInfo.do?mi=13606&nttSn=1436335) · [국립창원대 시상식 기사](https://www.changwon.ac.kr/portal/na/ntt/selectNttInfo.do?mi=13606&nttSn=1437157)

| [<img src="https://github.com/unknownamed.png?size=192" width="64" alt=""><br>황대겸](https://github.com/unknownamed) | [<img src="https://github.com/jaylee1017.png?size=192" width="64" alt=""><br>jaylee1017](https://github.com/jaylee1017) | [<img src="https://github.com/xhieupeo.png?size=192" width="64" alt=""><br>Tô Xuân Hiếu](https://github.com/xhieupeo) | [<img src="https://github.com/jac6767.png?size=192" width="64" alt=""><br>nqcuong](https://github.com/jac6767) |
| :---: | :---: | :---: | :---: |

[시연 사진 출처와 가공 내역](docs/demo/sample-source.md) · [샘플 이미지 이용 조건](docs/demo/sample-license.txt)
